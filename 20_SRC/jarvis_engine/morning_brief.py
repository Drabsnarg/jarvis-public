"""D159: the morning brief. One code-written text over today's calendar, mail needing attention, tasks and pending cards.

No model call, no network, no send: everything is read from Jarvis's own records or from the dashboard's Situation facts
(daily_brief's source) and written by code. Mail privacy is the existing Daily Brief's: counts and subject lines only, never
bodies or snippets. Calendar lines are time and title only. Task lines are "Task <id> (<agent>): <state>" and the
chat_report.waiting_on_cj line; never a task's text, reason or result.

Delivery (deliver_if_due): once per local day at a CJ-set time (default OFF), as ONE local notification of COUNTS ONLY
(source "morning_brief", category "brief"); never by email or to a phone. The day key lives in engine_state so a restart never sends it
twice; the day key and the notification are written in one transaction. Held through the notification quiet hours (same day),
caught up when the PC starts late, expired at local midnight (the next day has its own). The full text is rendered on demand
(chat /morning) and is not stored.
"""
import datetime as dt
import json
import re
import time

from . import agents, approval_queue, control, notifications

KEY_SETTINGS = "brief:settings"
KEY_DAY = "brief:day"  # engine_state: the local day (YYYY-MM-DD) whose brief was delivered
DEFAULTS = {"enabled": False, "time": "08:00"}
_HHMM = re.compile(r"(?:[01]\d|2[0-3]):[0-5]\d")
MAX_LINES = 8
CAL_OK = ("current", "empty")
GMAIL_OK = ("connected", "degraded")
WHERE = {"Gmail": "Open the dashboard, Gmail drawer, to connect or reconnect it.",
         "Calendar": "Open the dashboard, Calendar drawer, to connect or reconnect it."}


class BriefRefused(ValueError):
    pass


# ---------------------------------------------------------------- settings (CJ only)
def _get(conn, key):
    r = conn.execute("SELECT value FROM engine_state WHERE key = ?", (key,)).fetchone()
    return r[0] if r else None


def _put(conn, key, value):
    conn.execute("INSERT INTO engine_state (key, value, ts) VALUES (?, ?, datetime('now')) ON CONFLICT(key) DO UPDATE SET "
                 "value = excluded.value, ts = excluded.ts", (key, value))


def settings(conn):
    out = dict(DEFAULTS)
    try:
        saved = json.loads(_get(conn, KEY_SETTINGS) or "{}")
    except ValueError:
        saved = {}
    if isinstance(saved, dict):
        if type(saved.get("enabled")) is bool:
            out["enabled"] = saved["enabled"]
        if isinstance(saved.get("time"), str) and _HHMM.fullmatch(saved["time"]):
            out["time"] = saved["time"]
    return out


def save_settings(conn, log, values, actor):
    """CJ turns the brief on or off and sets its time; logged as a "setting" row. Nobody else can (alerts.set_setting's rule)."""
    if actor not in control.CJ_ACTORS:
        raise PermissionError("not_cj")
    if not isinstance(values, dict) or not values or set(values) - set(DEFAULTS):
        raise ValueError("unknown setting")
    merged = settings(conn)
    merged.update(values)
    if type(merged["enabled"]) is not bool or not isinstance(merged["time"], str) or not _HHMM.fullmatch(merged["time"]):
        raise ValueError("The morning brief takes on/off and a 24-hour HH:MM time.")
    _put(conn, KEY_SETTINGS, json.dumps(merged, separators=(",", ":")))
    log.write("setting", "jarvis", actor, code="morning_brief", detail="%s %s" % ("on" if merged["enabled"] else "off", merged["time"]))
    return merged


def last_day(conn):
    return _get(conn, KEY_DAY)


def status(conn):
    s = settings(conn)
    return {"enabled": s["enabled"], "time": s["time"], "last_day": last_day(conn)}


# ---------------------------------------------------------------- when
def _now(now):
    return now if now is not None else dt.datetime.now().astimezone()


