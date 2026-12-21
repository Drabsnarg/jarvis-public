"""Google Calendar connection (slice 3): the incremental OAuth path, separate token storage,
transport error states, the production provider behind CalendarService previews, and the
dashboard runtime states. Fake Google and fake Credential Manager only; no network, no consent,
no real event."""
import io
import json
import sys
import unittest
import urllib.error
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import temp_home  # noqa: E402
from test_gmail_workflows import MemoryCredentials  # noqa: E402
from jarvis_engine import accounts, actionlog, availability, db, gmail_oauth, google_calendar  # noqa: E402
from jarvis_engine.calendar_connector import CalendarRefused  # noqa: E402
from jarvis_engine.gmail_api_transport import SCOPE  # noqa: E402
from jarvis_gui import runtime as gui_runtime  # noqa: E402

CAL_SCOPE = google_calendar.CAL_SCOPE


def google_event(ident="e1", summary="Dentist", start="2026-11-12T15:00:00-05:00",
                 end="2026-11-12T16:00:00-05:00", zone="America/New_York", **extra):
    row = {"id": ident, "summary": summary, "status": "confirmed",
           "start": {"dateTime": start, "timeZone": zone}, "end": {"dateTime": end, "timeZone": zone}}
    row.update(extra)
    return row


class FakeCalTransport:
    def __init__(self, account="cj@example.test"):
        self.account = account
        self.items = {}
        self.calls = []
        self.fail_identity = None

    def begin_operation(self):
        self.calls.append(("begin",))

    def identity(self):
        if self.fail_identity:
            raise self.fail_identity
        return self.account

    def events(self, time_min, time_max, q=None, limit=50, calendar_id="primary"):
        self.calls.append(("events", q))
        rows = [dict(v) for v in self.items.values()]
        if q:
            rows = [r for r in rows if q.lower() in (r.get("summary", "") + r.get("description", "")).lower()]
        return rows[:limit]

    def get_event(self, event_id, calendar_id="primary"):
        if event_id not in self.items:
            raise google_calendar.CalendarUnavailable("adapter_error", "That calendar or event was not found.")
        return dict(self.items[event_id])

    def insert(self, body, send_updates="none", calendar_id="primary"):
        self.calls.append(("insert", send_updates))
        ident = "made-%d" % (len(self.items) + 1)
        made = dict(body, id=ident, status="confirmed")
        self.items[ident] = made
        return made

    def patch(self, event_id, body, send_updates="none", calendar_id="primary"):
        self.calls.append(("patch", event_id, send_updates))
        self.items[event_id].update(body)
        return dict(self.items[event_id], id=event_id, status="confirmed")

    def delete(self, event_id, send_updates="none", calendar_id="primary"):
        self.calls.append(("delete", event_id, send_updates))
        self.items.pop(event_id, None)
        return {}


