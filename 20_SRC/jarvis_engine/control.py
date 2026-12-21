"""Pause / resume: the kill switch's control side (D15, D21; STEP3_DESIGN section 4).

All state is durable in the guarded DB's engine_state table, so it survives restarts:
- "pause": the whole engine (running | paused | killed; Step 2's switch, read by the wrapper too);
- "pause:<node>": one service or job (running | paused);
- "failed:<node>": set by the core when a service exceeded its restarts; it stays down until CJ
  resumes that node;
- "resume_request:<node>": CJ's node resume itself (audit A1-03); the core closes that node's
  suggested-fix tasks once for it and removes it.
The CLI and the GUI call pause()/resume() on their own connection; the running core reads the
state at every tick and does the stopping and starting itself. Nothing here starts a program.

Resume comes from CJ only: resume() accepts only the actors "cj_cli" and "cj_gui" (the GUI's
route is token-protected). No supervisor, scheduler or service code calls it.
"""
import datetime as dt
import functools
import inspect
import uuid

from . import pause as pause_state

CJ_ACTORS = ("cj_cli", "cj_gui")
ALL = "all"
NODE_STATES = ("running", "paused")
RESUME_REQUEST = "resume_request:"  # audit A1-03: "<newest task id then>:<unique>", taken once by the core


