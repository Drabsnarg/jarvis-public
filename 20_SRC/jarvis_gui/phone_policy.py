"""What CJ's phone may do, per dashboard route and action (v1.1.41, D166/D168, 10_DOCS/ACC_PLAN.md section 7).

Three classes:
  FREE     only takes away, or is a display preference: no password needed.
  STEP_UP  acts, or gives Jarvis more freedom: the phone sends the sign-in password again on that request.
  PC_ONLY  never from the phone, even with the password (sign-in settings, keys, backup key, terminal, account grants).

The class is worked out here from the parsed body, never from a field the client chooses. A route this table does
not know, or a body that is not an object, is REFUSE. test_v1141_phone checks every server.POST_ROUTES entry.
"""
FREE, STEP_UP, PC_ONLY, REFUSE = "free", "step_up", "pc_only", "refuse"

PC_ONLY_ROUTES = frozenset((
    "/api/private-access",       # the phone sign-in itself
    "/api/provider-credentials",  # API keys
    "/api/backup-center",        # the backup key
    "/api/open-terminal",        # a shell on the PC
    "/api/connections",          # account grants (OAuth happens in the PC's browser)
    "/api/providers",            # AI provider set-up (keys, endpoints)
    "/api/mcp",                  # MCP servers are programs started on the PC
    "/api/voice",                # engine paths to voice models and the interpreter
    "/api/file-inbox",           # folder paths on the PC
    "/api/library",              # v1.1.42 (audit v1.1.41 L1): adds and reads PC folders
    "/api/local-context",        # v1.1.42 (audit v1.1.41 L1): allowed PC folders
))

# Routes where only these actions may come from the phone (with the password); any other action is PC_ONLY.
PHONE_ACTIONS = {
    "/api/gmail": frozenset(("mail_rules_switch", "watch_rules", "scan_start", "cancel_scan",
                             # v1.1.42 (plan audit r1 L5, D170): Undo of a Gmail change (incl. Trash) only puts mail back
                             "undo", "undo_messages", "undo_run")),  # no account connect
}

# Routes with at least one FREE action, and how to tell which action is free.
FREE_ACTIONS = {
    "/api/chat": lambda b: b.get("action") in ("send", "cancel", "undo"),  # v1.1.42 (r1 L5): Undo is free
    "/api/sphere/layout": lambda b: True,
    "/api/system-monitor/settings": lambda b: True,
    "/api/autonomy": lambda b: b.get("level") == "off",
    # v1.1.42 (D169): turning a freedom off, removing a trusted address and Undo only take away; on / add ask the password
    # Exact shapes only (the runtime refuses any other shape too); raises stay fresh-only (default deny); never in the window
    "/api/freedoms": lambda b: (b.get("action") == "undo" and set(b) == {"action", "id"})
    or (b.get("action") == "set_switch" and set(b) == {"action", "switch", "on"} and b.get("on") is False)
    or (b.get("action") == "set_trusted" and set(b) == {"action", "address", "add"} and b.get("add") is False),
    "/api/runtime/pause": lambda b: True,
    "/api/alerts/ack": lambda b: True,
    "/api/gmail": lambda b: b.get("action") in ("cancel_scan", "undo", "undo_messages", "undo_run")  # v1.1.42 (r1 L5)
    # v1.1.42 (D173): the mail-rules switch OFF only takes away (exact shape; ON stays a fresh password)
    or (b.get("action") == "mail_rules_switch" and set(b) == {"action", "enabled", "per_run"} and b.get("enabled") is False),
    # v1.1.42 (D173, design review r2 M-new-4): what only takes power away from an agent is free from the phone, exact
    # shapes only: pause one agent or every agent, its kill switch ON, cancel a task. Resume, kill OFF and the rest ask.
    "/api/agents": lambda b: (b.get("action") == "pause" and set(b) == {"action", "name", "paused"} and b.get("paused") is True)
    or (b.get("action") == "kill" and set(b) == {"action", "name", "on"} and b.get("on") is True)
    or (b.get("action") == "task_cancel" and set(b) == {"action", "id"})
    # design review r3 M-r3-1 (D173): revoking one of an agent's tools only takes away
    or (b.get("action") == "revoke" and set(b) == {"action", "name", "tool"}),
    # design review r3 M-r3-1 (D173): switching the prospecting team OFF only takes away (ON and every other action ask)
    "/api/control": lambda b: set(b) == {"action", "on"} and b.get("action") == "team" and b.get("on") is False,
    "/api/calendar": lambda b: set(b) == {"action"} and b.get("action") == "undo",  # D172/D173: Undo never asks
}
FREE_ROUTES = frozenset(FREE_ACTIONS)


# v1.1.42 (D170, plan audit r1 M6 / r2 M2): what the 10-minute password window may admit WITHOUT the password.
# Only actions on items CJ is SHOWN (a card, an approval, a preview), Undo, Gmail scans, and pausing/stopping.
# Default deny: a route or action not named here needs a FRESH password every time (areas or freedoms ON, the trusted
# list, agent creation and grants, Start again, /api/control, the mail-rules switch, auto-send, providers, skills, ...).
WINDOW_CHAT_KINDS = frozenset(("gmail_send", "gmail_actions", "mail_rescue", "calendar_op", "task", "web_query",
                               "no_think"))  # the STORED card kind (chat.draft_kind); agent, mail_rule, unknown: fresh
WINDOW_ACTIONS = {
    "/api/approvals/decide": lambda b, k: b.get("decision") in ("approve", "reject"),  # a shown approval
    "/api/memory/decide": lambda b, k: b.get("decision") in ("merge", "merge_redacted", "merge_as_is", "reject"),
    "/api/send": lambda b, k: b.get("action") in ("confirm", "reject"),  # a previewed send card; never auto_send_settings
    "/api/gmail": lambda b, k: b.get("action") in ("scan_start", "cancel_scan"),
    "/api/calendar": lambda b, k: b.get("action") == "undo",
    "/api/agents": lambda b, k: ((b.get("action") == "pause" and b.get("paused") is True)
                                 or (b.get("action") == "kill" and b.get("on") is True)
                                 or b.get("action") == "task_cancel"),  # pause / stop only, never resume
    "/api/chat": lambda b, k: b.get("action") == "dismiss" or (b.get("action") == "confirm" and k in WINDOW_CHAT_KINDS),
}


def window_admits(path, body, card_kind=None):
    """True when the 10-minute window (not a fresh password) may admit this STEP_UP request. `card_kind` is the stored
    kind of the chat card being confirmed, read by the handler from the database (never from the body)."""
    if not isinstance(body, dict):
        return False
    rule = WINDOW_ACTIONS.get(path)
    return bool(rule is not None and rule(body, card_kind))


def classify(path, body, routes):
    """The class of one phone POST. `routes` is server.POST_ROUTES (passed in to keep this module import-free)."""
    if path not in routes:
        return REFUSE
    if path in PC_ONLY_ROUTES:
        return PC_ONLY
    if not isinstance(body, dict):
        return REFUSE
    allowed = PHONE_ACTIONS.get(path)
    if allowed is not None and body.get("action") not in allowed:
        return PC_ONLY
    free = FREE_ACTIONS.get(path)
    if free is not None and free(body):
        return FREE
    return STEP_UP
