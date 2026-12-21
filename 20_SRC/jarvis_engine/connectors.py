"""Read-only digest connectors: Calendar and Gmail (D12; D33 part 8; 10_DOCS/FULLRUN_DESIGN.md part 8).

CalendarConnector.today(day) -> [{"time", "title"}] (at most 20, one plain line each) and
MailConnector.unread(senders) -> {"total", "by_sender": {sender: count}} (counts only: no subject, no
body). Their transports are INJECTED (audit S2-5 rule); the real ones would be wired only in
production.py, which refuses in this round. Each connector also needs CJ's switch (engine_state
connector:<name>, off by default, CJ only, logged). gather() turns them into the digest's plain
"Today" lines; while off or unwired it says "Calendar/Email: not connected.", and a failure says
"could not be read today" without stopping the digest. The data is personal (sensitive): it goes
only into CJ's own digest email, never to a model.
"""
import json
import re

from . import control
from .openai_compat import InjectionRequired

NAMES = ("calendar", "gmail")
KEY, SENDERS = "connector:", "connector:key_senders"
MAX_EVENTS = 20
_CTRL = re.compile(r"[\x00-\x1f\x7f]+")
_TIME = re.compile(r"(?:T|^)(\d{2}:\d{2})")
_SENDER = re.compile(r"^[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9.-]{1,120}\.[A-Za-z]{2,24}$")


class ConnectorRefused(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _line(text, limit=120):
    return re.sub(r"\s+", " ", _CTRL.sub(" ", str(text or ""))).strip()[:limit]


class CalendarConnector:
    def __init__(self, transport=None):
        if not callable(transport):
            raise InjectionRequired("CalendarConnector needs an explicit transport (no default real one)")
        self.transport = transport

    def today(self, day):
        rows = self.transport(day.isoformat())
        if not isinstance(rows, list):
            raise ValueError("not a list")
        out = []
        for r in rows[:MAX_EVENTS]:
            if not isinstance(r, dict):
                continue
            m = _TIME.search(str(r.get("start", "")))
            out.append({"time": m.group(1) if m else "all day", "title": _line(r.get("summary")) or "(no title)"})
        return sorted(out, key=lambda e: (e["time"] != "all day", e["time"]))


class MailConnector:
    def __init__(self, transport=None):
        if not callable(transport):
            raise InjectionRequired("MailConnector needs an explicit transport (no default real one)")
        self.transport = transport

    def unread(self, senders):
        r = self.transport(list(senders))
        if not isinstance(r, dict) or not isinstance(r.get("total"), int):
            raise ValueError("bad answer")
        by = r.get("by_sender") or {}
        return {"total": max(0, r["total"]),
                "by_sender": {s: int(by[s]) for s in senders if isinstance(by.get(s), int) and by[s] > 0}}


class Connectors:
    """What the core holds: the wired connectors (None each, as shipped)."""

    def __init__(self, calendar=None, gmail=None):
        self.calendar, self.gmail = calendar, gmail


def on(conn, name):
    try:
        r = conn.execute("SELECT value FROM engine_state WHERE key = ?", (KEY + name,)).fetchone()
    except Exception:
        return False
    return bool(r) and r[0] == "on"


def switch(conn, log, name, want_on, actor):
    if actor not in control.CJ_ACTORS:
        raise ConnectorRefused("not_cj")
    if name not in NAMES or not isinstance(want_on, bool):
        raise ConnectorRefused("bad_request")
    conn.execute("INSERT INTO engine_state (key, value, ts) VALUES (?, ?, datetime('now')) ON CONFLICT(key) DO UPDATE "
                 "SET value = excluded.value, ts = excluded.ts", (KEY + name, "on" if want_on else "off"))
    log.write("setting", "jarvis", actor, code="connector", detail="%s=%s" % (name, "on" if want_on else "off"))
    return want_on


def senders(conn):
    try:
        r = conn.execute("SELECT value FROM engine_state WHERE key = ?", (SENDERS,)).fetchone()
        v = json.loads(r[0]) if r else []
        return [s for s in v if isinstance(s, str) and _SENDER.match(s)][:20]
    except Exception:
        return []


def set_senders(conn, log, values, actor):
    if actor not in control.CJ_ACTORS:
        raise ConnectorRefused("not_cj")
    values = [v.strip() for v in values if v.strip()]
    if len(values) > 20 or not all(_SENDER.match(v) for v in values):
        raise ConnectorRefused("bad_sender")
    conn.execute("INSERT INTO engine_state (key, value, ts) VALUES (?, ?, datetime('now')) ON CONFLICT(key) DO UPDATE "
                 "SET value = excluded.value, ts = excluded.ts", (SENDERS, json.dumps(values)))
    log.write("setting", "jarvis", actor, code="connector_senders", detail="count=%d" % len(values))
    return values


def status(conn, wired=None):
    """{name: "connected" | "switched on, not set up" | "off"}."""
    out = {}
    for n in NAMES:
        has = wired is not None and getattr(wired, n, None) is not None
        out[n] = "connected" if on(conn, n) and has else ("switched on, not set up" if on(conn, n) else "off")
    return out


def gather(conn, wired, day):
    """The digest's "Today" lines (plain words)."""
    cal = wired.calendar if wired is not None and on(conn, "calendar") else None
    mail = wired.gmail if wired is not None and on(conn, "gmail") else None
    if cal is None and mail is None:
        return ["Calendar/Email: not connected."]
    lines = []
    if cal is None:
        lines.append("Calendar: not connected.")
    else:
        try:
            ev = cal.today(day)
            lines.append("Today's calendar: " + ("; ".join("%s %s" % (e["time"], e["title"]) for e in ev) + "."
                                                if ev else "nothing planned."))
        except Exception:
            lines.append("Calendar: could not be read today.")
    if mail is None:
        lines.append("Email: not connected.")
    else:
        try:
            keys = senders(conn)
            r = mail.unread(keys)
            by = ", ".join("%s %d" % (s, n) for s, n in sorted(r["by_sender"].items()))
            lines.append("Unread email: %d in all%s." % (r["total"], ("; from your key senders: " + by) if by else
                                                         ("; none from your key senders" if keys else "")))
        except Exception:
            lines.append("Email: could not be read today.")
    return lines
