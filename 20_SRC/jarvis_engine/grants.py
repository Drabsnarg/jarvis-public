"""Standing grants per agent (D49; 10_DOCS/SPHERE_DESIGN.md section 6).

CJ pre-approves tools per agent; a granted agent then uses them without asking. A grant is explicit
(one row naming the agent, the tool and its scope), scoped, revocable (a revoke is a new state on
the row, kept for history), rate-capped (uses an hour and a day) and action-logged.

use() is the ONE place a tool runs. In order, at every single use:
1. the tool must be in the catalog; anything else is refused, and the six kinds that can never be
   granted (sending to anyone but CJ, deleting files, spending money, posting publicly, running code
   or commands, Credential Manager) are refused by name;
2. the agent's kill switch and every pause (all of Jarvis, the Agents group, the agent);
3. a live grant, read fresh from the DB (so a revoke takes effect on the very next use);
4. the rate caps (this tool's successful uses in the last hour and day);
5. the tool itself, which checks its own scope (agent_tools.py, imported only here).
Every use, allowed or refused, writes one agent_tool_use row and one action-log row (kind "run",
code tool_ok / tool_refused, detail agent, tool and why). Nothing here sends, fetches or starts
anything by itself: the transports are in the context the caller passes (tests inject fakes; the
core's are wired only in production.py).
"""
import datetime as dt
import json
import ntpath
import re
from urllib.parse import urlsplit
from dataclasses import dataclass, field

from . import control, db,secretscan

CATALOG = db.GRANT_TOOLS
NOT_GRANTABLE = {"send_to_others": "sending to anyone but CJ", "delete_files": "deleting files",
                 "spend_money": "spending money", "post_publicly": "posting publicly",
                 "run_code": "running code or commands", "credentials": "Credential Manager access"}
DEFAULT_CAPS = {"read_folders": (60, 400), "write_output": (10, 40), "notify_cj": (2, 3), "create_task": (5, 20),
                "create_approval": (5, 20), "fetch_public_url": (20, 100), "use_ai": (30, 200), "manage_agents": (10,50),
                "gmail": (120, 1000), "web_search": (30, 200), "web_fetch": (60, 400),
                "memory_query": (30, 200),  # v1.1.20 s3 F2: read-only personal memory  # D99 row 21 (v1.1.20)
                "mcp": (30, 200),
                "memory_propose": (5, 20)}  # v1.1.38 (D154 / D155): an agent may only PROPOSE a fact; 3 a run  # v1.1.37 (D154): the agent's total MCP calls; each MCP tool has its own caps too
# v1.1.22 item 3 (D117): what CJ may grant per tool; the daily ceiling matches the 5000 AI calls a day an agent may
# be given (a run's every model call is also a use_ai use). The shipped defaults (DEFAULT_CAPS) are unchanged.
MAX_PER_HOUR, MAX_PER_DAY = 600, 5000
# After mail text (row 5): the agent may still use Gmail within its grant (changes only on IDs it read),
# think, write its own report and tell CJ only through the code-checked mail notice (D105a, in use()). Everything else (web, other agents, files, task and approval
# cards, any new tool) is refused, so an email cannot steer a fetch, an agent, a grant or a send, put an
# approval request in front of CJ or queue work for other agents (D105). An allowlist: unknown = refused.
MAIL_TAINT_ALLOWED = ("gmail", "use_ai", "write_output", "notify_cj")
MAX_CHANGES_PER_RUN = 500
HOST = re.compile(r"^(\*\.)?(?=.{1,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)(\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+$")
FORBIDDEN_FOLDERS = (r"C:\Jarvis", r"C:\JarvisBackup", r"C:\Windows", r"C:\Program Files", r"C:\Program Files (x86)",
                     r"C:\ProgramData")


class GrantRefused(Exception):
    def __init__(self, code, detail=""):
        super().__init__(code)
        self.code, self.detail = code, detail


