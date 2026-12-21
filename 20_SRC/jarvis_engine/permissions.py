"""F0 (D107): the ONE permission layer every action path goes through.

check(conn, path, action, actor=..., approval=...) decides for every path: chat tools, agent tools,
the Research Desk, watchlists, pilot, the scheduler, sub-agents and GUI actions. The existing gates
(grants.use, research_desk.guard, chat.confirm, the approval queue, the scheduler, agent_management,
the dashboard's POST handler) each call it first, and stop when it refuses. It never takes a
caller-computed "ok": it decides from the path, the action, the actor and the approval evidence.

Order, at every call:
1. ALWAYS GATED, in every profile, hard-coded here: sending to anyone, permanent delete and spending
   money. Each needs Approval evidence of that exact kind, from CJ (a CJ actor), produced by the
   caller's own preview/digest check on CJ's click on the local PC (D61/D81/ADR-044). Nothing else
   passes it, and no profile changes it.
2. The path must be known and the action declared for it (PATH_ACTIONS); unknown = refused.
3. The profile (config `permissions_profile`, read once at config load; unknown = "live"):
   - live: the shipped tightened defaults; nothing is relaxed.
   - dev:  only what RELAXABLE lists (per-tool hour/day rate caps and the agent daily run/AI-call
     caps), for the dev instance and fakes. The ESSENTIAL guardrails are never relaxable: mail and
     web taint (rows 4-5), read-IDs-only Gmail changes, kill/pause, NOT_GRANTABLE, the D100r1
     query origins, the always-gated set above.
   The profile comes from config only: no engine_state key, GUI route or tool argument sets it.

v1.1.26 (D128), the ONE narrow Gmail move grant: action "spam_move" on path "gmail" moves a message to Gmail
Spam (add SPAM, remove INBOX). Only an agent in SPAM_MOVE_AGENTS ("spam-filter") may do it, and only with exactly
SPAM_MOVE_CHANGE; every other agent, label change and path is refused here. It is reversible (Undo restores the
journaled label set) and is never a Trash or a delete. Callers pass `agent=` and `change=` for this action.

"send" here means a message leaving Jarvis to anyone through a provider (Gmail send). notify_cj to CJ
himself is not a send (builder default, CJ to confirm).

v1.1.36 (D153), auto-send step 1, the ONE narrow own-address send: action "self_send" on path "gmail" emails CJ's
OWN address without a click. It is not an Approval and never opens ALWAYS_GATED "send". It passes only when the
recipients of the message actually built are exactly [own_address], own_address being the plain address the Gmail
profile returned at send time (exact string; no display name, case, dot or plus variant), and CJ's "Auto-send to
me" switch (engine_state SELF_SEND_SETTINGS_KEY, default ON) is on in this DB. Callers pass `recipients=` and
`own_address=`. Everything else (the per-run limit, taint, child runs, the journal) is in self_send.py.

v1.1.42 (D167/D169), the ONE narrow trusted-list send: action "trusted_send" on path "gmail" emails ONE address on
CJ's trusted list (freedoms.py; CJ-only, OFF and empty by default) after the Undo hold (trusted_send.py). It is not an
Approval and never opens ALWAYS_GATED "send". It passes only when the recipients of the message actually built are
exactly [one address] and that address is on the list READ HERE from the DB (freedoms.trusted; the caller passes no
list), with the "trusted_send" switch on. Callers pass `recipients=`. The Sending area applies (autonomy).
"""
from dataclasses import dataclass
import json
import re

from . import control

ALWAYS_GATED = frozenset({"send", "permanent_delete", "spend_money"})
PROFILES = ("live", "dev")
DEFAULT_PROFILE = "live"
RELAXABLE = frozenset({"rate_caps", "agent_daily_caps"})
PROFILE_RELAX = {"live": frozenset(), "dev": frozenset({"rate_caps", "agent_daily_caps"})}

