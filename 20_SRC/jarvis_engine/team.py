"""The prospecting team, engine side (D18, D21; STEP5_DESIGN sections 2, 3, 6, 7).

The team is three registry services: prospecting-manager, with site-finder and sample-maker as its
workers. Everything here lives in the guarded DB; nothing here starts a program.

- On/off: engine_state "team:prospecting" = enabled | disabled (absent = disabled). Only CJ flips
  it (set_enabled: actor cj_cli or cj_gui, logged). The running core reads it every tick (apply):
  enabled -> it starts the three through the supervisor (refused while paused, failed or held);
  disabled -> it stops them, and nothing starts them again (may_start) until CJ enables the team.
- Limits: at start the core writes each registry node's EFFECTIVE limits (tree.py) to
  engine_state "limits:<node>": data class, cap and the chain of the node and its ancestors with
  their effective caps. A service reads only its own.
- AI budget (ai_reserve): one slot per model call, in one BEGIN IMMEDIATE, counted against the
  node's cap AND every ancestor's (a child's use counts against its parent's ceiling and never adds
  to it). No limits written = cap 0 (fail closed).
- Beats ("team:beat:<node>"), the manager's restart asks for a hung worker
  ("team:restart:<worker>", taken by the core within RESTART_MAX_AGE_S, team workers only) and the
  work orders (table team_work) the manager hands out and the workers claim.
"""
import datetime as dt
import json

from . import control

TEAM = "prospecting"
MANAGER, FINDER, MAKER = "prospecting-manager", "site-finder", "sample-maker"
MEMBERS = (MANAGER, FINDER, MAKER)
WORKERS = (FINDER, MAKER)
SETTING = "team:" + TEAM
BEAT_PREFIX, RESTART_PREFIX, LIMITS_PREFIX = "team:beat:", "team:restart:", "limits:"
RESTART_MAX_AGE_S = 120
KINDS = {"search": FINDER, "build": MAKER}


def _iso(epoch=None):
    d = dt.datetime.now(dt.timezone.utc) if epoch is None else dt.datetime.fromtimestamp(epoch, dt.timezone.utc)
    return d.isoformat(timespec="seconds")


def _get(conn, key):
    row = conn.execute("SELECT value FROM engine_state WHERE key = ?", (key,)).fetchone()
    return row[0] if row else None


def _put(conn, key, value):
    conn.execute("INSERT INTO engine_state (key, value, ts) VALUES (?, ?, ?) "
                 "ON CONFLICT(key) DO UPDATE SET value = excluded.value, ts = excluded.ts", (key, value, _iso()))


# ---------------------------------------------------------------- on / off (CJ only)
def enabled(conn):
    """Is the team switched on? Unreadable counts as off (fail closed)."""
    try:
        return _get(conn, SETTING) == "enabled"
    except Exception:
        return False


def set_enabled(conn, log, on, actor):
    if actor not in control.CJ_ACTORS:
        raise control.ControlRefused("not_cj")
    _put(conn, SETTING, "enabled" if on else "disabled")
    log("setting", MANAGER, actor, code="team_enabled" if on else "team_disabled")
    return on


def members(reg):
    return [n for n in MEMBERS if n in reg.entries]


# ---------------------------------------------------------------- limits and the AI budget
def write_limits(conn, tree, reg):
    """The core, at start: each registry node's effective limits, for the node itself to read."""
    for name in reg.entries:
        eff = tree.effective(name)
        chain = [[n, tree.effective(n).cap_per_day] for n in [name] + tree.ancestors(name)]
        _put(conn, LIMITS_PREFIX + name, json.dumps({"data_class": eff.data_class, "cap_per_day": eff.cap_per_day,
                                                     "chain": chain}, sort_keys=True))


def read_limits(conn, node):
    try:
        d = json.loads(_get(conn, LIMITS_PREFIX + node) or "null")
    except ValueError:
        return None
    if not (isinstance(d, dict) and isinstance(d.get("chain"), list) and d["chain"]
            and all(isinstance(x, list) and len(x) == 2 and isinstance(x[0], str) and isinstance(x[1], int)
                    for x in d["chain"]) and d["chain"][0][0] == node):
        return None
    return d