def due(conn, now=None):
    """Cheap, DB only: on, the time has come, today's brief is not delivered yet, and it is not quiet hours."""
    now = _now(now)
    s = settings(conn)
    if not s["enabled"]:
        return False
    if now.strftime("%H:%M") < s["time"] or last_day(conn) == now.date().isoformat():
        return False
    return not notifications.quiet_now(notifications.settings(conn), now.hour * 60 + now.minute)


# ---------------------------------------------------------------- what
def task_facts(conn, now=None):
    """{"done", "failed", "running", "waiting": [(id, agent, line)], "cards", "approvals", "sends"}: ids, agents, states, counts."""
    from . import chat_report
    now = _now(now)
    yesterday = dt.datetime.combine(now.date() - dt.timedelta(days=1), dt.time.min).astimezone(dt.timezone.utc)
    cutoff = yesterday.isoformat(timespec="seconds")
    rows = conn.execute("SELECT id, agent, state, finished_ts FROM agent_task WHERE state IN ('queued', 'running') "
                        "OR finished_ts >= ? ORDER BY id DESC LIMIT 80", (cutoff,)).fetchall()
    out = {"done": [], "failed": [], "running": [], "queued": [], "waiting": []}
    for tid, agent, state, finished in rows:
        if state == "done" and finished and finished >= cutoff:
            out["done"].append((tid, agent))
        elif state in ("failed", "refused") and finished and finished >= cutoff:
            out["failed"].append((tid, agent))
        elif state == "running":
            out["running"].append((tid, agent))
        elif state == "queued":
            out["queued"].append((tid, agent))
        task = agents.get_task(conn, tid) if state in ("queued", "running", "done", "refused") else None
        try:
            line = chat_report.waiting_on_cj(conn, task) if task else None
        except Exception:
            line = None
        if line and not line.startswith("Not waiting"):
            out["waiting"].append((tid, agent, line))
    out["cards"] = conn.execute("SELECT COUNT(*) FROM agent_card WHERE state = 'open'").fetchone()[0]
    out["approvals"] = approval_queue.counts(conn).get("ready_for_review", 0)
    out["sends"] = conn.execute("SELECT COUNT(*) FROM send_proposal WHERE state = 'pending' AND expires > ?",
                                (time.time(),)).fetchone()[0]
    return out


def _clock(value):
    """HH:MM of an event start as written, or "All day" for a bare date."""
    if not isinstance(value, str) or not value:
        return "Time unknown"
    if len(value) == 10:
        return "All day"
    try:
        return dt.datetime.fromisoformat(value.replace("Z", "+00:00")).strftime("%H:%M")
    except ValueError:
        return "Time unknown"


def _plural(n, one, many=None):
    return "%d %s" % (n, one if n == 1 else (many or one + "s"))


def _events(data):
    cal = data.get("calendar") or {}
    return cal.get("state"), [e for e in (cal.get("items") or []) if isinstance(e, dict)]


def _mail(data):
    g = data.get("gmail_brief") or {}
    return g.get("state"), (g.get("important_unread") or []), (g.get("needs_reply") or [])


def _missing(name, state):
    return "%s is not connected or could not be read (%s). %s" % (name, state or "unavailable", WHERE[name])


def summary(data, facts, now):
    """The notification text: COUNTS only, no subject, title, sender or task detail."""
    cal_state, events = _events(data)
    mail_state, unread, replies = _mail(data)
    bits = [_plural(len(events), "event") + " today" if cal_state in CAL_OK else "Calendar not connected"]
    bits.append("%s need attention (%d possible %s)" % (_plural(len(unread) + len(replies), "mail item"), len(replies),
                                                       "reply" if len(replies) == 1 else "replies")
                if mail_state in GMAIL_OK else "Gmail not connected")
    bits.append("%d running, %d done since yesterday, %d waiting on you" % (len(facts["running"]), len(facts["done"]),
                                                                           len(facts["waiting"])))
    bits.append(_plural(facts["cards"] + facts["approvals"] + facts["sends"], "pending card"))
    return "; ".join(bits) + ". Open The Situation or send /morning in chat for the details."