# Every action class each path may ask about. An action a path has not declared is refused, and the
# completeness test (test_v1120_s3.F0Completeness) fails when a new tool, route or kind is unmapped.
PATH_ACTIONS = {
    "agent_tool": None,        # filled below from the grant catalog: "tool:<name>"
    "subagent": frozenset({"delegate", "child_tool"}),
    "chat_tool": None,         # filled below: "chat:<tool name>"
    "chat_confirm": frozenset({"create_agent", "queue_task", "no_think", "web_query", "gmail_actions",
                               "calendar_op", "send", "mail_rule", "mail_rescue"}),
    "research_desk": frozenset({"web_search", "web_report"}),
    "watchlist": frozenset({"web_search"}),
    "pilot": frozenset({"web_search", "web_fetch"}),
    "scheduler": frozenset({"enqueue_task"}),
    "approval": frozenset({"project_dispatch", "project_file_write", "external_send", "publish",
                           "permanent_delete", "send"}),
    "gmail": frozenset({"send", "mail_change", "draft", "spam_move", "self_send", "trusted_send"}),
    "calendar": frozenset({"calendar_change", "permanent_delete"}),
    "gui": None,               # filled below: "route:<POST route>"
    "memory": frozenset({"memory_write"}),
    "event_loop": frozenset({"start_task", "notify"}),
    # v1.1.23 (D121): a model call on a subscription CLI lane (wrapper -> subscription_lanes.admit)
    "model_lane": frozenset({"subscription:claude", "subscription:codex"}),
    # v1.1.37 (D154): a tool on a CJ-registered MCP server (mcp_registry.call). "call" = an approved read-only tool;
    # send / permanent_delete / spend_money = a tool whose name, description or annotations imply them: ALWAYS_GATED
    # above, so refused without CJ's click. Write-outside-Jarvis and run-code tools have no action here: refused.
    "mcp": frozenset({"call", "send", "permanent_delete", "spend_money"}),
}
# Origins of research_desk.guard -> the path that query belongs to.
ORIGIN_PATH = {"cj_typed": "research_desk", "ai_chat": "chat_tool", "agent": "agent_tool",
               "watchlist": "watchlist", "pilot": "pilot"}

_profile = DEFAULT_PROFILE

# v1.1.26 (D128): the move-to-Spam grant, exactly this scope (approved by CJ; auditors check it is no wider)
SPAM_MOVE_ACTION = "spam_move"
SPAM_MOVE_AGENTS = frozenset({"spam-filter"})
SPAM_MOVE_CHANGE = {"add": ("SPAM",), "remove": ("INBOX",)}


# v1.1.36 (D153): the own-address send, exactly this scope (auditors check it is no wider)
SELF_SEND_ACTION = "self_send"
SELF_SEND_SETTINGS_KEY = "autosend:settings"
PLAIN_ADDRESS = re.compile(r"^[a-z0-9._%+-]{1,64}@[a-z0-9-]{1,63}(\.[a-z0-9-]{1,63})+$")


def plain_address(value):
    """`value` when it is one plain lowercase address (the whole string: fullmatch, so no trailing newline), else None."""
    if not isinstance(value, str) or len(value) > 254 or not PLAIN_ADDRESS.fullmatch(value):
        return None
    return value


def self_send_enabled(conn):
    """CJ's "Auto-send to me" switch. Default ON (D153); no DB = off (fail closed)."""
    if conn is None:
        return False
    row = conn.execute("SELECT value FROM engine_state WHERE key=?", (SELF_SEND_SETTINGS_KEY,)).fetchone()
    if row is None:
        return True
    try:
        value = json.loads(row[0])
    except (TypeError, ValueError):
        return False
    return isinstance(value, dict) and value.get("enabled") is True


def _self_send_decision(conn, path, recipients, own_address):
    if path != "gmail" or plain_address(own_address) is None:
        return Decision(False, "permission_self_send_scope")
    if not isinstance(recipients, (list, tuple)) or len(recipients) != 1 or recipients[0] != own_address:
        return Decision(False, "permission_self_send_scope")
    if conn is None:
        return Decision(False, "permission_self_send_scope")
    if not self_send_enabled(conn):
        return Decision(False, "permission_self_send_off")
    return Decision(True, "ok")


