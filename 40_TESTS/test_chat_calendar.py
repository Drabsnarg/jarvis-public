"""Calendar through Jarvis Chat: status facts, read tools, proposal cards and the trust boundary
(CJ's click, never model text, applies a previewed event, and only unchanged events apply).
All fakes; no network, no real Calendar."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import FakeKeyBackend, forbid_network_and_spawn, temp_home  # noqa: E402
from runtime_support import FakeClock  # noqa: E402
from test_calendar_production import FakeCalTransport, google_event  # noqa: E402
from test_chat_gmail import ScriptedLocal  # noqa: E402
from test_gmail_workflows import MemoryCredentials  # noqa: E402
from test_sphere_grants import tiny_registry  # noqa: E402
from jarvis_engine import (accounts, actionlog, availability, chat, config, core, db, gmail_oauth,  # noqa: E402
                           google_calendar, local, pause, wrapper)
from jarvis_engine.keystore import KeyStore  # noqa: E402

CAL_SCOPE = google_calendar.CAL_SCOPE


class ChatCalendarCase(unittest.TestCase):
    def setUp(self):
        self._iso = forbid_network_and_spawn()
        self._iso.__enter__()
        self.addCleanup(self._iso.__exit__, None, None, None)
        h = temp_home()
        self.base, self.home, self.vols = h.__enter__()
        self.addCleanup(h.__exit__, None, None, None)
        self.store = db.Store(self.home, self.base, self.vols)
        self.backend = MemoryCredentials()
        self.vault = gmail_oauth.GmailVault(self.backend)
        self.transport = FakeCalTransport()
        self.access = google_calendar.CalendarAccess(self.home, self.base, self.vols, vault=self.vault,
                                                     transport_factory=lambda _a, _c: self.transport)

    def start_core(self, replies):
        self.fake = ScriptedLocal(replies)
        engine = wrapper.Engine(config.load(), self.store, pause.PauseSwitch(self.store),
                                KeyStore(FakeKeyBackend({})), transport=lambda *a: (500, b""),
                                runner=lambda *a: (1, ""), local_transport=self.fake)
        self.c = core.Core(self.home, tiny_registry(), allowed_base=self.base, resolver=self.vols,
                           clock=FakeClock(), cfg=config.load(), grace_s=1.0, jobs={},
                           models_engine=engine, calendar=self.access)
        self.c.start()
        self.addCleanup(self.c.shutdown)
        self.log = actionlog.ActionLog(self.c.conn, ())
        local.switch(self.c.conn, self.log, True, "cj_cli")

    def connect(self):
        with self.store.connect() as conn:
            ident = accounts.save(conn, actionlog.ActionLog(conn, ()), {
                "id": None, "label": "CJ", "client_id": "fixture.apps.googleusercontent.com",
                "permissions": {k: k == "read" for k in accounts.SCOPES}, "revision": 0}, "cj_gui")
            availability._put(conn, "gmail_account_emails", json.dumps({ident: self.transport.account}))
        self.vault.set_client_secret(ident, "client-secret")
        self.vault.put(ident, {"access_token": "cal-a", "refresh_token": "cal-r", "scope": CAL_SCOPE,
                               "expires_at": 9999999999}, kind="calendar")
        return ident

    def ask(self, text):
        mid = chat.send(self.c.conn, self.log, text, "cj_gui", origin=None)
        self.c.tick()
        self.assertTrue(self.c.settle(20))
        return mid, chat.history(self.c.conn)[-1]


class Disconnected(ChatCalendarCase):
    def test_chat_names_the_exact_calendar_reason_and_offers_no_tools(self):
        self.start_core(["Calendar isn't connected yet."])
        _, reply = self.ask("What's on my calendar?")
        self.assertEqual(reply["state"], "done")
        system = self.fake.calls[0][1]["messages"][0]["content"]
        self.assertIn("calendar: No Google account is set up yet.", system)
        self.assertNotIn("calendar_agenda", system, "no Calendar tools while disconnected")


class ConnectedReads(ChatCalendarCase):
    def test_agenda_tool_loop_answers_from_events(self):
        self.connect()
        self.transport.items["e1"] = google_event()
        self.start_core(['TOOL {"tool": "calendar_agenda", "args": {}}',
                         "One event: Dentist, 3 to 4 pm."])
        _, reply = self.ask("What's today?")
        self.assertEqual(reply["text"], "One event: Dentist, 3 to 4 pm.")
        system = self.fake.calls[0][1]["messages"][0]["content"]
        self.assertIn("calendar_agenda", system)
        followup = self.fake.calls[1][1]["messages"][-1]["content"]
        self.assertIn("Dentist", followup, "the agenda reached the model")


class ProposalConfirmation(ChatCalendarCase):
    EVENT = {"title": "Lunch", "start": "2026-11-12T12:00:00-05:00", "end": "2026-11-12T13:00:00-05:00",
             "timezone": "America/New_York", "location": "", "guests": [], "description": "",
             "reminders": [], "notify_guests": False}

    def propose_script(self):
        return ['TOOL {"tool": "calendar_propose", "args": {"action": "create", "event": %s}}'
                % json.dumps(self.EVENT),
                "I prepared the event. Review the card and press Confirm."]

    def test_card_waits_and_cj_click_applies_once_behind_the_gate(self):
        self.connect()
        self.start_core(self.propose_script())
        _, reply = self.ask("Put lunch on my calendar")
        d = reply["draft"]
        self.assertEqual((d["kind"], reply["draft_state"], d["action"]), ("calendar_op", "waiting", "create"))
        self.assertEqual(d["event"]["title"], "Lunch")
        self.assertEqual(d["account"], "cj@example.test")
        self.assertEqual([c for c in self.transport.calls if c[0] == "insert"], [], "preview changed nothing")
        with self.assertRaises(chat.ChatRefused) as refused:
            chat.confirm(self.c.conn, self.log, None, reply["id"], "cj_gui", calendar=self.access,
                         calendar_mutations_enabled=False)
        self.assertEqual(refused.exception.code, "calendar_mutations_disabled")
        outcome = chat.confirm(self.c.conn, self.log, None, reply["id"], "cj_gui", calendar=self.access,
                               calendar_mutations_enabled=True)
        self.assertEqual(outcome["operation"]["action"], "create")
        self.assertEqual([c for c in self.transport.calls if c[0] == "insert"], [("insert", "none")])
        self.assertEqual(chat.history(self.c.conn)[-1]["draft_state"], "done")
        with self.assertRaises(chat.ChatRefused):
            chat.confirm(self.c.conn, self.log, None, reply["id"], "cj_gui", calendar=self.access,
                         calendar_mutations_enabled=True)
        self.assertEqual([c for c in self.transport.calls if c[0] == "insert"], [("insert", "none")],
                         "a second click cannot apply twice")

    def test_changed_event_invalidates_an_edit_confirmation(self):
        self.connect()
        self.transport.items["e1"] = google_event()
        moved = dict(self.EVENT, title="Dentist", start="2026-11-12T17:00:00-05:00",
                     end="2026-11-12T18:00:00-05:00", id="e1")
        self.start_core(['TOOL {"tool": "calendar_propose", "args": {"action": "edit", "event_id": "e1", '
                         '"event": %s}}' % json.dumps(moved),
                         "Reschedule prepared; confirm to apply."])
        _, reply = self.ask("Move the dentist to 5pm")
        self.assertEqual(reply["draft"]["original"]["title"], "Dentist", "the card shows the original values")
        self.transport.items["e1"]["summary"] = "Dentist CHANGED MEANWHILE"
        with self.assertRaises(chat.ChatRefused) as refused:
            chat.confirm(self.c.conn, self.log, None, reply["id"], "cj_gui", calendar=self.access,
                         calendar_mutations_enabled=True)
        self.assertEqual(refused.exception.code, "calendar_refused")
        self.assertIn("changed after this preview", refused.exception.detail)
        self.assertEqual([c for c in self.transport.calls if c[0] == "patch"], [], "nothing was applied")

    def test_recurring_series_proposals_are_refused_at_the_tool(self):
        self.connect()
        self.transport.items["r1"] = google_event("r1", recurringEventId="series-1")
        self.start_core(['TOOL {"tool": "calendar_propose", "args": {"action": "cancel", "event_id": "r1"}}',
                         "I can't change repeating series; do it in Google Calendar."])
        _, reply = self.ask("Cancel the standup series")
        self.assertIsNone(reply["draft"], "no card for a repeating series")
        followup = self.fake.calls[1][1]["messages"][-1]["content"]
        self.assertIn("repeating series", followup)


if __name__ == "__main__":
    unittest.main()