class OAuthPaths(unittest.TestCase):
    """Calendar consent is incremental and its tokens live apart from Gmail's."""

    def setUp(self):
        fixture = temp_home()
        self.base, self.home, self.vols = fixture.__enter__()
        self.addCleanup(fixture.__exit__, None, None, None)
        self.store = db.Store(self.home, self.base, self.vols)
        self.conn = self.store.open()
        self.addCleanup(self.conn.close)
        self.log = actionlog.ActionLog(self.conn, ())
        self.backend = MemoryCredentials()
        self.vault = gmail_oauth.GmailVault(self.backend)
        self.account = accounts.save(self.conn, self.log, {
            "id": None, "label": "CJ", "client_id": "fixture.apps.googleusercontent.com",
            "permissions": {k: k == "read" for k in accounts.SCOPES}, "revision": 0}, "cj_gui")
        self.conn.commit()

    def begin(self, purpose):
        return accounts.begin(self.conn, self.log, self.account, "http://127.0.0.1:4321/oauth/google/callback",
                              "cj_gui", vault=self.vault, exchange=lambda a: {}, purpose=purpose)

    def finish(self, url, tokens):
        state = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)["state"][0]
        accounts.finish(self.conn, self.log, state, "auth-code", "cj_gui", vault=self.vault,
                        exchange=lambda a: tokens)

    def test_calendar_consent_is_incremental_and_separate(self):
        with self.assertRaises(ValueError):
            self.begin("calendar")  # the Calendar permission is off: nothing is requested
        accounts.set_calendar_permission(self.conn, self.log, self.account, True, "cj_gui", vault=self.vault)
        url = self.begin("calendar")
        asked = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)["scope"][0].split()
        self.assertEqual(asked, [CAL_SCOPE], "exactly the Calendar events scope, nothing else")
        gmail_url = self.begin("gmail")
        asked = urllib.parse.parse_qs(urllib.parse.urlsplit(gmail_url).query)["scope"][0].split()
        self.assertEqual(asked, [SCOPE], "Gmail consent stays exactly gmail.modify")

    def test_finish_stores_calendar_tokens_without_touching_gmail(self):
        self.vault.set_client_secret(self.account, "client-secret")
        self.vault.put(self.account, {"access_token": "gm", "refresh_token": "gm-r", "scope": SCOPE,
                                      "expires_at": 9999999999})
        self.conn.execute("UPDATE connected_account SET status='connected', token_ref='ref' WHERE id=?",
                          (self.account,))
        accounts.set_calendar_permission(self.conn, self.log, self.account, True, "cj_gui", vault=self.vault)
        url = self.begin("calendar")
        self.finish(url, {"access_token": "cal-a", "refresh_token": "cal-r", "scope": CAL_SCOPE, "expires_in": 3600})
        saved = self.vault.read(self.account, "calendar")
        self.assertEqual(saved["refresh_token"], "cal-r")
        self.assertEqual(self.vault.read(self.account, "tokens")["refresh_token"], "gm-r", "Gmail tokens untouched")
        row = self.conn.execute("SELECT status, token_ref FROM connected_account WHERE id=?", (self.account,)).fetchone()
        self.assertEqual(tuple(row), ("connected", "ref"), "the Gmail connection record is untouched")
        self.assertIn("calendar", json.loads(availability._get(self.conn, "calendar:connected:" + self.account))["ref"])

    def test_wrong_scope_grants_are_refused(self):
        accounts.set_calendar_permission(self.conn, self.log, self.account, True, "cj_gui", vault=self.vault)
        self.vault.set_client_secret(self.account, "client-secret")
        url = self.begin("calendar")
        with self.assertRaises(ValueError):
            self.finish(url, {"access_token": "a", "refresh_token": "r", "scope": SCOPE, "expires_in": 3600})
        self.assertIsNone(self.vault.read(self.account, "calendar"))

    def test_permission_toggle_never_resets_the_gmail_connection(self):
        self.conn.execute("UPDATE connected_account SET status='connected', token_ref='ref' WHERE id=?",
                          (self.account,))
        accounts.set_calendar_permission(self.conn, self.log, self.account, True, "cj_gui", vault=self.vault)
        row = self.conn.execute("SELECT status, token_ref FROM connected_account WHERE id=?", (self.account,)).fetchone()
        self.assertEqual(tuple(row), ("connected", "ref"))


class TransportErrors(unittest.TestCase):
    def transport(self, opener):
        backend = MemoryCredentials()
        vault = gmail_oauth.GmailVault(backend)
        account = "a" * 32
        vault.set_client_secret(account, "client-secret")
        backend.write_application("Jarvis/gmail/%s/calendar" % account, json.dumps(
            {"access_token": "cal-a", "refresh_token": "cal-r", "scope": CAL_SCOPE,
             "expires_at": 9999999999}).encode())
        return google_calendar.CalendarRestTransport(account, "fixture.apps.googleusercontent.com", vault, opener)

    def http_error(self, code):
        def opener(request, timeout=10):
            raise urllib.error.HTTPError(request.full_url, code, "err", {}, io.BytesIO(b"body-sentinel"))
        return opener

    def test_status_codes_become_exact_states_with_instructions(self):
        for code, state in ((401, "token_revoked"), (403, "api_not_enabled"), (429, "provider_unavailable"),
                            (500, "provider_unavailable")):
            with self.subTest(code=code):
                with self.assertRaises(google_calendar.CalendarUnavailable) as caught:
                    self.transport(self.http_error(code)).identity()
                self.assertEqual(caught.exception.state, state)
                self.assertNotIn("body-sentinel", caught.exception.reason)
        with self.assertRaises(google_calendar.CalendarUnavailable) as caught:
            self.transport(self.http_error(403)).identity()
        self.assertIn("console.cloud.google.com", caught.exception.reason)
        self.assertIn("Google Calendar API", caught.exception.reason)

    def test_network_failure_and_bad_answers_are_redacted(self):
        def broken(request, timeout=10):
            raise urllib.error.URLError("no route; secret-echo")
        with self.assertRaises(google_calendar.CalendarUnavailable) as caught:
            self.transport(broken).identity()
        self.assertEqual(caught.exception.state, "network")
        self.assertNotIn("secret-echo", caught.exception.reason)


