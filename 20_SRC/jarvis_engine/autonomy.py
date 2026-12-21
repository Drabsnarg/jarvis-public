"""Autonomy Control Center areas (D166, 10_DOCS/ACC_PLAN.md, v1.1.40).

Each area is "on" or "off". "on" is today's behaviour, so installing this changes nothing. "off" only takes away: the
central check (permissions.check) refuses a non-CJ action in an "off" area. CJ's own actions (CJ actors, CJ-approved
cards) are never refused by an area: an area limits what Jarvis does by itself, not what CJ does.

Storage: ONE engine_state key. Missing = every area on. Damaged = every area on as well (today's behaviour, never
looser than today: an area can only ever take away). A read error makes the check refuse (fail closed) only for
the action asking; the caller's own rules still apply on top.

Hard lines (permissions.ALWAYS_GATED, grants.NOT_GRANTABLE) have no area and no switch.
"""
import json
import time

from .control import withdraws

KEY = "autonomy:areas"
LEVELS = ("off", "on")
PHONE = "cj_phone"

# Area -> plain sentence of what "on" allows (the Control page shows it).
AREAS = {
    "mail": "Jarvis reads, sorts, labels and archives mail by your rules and its mail agents.",
    "sending": "Jarvis sends email it is allowed to send by itself: to your own address, and to your trusted list only if you turn that on (each waits 2 minutes with Undo).",
    "research": "Jarvis searches and reads the public web for you, your agents and your watchlists.",
    "agents": "Your agents run on schedule and when events happen, and may hand work to helper agents.",
    "ai": "Agents may use AI (any model, local included), and agents, watchlists and page reads may use your Claude and Codex subscriptions. Chat and what you type are not affected.",
    "tools": "Jarvis may use the tools of MCP servers you registered.",
}

# (path, action) -> area. An action is matched exactly first, then by its path's default. Every path in
# permissions.PATH_ACTIONS must resolve (test_autonomy checks it), except EXEMPT paths.
PATH_AREA = {
    "agent_tool": "agents", "subagent": "agents", "scheduler": "agents", "event_loop": "agents",
    "research_desk": "research", "watchlist": "research", "pilot": "research",
    "gmail": "mail", "mcp": "tools",
    "approval": "sending",
}
ACTION_AREA = {
    ("gmail", "send"): "sending", ("gmail", "self_send"): "sending", ("gmail", "trusted_send"): "sending", ("gmail", "draft"): "sending",
    # agent tools by what they do (audit v1.1.40 r1 MEDIUM 1), not by who asks
    ("agent_tool", "web_search"): "research", ("agent_tool", "tool:web_search"): "research",
    ("agent_tool", "tool:web_fetch"): "research", ("agent_tool", "tool:fetch_public_url"): "research",
    ("agent_tool", "tool:gmail"): "mail", ("agent_tool", "tool:mcp"): "tools", ("agent_tool", "tool:use_ai"): "ai",
    ("event_loop", "notify"): "sending",
    ("approval", "project_dispatch"): "agents", ("approval", "project_file_write"): "agents",
}
# Paths an area never touches: CJ's own dashboard routes, CJ's confirms of chat cards, the tools chat uses to answer
# CJ's own chat message (audit r1 MEDIUM 3: "what you ask in chat still works"), and memory writes (always CJ-approved).
# audit r5: "calendar" (every calendar change is CJ's confirmed card) and "model_lane" (the lane check knows no origin;
# subscription_lanes.admit_detail applies the AI area itself, to unattended origins only).
EXEMPT = frozenset({"gui", "chat_confirm", "chat_tool", "memory", "calendar", "model_lane"})


def area_for(path, action):
    if path in EXEMPT:
        return None
    if (path, action) in ACTION_AREA:
        return ACTION_AREA[(path, action)]
    return PATH_AREA.get(path)


def _default():
    return {a: "on" for a in AREAS}


def levels(conn):
    """Every area's level. Missing or damaged = all on (today's behaviour). Read errors propagate."""
    row = conn.execute("SELECT value FROM engine_state WHERE key=?", (KEY,)).fetchone()
    out = _default()
    if row is None:
        return out
    try:
        stored = json.loads(row[0])
    except (TypeError, ValueError):
        return out
    if not isinstance(stored, dict):
        return out
    for a in AREAS:
        if stored.get(a) in LEVELS:
            out[a] = stored[a]
    return out


def refuses(conn, path, action, actor):
    """The reason an area refuses this action, or None. CJ actors and exempt paths: never refused."""
    from . import control
    if actor in control.CJ_ACTORS:
        return None
    area = area_for(path, action)
    if area is None or conn is None:
        return None  # conn None: callers that pass no DB are listed in test_autonomy.NO_CONN_CALLERS
    try:
        return "autonomy_off:" + area if levels(conn)[area] == "off" else None
    except Exception:
        return "autonomy_unreadable"


# v1.1.42 (D169, plan audit r5 M1 / r6 M1): Agents, Mail or Sending set to anything but On withdraws every held
# trusted-list email, in the same transaction
@withdraws(lambda a: "area_off" if a.get("area") in ("agents", "mail", "sending") and a.get("level") != "on" else None)
def set_level(conn, log, area, level, actor, clock=time.time, step_up=None):
    """CJ sets one area. From the PC (CJ actors) either way. From the phone (cj_phone): OFF always; ON only when
    step_up == "fresh" (v1.1.41 D168 / v1.1.42 D170: the phone handler checked the sign-in password on this very
    request; the 10-minute window, "window", never raises). `step_up` means nothing for any other actor. Returns the levels."""
    from . import control
    if actor not in control.CJ_ACTORS and actor != PHONE:
        raise PermissionError("Only CJ changes autonomy areas.")
    if not isinstance(area, str) or not isinstance(level, str) or area not in AREAS or level not in LEVELS:
        raise ValueError("Unknown area or level.")
    if actor == PHONE and level != "off" and step_up != "fresh":
        raise PermissionError("To turn an area on from the phone, enter your Jarvis password again.")
    cur = levels(conn)
    old = cur[area]
    cur[area] = level
    conn.execute("INSERT INTO engine_state (key, value, ts) VALUES (?, ?, ?) ON CONFLICT(key) DO UPDATE SET "
                 "value=excluded.value, ts=excluded.ts", (KEY, json.dumps(cur, sort_keys=True), str(int(clock()))))
    if log is not None:
        log.write("setting", "jarvis", actor, code="autonomy_area", detail=("area=%s,from=%s,to=%s" % (area, old, level)))
    return cur


def history(conn, limit=30):
    """CJ's area changes, newest first: when, who (cj_gui = PC, cj_phone = phone), and what changed."""
    rows = conn.execute("SELECT ts, actor, detail FROM action_log WHERE code='autonomy_area' ORDER BY id DESC LIMIT ?",
                        (int(limit),)).fetchall()
    return [{"at": r[0], "device": "phone" if r[1] == PHONE else "PC", "change": r[2]} for r in rows]


def view_locked():
    """What always asks CJ, with no switch (v1.1.42: the trusted list is the one send without a click besides CJ's own
    address, and only when CJ turns it on)."""
    return ["Spending money", "Posting publicly", "Passwords and keys", "Jarvis raising its own limits",
            "Sending to anyone not on your trusted list without your click", "Deleting forever"]


def view(conn):
    lv = levels(conn)
    return {"areas": [{"name": a, "level": lv[a], "what": AREAS[a]} for a in AREAS],
            "locked": view_locked(),
            "history": history(conn)}
