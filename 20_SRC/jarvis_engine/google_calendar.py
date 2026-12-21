"""Google Calendar connection: the bounded REST transport, the production provider behind the
existing CalendarService preview/confirm boundary, and the connection-state reasons.

The Calendar authorization is its own incremental Google consent (accounts.begin purpose
"calendar", exactly the calendar.events scope) with its own Credential Manager entry
(Jarvis/gmail/<account>/calendar), so connecting or disconnecting Calendar never touches the
Gmail connection. All calls go to the one fixed host through the same bounded opener as
Gmail's; errors carry fixed words, never provider response text. Every mutation still goes
through CalendarService: an exact expiring preview, a digest-bound confirmation, and
sendUpdates follows the preview's own notify_guests choice - guests are never notified and
recurring series are never changed by this adapter (single instances and plain events only).
This module imports no network module; it reuses gmail_oauth's bounded Google machinery.
"""
import json
import time
import urllib.error
import urllib.parse

from .accounts import SCOPES
from .calendar_connector import CalendarRefused, CalendarService
from .gmail_oauth import (MAX_OPERATION_SECONDS, OAuthRefused, _bounded_response, google_request,
                          google_urlopen, refreshed_token)

CAL_SCOPE = SCOPES["calendar"]
ROOT = "https://www.googleapis.com/calendar/v3"
MAX_EVENTS = 50
RESPONSE_MAX = 512 * 1024

ROUTE = "Open Settings, Accounts & Connectors."
REASONS = {
    "not_configured": "No Google account is set up yet. " + ROUTE + " Add your Google Desktop client first.",
    "consent_required": "Calendar is not authorized yet. " + ROUTE + " Press Connect Calendar and finish "
                        "Google's browser consent (it is separate from Gmail's).",
    "token_missing": "The saved Calendar authorization was not found in Windows Credential Manager. "
                     + ROUTE + " Press Connect Calendar to reconnect.",
    "vault_unavailable": "Windows Credential Manager could not be read, so the saved Calendar authorization "
                         "is unavailable. Sign in to Windows normally, then reconnect in Settings if it persists.",
    "api_not_enabled": "Google answered 'permission denied'. Usually the Google Calendar API is not enabled "
                       "for your Google Cloud project: open console.cloud.google.com, choose your project, "
                       "open 'APIs & Services', enable 'Google Calendar API', wait a minute, then try again. "
                       "If it is already enabled, reconnect Calendar to grant the permission again.",
    "token_expired": "The Calendar authorization expired. " + ROUTE + " Press Connect Calendar to reconnect.",
    "token_revoked": "Google no longer accepts the saved Calendar authorization (it may have been revoked). "
                     + ROUTE + " Press Connect Calendar to reconnect.",
    "wrong_account": "The Google account answering for Calendar is not the connected one. Reconnect Calendar "
                     "and pick the right account in Google's chooser.",
    "provider_unavailable": "Google Calendar did not answer. Try again in a minute.",
    "network": "Google Calendar could not be reached. Check this PC's connection and try again.",
    "adapter_error": "Calendar answered in a way Jarvis did not understand. Nothing was changed.",
    "connected": "Calendar is connected.",
}


class CalendarUnavailable(ValueError):
    def __init__(self, state, reason=None):
        super().__init__(reason or REASONS.get(state, REASONS["not_configured"]))
        self.state = state
        self.reason = reason or REASONS.get(state, REASONS["not_configured"])


