"""v1.1.42 (D167/D169): the three new freedoms CJ approved, each behind its own CJ-only switch, all OFF by default.

  trusted_send   Jarvis may email people on CJ's trusted list, held for UNDO_SECONDS with Undo (trusted_send.py)
  trash_alone    an agent may move mail it read in that run to Gmail Trash without a card (Undo for Gmail's 30 days)
  chat_no_card   a rule or agent CJ typed in chat (PC, or phone with the password) is made without the confirm card

Storage: ONE engine_state key. Missing or damaged = everything OFF and an empty list (fail closed: a bad read never
loosens). Changes: CJ actors (the PC) either way; the phone (cj_phone) may turn a switch OFF or remove a list entry
freely, and turn ON / add only with step_up == "fresh" (the password on that very request; v1.1.42 D170: the 10-minute
window never raises). Nobody else, ever: no agent, chat tool,
MCP tool or mail text. Every change is logged (who, device, what).
"""
import json
import re
import time

from .control import withdraws

KEY = "freedoms:settings"
SWITCHES = ("trusted_send", "trash_alone", "chat_no_card")
PHONE = "cj_phone"
MAX_TRUSTED = 25
UNDO_SECONDS = 120
_ADDR = re.compile(r"[a-z0-9%+_-]+(?:\.[a-z0-9%+_-]+)*@[a-z0-9-]{1,63}(?:\.[a-z0-9-]{1,63})+")  # no leading, trailing or double dots

WHAT = {
    "trusted_send": "Jarvis may email people on your trusted list by itself. Each email waits 2 minutes with Undo first. "
                    "Never after reading outside mail or web text.",
    "trash_alone": "Jarvis may move mail it read to Gmail Trash by itself, with Undo. Gmail empties Trash after 30 days. "
                   "Deleting forever still asks you.",
    "chat_no_card": "A mail rule or agent you type in chat is made at once, with Undo, instead of a confirm card. "
                    "Not for chats that brought in mail or web text, or typed on the phone without your password.",
}


def _default():
    return {"switches": {s: False for s in SWITCHES}, "trusted": []}


def address(value):
    """One plain lowercase address, or ValueError. No display name, no list, no spaces."""
    if not isinstance(value, str) or len(value) > 254 or len(value.split("@")[0]) > 64 or not _ADDR.fullmatch(value):
        raise ValueError("Use one plain email address, all lowercase.")
    return value


def settings(conn):
    row = conn.execute("SELECT value FROM engine_state WHERE key=?", (KEY,)).fetchone()
    out = _default()
    if row is None:
        return out
    try:
        stored = json.loads(row[0])
        sw, tr = stored["switches"], stored["trusted"]
        if not isinstance(sw, dict) or not isinstance(tr, list):
            return out
        for s in SWITCHES:
            out["switches"][s] = sw.get(s) is True
        if len(tr) > MAX_TRUSTED:
            return _default()  # plan audit r1 L6: an over-long stored list fails closed
        clean = []
        for a in tr:
            clean.append(address(a))
        out["trusted"] = sorted(set(clean))
    except (TypeError, ValueError, KeyError):
        return _default()
    return out


def enabled(conn, switch):
    """True only when CJ turned this switch on and the stored value reads cleanly. Read errors propagate (callers refuse)."""
    if switch not in SWITCHES:
        raise ValueError("unknown freedom")
    return settings(conn)["switches"][switch]


def trusted(conn):
    """CJ's trusted list (exact lowercase addresses); empty unless trusted_send is on."""
    s = settings(conn)
    return list(s["trusted"]) if s["switches"]["trusted_send"] else []


def _who(actor, step_up):
    from . import control
    if actor in control.CJ_ACTORS:
        return True
    if actor == PHONE:
        return step_up == "fresh"  # plan audit r4 L5: never "window"
    raise PermissionError("Only CJ changes these settings.")


def _save(conn, log, cur, actor, detail, clock):
    conn.execute("INSERT INTO engine_state (key, value, ts) VALUES (?, ?, ?) ON CONFLICT(key) DO UPDATE SET "
                 "value=excluded.value, ts=excluded.ts", (KEY, json.dumps(cur, sort_keys=True), str(int(clock()))))
    if log is not None:
        log.write("setting", "jarvis", actor, code="freedom_change", detail=detail)
    return cur


@withdraws(lambda a: "switch_off" if a.get("switch") == "trusted_send" and a.get("on") is False else None)
def set_switch(conn, log, switch, on, actor, step_up=None, clock=time.time):
    may_raise = _who(actor, step_up)
    if switch not in SWITCHES or type(on) is not bool:
        raise ValueError("Unknown switch.")
    if on and not may_raise:
        raise PermissionError("To turn this on from the phone, enter your Jarvis password again.")
    cur = settings(conn)
    old = cur["switches"][switch]
    cur["switches"][switch] = on
    return _save(conn, log, cur, actor, "switch=%s,from=%s,to=%s" % (switch, "on" if old else "off", "on" if on else "off"), clock)


@withdraws(lambda a: "not_on_list" if a.get("add") is False else None)
def set_trusted(conn, log, addr, add, actor, step_up=None, clock=time.time):
    """Add or remove ONE address. Adding is a raise (PC, or the phone with a fresh password)."""
    may_raise = _who(actor, step_up)
    addr = address(addr)
    if type(add) is not bool:
        raise ValueError("Say add or remove.")
    if add and not may_raise:
        raise PermissionError("To add someone from the phone, enter your Jarvis password again.")
    cur = settings(conn)
    lst = set(cur["trusted"])
    if add:
        if addr not in lst and len(lst) >= MAX_TRUSTED:
            raise ValueError("The trusted list holds at most %d addresses." % MAX_TRUSTED)
        lst.add(addr)
    else:
        lst.discard(addr)
    cur["trusted"] = sorted(lst)
    # the address itself is not written to the action log (privacy); the count is
    return _save(conn, log, cur, actor, "trusted=%s,count=%d" % ("add" if add else "remove", len(lst)), clock)


def view(conn):
    s = settings(conn)
    return {"switches": [{"name": k, "on": s["switches"][k], "what": WHAT[k]} for k in SWITCHES],
            "trusted": s["trusted"], "max_trusted": MAX_TRUSTED, "undo_seconds": UNDO_SECONDS}