# v1.1.42 (D169): the trusted-list send, exactly this scope (auditors check it is no wider)
TRUSTED_SEND_ACTION = "trusted_send"


def _trusted_send_decision(conn, path, recipients):
    if path != "gmail" or conn is None:
        return Decision(False, "permission_trusted_send_scope")
    if not isinstance(recipients, (list, tuple)) or len(recipients) != 1 or plain_address(recipients[0]) is None:
        return Decision(False, "permission_trusted_send_scope")
    from . import freedoms
    if not freedoms.enabled(conn, "trusted_send"):
        return Decision(False, "permission_trusted_send_off")
    if recipients[0] not in freedoms.trusted(conn):
        return Decision(False, "permission_trusted_send_scope")
    return Decision(True, "ok")


def _spam_move_ok(path, agent, change):
    if path != "gmail" or not isinstance(agent, str) or agent not in SPAM_MOVE_AGENTS:
        return False
    if not isinstance(change, dict) or set(change) != {"add", "remove"}:
        return False
    add, remove = change["add"], change["remove"]
    if not all(isinstance(v, (list, tuple)) and all(isinstance(x, str) for x in v) for v in (add, remove)):
        return False
    return (list(add) == list(SPAM_MOVE_CHANGE["add"]) and list(remove) == list(SPAM_MOVE_CHANGE["remove"]))


# The chat tools by name. Listed here, not imported: importing the chat modules would pull the model
# wrapper into every service's import closure (test_runtime_registry). The completeness test checks this list
# against chat_gmail, chat_web and chat_calendar.
CHAT_TOOLS = ("gmail_status", "gmail_search", "gmail_unread", "gmail_summary", "gmail_needs_reply", "gmail_read",
              "gmail_thread", "gmail_classify", "gmail_rules", "gmail_draft", "gmail_send_preview", "gmail_actions",
              "web_search", "web_fetch",
              "calendar_status", "calendar_agenda", "calendar_search", "calendar_event", "calendar_propose")


def _fill():
    from . import db
    PATH_ACTIONS["agent_tool"] = frozenset("tool:" + t for t in db.GRANT_TOOLS) | {"web_search"}
    PATH_ACTIONS["chat_tool"] = frozenset("chat:" + t for t in CHAT_TOOLS) | {"web_search"}
    PATH_ACTIONS["gui"] = frozenset("route:" + r for r in GUI_ROUTES)


GUI_ROUTES = (
    "/api/system-monitor/settings", "/api/open-terminal", "/api/runtime/pause", "/api/runtime/resume",
    "/api/alerts/ack", "/api/alerts/settings", "/api/approvals/decide", "/api/profile", "/api/local", "/api/brain",
    "/api/agents", "/api/voice", "/api/private-access", "/api/connections", "/api/pilot", "/api/availability",
    "/api/projects/dispatch", "/api/workers", "/api/sphere/layout", "/api/control", "/api/chat", "/api/memory/decide",
    "/api/memory/write", "/api/skills/create", "/api/skills/decide", "/api/training", "/api/about", "/api/gmail",
    "/api/provider-credentials", "/api/providers", "/api/personal-tasks", "/api/capture", "/api/commitments",
    "/api/contacts", "/api/reply-drafts", "/api/autonomy", "/api/idea-path", "/api/weekly-reality", "/api/local-context",
    "/api/notifications", "/api/command-palette", "/api/calendar", "/api/search", "/api/research", "/api/library",
    "/api/file-inbox", "/api/automations", "/api/backup-center", "/api/drive", "/api/send", "/api/mcp", "/api/memory/facts", "/api/freedoms")


@dataclass(frozen=True)
class Approval:
    """Evidence that CJ approved this exact gated action: its kind, the approving CJ actor, the
    preview/approval id and the digest the caller already verified against the stored preview."""
    kind: str
    actor: str
    ref: str
    digest: str