class ProviderAndService(unittest.TestCase):
    def setUp(self):
        self.transport = FakeCalTransport()
        self.provider = google_calendar.ProductionCalendarProvider(self.transport, "cj@example.test",
                                                                   zone="America/New_York")
        from jarvis_engine.calendar_connector import CalendarService
        self.service = CalendarService(self.provider)

    def test_agenda_maps_timezones_all_day_and_guests(self):
        self.transport.items["e1"] = google_event(attendees=[{"email": "Pat@example.test"}],
                                                  reminders={"overrides": [{"method": "popup", "minutes": 10}]})
        self.transport.items["e2"] = {"id": "e2", "summary": "Trip", "status": "confirmed",
                                      "start": {"date": "2026-11-13"}, "end": {"date": "2026-11-14"}}
        out = self.service.agenda("2026-11-12T00:00:00-05:00", "2026-11-15T00:00:00-05:00", "America/New_York")
        rows = {e["id"]: e for e in out["events"]}
        self.assertEqual(rows["e1"]["timezone"], "America/New_York")
        self.assertEqual(rows["e1"]["guests"], ["pat@example.test"])
        self.assertEqual(rows["e1"]["reminders"], [10])
        self.assertTrue(rows["e2"]["all_day"])
        self.assertEqual(rows["e1"]["source"], "Google Calendar", "honest source labeling")

    def test_create_edit_cancel_follow_the_previewed_notify_choice(self):
        event = {"title": "Lunch", "start": "2026-11-12T12:00:00-05:00", "end": "2026-11-12T13:00:00-05:00",
                 "timezone": "America/New_York", "location": "", "guests": ["pat@example.test"],
                 "description": "", "reminders": [10], "notify_guests": False}
        proposal = self.service.preview("create", event)
        made = self.service.confirm(proposal["id"], proposal["digest"])
        self.assertEqual(self.transport.calls[-1], ("insert", "none"), "guests are not emailed silently")
        self.assertIn(made["result"]["id"], self.transport.items)
        loud = dict(event, notify_guests=True, title="Loud lunch")
        proposal = self.service.preview("create", loud)
        self.service.confirm(proposal["id"], proposal["digest"])
        self.assertEqual(self.transport.calls[-1], ("insert", "all"), "only the previewed choice notifies")
        with self.assertRaises(CalendarRefused):
            self.service.confirm(proposal["id"], proposal["digest"])  # consumed: never applied twice

    def test_recurring_series_are_never_changed(self):
        self.transport.items["r1"] = google_event("r1", recurringEventId="series-1")
        self.provider.fetch_event("r1")
        event = {"title": "Moved", "start": "2026-11-12T15:00:00-05:00", "end": "2026-11-12T16:00:00-05:00",
                 "timezone": "America/New_York", "location": "", "guests": [], "description": "",
                 "reminders": [], "notify_guests": False, "id": "r1"}
        proposal = self.service.preview("edit", event, "r1")
        with self.assertRaises(CalendarRefused) as caught:
            self.service.confirm(proposal["id"], proposal["digest"])
        self.assertIn("repeating series", str(caught.exception))
        self.assertNotIn(("patch", "r1", "none"), self.transport.calls)

    def test_search_is_bounded_and_cached_for_cancel_previews(self):
        self.transport.items["e1"] = google_event(summary="Budget review?")
        rows = self.provider.search("budget", "2026-11-01T00:00:00-05:00", "2026-11-30T00:00:00-05:00")
        self.assertEqual([r["id"] for r in rows], ["e1"])
        proposal = self.service.preview("cancel", None, "e1")
        self.assertEqual(proposal["event"]["title"], "Budget review?")
        # v1.1.20 s3 (F0, D107, policy flip): a cancel is a permanent delete, so the confirm carries the CJ
        # click handler's approver, as the dashboard and chat handlers pass it
        out = self.service.confirm(proposal["id"], proposal["digest"], approver="cj_gui")
        self.assertEqual(self.transport.calls[-1], ("delete", "e1", "none"))
        self.assertEqual(out["operation"]["action"], "cancel")