class CalendarRestTransport:
    """Fixed-host Calendar v3 adapter; bounded, redacted, calendar.events scope only."""

    def __init__(self, account_id, client_id, vault, opener=google_urlopen, request_timeout=10):
        self.account_id, self.client_id, self.vault, self.opener = account_id, client_id, vault, opener
        self.request_timeout = request_timeout
        self.deadline = None

    def begin_operation(self):
        self.deadline = time.monotonic() + MAX_OPERATION_SECONDS

    def check_timeout(self):
        if self.deadline is not None and self.deadline <= time.monotonic():
            raise CalendarUnavailable("provider_unavailable", "The Calendar operation exceeded its time limit.")

    def _request(self, method, path, query=None, body=None):
        token = refreshed_token(self.vault, self.account_id, self.client_id, opener=self.opener,
                                kind="calendar", scope=CAL_SCOPE, what="Calendar")
        url = ROOT + path + (("?" + urllib.parse.urlencode(query, doseq=True)) if query else "")
        headers = {"Authorization": "Bearer " + token, "Accept": "application/json"}
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = google_request(url, data=data, headers=headers, method=method)
        try:
            self.check_timeout()
            timeout = self.request_timeout if self.deadline is None else \
                min(self.request_timeout, max(0.05, self.deadline - time.monotonic()))
            raw = _bounded_response(self.opener, req, timeout, RESPONSE_MAX)
            if len(raw) > RESPONSE_MAX:
                raise CalendarUnavailable("adapter_error")
            if not raw and method == "DELETE":
                return {}  # a cancelled event answers 204 with an empty body
            result = json.loads(raw.decode("utf-8"))
            if not isinstance(result, dict):
                raise CalendarUnavailable("adapter_error")
            return result
        except (CalendarUnavailable, OAuthRefused):
            raise
        except urllib.error.HTTPError as ex:
            code = ex.code
            ex.close()
            if code == 401:
                raise CalendarUnavailable("token_revoked") from None
            if code == 403:
                raise CalendarUnavailable("api_not_enabled") from None
            if code == 404:
                raise CalendarUnavailable("adapter_error", "That calendar or event was not found. Refresh and "
                                                            "preview again; nothing was changed.") from None
            if code == 429 or code >= 500:
                raise CalendarUnavailable("provider_unavailable") from None
            raise CalendarUnavailable("adapter_error") from None
        except TimeoutError:
            raise CalendarUnavailable("provider_unavailable") from None
        except (urllib.error.URLError, OSError):
            raise CalendarUnavailable("network") from None
        except ValueError:
            raise CalendarUnavailable("adapter_error") from None

    def identity(self):
        result = self._request("GET", "/calendars/primary")
        ident = result.get("id")
        if not isinstance(ident, str) or "@" not in ident:
            raise CalendarUnavailable("adapter_error", "Google did not name the primary calendar's account.")
        return ident.lower()

    def list_calendars(self):
        result = self._request("GET", "/users/me/calendarList", {"maxResults": 50})
        items = result.get("items", [])
        if not isinstance(items, list):
            raise CalendarUnavailable("adapter_error")
        return [{"id": str(i.get("id", ""))[:200], "summary": str(i.get("summary", ""))[:200],
                 "primary": bool(i.get("primary"))} for i in items if isinstance(i, dict)][:50]

    def events(self, time_min, time_max, q=None, limit=MAX_EVENTS, calendar_id="primary"):
        query = {"timeMin": time_min, "timeMax": time_max, "singleEvents": "true", "orderBy": "startTime",
                 "maxResults": min(int(limit), MAX_EVENTS)}
        if q:
            query["q"] = str(q)[:200]
        result = self._request("GET", "/calendars/%s/events" % urllib.parse.quote(calendar_id, safe=""), query)
        items = result.get("items", [])
        if not isinstance(items, list) or len(items) > MAX_EVENTS:
            raise CalendarUnavailable("adapter_error")
        return [i for i in items if isinstance(i, dict)]

    def get_event(self, event_id, calendar_id="primary"):
        return self._request("GET", "/calendars/%s/events/%s" % (urllib.parse.quote(calendar_id, safe=""),
                                                                 urllib.parse.quote(str(event_id), safe="")))

    def insert(self, body, send_updates="none", calendar_id="primary"):
        return self._request("POST", "/calendars/%s/events" % urllib.parse.quote(calendar_id, safe=""),
                             {"sendUpdates": send_updates}, body)

    def patch(self, event_id, body, send_updates="none", calendar_id="primary"):
        return self._request("PATCH", "/calendars/%s/events/%s" % (urllib.parse.quote(calendar_id, safe=""),
                                                                   urllib.parse.quote(str(event_id), safe="")),
                             {"sendUpdates": send_updates}, body)

    def delete(self, event_id, send_updates="none", calendar_id="primary"):
        return self._request("DELETE", "/calendars/%s/events/%s" % (urllib.parse.quote(calendar_id, safe=""),
                                                                    urllib.parse.quote(str(event_id), safe="")),
                             {"sendUpdates": send_updates})


# ---------------------------------------------------------------- event mapping
def _clean(value, limit):
    return " ".join(str(value or "").split())[:limit]