@dataclass
class Context:
    """What a tool use may touch. Built by the agent run (agents.run); every outside effect is a
    function here, so tests pass fakes and nothing real is reachable by accident."""
    conn: object
    log: object  # actionlog.ActionLog
    actor: str
    home: str = None
    allowed_base: str = None
    resolver: object = None
    fetch: object = None  # (url, host) -> (status, headers, body bytes, cut); None = not wired
    local_search: object = None  # D95: (url) -> same, for CJ's loopback SearXNG; None = searxng_local.transport
    label_of: object = None  # drive root "T:\\" -> volume label, or None
    raise_alert: object = None  # (node, code, level, tried) -> id
    now: object = None  # () -> aware datetime
    tagged: list = field(default_factory=list)  # data classes of what the run has read so far
    delegation_task: int = None  # assigned only by the trusted task runner, never model arguments
    task_id: int = None
    observes_quiet: bool = False
    work_clock: object = None
    citations: list = field(default_factory=list)  # v1.1.20: URLs actually fetched in this run, never search hits
    search_results: set = field(default_factory=set)  # v1.1.20: exact result URLs of this run's own web_search
    job_class: str = 'public'  # trusted runner replaces this with the effective agent class
    should_stop: object = None
    gmail: object = None  # gmail_workflows.GmailAccess; None = not wired (tests pass fakes)
    untrusted_web: bool = False  # set after any public web result; it cannot authorize later actions
    # v1.1.20 (D99 row 5, ESSENTIAL): set once mail text enters the run. After it, only MAIL_TAINT_ALLOWED
    # tools run, and Gmail changes only touch message IDs the transport returned to THIS run (never IDs
    # from model arguments). The flag is checkpointed; the IDs are not, so a resumed run changes nothing
    # until it reads again (fail closed).
    untrusted_mail: bool = False
    mail_ids: set = field(default_factory=set)
    mail_seen: dict = field(default_factory=dict)  # id -> the cleaned row the transport returned
    mail_changed: set = field(default_factory=set)  # distinct message IDs changed in this run (row 21 cap)
    # v1.1.22 item 2 (D117): the ids a classify step of THIS run flagged as spam. label / archive / mark_spam take
    # only these. Like mail_ids they are never checkpointed: a resumed run re-reads and re-classifies first.
    mail_flagged: set = field(default_factory=set)
    spam_breaker: dict = None  # set by code when the run's flagged share or count passes CJ's limits
    # v1.1.22 fix round 2 (audit 11822f1). In memory only, like mail_flagged:
    mail_protected: set = field(default_factory=set)  # ids a classify of this run found protected: never flagged again
    # v1.1.27 (D132): ids the fixed sweep's judge could not answer (empty / malformed / refused / capped). They are
    # "unsure": never flagged, so never labelled, moved or counted by the breaker; the report counts them.
    mail_unjudged: set = field(default_factory=set)
    mail_classified: bool = False  # a classify step ran in THIS attempt (fresh evidence; a resumed run starts False)
    fixed_sweep: bool = False
    sweep_preview: bool = False
    mail_sealed: bool = False  # a spam change began in this run: no later classification may decide anything
    mail_drafts: set = field(default_factory=set)  # draft ids THIS run created (propose_send takes only these)
    mail_changes: list = field(default_factory=list)  # journal records of this run's batches, for its report
    # v1.1.26 r2: id -> {sender, subject} from this run's own headers, for the change lines of the report (in memory
    # only; the journal holds no mail text)
    mail_names: dict = field(default_factory=dict)
    mail_proposals: list = field(default_factory=list)  # previews this run proposed for CJ
    mail_notices: list = field(default_factory=list)  # inbox-watcher notices (delivered, held or review)
    auto_sends: list = field(default_factory=list)  # v1.1.36 (D153): auto_send ids THIS run sent (per-run limit)
    trusted_holds: list = field(default_factory=list)  # v1.1.42 (D169): trusted_hold ids THIS run held (per-run limit)
    folders_read: bool = False  # v1.1.42 (plan audit r3 L7): this run read folder text (read_folders); no trusted send after
    # v1.1.37 (D154, review F1): MCP servers whose results this run holds and how many "sensitive" tags they added.
    # In memory only: a resumed run does not know them, so its MCP data counts as private for every server.
    mcp_servers: set = field(default_factory=set)
    mcp_tags: int = 0
    # v1.1.20 s3 item 4 (real sub-agents; subagents.py). Set only by trusted code, never by model arguments.
    engine: object = None        # the run's model engine and call function, for a nested child run
    call: object = None
    agent_chain: list = None     # ancestors of this run, root first (a child run: parent chain + itself)
    parent_ctx: object = None    # the parent's Context when this is a child run
    grant_view: object = None    # (tool) -> intersected grant rows (child AND every ancestor), read fresh
    subrun: dict = None          # shared by the whole tree: child count and the step budget left
    record_task: int = None      # the root task record that child steps are written into
    # v1.1.38 (D154 / D155, F2 memory): set by code (memory_facts.mark_run) once the run holds CJ's memory facts: every model
    # call of the run then carries private_memory (Claude subscription lane or local only). memory_proposals counts this run's
    # memory_propose uses (3 a run). In memory only: a resumed run learns it from memory_fact_use (fail closed).
    memory_facts: bool = False
    memory_proposals: int = 0
    research_route: object = None  # v1.1.29 r3 (D143): cited_research.Route, set only by cited_research.guard
    record_step: int = None      # the parent's step that is running the child

    def clock(self):
        return self.now() if self.now else dt.datetime.now(dt.timezone.utc)


