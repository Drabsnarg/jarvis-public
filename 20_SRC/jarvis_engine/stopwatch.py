"""v1.1.22 item 4 (D117): responsiveness, measured and shown.

- The stopwatch keeps the last KEEP samples (milliseconds) of: chat_first_token_ms (from the start of a chat
  answer's model call, queue wait included, to its first streamed text), chat_queue_wait_ms and
  agent_queue_wait_ms (how long a call waited for the local model), and model_busy_ms (how long each local
  call kept the model busy). One engine_state row (no schema change); written by the wrapper.
- chat_waiting(): CJ's chat sets it while a question waits for, or is being answered by, the local model.
  Agents' local calls yield while it is set (caps.reserve), so CJ's chat jumps the local-model queue.
- busy(): what runs right now (model calls in flight, running agent tasks, a chat answer), each with what the
  page needs to cancel it (the existing task_cancel / chat cancel paths). Read-only.
"""
import datetime as dt
import json
import time

KEY = "perf:stopwatch"
CHAT_WAITING = "local:chat_waiting"
KEEP = 50
KINDS = ("chat_first_token_ms", "chat_queue_wait_ms", "agent_queue_wait_ms", "model_busy_ms")
CHAT_FLAG_FRESH_S = 600  # a flag older than this (a crash mid-answer) no longer holds agents back
# what the dashboard calls slow (shown next to the numbers; the perf tests use tighter fakes)
THRESHOLDS_MS = {"chat_first_token_ms": 30000, "chat_queue_wait_ms": 15000, "agent_queue_wait_ms": 300000,
                 "model_busy_ms": 120000}


def _get(conn, key):
    r = conn.execute("SELECT value FROM engine_state WHERE key = ?", (key,)).fetchone()
    return r[0] if r else None


def _put(conn, key, value):
    if value is None:
        conn.execute("DELETE FROM engine_state WHERE key = ?", (key,))
        return
    conn.execute("INSERT INTO engine_state (key, value, ts) VALUES (?, ?, datetime('now')) ON CONFLICT(key) DO UPDATE "
                 "SET value = excluded.value, ts = excluded.ts", (key, value))


def note(conn, kind, ms):
    """Record one sample; never raises (a stopwatch must not break a call)."""
    if kind not in KINDS:
        return
    try:
        raw = json.loads(_get(conn, KEY) or "{}")
        raw = raw if isinstance(raw, dict) else {}
        vals = [v for v in raw.get(kind, []) if isinstance(v, int)][-(KEEP - 1):] + [max(0, int(ms))]
        raw[kind] = vals
        _put(conn, KEY, json.dumps(raw, sort_keys=True))
    except Exception:
        pass


def _pct(vals, p):
    s = sorted(vals)
    return s[min(len(s) - 1, int(round(p / 100.0 * (len(s) - 1))))]


def summary(conn):
    """{kind: {"n", "last", "p50", "p90", "slow_over"}} for kinds with samples, and "busy_now_s": how long the
    current local model call has run (None when idle)."""
    try:
        raw = json.loads(_get(conn, KEY) or "{}")
    except ValueError:
        raw = {}
    out = {}
    for kind in KINDS:
        vals = [v for v in (raw.get(kind) or []) if isinstance(v, int)]
        if vals:
            out[kind] = {"n": len(vals), "last": vals[-1], "p50": _pct(vals, 50), "p90": _pct(vals, 90),
                         "slow_over": THRESHOLDS_MS[kind]}
    calls = busy(conn)["model_calls"]
    local = [c for c in calls if c["kind"] == "local"]
    out["busy_now_s"] = max((c["since_s"] for c in local), default=None)
    return out


def chat_waiting(conn, on, message_id=None):
    """CJ's chat question waits for, or is being answered by, the local model (on) or is finished (off)."""
    _put(conn, CHAT_WAITING, json.dumps({"t": time.time(), "id": message_id}) if on else None)


def _chat_flag(conn):
    try:
        v = json.loads(_get(conn, CHAT_WAITING) or "null")
    except ValueError:
        return None
    if not isinstance(v, dict) or not isinstance(v.get("t"), (int, float)) or time.time() - v["t"] >= CHAT_FLAG_FRESH_S:
        return None
    return v


def chat_is_waiting(conn):
    return _chat_flag(conn) is not None


def _since(ts):
    try:
        t = dt.datetime.fromisoformat(ts)
        return max(0, int((dt.datetime.now(dt.timezone.utc) - t).total_seconds()))
    except (TypeError, ValueError):
        return None


def busy(conn):
    """What is running now, for the "Busy with X - Cancel" bar."""
    calls = []
    for lane, agent, purpose, provider, kind, model, ts in conn.execute(
            "SELECT lane, agent, purpose, provider, provider_kind, model, ts_start FROM call_log "
            "WHERE outcome = 'in_flight' ORDER BY id"):
        calls.append({"what": "%s model call (%s, %s)" % (lane, provider, model or ""), "lane": lane,
                      "purpose": purpose, "kind": kind, "since_s": _since(ts)})
    tasks = [{"what": "agent %s: %s" % (a, (t or "")[:80]), "task": tid, "since_s": _since(s),
              "cancel": {"api": "/api/agents", "body": {"action": "task_cancel", "id": tid}}}
             for tid, a, t, s in conn.execute("SELECT id, agent, text, started_ts FROM agent_task WHERE state = 'running' "
                                              "ORDER BY id")]
    chat = None
    flag = _chat_flag(conn)
    if flag is not None:
        chat = {"what": "your chat question", "since_s": int(time.time() - flag["t"]),
                "cancel": {"api": "/api/chat", "body": {"action": "cancel", "id": flag["id"]}} if isinstance(flag.get("id"), int) else None}
    return {"model_calls": calls, "tasks": tasks, "chat": chat}
