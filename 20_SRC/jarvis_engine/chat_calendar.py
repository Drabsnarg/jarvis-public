"""Jarvis Chat's Calendar tools (slice: Calendar workflows in chat).

The chat model may read the connected Google Calendar (agenda, search, one event) and may
PREPARE event proposals: create, edit (reschedule) or cancel. A proposal becomes a card on the
reply with the exact preview (account, calendar, title, start, end, timezone, guests, location,
description, reminders, and the original values for a change); only CJ's click executes it,
bound to the proposal digest and expiry, after the event is re-read and found unchanged.
Model text is never a confirmation; recurring series are never changed; guests are only
notified when the preview said so.
"""
import json

from .calendar_connector import CalendarRefused
from .google_calendar import CalendarUnavailable

MAX_RESULT_CHARS = 4000
PROPOSAL_PREFIX = "calendar:proposal:"

TOOLS_HELP = """You can also use CJ's connected Google Calendar through these tools, and only these:
- calendar_status {}
- calendar_agenda {"start":"<iso>","end":"<iso>"} (both optional; default the next 7 days)
- calendar_search {"text":"...","start":"<iso>","end":"<iso>"} (text in event titles and notes)
- calendar_event {"id":"<event id>"}
- calendar_propose {"action":"create","event":{"title":"...","start":"<iso with offset>","end":"<iso>",
  "timezone":"America/New_York","location":"","guests":[],"description":"","reminders":[10],"notify_guests":false}}
  or {"action":"edit","event_id":"...","event":{...full event...}} or {"action":"cancel","event_id":"..."}
  (attaches the exact event preview to your reply; ONLY CJ's click can apply it; never claim an
  event was created, moved or cancelled. Repeating series cannot be changed.)"""

TOOL_NAMES = ("calendar_status", "calendar_agenda", "calendar_search", "calendar_event", "calendar_propose")
_COMPARED = ("title", "start", "end", "timezone", "location", "guests", "description")


def _service(access, holder, zone):
    if holder.get("cal") is None:
        holder["cal"] = access.service(zone=zone)
    return holder["cal"]


def _window(args, days=7):
    import datetime as dt
    now = dt.datetime.now().astimezone()
    start = args.get("start") or now.isoformat()
    end = args.get("end") or (now + dt.timedelta(days=days)).isoformat()
    return str(start)[:64], str(end)[:64]


def _store_proposal(conn, proposal, original, account):
    payload = {"proposal": proposal, "original": original, "account": account}
    conn.execute("INSERT INTO engine_state (key, value, ts) VALUES (?, ?, datetime('now')) ON CONFLICT(key) "
                 "DO UPDATE SET value = excluded.value, ts = excluded.ts",
                 (PROPOSAL_PREFIX + proposal["id"], json.dumps(payload)))


def load_proposal(conn, proposal_id):
    row = conn.execute("SELECT value FROM engine_state WHERE key = ?", (PROPOSAL_PREFIX + str(proposal_id),)).fetchone()
    if not row:
        return None
    try:
        payload = json.loads(row[0])
    except ValueError:
        return None
    return payload if isinstance(payload, dict) and isinstance(payload.get("proposal"), dict) else None


def drop_proposal(conn, proposal_id):
    conn.execute("DELETE FROM engine_state WHERE key = ?", (PROPOSAL_PREFIX + str(proposal_id),))


def _card(proposal, original, account):
    event = proposal.get("event") or {}
    return {"kind": "calendar_op", "proposal_id": proposal["id"], "digest": proposal["digest"],
            "action": proposal["action"], "account": account, "calendar": proposal.get("calendar", "primary"),
            "event": {k: event.get(k) for k in ("title", "start", "end", "timezone", "location", "guests",
                                                 "description", "reminders", "notify_guests")},
            "event_id": proposal.get("event_id"), "original": original, "expires": proposal["expires"]}