def _cj(actor):
    if actor not in control.CJ_ACTORS:
        raise GrantRefused("not_cj")


def _iso(when):
    return when.astimezone(dt.timezone.utc).isoformat(timespec="seconds")


# ---------------------------------------------------------------- scopes
def _folder(p):
    if not isinstance(p, str) or len(p) > 260 or not re.match(r"^[A-Za-z]:\\", p) or "\x00" in p:
        raise GrantRefused("bad_scope", "a folder is a full path like D:\\Notes")
    norm = ntpath.normpath(p)
    if norm != p.rstrip("\\") and norm != p or ".." in p.split("\\"):
        raise GrantRefused("bad_scope", "write the folder's plain full path")
    low = norm.lower()
    for bad in FORBIDDEN_FOLDERS:
        b = bad.lower()
        if low == b or low.startswith(b + "\\") or (len(low) == 2 and b.startswith(low)):
            raise GrantRefused("bad_scope", "Jarvis's own folders and Windows' folders can't be granted")
    if len(norm) <= 3:
        raise GrantRefused("bad_scope", "a whole drive can't be granted; pick a folder")
    return norm


def clean_scope(tool, scope):
    """The checked scope for a grant (unknown keys refused)."""
    scope = {} if scope is None else scope
    if not isinstance(scope, dict):
        raise GrantRefused("bad_scope")
    allowed = {"read_folders": {"folders"}, "fetch_public_url": {"domains",'urls'},
               "web_fetch": {"domains", 'urls', "follow_search_results"}, "notify_cj": {"channels", "mail_notices"},
               "gmail": {"ops", "account", "labels", "max_changes_per_run", "breaker_pct", "breaker_max", "scan_limit"},
               "memory_query": {"kinds"}, "mcp": {"tools"}}.get(tool, set())
    if set(scope) - allowed:
        raise GrantRefused("bad_scope", "that tool takes no such setting")
    if tool == "gmail":
        ops = scope.get("ops")
        if not isinstance(ops, list) or not 1 <= len(ops) <= 2 * len(db.GMAIL_OPS) or \
                any(o not in db.GMAIL_OPS for o in ops):
            raise GrantRefused("bad_scope", "pick which Gmail operations, from: " + ", ".join(db.GMAIL_OPS))
        out = {"ops": sorted(set(ops))}
        if "scan_limit" in scope:
            limit = scope["scan_limit"]
            if type(limit) is not int or not 1 <= limit <= 25:
                raise GrantRefused("bad_scope", "scan_limit is 1 to 25")
            out["scan_limit"] = limit
        labelling = {"label", "unlabel"} & set(ops)
        labels = scope.get("labels")
        if labelling or labels is not None:
            from .gmail_triage import JARVIS_LABEL
            if not labelling or not isinstance(labels, list) or not 1 <= len(labels) <= 10 or \
                    any(not isinstance(x, str) or not JARVIS_LABEL.fullmatch(x) for x in labels):
                raise GrantRefused("bad_scope", "label and unlabel need 1 to 10 labels named JARVIS/<name>")
            out["labels"] = sorted(set(labels))
        cap = scope.get("max_changes_per_run")
        if cap is not None:
            if type(cap) is not int or not 1 <= cap <= MAX_CHANGES_PER_RUN or not set(ops) & set(db.GMAIL_CHANGE_OPS):
                raise GrantRefused("bad_scope", "max_changes_per_run is 1 to %d, with a changing op" % MAX_CHANGES_PER_RUN)
            out["max_changes_per_run"] = cap
        for key, hi in (("breaker_pct", 100), ("breaker_max", MAX_CHANGES_PER_RUN)):  # v1.1.22 item 2b
            v = scope.get(key)
            if v is not None:
                if type(v) is not int or not 1 <= v <= hi:
                    raise GrantRefused("bad_scope", "%s is 1 to %d" % (key, hi))
                out[key] = v
        account = scope.get("account")
        if account is not None:
            if not isinstance(account, str) or not re.fullmatch(r"[a-f0-9]{32}", account):
                raise GrantRefused("bad_scope", "the account is a configured Gmail account's id")
            out["account"] = account
        return out
    if tool == "mcp":  # v1.1.37 (D154): one entry per MCP server/tool, each with its own hour / day caps
        from . import mcp_registry
        return mcp_registry.clean_scope(scope)
    if tool == "memory_query":  # F2: which kinds of CJ's personal memory it may read
        from .personal_memory import KINDS
        kinds = scope.get("kinds")
        if not isinstance(kinds, list) or not 1 <= len(kinds) <= len(KINDS) or any(k not in KINDS for k in kinds):
            raise GrantRefused("bad_scope", "pick kinds from: " + ", ".join(KINDS))
        return {"kinds": sorted(set(kinds))}
    if tool == "read_folders":
        folders = scope.get("folders")
        if not isinstance(folders, list) or not 1 <= len(folders) <= 10:
            raise GrantRefused("bad_scope", "pick 1 to 10 folders")
        return {"folders": sorted({_folder(f) for f in folders}, key=str.lower)}
    if tool in ("fetch_public_url", "web_fetch"):
        # v1.1.20 (D99 row 14): a web_fetch grant may instead (or also) follow the exact result URLs
        # of the agent's own web_search in the same run; every other fetch check is unchanged.
        follow = scope.get("follow_search_results", False)
        if not isinstance(follow, bool):
            raise GrantRefused("bad_scope", "follow_search_results is true or false")
        domains = scope.get("domains", [] if follow else None)
        if not isinstance(domains, list) or not (0 if follow else 1) <= len(domains) <= 20:
            raise GrantRefused("bad_scope", "list 1 to 20 web addresses it may read")
        out = []
        for d in domains:
            d = d.strip().lower() if isinstance(d, str) else ""
            if not HOST.match(d) or d.endswith(".local") or d.endswith(".localhost") or d.endswith(".internal") or                     d.rsplit(".", 1)[-1].isdigit():  # an address, not a name (10.0.0.1): never on the list
                raise GrantRefused("bad_scope", "a site is a name like example.com or *.example.com")
            out.append(d)
        result={"domains": sorted(set(out))}
        urls=scope.get('urls',[])
        if not isinstance(urls,list) or len(urls)>50:raise GrantRefused('bad_scope','at most fifty exact HTTPS URLs')
        for url in urls:
            if not isinstance(url,str) or len(url)>2000 or any(ord(c)<32 for c in url) or secretscan.find(url):raise GrantRefused('bad_scope','plain approved URLs, without secrets')
            try:p=urlsplit(url);host=(p.hostname or '').lower();port=p.port
            except ValueError:raise GrantRefused('bad_scope')
            if p.scheme!='https' or p.username or p.password or p.fragment or port not in (None,443) or not any(host==d or (d.startswith('*.') and host.endswith(d[1:])) for d in out):raise GrantRefused('bad_scope','exact URLs must remain inside approved HTTPS domains')
        if urls:result['urls']=sorted(set(urls))
        if follow:result['follow_search_results']=True
        return result
    if tool == "notify_cj":
        ch = scope.get("channels", ["email", "push"])
        # v1.1.20 (D103): "jarvis" = only Jarvis's own notification center and the PC tray, never email
        # or phone; it cannot be mixed with them.
        if not isinstance(ch, list) or not ch or set(ch) - {"email", "push", "jarvis"} or ("jarvis" in ch and len(set(ch)) > 1):
            raise GrantRefused("bad_scope", "email, push or both; or jarvis alone")
        out = {"channels": sorted(set(ch))}
        notices = scope.get("mail_notices", False)
        if not isinstance(notices, bool) or (notices and out["channels"] != ["jarvis"]):
            raise GrantRefused("bad_scope", "mail notices go to Jarvis notifications only")
        if notices:
            out["mail_notices"] = True
        return out
    return {}