def row_from_google(item, zone):
    """One Google event as the CalendarService's canonical shape (timezone-aware display)."""
    start, end = item.get("start") or {}, item.get("end") or {}
    all_day = "date" in start
    start_value = start.get("dateTime") or ((start.get("date") or "") + "T00:00:00+00:00")
    end_value = end.get("dateTime") or ((end.get("date") or "") + "T00:00:00+00:00")
    guests = [a.get("email", "").lower() for a in (item.get("attendees") or []) if isinstance(a, dict)
              and isinstance(a.get("email"), str)][:20]
    overrides = ((item.get("reminders") or {}).get("overrides") or [])
    reminders = sorted({int(o["minutes"]) for o in overrides if isinstance(o, dict)
                        and isinstance(o.get("minutes"), int) and 0 <= o["minutes"] <= 10080})[:5]
    return {"id": _clean(item.get("id"), 80), "title": _clean(item.get("summary"), 200) or "(no title)",
            "start": start_value, "end": end_value, "timezone": start.get("timeZone") or zone,
            "location": _clean(item.get("location"), 500), "guests": sorted(set(g for g in guests if "@" in g)),
            "description": str(item.get("description") or "")[:4000], "reminders": reminders,
            "notify_guests": False, "all_day": all_day,
            "recurring": bool(item.get("recurringEventId") or item.get("recurrence")),
            "status": _clean(item.get("status"), 40)}


def google_from_row(event):
    """The Google request body for one validated CalendarService event."""
    body = {"summary": event["title"], "location": event["location"], "description": event["description"],
            "start": {"dateTime": event["start"], "timeZone": event["timezone"]},
            "end": {"dateTime": event["end"], "timeZone": event["timezone"]},
            "attendees": [{"email": g} for g in event["guests"]],
            "reminders": {"useDefault": not event["reminders"],
                          "overrides": [{"method": "popup", "minutes": m} for m in event["reminders"]]}}
    if not event["reminders"]:
        body["reminders"].pop("overrides")
    return body


class ProductionCalendarProvider:
    """The CalendarService provider over the REST transport. Reads cache the rows the service
    needs for cancel previews; mutations never touch a recurring series and sendUpdates always
    follows the previewed notify_guests choice."""

    source_label = "Google Calendar"

    def __init__(self, transport, account, calendar="primary", zone="UTC"):
        self.transport = transport
        self.account = account
        self.calendar = calendar
        self.zone = zone
        self.events = []  # the service reads this cache for cancel previews

    def _remember(self, rows):
        by_id = {e["id"]: e for e in self.events}
        for row in rows:
            by_id[row["id"]] = row
        self.events = list(by_id.values())[-200:]

    def _rows(self, items):
        rows = []
        for item in items:
            row = row_from_google(item, self.zone)
            if row["id"] and row.get("status") != "cancelled":
                rows.append(row)
        self._remember(rows)
        return rows

    def agenda(self, start, end, timezone):
        self.transport.begin_operation()
        rows = self._rows(self.transport.events(start, end, limit=MAX_EVENTS, calendar_id=self.calendar))
        for row in rows:
            row.setdefault("timezone", timezone)
        return rows[:MAX_EVENTS]

    def search(self, text, start, end):
        self.transport.begin_operation()
        return self._rows(self.transport.events(start, end, q=text, limit=25, calendar_id=self.calendar))

    def fetch_event(self, event_id):
        self.transport.begin_operation()
        rows = self._rows([self.transport.get_event(event_id, calendar_id=self.calendar)])
        if not rows:
            raise CalendarRefused("Calendar event is missing; refresh and preview again.")
        return rows[0]

    def _refuse_recurring(self, event_id):
        current = next((e for e in self.events if e.get("id") == event_id), None) or self.fetch_event(event_id)
        if current.get("recurring"):
            raise CalendarRefused("That event belongs to a repeating series. Jarvis does not change repeating "
                                  "series; change it in Google Calendar yourself.")
        return current

    def apply(self, action, event_id, event):
        self.transport.begin_operation()
        send = "all" if (event and event.get("notify_guests")) else "none"
        if action == "create":
            made = self.transport.insert(google_from_row(event), send_updates=send, calendar_id=self.calendar)
            row = row_from_google(made, self.zone)
            self._remember([row])
            return row
        if action == "edit":
            self._refuse_recurring(event_id)
            made = self.transport.patch(event_id, google_from_row(event), send_updates=send,
                                        calendar_id=self.calendar)
            row = row_from_google(made, self.zone)
            self._remember([row])
            return row
        if action == "cancel":
            before = self._refuse_recurring(event_id)
            send = "all" if (before.get("notify_guests") or (event or {}).get("notify_guests")) else "none"
            self.transport.delete(event_id, send_updates=send, calendar_id=self.calendar)
            self.events = [e for e in self.events if e.get("id") != event_id]
            return before
        raise CalendarRefused("Unsupported Calendar action.")