@dataclass(frozen=True)
class Decision:
    ok: bool
    why: str

    def __bool__(self):
        return self.ok


class PermissionRefused(Exception):
    def __init__(self, why):
        super().__init__(why)
        self.why = why


def configure(profile):
    """Set the profile from the loaded config (config.load calls this). Unknown = live."""
    global _profile
    _profile = profile if profile in PROFILES else DEFAULT_PROFILE
    return _profile


def profile():
    return _profile


def relaxed(what):
    """True when the active profile relaxes `what` (only names in RELAXABLE can ever be relaxed)."""
    return what in RELAXABLE and what in PROFILE_RELAX.get(_profile, frozenset())


def _decide(path, action, actor, approval):
    if not isinstance(action, str) or not isinstance(path, str):
        return Decision(False, "permission_unknown_action")
    base = action.split(":", 1)[-1] if action.startswith(("tool:", "chat:")) else action
    if action in ALWAYS_GATED or base in ALWAYS_GATED:
        kind = action if action in ALWAYS_GATED else base
        if not isinstance(approval, Approval) or approval.kind != kind or approval.actor not in control.CJ_ACTORS \
                or not (isinstance(approval.ref, str) and approval.ref) or not (isinstance(approval.digest, str) and approval.digest):
            return Decision(False, "permission_needs_cj_approval")
        if actor not in control.CJ_ACTORS:
            return Decision(False, "permission_needs_cj_approval")
    if PATH_ACTIONS.get("gui") is None:
        _fill()
    allowed = PATH_ACTIONS.get(path)
    if allowed is None:
        return Decision(False, "permission_unknown_path")
    if action not in allowed:
        return Decision(False, "permission_unknown_action")
    return Decision(True, "ok")


def check(conn, path, action, *, actor, approval=None, log=None, agent=None, change=None, recipients=None,
          own_address=None):
    """The central decision. Returns a Decision (truthy when allowed); a refusal is written to the
    action log when a log is given. Never raises for a refusal. `agent`/`change`: the spam_move grant (D128).
    `recipients`/`own_address`: the own-address send (D153)."""
    try:
        if action == SPAM_MOVE_ACTION and not _spam_move_ok(path, agent, change):
            d = Decision(False, "permission_spam_move_scope")  # D128: who and what, before the general rules
        elif action == SELF_SEND_ACTION:
            d = _self_send_decision(conn, path, recipients, own_address)  # D153: before the general rules
            if d.ok:
                d = _decide(path, action, actor, approval)
        elif action == TRUSTED_SEND_ACTION:
            d = _trusted_send_decision(conn, path, recipients)  # D169: before the general rules
            if d.ok:
                d = _decide(path, action, actor, approval)
        else:
            d = _decide(path, action, actor, approval)
        if d.ok:
            from . import autonomy  # v1.1.40 (D166): an area CJ turned off refuses Jarvis's own actions
            why = autonomy.refuses(conn, path, action, actor)
            if why:
                d = Decision(False, why)
                if why.startswith("autonomy_"):
                    return d  # audit r1 MEDIUM 2 / r2 LOW 2: shown on the Control page, never one log row per tick
    except Exception:
        d = Decision(False, "permission_error")  # fail closed
    if not d.ok and log is not None:
        try:
            log.write("run", "jarvis", actor if isinstance(actor, str) else "core", code="permission_refused",
                      detail=("path=%s,why=%s" % (path, d.why))[:200])
        except Exception:
            pass
    return d


def require(conn, path, action, *, actor, approval=None, log=None, agent=None, change=None, recipients=None,
            own_address=None):
    """check(), raising PermissionRefused on a refusal (for call sites that already raise)."""
    d = check(conn, path, action, actor=actor, approval=approval, log=log, agent=agent, change=change,
              recipients=recipients, own_address=own_address)
    if not d.ok:
        raise PermissionRefused(d.why)
    return d