# ---------------------------------------------------------------- the store
def _row(r):
    keys = ("id", "agent", "tool", "scope", "per_hour", "per_day", "given_by", "given_ts", "revoked_by", "revoked_ts")
    d = dict(zip(keys, r))
    try:
        d["scope"] = json.loads(d["scope"])
    except ValueError:
        d["scope"] = None  # damaged: unusable (use() refuses it)
    return d


def live(conn, agent, tool=None):
    """The agent's live grants (newest per tool), fresh from the DB."""
    q = ("SELECT id, agent, tool, scope, per_hour, per_day, given_by, given_ts, revoked_by, revoked_ts FROM agent_grant "
         "WHERE agent = ? AND revoked_ts IS NULL" + (" AND tool = ?" if tool else "") + " ORDER BY id")
    rows = [_row(r) for r in conn.execute(q, (agent, tool) if tool else (agent,))]
    newest = {}
    for r in rows:
        newest[r["tool"]] = r
    return [newest[t] for t in CATALOG if t in newest]


def history(conn, agent):
    return [_row(r) for r in conn.execute(
        "SELECT id, agent, tool, scope, per_hour, per_day, given_by, given_ts, revoked_by, revoked_ts FROM agent_grant "
        "WHERE agent = ? ORDER BY id", (agent,))]


