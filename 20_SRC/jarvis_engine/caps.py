"""Call caps (D3, D18, D21 grant (c)): provider attempts per local day.

- Scopes: the calling agent, EVERY ancestor (a child's attempts count against each ancestor's
  ceiling and never add to it), the lane, and the provider (Claude's cap is 0 until CJ sets it).
- A refusal before an attempt does not count; every attempt counts whatever its outcome, including
  ones still in flight and abandoned ones.
- Default 0 everywhere, so nothing spends until CJ sets a number.
- Atomic: one BEGIN IMMEDIATE transaction counts today's attempt rows per scope, compares with each
  cap, and inserts this attempt as 'in_flight', then commits. Only then is the provider called.
  SQLite lets one IMMEDIATE writer in at a time, so two calls cannot both take the last slot.
- Recovery: at startup, 'in_flight' rows older than the longest timeout become 'abandoned' (still counted).
- Pause is part of admission (audit S2-2): the same transaction first reads the persisted pause/kill
  state; anything but "running" (or a state that cannot be read) admits nothing. A pause written
  after the reservation commits does not cancel that attempt (pause.py).
"""
import datetime as dt

from . import pause

ROW_FIELDS = ("call_id", "attempt_no", "ts_start", "day", "agent", "ancestors", "lane", "data_class", "purpose",
              "caller", "provider", "provider_kind", "model", "spawned", "prompt_chars", "prompt_sha256")


def today(now=None):
    return (now or dt.datetime.now()).date().isoformat()


def utc_now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds")


LANE_CAP_KEY = "lanes:cap:"  # v1.1.22: CJ's runtime daily cap for the agents lanes (D94, D110)
AGENT_LANES = ("agents", "agents_public")


def lane_cap(conn, lane, default):
    """The agents lanes' daily cap for capped (non-local) providers: CJ's runtime setting, else the config's."""
    if lane not in AGENT_LANES:
        return default
    row = conn.execute("SELECT value FROM engine_state WHERE key = ?", (LANE_CAP_KEY + lane,)).fetchone()
    return int(row[0]) if row and str(row[0]).isdigit() else default


def set_lane_cap(conn, log, lane, cap, actor):
    from . import control
    if actor not in control.CJ_ACTORS:
        raise ValueError("only CJ sets a lane cap")
    if lane not in AGENT_LANES:
        raise ValueError("only the agents lanes have a runtime cap")
    if type(cap) is not int or not 0 <= cap <= 100000:
        raise ValueError("a lane cap is 0 to 100000 calls a day")
    conn.execute("INSERT INTO engine_state (key, value, ts) VALUES (?, ?, datetime('now')) ON CONFLICT(key) DO UPDATE "
                 "SET value = excluded.value, ts = excluded.ts", (LANE_CAP_KEY + lane, str(cap)))
    log.write("setting", "jarvis", actor, code="lane_cap", detail="lane=%s,cap=%d" % (lane, cap))
    return cap


def limits_for(cfg, agent_chain, lane_id, provider_id):
    """[(scope, name, cap)] for one attempt: every agent in the chain, the lane, the provider."""
    out = [("agent", a, cfg.agents[a].cap_per_day) for a in agent_chain]
    out.append(("lane", lane_id, cfg.lanes[lane_id].cap_per_day))
    out.append(("provider", provider_id, cfg.providers[provider_id].cap_per_day))
    return out


def _count(conn, day, scope, name):
    not_local = " AND (provider_kind IS NULL OR provider_kind != 'local')"  # D34: local calls are not capped
    if scope == "agent":  # the agent itself or anyone below it
        sql = ("SELECT COUNT(*) FROM call_log WHERE day = ? AND attempt_no > 0 AND "
               "(agent = ? OR instr('/' || ancestors || '/', '/' || ? || '/') > 0)" + not_local)
        return conn.execute(sql, (day, name, name)).fetchone()[0]
    col = {"lane": "lane", "provider": "provider"}[scope]
    return conn.execute("SELECT COUNT(*) FROM call_log WHERE day = ? AND attempt_no > 0 AND %s = ?%s" % (col, not_local),
                        (day, name)).fetchone()[0]


def reserve(conn, row, limits, yield_to_chat=False):
    """Insert `row` as an in-flight attempt if the engine is running and every cap allows it.
    Returns (row id, None); (None, ("pause", state)) when paused or killed; or (None, (scope, name))
    for the first cap that is full. Atomic."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        try:
            state = pause.stored_state(conn)
        except Exception:
            state = "unreadable"  # fail closed
        if state != "running":
            conn.execute("ROLLBACK")
            return None, ("pause", state)
        if row.get('provider_kind')=='local' and conn.execute("SELECT 1 FROM call_log WHERE provider_kind='local' AND outcome='in_flight' LIMIT 1").fetchone():
            conn.execute('ROLLBACK')
            return None,('local_busy','local')
        if row.get('provider_kind')=='local' and yield_to_chat:
            from . import stopwatch  # v1.1.22 item 4 (D117): CJ's waiting chat question goes first
            if stopwatch.chat_is_waiting(conn):
                conn.execute('ROLLBACK')
                return None,('local_busy','chat')
        for scope, name, cap in limits:
            if _count(conn, row["day"], scope, name) >= cap:
                conn.execute("ROLLBACK")
                return None, (scope, name)
        cols = ROW_FIELDS + ("outcome",)
        vals = [row.get(c) for c in ROW_FIELDS] + ["in_flight"]
        cur = conn.execute("INSERT INTO call_log (%s) VALUES (%s)" % (", ".join(cols), ", ".join("?" * len(cols))), vals)
        conn.execute("COMMIT")
        return cur.lastrowid, None
    except BaseException:
        try:
            conn.execute("ROLLBACK")
        except Exception:
            pass
        raise


def finish(conn, row_id, outcome, http_status=None, latency_ms=None, tokens_in=None, tokens_out=None, cost_usd=None,
           spawned=None):
    sets = "outcome = ?, ts_end = ?, http_status = ?, latency_ms = ?, tokens_in = ?, tokens_out = ?, cost_usd = ?"
    args = [outcome, utc_now(), http_status, latency_ms, tokens_in, tokens_out, cost_usd]
    if spawned is not None:
        sets += ", spawned = ?"
        args.append(1 if spawned else 0)
    conn.execute("UPDATE call_log SET %s WHERE id = ? AND outcome = 'in_flight'" % sets, args + [row_id])


def note_queue_wait(conn, row_id, wait_ms):
    """v1.1.28 (D137): the time a reserved local attempt waited for the model, on its own row. Measurement only."""
    conn.execute("UPDATE call_log SET queue_wait_ms = ? WHERE id = ?", (max(0, int(round(wait_ms))), row_id))


def recover(conn, older_than_s, now=None):
    """Mark in-flight rows older than `older_than_s` as abandoned. Returns how many."""
    now = now or dt.datetime.now(dt.timezone.utc)
    cutoff = (now - dt.timedelta(seconds=older_than_s)).isoformat(timespec="milliseconds")
    cur = conn.execute("UPDATE call_log SET outcome = 'abandoned', ts_end = ? WHERE outcome = 'in_flight' AND ts_start < ?",
                       (utc_now(), cutoff))
    return cur.rowcount


def used(conn, day, scope, name):
    """Attempts counted today against one scope (for reports and tests)."""
    return _count(conn, day, scope, name)