def build(data, facts, now):
    """The full brief text. Pure: the facts and the Situation data in, text out."""
    now = _now(now)
    lines = ["Morning brief · " + now.strftime("%a %d %b %Y"), "", "Today's calendar"]
    cal_state, events = _events(data)
    if cal_state not in CAL_OK:
        lines.append("- " + _missing("Calendar", cal_state))
    elif not events:
        lines.append("- No events today.")
    for e in (events[:MAX_LINES] if cal_state in CAL_OK else []):
        when = _clock(e.get("start"))
        lines.append("- %s %s" % (when, str(e.get("title") or "Event")[:120]))
    if cal_state in CAL_OK and len(events) > MAX_LINES:
        lines.append("- and %d more." % (len(events) - MAX_LINES))
    lines += ["", "Mail needing attention"]
    mail_state, unread, replies = _mail(data)
    if mail_state not in GMAIL_OK:
        lines.append("- " + _missing("Gmail", mail_state))
    else:
        lines.append("- %s, %s." % (_plural(len(unread), "important unread"),
                                    _plural(len(replies), "possible reply", "possible replies")))
        for title, rows in (("Unread", unread), ("Possible reply", replies)):
            for r in rows[:MAX_LINES]:
                lines.append("- %s: %s · %s" % (title, str(r.get("subject") or "(no subject)")[:120], str(r.get("account") or "Gmail")))
    lines += ["", "Tasks"]
    if facts is None:
        lines.append("Tasks: could not be read right now.")
        facts = {"done": [], "failed": [], "running": [], "queued": [], "waiting": [], "cards": 0, "approvals": 0, "sends": 0}
        unread_note = True
    else:
        unread_note = False
    for label, key in (("Done since yesterday", "done"), ("Ended with a problem", "failed"), ("Running", "running"), ("Queued", "queued")):
        for tid, agent in facts[key][:MAX_LINES]:
            lines.append("- %s: Task %d (%s)" % (label, tid, agent))
    if not unread_note and not any(facts[k] for k in ("done", "failed", "running", "queued")):
        lines.append("- No agent tasks yesterday or today.")
    lines += ["", "Waiting on you"]
    for tid, agent, line in facts["waiting"][:MAX_LINES]:
        lines.append("- Task %d (%s): %s" % (tid, agent, line))
    if not facts["waiting"]:
        lines.append("- Could not be read right now." if unread_note else "- Nothing is held on you.")
    lines.append("")
    lines.append("Pending cards and approvals: could not be read right now." if unread_note else
                 "Pending cards and approvals: %d (%d agent cards, %d approvals, %d send cards)" % (
                     facts["cards"] + facts["approvals"] + facts["sends"], facts["cards"], facts["approvals"], facts["sends"]))
    lines.append("Read only. Nothing was changed, sent or started to make this brief.")
    return "\n".join(lines)[:6000]


def text(data, conn, now=None):
    """The on-demand brief. An unreadable task source degrades to one line, never an error."""
    now = _now(now)
    try:
        facts = task_facts(conn, now)
    except Exception:
        facts = None
    return build(data, facts, now)


# ---------------------------------------------------------------- delivery
@agents.atomic
def _claim(conn, day, title, explanation, now):
    if last_day(conn) == day:
        return False
    made = notifications.emit(conn, priority="normal", category="brief", source="morning_brief", source_key="brief:" + day,
                              title=title, explanation=explanation, rate_limit=False, now=now.timestamp())
    if not made.get("id"):
        raise RuntimeError("the notification was not written")
    _put(conn, KEY_DAY, day)
    return True


def deliver_if_due(conn, situation_fn, now=None):
    """"not_due", "deferred" (Situation unreadable: the day is NOT used up, try again), or "delivered".
    A raised error from situation_fn propagates with the day unused."""
    now = _now(now)
    if not due(conn, now):
        return "not_due"
    data = situation_fn()
    if not isinstance(data, dict) or not data.get("connected"):
        return "deferred"
    facts = task_facts(conn, now)
    day = now.date().isoformat()
    ok = _claim(conn, day, "Morning brief for " + now.strftime("%a %d %b"), summary(data, facts, now), now)
    return "delivered" if ok else "not_due"