@control.withdraws(lambda a: "grant_revoked" if a.get("tool") == "gmail" else None)
def give(conn, log, agent, tool, scope, actor, per_hour=None, per_day=None, now=None, narrow_mcp=False):
    """CJ grants `tool` to `agent` (replacing a live grant of the same tool). Returns the row id. narrow_mcp (v1.1.37
    review F7): an `mcp` grant that only removes entries from the live one skips the approved-tool check."""
    _cj(actor)
    if not isinstance(tool,str):
        raise GrantRefused('unknown_tool')
    if tool in NOT_GRANTABLE:
        raise GrantRefused("not_grantable", NOT_GRANTABLE[tool])
    if tool not in CATALOG:
        raise GrantRefused("unknown_tool")
    from . import agents
    if agent not in agents.names(conn):
        raise GrantRefused("unknown_agent")
    from . import agent_management
    if agent_management.lifecycle(conn,agent)!='active':
        raise GrantRefused('inactive')
    scope = clean_scope(tool, scope)
    if tool == "gmail" and "move_spam" in scope["ops"]:
        # v1.1.26 (D128): the move-to-Spam grant is decided by the central permission check, never here
        from . import permissions
        if not permissions.check(conn, "gmail", permissions.SPAM_MOVE_ACTION, actor=actor, agent=agent,
                                 change=permissions.SPAM_MOVE_CHANGE):
            raise GrantRefused("bad_scope", "only spam-filter may move spam to Gmail Spam")
    if tool == "mcp":  # v1.1.37 (D154): only an active server's approved, current, read-only tools
        from . import mcp_registry
        if narrow_mcp:
            current = {(e["server"], e["tool"]) for e in mcp_registry.granted(conn, agent)}
            if not {(e["server"], e["tool"]) for e in scope["tools"]} <= current:
                raise GrantRefused("bad_scope", "a narrowing grant only removes MCP tools")
        else:
            mcp_registry.check_grantable(conn, scope)
    dh, dd = DEFAULT_CAPS[tool]
    per_hour, per_day = dh if per_hour is None else per_hour, dd if per_day is None else per_day
    for v, hi in ((per_hour, MAX_PER_HOUR), (per_day, MAX_PER_DAY)):
        if not isinstance(v, int) or isinstance(v, bool) or not 0 <= v <= hi:
            raise GrantRefused("bad_caps")
    when = _iso(now or dt.datetime.now(dt.timezone.utc))
    for old in live(conn, agent, tool):
        conn.execute("UPDATE agent_grant SET revoked_by = ?, revoked_ts = ? WHERE id = ?", (actor, when, old["id"]))
    cur = conn.execute("INSERT INTO agent_grant (agent, tool, scope, per_hour, per_day, given_by, given_ts) "
                       "VALUES (?, ?, ?, ?, ?, ?, ?)", (agent, tool, json.dumps(scope), per_hour, per_day, actor, when))
    log.write("setting", "jarvis", actor, code="grant_given", detail="agent=%s,tool=%s" % (agent, tool))
    return cur.lastrowid


