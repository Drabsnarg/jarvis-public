"""The self-check job (D14, D21 watchdog rule; STEP3_DESIGN section 7).

Run by the scheduler in the core (registry job "self-check", every 300 s, also while paused: it
only reads). It checks three things and records one "health" row:
- core loop: the time since the previous tick is no more than STALL_FACTOR ticks (else "stalled");
- database: PRAGMA quick_check on the core's guarded connection says ok;
- alert path: whether Step 4's alert sender is ready. Step 4 is not built, so this is "not_built"
  unless a readiness check is given (tests only).
heartbeat_payload() is what Step 4's watchdog ping will send (grant (a)): {"status": "OK"} or, while
the kill switch is on, {"status": "PAUSED"}, and ONLY if the NEWEST health row is recent and all
three checks passed. An exception in a check, or in the job itself, writes a degraded row (S3-4). Otherwise it returns None, so no heartbeat is sent and the external watchdog
alerts CJ (D21 case 4). Today the alert path is not built, so it returns None.
"""
import datetime as dt

from . import control

STALL_FACTOR = 3
MIN_STALL_S = 5.0
MAX_AGE_S = 900             # the newest health row must be at most this old ...
FUTURE_TOLERANCE_S = 120    # ... and at most this far in the future (clock skew), audit S4-05


def db_ok(conn):
    try:
        return conn.execute("PRAGMA quick_check").fetchone()[0] == "ok"
    except Exception:
        return False


def _loop(core):
    gap, tick_s = core.tick_gap, core.tick_s
    return "ok" if gap <= max(STALL_FACTOR * tick_s, MIN_STALL_S) else "stalled"


def _db(core):
    return "ok" if db_ok(core.conn) else "fail"


def _alert(core):
    ready = core.alert_path_ready
    return "not_built" if ready is None else ("ok" if ready() is True else "fail")


def _state(core):
    return "PAUSED" if control.engine_state(core.conn) != "running" else "RUNNING"


def run(core):
    """The job function. `core` is the running Core (the scheduler's context). Audit S3-4: an
    exception in any part is that part's FAILURE ("error"), never a pass; the health row is
    still written, so it becomes the newest one and the heartbeat stops."""
    parts = {}
    for name, fn in (("core", _loop), ("db", _db), ("alert", _alert), ("state", _state)):
        try:
            parts[name] = fn(core)
        except Exception:
            parts[name] = "error"
    ok = (parts["core"], parts["db"], parts["alert"]) == ("ok", "ok", "ok") and parts["state"] != "error"
    code = "ok" if ok else "degraded"
    detail = "core=%(core)s,db=%(db)s,alert=%(alert)s,state=%(state)s" % parts
    core.log("health", "self-check", "scheduler", code=code, detail=detail)
    return {"code": code, "detail": detail}


def job_failed(core, exc):
    """The scheduler's hook when the self-check job itself raised (S3-4): a degraded health row,
    so the newest health row is never an older OK."""
    core.log("health", "self-check", "scheduler", code="degraded", detail="error=" + type(exc).__name__)


def row_age_s(ts, now=None):
    """Seconds since an action-log timestamp, or None if it cannot be trusted: malformed, a date
    without a time, or no valid time zone (audit S4-05). Negative means in the future."""
    if not isinstance(ts, str) or "T" not in ts:
        return None
    try:
        when = dt.datetime.fromisoformat(ts)
    except ValueError:
        return None
    if when.tzinfo is None or when.utcoffset() is None:
        return None
    now = now or dt.datetime.now(dt.timezone.utc)
    if now.tzinfo is None:
        return None
    return (now - when).total_seconds()


def fresh(ts, now=None, max_age_s=MAX_AGE_S):
    """True only for a trusted timestamp no older than max_age_s and no more than
    FUTURE_TOLERANCE_S in the future."""
    age = row_age_s(ts, now)
    return age is not None and -FUTURE_TOLERANCE_S <= age <= max_age_s


def heartbeat_payload(conn, max_age_s=MAX_AGE_S, now=None):
    """What a watchdog heartbeat may say now, or None if none may be sent. Fails closed on a newest
    health row that is not OK, too old, too far in the future, malformed or without a time zone."""
    row = conn.execute("SELECT ts, code FROM action_log WHERE kind = 'health' AND node = 'self-check' "
                       "ORDER BY id DESC LIMIT 1").fetchone()
    if row is None or row[1] != "ok" or not fresh(row[0], now, max_age_s):
        return None
    return {"status": "PAUSED" if control.engine_state(conn) != "running" else "OK"}


# ---------------------------------------------------------------- the health tile (GUI) and the tray (D37)
def span(seconds):
    s = int(abs(seconds))
    for unit, size in (("day", 86400), ("hour", 3600), ("minute", 60)):
        if s >= size:
            n = s // size
            return "%d %s%s" % (n, unit, "" if n == 1 else "s")
    return "less than a minute"


def health_tile(alive, code, ts, now=None):
    """(colour, plain sentence) for the health tile (audit S4-09). Green ONLY when the core is
    running now AND the newest health check is fresh (fresh) AND it passed; a past
    success never makes the tile green."""
    age = row_age_s(ts, now) if ts else None
    when = ""
    if code is None:
        when = " No health check yet."
    elif age is None:
        when = " The last check's time can't be read."
    elif age < -FUTURE_TOLERANCE_S:
        when = " The last check is dated in the future, so it can't be trusted."
    elif age > MAX_AGE_S:
        when = " Last check %s ago." % span(age)
    if not alive:
        return "red", "Jarvis isn't running." + (when or " Last check %s ago." % span(age or 0))
    if code is not None and code != "ok":
        return "red", "Jarvis's last health check found a problem." + when
    if when:
        return "amber", "Jarvis is running, but its health isn't confirmed." + when
    return "green", "Jarvis is healthy."