def run(access, conn, holder, pending, tool, args, zone="UTC"):
    """One chat Calendar tool call. Returns {"ok", "why", "result"}; never raises. A produced
    proposal waits in `pending` to become the reply's confirmation card."""
    args = args if isinstance(args, dict) else {}
    try:
        if tool == "calendar_status":
            return {"ok": True, "why": "ok", "result": access.overview(conn)}
        svc = _service(access, holder, zone)
        if tool == "calendar_agenda":
            start, end = _window(args)
            return {"ok": True, "why": "ok", "result": svc.agenda(start, end, zone)}
        if tool == "calendar_search":
            start, end = _window(args, days=30)
            rows = svc.provider.search(str(args.get("text") or "")[:200], start, end)
            return {"ok": True, "why": "ok", "result": {"events": rows}}
        if tool == "calendar_event":
            return {"ok": True, "why": "ok", "result": svc.provider.fetch_event(args.get("id"))}
        if tool == "calendar_propose":
            action = args.get("action")
            if action not in ("create", "edit", "cancel"):
                return {"ok": False, "why": "calendar_propose action must be create, edit or cancel"}
            original = None
            if action in ("edit", "cancel"):
                original = svc.provider.fetch_event(args.get("event_id"))
                if original.get("recurring"):
                    return {"ok": False, "why": "That event belongs to a repeating series; Jarvis does not "
                                                "change repeating series. Tell CJ to change it in Google Calendar."}
            proposal = svc.preview(action, args.get("event"), args.get("event_id"))
            account = getattr(svc.provider, "account", "")
            _store_proposal(conn, proposal, original, account)
            pending["card"] = _card(proposal, original, account)
            return {"ok": True, "why": "ok", "result": {"attached": "The exact Calendar preview is attached to "
                    "your reply as a card. Tell CJ what it proposes and that only their Confirm click can apply "
                    "it.", "action": action, "expires": proposal["expires"]}}
        return {"ok": False, "why": "unknown_tool"}
    except CalendarUnavailable as ex:
        return {"ok": False, "why": ex.reason, "state": ex.state}
    except CalendarRefused as ex:
        return {"ok": False, "why": str(ex)[:300]}
    except (ValueError, TypeError) as ex:
        return {"ok": False, "why": str(ex)[:300] or "invalid_arguments"}
    except Exception as ex:
        return {"ok": False, "why": "calendar_error_" + type(ex).__name__}


def confirm(conn, access, card, zone="UTC", approver=None):
    """Execute one previewed Calendar operation after CJ's click (trusted path only). Revalidates
    expiry, digest, account and - for a change - that the event is still exactly what the preview
    showed. Raises ValueError with a plain sentence on any mismatch; applies once."""
    import time
    stored = load_proposal(conn, card.get("proposal_id"))
    if not stored:
        raise ValueError("That Calendar preview was not found; ask for a fresh one")
    proposal = stored["proposal"]
    if time.time() >= float(proposal.get("expires", 0)):
        drop_proposal(conn, card.get("proposal_id"))
        raise ValueError("The Calendar preview expired; ask for a fresh one")
    if card.get("digest") != proposal.get("digest"):
        raise ValueError("The confirmation does not match the exact preview")
    svc = access.service(zone=zone)
    live_account = getattr(svc.provider, "account", "")
    if stored.get("account") and live_account and stored["account"] != live_account:
        raise ValueError("The connected Google account changed; ask for a fresh preview")
    original = stored.get("original")
    if original:
        current = svc.provider.fetch_event(proposal.get("event_id"))
        for key in _COMPARED:
            if current.get(key) != original.get(key):
                raise ValueError("The event changed after this preview (%s differs); ask for a fresh one" % key)
    svc.proposals[proposal["id"]] = proposal
    outcome = svc.confirm(proposal["id"], proposal["digest"], approver=approver)
    drop_proposal(conn, card.get("proposal_id"))
    return outcome