@control.withdraws(lambda a: "grant_revoked" if a.get("tool") == "gmail" else None)
def revoke(conn, log, agent, tool, actor, now=None):
    _cj(actor)
    rows = live(conn, agent, tool)
    if not rows:
        raise GrantRefused("no_grant")
    when = _iso(now or dt.datetime.now(dt.timezone.utc))
    conn.execute("UPDATE agent_grant SET revoked_by = ?, revoked_ts = ? WHERE agent = ? AND tool = ? AND revoked_ts IS NULL",
                 (actor, when, agent, tool))
    log.write("setting", "jarvis", actor, code="grant_revoked", detail="agent=%s,tool=%s" % (agent, tool))
    return len(rows)


def uses(conn, agent, tool, since, own_only=False):
    """own_only=True excludes the by_child rows a child's use writes for its ancestors: the daily
    AI-call cap stays per agent (D112; r6 ultrareview 8), while the grant rate caps count them."""
    q = "SELECT COUNT(*) FROM agent_tool_use WHERE agent = ? AND tool = ? AND ok = 1 AND ts >= ?"
    if own_only:
        q += " AND why != 'by_child'"
    return conn.execute(q, (agent, tool, _iso(since))).fetchone()[0]


def uses_today(conn, agent, now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    return {t: uses(conn, agent, t, now - dt.timedelta(days=1)) for t in CATALOG}


# ---------------------------------------------------------------- THE enforcement point
def effective(ctx, agent, tool=None):
    if ctx.grant_view is not None:  # a nested child: its grants intersected with every ancestor's (item 4)
        return ctx.grant_view(tool)
    if ctx.delegation_task is None:
        return live(ctx.conn,agent,tool)
    from . import agent_management
    return agent_management.effective_ai(ctx,agent) if tool in (None,'use_ai') else []


def use(ctx, agent, tool, args):
    """Run one tool for `agent`, or refuse. Returns {"ok", "why", "result"}; never raises for a refusal."""
    from . import agent_tools, agents
    now = ctx.clock()

    def done(ok, why, result=None):
        ctx.conn.execute("INSERT INTO agent_tool_use (ts, agent, tool, ok, why) VALUES (?, ?, ?, ?, ?)",
                         (_iso(now), agent, tool if isinstance(tool, str) else "?", 1 if ok else 0, why))
        op = ""
        if tool == "gmail":  # v1.1.20 s3 item 1: which Gmail op each step ran (a catalog name, never free text)
            asked_op = args.get("op") if isinstance(args, dict) else None
            op = ",op=%s" % (asked_op if asked_op in db.GMAIL_OPS else "unknown")
        ctx.log.write("run", "jarvis", ctx.actor, code="tool_ok" if ok else "tool_refused",
                      detail=("agent=%s,tool=%s%s,why=%s" % (agent, tool, op, why))[:240])
        return {"ok": ok, "why": why, "result": result}
    if not isinstance(tool, str) or tool not in CATALOG:
        return done(False, "not_grantable" if isinstance(tool,str) and tool in NOT_GRANTABLE else "unknown_tool")
    from . import permissions  # F0 (D107): the one permission layer decides first, for every tool use
    child_run = ctx.parent_ctx is not None
    if ctx.delegation_task is not None or child_run:
        allowed = permissions.check(ctx.conn, "subagent", "child_tool", actor=ctx.actor, log=None)
        if allowed:  # v1.1.40 audit r2 MEDIUM 1 (D166): a child's tool is also stopped by that tool's own area
            from . import autonomy
            why = autonomy.refuses(ctx.conn, "agent_tool", "tool:" + tool, ctx.actor)
            if why:
                allowed = permissions.Decision(False, why)
    else:
        allowed = permissions.check(ctx.conn, "agent_tool", "tool:" + tool, actor=ctx.actor, log=None)
    if not allowed:
        return done(False, allowed.why)
    stop = agents.stopped(ctx.conn, agent)
    if ctx.should_stop is not None and ctx.should_stop():stop='stopped'
    if ctx.task_id is not None and agents.task_cancelled(ctx.conn,ctx.task_id):
        stop = 'cancelled'
    if stop:
        return done(False, stop)
    grant = effective(ctx, agent, tool)
    if not grant or grant[0]["scope"] is None:
        return done(False, "no_grant")
    g = grant[0]
    # ESSENTIAL (D99 row 4): after web text, nothing it says can authorize an action. Writing the
    # agent's own new output file stays allowed; notify_cj stays in this allowlist for the public
    # data-class tag, but under real web taint it is narrowed below to the code-checked notice shape.
    # item 4: running a linked child is allowed after web text, because the child inherits this run's taints
    # (it can authorize nothing either) and its grants are the intersection with this run's.
    child_run_op = tool == "manage_agents" and isinstance(args, dict) and args.get("action") == "run"
    # v1.1.37 (D154): "mcp" is allowed after web text like web_fetch: an MCP result is web-like untrusted text itself;
    # only CJ-approved read-only tools ever run (send / delete / spend / write / code are gated or refused in mcp_registry)
    if (ctx.untrusted_web or "public" in ctx.tagged) and tool not in ("web_search", "web_fetch", "fetch_public_url",
                                                                       "use_ai", "write_output", "notify_cj", "mcp")             and not child_run_op:
        return done(False, "untrusted_web_cannot_authorize_action")
    # r6 (ultrareview 4 / full-codebase P1-F1): the D105a rule applied to web taint. After web text,
    # notify_cj runs only as a code-checked mail notice ({message_id, rule} on a mail_notices grant);
    # free text, which could carry what a web page told the model to say, is refused on every channel.
    if ctx.untrusted_web and tool == "notify_cj" and not (
            (g["scope"] or {}).get("mail_notices") and isinstance(args, dict) and set(args) == {"message_id", "rule"}):
        return done(False, "untrusted_web_cannot_authorize_action")
    if ctx.untrusted_mail and tool not in MAIL_TAINT_ALLOWED:  # ESSENTIAL (D99 row 5)
        return done(False, "untrusted_mail_cannot_authorize_action")
    # D105a: after mail text, notify_cj runs only as a code-checked mail notice ({message_id, rule} on a
    # mail_notices grant); free text, which could carry what an email told the model to say, is refused.
    if ctx.untrusted_mail and tool == "notify_cj" and not (
            (g["scope"] or {}).get("mail_notices") and isinstance(args, dict) and set(args) == {"message_id", "rule"}):
        return done(False, "untrusted_mail_cannot_authorize_action")
    # v1.1.38 fix round 4 (D160): the ONE outbound gate for a run that holds CJ's memory facts (memory_facts.outbound_refusal)
    from . import memory_facts
    why = memory_facts.outbound_refusal(ctx, tool, args)
    if why:
        return done(False, why)
    capped = not permissions.relaxed("rate_caps")  # F0: only the dev profile relaxes these
    # a child's uses count against every ancestor's caps too (item 4: shared budgets, never multiplied)
    who = [agent] + (list(ctx.agent_chain[:-1]) if child_run and ctx.agent_chain else [])
    if capped and max(uses(ctx.conn, a, tool, now - dt.timedelta(hours=1)) for a in who) >= g["per_hour"]:
        return done(False, "rate_cap_hour")
    if capped and max(uses(ctx.conn, a, tool, now - dt.timedelta(days=1)) for a in who) >= g["per_day"]:
        return done(False, "rate_cap_day")
    # D112: each child's step budget is its own (its run loop enforces it); the run-wide ceiling is the
    # runaway backstop, checked before the effect of EVERY non-AI tool step, root or child (s4 audit
    # HIGH). Once hit, no agent in the tree takes another tool step.
    if tool != "use_ai":
        from . import subagents
        try:
            hit = subagents.count_step(ctx, agent, child_run)
        except OSError:  # the run's spec cannot be read: refuse before any effect, as the tool would
            return done(False, "io_error")
        if hit:
            return done(False, hit)
    if ctx.delegation_task is not None:
        from . import agent_management
        try:
            agent_management.reserve_ai(ctx.conn,ctx.log,agents.Home(ctx.home,ctx.allowed_base,ctx.resolver),ctx.delegation_task,agent,now)
        except agents.AgentRefused as ex:
            return done(False,ex.code)
        # item 4: no shortcut result; the tool itself runs (a delegated draft holds use_ai only)
    row = None
    if child_run and ctx.record_task is not None and tool != "use_ai":
        from . import task_record  # item 4: the child's step is an `added` row in the root record, before it runs
        a = args if isinstance(args, dict) else {}
        row = task_record.add_step(ctx.conn, ctx.record_task, agent, tool, a.get("op") if isinstance(a.get("op"), str) else None,
                                   a, parent_step=ctx.record_step)
        task_record.start_step(ctx.conn, ctx.record_task, row)
    def finish(out):
        if row is not None:
            from . import task_record
            ev = task_record.evidence(tool, args if isinstance(args, dict) else {}, out)
            passed, why = task_record.run_check("tool_ok", None, out, ev)
            ev["check"] = why
            uncertain = why == "uncertain_effect" or out.get("why") == "io_error"
            task_record.finish_step(ctx.conn, ctx.record_task, row, passed, ev,
                                    state="uncertain" if uncertain else None)
        if child_run and out["ok"]:
            for a in who[1:]:  # the child's use counts against each ancestor's caps
                ctx.conn.execute("INSERT INTO agent_tool_use (ts, agent, tool, ok, why) VALUES (?, ?, ?, 1, ?)",
                                 (_iso(now), a, tool, "by_child"))
        return out
    try:
        result = agent_tools.run(ctx, agent, tool, g["scope"], args if isinstance(args, dict) else {})
    except agent_tools.ToolRefused as ex:
        return finish(done(False, ex.code))
    except OSError:
        return finish(done(False, "io_error"))
    return finish(done(True, "ok", result))