class AccessAndRuntime(unittest.TestCase):
    def setUp(self):
        fixture = temp_home()
        self.base, self.home, self.vols = fixture.__enter__()
        self.addCleanup(fixture.__exit__, None, None, None)
        self.store = db.Store(self.home, self.base, self.vols)
        self.backend = MemoryCredentials()
        self.vault = gmail_oauth.GmailVault(self.backend)
        self.transport = FakeCalTransport()
        self.view = gui_runtime.RuntimeView(self.home, self.base, self.vols)
        self.addCleanup(self.view.close)
        self.view._calendar_vault = self.vault
        self.view._calendar_transport_factory = lambda _aid, _cid: self.transport

    def account(self, calendar_tokens=True):
        with self.store.connect() as conn:
            log = actionlog.ActionLog(conn, ())
            ident = accounts.save(conn, log, {
                "id": None, "label": "CJ", "client_id": "fixture.apps.googleusercontent.com",
                "permissions": {k: k == "read" for k in accounts.SCOPES}, "revision": 0}, "cj_gui")
            conn.execute("UPDATE connected_account SET status='connected' WHERE id=?", (ident,))
            availability._put(conn, "gmail_account_emails", json.dumps({ident: self.transport.account}))
        self.vault.set_client_secret(ident, "client-secret")
        if calendar_tokens:
            self.vault.put(ident, {"access_token": "cal-a", "refresh_token": "cal-r", "scope": CAL_SCOPE,
                                   "expires_at": 9999999999}, kind="calendar")
        return ident

    def test_states_consent_token_vault_and_wrong_account(self):
        access = self.view._calendar_access()
        with self.store.connect() as conn:
            self.assertEqual(access.overview(conn)["state"], "not_configured")
        ident = self.account(calendar_tokens=False)
        with self.store.connect() as conn:
            overview = access.overview(conn)
        self.assertEqual(overview["state"], "consent_required")
        self.assertIn("Connect Calendar", overview["reason"])
        self.vault.put(ident, {"access_token": "cal-a", "refresh_token": "cal-r", "scope": CAL_SCOPE,
                               "expires_at": 9999999999}, kind="calendar")
        with self.store.connect() as conn:
            self.assertEqual(access.overview(conn)["state"], "connected")
        self.transport.account = "other@example.test"
        with self.assertRaises(google_calendar.CalendarUnavailable) as caught:
            access.service()
        self.assertEqual(caught.exception.state, "wrong_account")
        self.transport.account = "cj@example.test"
        self.backend.fail = True
        with self.store.connect() as conn:
            self.assertEqual(access.overview(conn)["state"], "vault_unavailable")
        self.backend.fail = False

    def test_agenda_and_gated_mutations_through_the_dashboard(self):
        self.account()
        self.transport.items["e1"] = google_event()
        out = self.view.calendar_agenda()
        self.assertEqual((out["connected"], out["state"]), (True, "current"))
        self.assertEqual(out["events"][0]["title"], "Dentist")
        event = {"title": "Lunch", "start": "2026-11-12T12:00:00-05:00", "end": "2026-11-12T13:00:00-05:00",
                 "timezone": "America/New_York", "location": "", "guests": [], "description": "",
                 "reminders": [], "notify_guests": False}
        preview = self.view.calendar_action({"action": "preview", "operation": "create", "event": event})
        self.assertTrue(preview["ok"])
        with self.assertRaises(gui_runtime.RuntimeRefused) as refused:
            self.view.calendar_action({"action": "confirm", "proposal_id": preview["proposal"]["id"],
                                       "digest": preview["proposal"]["digest"]})
        self.assertIn("disabled until", refused.exception.message)
        self.assertEqual([c for c in self.transport.calls if c[0] == "insert"], [], "the gate held")
        self.view._calendar_mutations_enabled = True
        done = self.view.calendar_action({"action": "confirm", "proposal_id": preview["proposal"]["id"],
                                          "digest": preview["proposal"]["digest"]})
        self.assertTrue(done["ok"])
        self.assertEqual([c for c in self.transport.calls if c[0] == "insert"], [("insert", "none")])
        with self.store.connect() as conn:
            oplog = json.loads(availability._get(conn, "calendar:oplog"))
        self.assertEqual(oplog[-1]["action"], "create", "the operation journal recorded it")

    def test_disconnected_agenda_names_the_exact_reason(self):
        self.account(calendar_tokens=False)
        out = self.view.calendar_agenda()
        self.assertEqual(out["state"], "consent_required")
        self.assertIn("Connect Calendar", out["reason"])
        self.assertEqual(out["events"], [])


if __name__ == "__main__":
    unittest.main()