class CalendarAccess:
    """Connection state and per-account composition for the dashboard, chat and the brief."""

    def __init__(self, home, allowed_base=None, resolver=None, vault=None, opener=None,
                 transport_factory=None, clock=time.time):
        from . import dataroot
        self.home = home
        self.allowed_base = allowed_base if allowed_base is not None else dataroot.ALLOWED_BASE
        self.resolver = resolver
        self._vault = vault
        self._opener = opener
        self._transport_factory = transport_factory
        self.clock = clock

    def vault(self):
        if self._vault is None:
            from . import keystore
            from .gmail_oauth import GmailVault
            self._vault = GmailVault(keystore.WinCredBackend())
        return self._vault

    def _store(self):
        from . import db
        return db.Store(self.home, self.allowed_base, self.resolver)

    def account_states(self, conn):
        from . import availability
        rows = conn.execute("SELECT id, label, client_id, permissions FROM connected_account ORDER BY rowid").fetchall()
        try:
            email_map = json.loads(availability._get(conn, "gmail_account_emails") or "{}")
        except ValueError:
            email_map = {}
        out = []
        vault = self.vault()
        for ident, label, client_id, permissions in rows:
            try:
                client = bool(client_id and vault.read(ident, "client"))
                tokens = vault.read(ident, "calendar") if client else None
            except Exception as ex:
                from .keystore import KeyStoreUnavailable
                state = "vault_unavailable" if isinstance(ex, KeyStoreUnavailable) else "adapter_error"
                out.append({"id": ident, "label": label, "state": state, "reason": REASONS[state], "email": ""})
                continue
            if not client:
                state = "not_configured"
            elif not isinstance(tokens, dict):
                state = "consent_required"
            elif not tokens.get("refresh_token"):
                state = "token_missing"
            else:
                state = "connected"
            permitted = bool(json.loads(permissions or "{}").get("calendar"))
            out.append({"id": ident, "label": label, "state": state,
                        "permission_on": permitted, "email": email_map.get(ident, ""),
                        "reason": REASONS.get(state, REASONS["not_configured"])})
        return out

    def overview(self, conn):
        try:
            accounts = self.account_states(conn)
        except Exception:
            return {"state": "adapter_error", "reason": REASONS["adapter_error"], "accounts": []}
        if not accounts:
            return {"state": "not_configured", "reason": REASONS["not_configured"], "accounts": []}
        connected = [a for a in accounts if a["state"] == "connected"]
        if connected:
            email = connected[0]["email"]
            reason = ("Calendar is connected as %s." % email) if email else REASONS["connected"]
            return {"state": "connected", "reason": reason, "accounts": accounts}
        first = accounts[0]
        return {"state": first["state"], "reason": first["reason"], "accounts": accounts}

    def service(self, account_id=None, zone="UTC"):
        """A ready CalendarService (with its production provider) for one connected account, or
        CalendarUnavailable with the exact state and sentence."""
        with self._store().connect() as conn:
            accounts = self.account_states(conn)
            match = [a for a in accounts if a["id"] == account_id] if account_id else \
                [a for a in accounts if a["state"] == "connected"]
            if not match:
                if account_id or not accounts:
                    raise CalendarUnavailable("not_configured")
                raise CalendarUnavailable(accounts[0]["state"], accounts[0]["reason"])
            account = match[0]
            if account["state"] != "connected":
                raise CalendarUnavailable(account["state"], account["reason"])
            row = conn.execute("SELECT client_id FROM connected_account WHERE id=?", (account["id"],)).fetchone()
        if self._transport_factory is not None:
            transport = self._transport_factory(account["id"], row[0])
        else:
            transport = CalendarRestTransport(account["id"], row[0], self.vault(),
                                              self._opener or google_urlopen)
        live = transport.identity()
        if account["email"] and live != account["email"]:
            raise CalendarUnavailable("wrong_account")
        provider = ProductionCalendarProvider(transport, live, zone=zone)
        return CalendarService(provider)