def ai_reserve(conn, node, day=None):
    """(True, "") and one slot taken, or (False, why) and nothing taken."""
    lim = read_limits(conn, node)
    if lim is None:
        return False, "no_limits"
    day = day or dt.date.today().isoformat()
    names = [n for n, _cap in lim["chain"]]
    conn.execute("BEGIN IMMEDIATE")
    try:
        for scope, cap in lim["chain"]:
            used = conn.execute("SELECT COUNT(*) FROM team_ai_use WHERE day = ? AND "
                                "instr('/' || chain || '/', '/' || ? || '/') > 0", (day, scope)).fetchone()[0]
            if used >= cap:
                conn.execute("ROLLBACK")
                return False, "cap=" + scope
        conn.execute("INSERT INTO team_ai_use (ts, day, node, chain) VALUES (?, ?, ?, ?)",
                     (_iso(), day, node, "/".join(names)))
        conn.execute("COMMIT")
        return True, ""
    except BaseException:
        conn.execute("ROLLBACK")
        raise


def ai_used(conn, scope, day=None):
    day = day or dt.date.today().isoformat()
    return conn.execute("SELECT COUNT(*) FROM team_ai_use WHERE day = ? AND instr('/' || chain || '/', '/' || ? || '/') > 0",
                        (day, scope)).fetchone()[0]


# ---------------------------------------------------------------- beats and restart asks
def beat(conn, node, now=None):
    _put(conn, BEAT_PREFIX + node, _iso(now))


def last_beat(conn, node):
    ts = _get(conn, BEAT_PREFIX + node)
    try:
        return dt.datetime.fromisoformat(ts).timestamp() if ts else None
    except ValueError:
        return None


def request_restart(conn, log, worker, wall):
    """The manager asks the core to restart a hung worker (the core decides and does it)."""
    if worker not in WORKERS:
        raise ValueError("not a team worker")
    _put(conn, RESTART_PREFIX + worker, str(int(wall)))
    log("run", MANAGER, "service", code="restart_request", detail="worker=" + worker)


def take_restarts(conn, wall):
    """[(worker, age in s)] of pending restart asks, removed so each is acted on once."""
    out = []
    for key, value in conn.execute("SELECT key, value FROM engine_state WHERE key LIKE ?",
                                   (RESTART_PREFIX + "%",)).fetchall():
        conn.execute("DELETE FROM engine_state WHERE key = ?", (key,))
        try:
            out.append((key[len(RESTART_PREFIX):], wall - int(value)))
        except ValueError:
            out.append((key[len(RESTART_PREFIX):], None))
    return out


# ---------------------------------------------------------------- work orders
ORDER_KEYS = ("id", "ts", "team", "worker", "kind", "args", "state", "attempts", "claimed_ts", "finished_ts", "result")


def _order(row):
    d = dict(zip(ORDER_KEYS, row))
    d["args"] = json.loads(d["args"])
    return d


def add_order(conn, kind, args, now=None):
    cur = conn.execute("INSERT INTO team_work (ts, team, worker, kind, args) VALUES (?, ?, ?, ?, ?)",
                       (_iso(now), TEAM, KINDS[kind], kind, json.dumps(args, sort_keys=True)))
    return cur.lastrowid


def orders(conn, states=None, kind=None, limit=500):
    sql, args = "SELECT %s FROM team_work WHERE 1 = 1" % ", ".join(ORDER_KEYS), []
    if states:
        sql += " AND state IN (%s)" % ", ".join("?" * len(states))
        args += list(states)
    if kind:
        sql += " AND kind = ?"
        args.append(kind)
    return [_order(r) for r in conn.execute(sql + " ORDER BY id LIMIT ?", args + [limit])]