class ControlRefused(Exception):
    """A pause or resume that is not allowed. `code` is a fixed word."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def _get(conn, key):
    row = conn.execute("SELECT value FROM engine_state WHERE key = ?", (key,)).fetchone()
    return row[0] if row else None


def _put(conn, key, value):
    conn.execute("INSERT INTO engine_state (key, value, ts) VALUES (?, ?, ?) "
                 "ON CONFLICT(key) DO UPDATE SET value = excluded.value, ts = excluded.ts", (key, value, _now()))


def engine_state(conn):
    """running | paused | killed; anything unreadable or unknown counts as paused (fail closed)."""
    try:
        return pause_state.stored_state(conn)
    except Exception:
        return "paused"


def node_lifecycle(conn, name):
    value=_get(conn,'worker_lifecycle:'+name)
    return value or 'active'


def node_paused(conn, name):
    try:
        return _get(conn, "pause:" + name) == "paused" or node_lifecycle(conn,name) != "active"
    except Exception:
        return True


def is_failed(conn, name):
    try:
        return _get(conn, "failed:" + name) == "failed"
    except Exception:
        return True


def set_failed(conn, name):
    _put(conn, "failed:" + name, "failed")


def paused(conn, name, ancestors=()):
    """Is this node paused, by the engine switch, by itself or by any ancestor? (fail closed)"""
    if engine_state(conn) != "running":
        return True
    return any(node_paused(conn, n) for n in (name,) + tuple(ancestors))


def snapshot(conn, names):
    """Everything the core compares tick to tick to see what CJ changed."""
    return {"engine": engine_state(conn), "paused": {n: node_paused(conn, n) for n in names},
            "failed": {n: is_failed(conn, n) for n in names}}


def _target(target, nodes):
    if target == ALL:
        return ALL
    if not isinstance(target, str) or target not in nodes:
        raise ControlRefused("unknown_target")
    return target


def _withdraw_held(conn, why):
    """v1.1.42 (D169, plan audit r4 M1 / r5 M1): every trusted-list email still held -> refused with `why`, inside the
    caller's transaction. A database without the table (before migration 53) has nothing held.
    Plain SQL here, no import of trusted_send: control sits in the read-only services' import closure, which must stay
    free of the AI and network modules (test_runtime_registry). Returns how many rows were refused."""
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name IN "
                                         "('trusted_hold', 'notification', 'alert')")}
    if "trusted_hold" not in tables:
        return 0
    now = dt.datetime.now(dt.timezone.utc)
    n = 0
    for (ident,) in conn.execute("SELECT id FROM trusted_hold WHERE state='held'").fetchall():
        if conn.execute("UPDATE trusted_hold SET state='refused', why=?, state_ts=? WHERE id=? AND state='held'",
                        (why, now.isoformat(timespec="seconds"), ident)).rowcount != 1:
            continue
        n += 1
        conn.execute("UPDATE trusted_hold SET body='' WHERE id=? AND body<>''", (ident,))  # final: no body (r1 L2)
        if "notification" in tables:  # the dashboard notice (trusted_send.NOTICE_SOURCE)
            stamp = now.isoformat(timespec="seconds").replace("+00:00", "Z")
            conn.execute("UPDATE notification SET source_state='resolved', resolved_at=?, last_seen_at=? WHERE "
                         "source='trusted_send' AND source_key=? AND source_state!='resolved'", (stamp, stamp, "hold:%d" % ident))
        if "alert" in tables:  # the phone push not yet sent (trusted_send.PUSH_CODE)
            conn.execute("UPDATE alert SET state='closed' WHERE code='trusted_held' AND tried=? AND state='open'",
                         ("hold=%d" % ident,))
    return n


def withdraws(why_of):
    """v1.1.42 (D169, plan audit r5 M1 and L2): decorate a withdrawal (a switch off, an address removed, the Sending
    area off, a gmail grant changed, an agent stopped, a task cancelled). `why_of(a)` (a: the call's arguments by
    name) names the why, or None when this call withdraws nothing. The change and trusted_send.withdraw run in ONE `BEGIN IMMEDIATE` (a
    SAVEPOINT inside a caller's transaction): a withdrawal reversed before release_at cannot let a held email out."""
    def deco(fn):
        sig = inspect.signature(fn)

        @functools.wraps(fn)
        def wrapped(conn, *args, **kwargs):
            try:
                why = why_of(sig.bind(conn, *args, **kwargs).arguments)
            except TypeError:
                why = None  # a wrong call: fn raises its own TypeError below
            if not why:
                return fn(conn, *args, **kwargs)
            nested = conn.in_transaction
            conn.execute("SAVEPOINT trusted_withdraw" if nested else "BEGIN IMMEDIATE")
            try:
                _withdraw_held(conn, why)  # first, so the outermost withdrawal names the why (archive revokes grants)
                result = fn(conn, *args, **kwargs)
                conn.execute("RELEASE trusted_withdraw" if nested else "COMMIT")
                return result
            except BaseException:
                conn.execute("ROLLBACK TO trusted_withdraw" if nested else "ROLLBACK")
                if nested:
                    conn.execute("RELEASE trusted_withdraw")
                raise
        return wrapped
    return deco


def pause(conn, target, actor, nodes, log=None):
    """Pause the whole engine (target "all") or one node. Returns the new state."""
    if actor not in CJ_ACTORS:
        raise ControlRefused("not_cj")
    target = _target(target, nodes)
    conn.execute("BEGIN IMMEDIATE")
    try:
        if target == ALL:
            _put(conn, pause_state.KEY, "paused")
            _withdraw_held(conn, "paused")  # v1.1.42 (D169, plan audit r5 M1): in this same transaction
        else:
            _put(conn, "pause:" + target, "paused")
            _withdraw_held(conn, "paused")  # plan audit r6 L1: a single-node pause too, in this same transaction
        if log:
            log("pause", "jarvis" if target == ALL else target, actor, code="requested")
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    return status_of(conn, target)


def resume(conn, target, actor, nodes, log=None, ancestors_of=None):
    """Resume the whole engine or one node (also clearing its failed mark). CJ only.
    A node whose engine or ancestor is still paused is refused (it cannot widen its parent)."""
    if actor not in CJ_ACTORS:
        raise ControlRefused("not_cj")
    target = _target(target, nodes)
    conn.execute("BEGIN IMMEDIATE")
    try:
        if target == ALL:
            _put(conn, pause_state.KEY, "running")
            # v1.1.42 (D169, plan audit r4 M1): Start again refuses every trusted-list email still held, in this same
            # transaction, before any release can see the engine running (no Gmail call)
            _withdraw_held(conn, "paused")
            if log:
                log("resume", "jarvis", actor, code="requested")
        else:
            ancestors = tuple(ancestors_of(target)) if ancestors_of else ()
            if engine_state(conn) != "running" or any(node_paused(conn, a) for a in ancestors):
                if log:
                    log("policy_denial", target, actor, code="parent_paused")
                conn.execute("COMMIT")
                raise ControlRefused("parent_paused")
            _put(conn, "pause:" + target, "running")
            _put(conn, "failed:" + target, "cleared")
            # audit A1-03: the request itself, for the core to close this node's tasks written so far, once
            up_to = conn.execute("SELECT COALESCE(MAX(id), 0) FROM task WHERE node = ?", (target,)).fetchone()[0]
            _put(conn, RESUME_REQUEST + target, "%d:%s" % (up_to, uuid.uuid4().hex))
            if log:
                log("resume", target, actor, code="requested")
        conn.execute("COMMIT")
    except ControlRefused:
        raise
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    return status_of(conn, target)


def resume_requests(conn):
    """CJ's node resumes the core has not handled yet (audit A1-03): [(node, up_to_task_id, token)].
    A resume closes that node's open tasks up to the newest one when CJ asked, whatever state its
    process is in (running, paused or failed); it is not a state change the core has to notice."""
    out = []
    n = len(RESUME_REQUEST)
    for key, value in conn.execute("SELECT key, value FROM engine_state WHERE substr(key, 1, ?) = ? ORDER BY key",
                                   (n, RESUME_REQUEST)).fetchall():
        head = value.split(":", 1)[0]
        out.append((key[n:], int(head) if head.isdigit() else 0, value))  # unreadable: closes nothing
    return out


def resume_request_done(conn, node, token):
    """Remove the request the core handled, only if CJ has not made a newer one meanwhile."""
    conn.execute("DELETE FROM engine_state WHERE key = ? AND value = ?", (RESUME_REQUEST + node, token))


CORE_TICK_KEY = "core_tick"
CORE_ALIVE_S = 10


def write_core_tick(conn):
    _put(conn, CORE_TICK_KEY, _now())


def core_alive(conn, now=None):
    """(alive, last tick ISO or None, age in s or None): the core counts as running if it ticked recently."""
    ts = _get(conn, CORE_TICK_KEY)
    if not ts:
        return False, None, None
    now = now or dt.datetime.now(dt.timezone.utc)
    age = (now - dt.datetime.fromisoformat(ts)).total_seconds()
    return age <= CORE_ALIVE_S, ts, round(age, 1)


def write_status(conn, name, state, pid=None, restarts=0, last_exit=None):
    conn.execute("INSERT INTO runtime_status (node, state, pid, restarts, last_exit, ts) VALUES (?, ?, ?, ?, ?, ?) "
                 "ON CONFLICT(node) DO UPDATE SET state = excluded.state, pid = excluded.pid, "
                 "restarts = excluded.restarts, last_exit = excluded.last_exit, ts = excluded.ts",
                 (name, state, pid, restarts, last_exit, _now()))


def overview(conn, reg, tree):
    """Everything the CLI and the GUI show about the runtime, read from the DB, the registry and the
    tree only (no live process is asked). Labels and numbers, plus each entry's committed description."""
    alive, last_tick, age = core_alive(conn)
    status = {r[0]: {"state": r[1], "pid": r[2], "restarts": r[3], "last_exit": r[4], "ts": r[5]}
              for r in conn.execute("SELECT node, state, pid, restarts, last_exit, ts FROM runtime_status")}
    sched = {r[0]: {"next_due": r[1], "last_run": r[2], "runs": r[3], "failures": r[4], "skipped": r[5],
                    "total_ms": r[6], "last_outcome": r[7]}
             for r in conn.execute("SELECT job, next_due, last_run, runs, failures, skipped, total_ms, last_outcome "
                                   "FROM schedule_state")}
    held = {}
    from . import approvals
    for h in approvals.held_items(conn):  # v1.1.22 item 5: open rows only (superseded rows are closed)
        held[h["node"]] = held.get(h["node"], 0) + 1
    nodes = {}
    for name, e in reg.entries.items():
        eff = tree.effective(name)
        st = status.get(name, {}) if alive else {}
        nodes[name] = {"kind": e.kind, "parent": e.parent, "description": e.description,
                       "state": st.get("state") or ("not running" if e.kind == "service" else "scheduled"),
                       "pid": st.get("pid"), "restarts": st.get("restarts", 0), "last_exit": st.get("last_exit"),
                       "paused": node_paused(conn, name), "failed": is_failed(conn, name), "held": held.get(name, 0),
                       "limits": {"data_class": eff.data_class, "cap_per_day": eff.cap_per_day,
                                  "fs_write": sorted(eff.fs_write)},
                       "schedule": sched.get(name) if e.kind == "job" else None,
                       "every_s": e.every_s or None, "daily": e.daily or None}
    undelivered = conn.execute("SELECT COUNT(*) FROM alert WHERE state = 'open'").fetchone()[0]
    return {"engine": engine_state(conn), "core": {"alive": alive, "last_tick": last_tick, "age_s": age},
            "nodes": nodes, "held_total": sum(held.values()), "held_unknown": held.get("unknown", 0),
            "alerts_waiting": undelivered}


def status_of(conn, target):
    if target == ALL:
        return {"target": ALL, "state": engine_state(conn)}
    return {"target": target, "state": "paused" if node_paused(conn, target) else "running",
            "failed": is_failed(conn, target), "engine": engine_state(conn)}