def claim(conn, worker, now=None):
    """The oldest queued order for this worker, now claimed by it; None if there is none."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        if control.paused(conn,worker,(MANAGER,) if worker in WORKERS else ()) or conn.execute(
                "SELECT 1 FROM team_work WHERE worker=? AND state='claimed' LIMIT 1",(worker,)).fetchone():
            conn.execute('COMMIT');return None
        row = conn.execute("SELECT %s FROM team_work WHERE worker = ? AND state = 'queued' ORDER BY id LIMIT 1"
                           % ", ".join(ORDER_KEYS), (worker,)).fetchone()
        if row is None:
            conn.execute("COMMIT")
            return None
        conn.execute("UPDATE team_work SET state = 'claimed', claimed_ts = ?, attempts = attempts + 1 WHERE id = ?",
                     (_iso(now), row[0]))
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    o = _order(row)
    o.update(state="claimed", attempts=o["attempts"] + 1)
    return o


def release(conn, order_id):
    """A claimed order interrupted by a pause or a stop: queued again, the try not counted."""
    conn.execute("UPDATE team_work SET state = 'queued', attempts = MAX(0, attempts - 1), claimed_ts = NULL "
                 "WHERE id = ? AND state = 'claimed'", (order_id,))


def finish(conn, order_id, ok, result, now=None, max_attempts=3):
    """done; or, after a failure, queued again while attempts remain, else failed. Returns the state."""
    att = conn.execute("SELECT attempts FROM team_work WHERE id = ?", (order_id,)).fetchone()[0]
    state = "done" if ok else ("queued" if att < max_attempts else "failed")
    conn.execute("UPDATE team_work SET state = ?, finished_ts = ?, result = ? WHERE id = ? AND state = 'claimed'",
                 (state, _iso(now), result[:60], order_id))
    return state


# ---------------------------------------------------------------- the core's side
def may_start(core, name):
    """A team service may be started only while the team is enabled."""
    return name not in MEMBERS or enabled(core.conn)


def apply(core):
    """Called by the core at each tick: start or stop the team when CJ switched it, and act on the
    manager's restart asks for a hung worker (as if it crashed: the supervisor's normal
    detection, restart with backoff and restart limit follow)."""
    names = members(core.reg)
    if not names:
        return
    on = enabled(core.conn)
    if on != core.team_on:
        core.team_on = on
        for n in names:
            node = core.sup.nodes[n]
            if on and node.state == "stopped":
                core.sup.start(n, "core", "team_enabled")
            elif not on and node.state in ("running", "backoff", "paused"):
                if node.state == "paused":
                    core.sup._set(node, "stopped")  # a later resume must not start a disabled team
                    core.log("stop", n, "core", code="team_disabled", detail="was=paused")
                else:
                    core.sup.stop(n, "core", "team_disabled", then="stopped")
    for worker, age in take_restarts(core.conn, core.wall()):
        node = core.sup.nodes.get(worker)
        if worker not in WORKERS or node is None:
            core.log("refuse", "jarvis", "core", code="team_restart_unknown")
            continue
        if age is None or abs(age) > RESTART_MAX_AGE_S:
            core.log("refuse", worker, "core", code="team_restart_stale")
            continue
        run = node.run
        if node.state != "running" or run is None:
            core.log("refuse", worker, "core", code="team_restart_not_running", detail="state=" + node.state)
            continue
        core.log("stop", worker, "core", code="team_restart", detail="pid=%d" % run.pid)
        if run.job is not None:
            run.job.terminate()
        else:
            run.proc.kill()


def status(conn):
    """What the CLI and the GUI show about the team (labels and numbers)."""
    from . import approval_queue
    n = {s: c for s, c in conn.execute("SELECT state, COUNT(*) FROM prospect GROUP BY state")}
    w = {s: c for s, c in conn.execute("SELECT state, COUNT(*) FROM team_work GROUP BY state")}
    return {"enabled": enabled(conn), "prospects": {k: n.get(k, 0) for k in ("flagged", "not_weak", "unreachable")},
            "orders": {k: w.get(k, 0) for k in ("queued", "claimed", "done", "failed")},
            "queue": approval_queue.counts(conn, "outreach_draft"), "beats": {m: last_beat(conn, m) for m in MEMBERS}}
