"""F2 skeleton (D108): the event loop. Full build in v1.1.21.

Each tick: run the consumers (the inbox-watcher's digest/reminder pass is the first, ported here from
agent_work._mail_watch, keeping its 30-second throttle and its error isolation), then read each SOURCE's
new events and let the RULES decide: ignore, log, notify (tray + dashboard) or start an F1 task.
- Sources read LOCAL rows only, each with a persisted cursor: never Gmail, Calendar or any network. The
  skeleton's sources: mail (the inbox-watcher's recorded notices), calendar (none yet: v1.1.21), Jarvis
  health (open alerts) and failed agent runs (loop-started tasks excluded, so a failure cannot feed itself).
- Rules are DATA (event_rule), edited by CJ only, decided by code with no model call. None is shipped, so
  the default config does nothing but the consumers.
- A started task gets the rule's FIXED text, never event content, passes F0 (event_loop/start_task), the
  agent's stop/kill and quiet checks, a per-rule daily cap, and then the normal task runner, so it uses the
  same grants and approvals as a manual task. It is queued with source "schedule" and marked in event_task
  (builder default for the skeleton: the agent_task source CHECK has no "event_loop" value, and rebuilding
  that table under its foreign keys is left to v1.1.21). A loop-started run cannot propose a send.
- Mail-derived events are never notified as new free text: the inbox-watcher's own notice path owns that.
- Each event is decided once (event_seen), so a restart never repeats it.
"""
import datetime as dt
import json

ACTIONS = ("ignore", "log", "notify", "start_task")
SOURCES = ("mail", "calendar", "jarvis_health", "failed_runs")
MAX_EVENTS_PER_TICK = 50


def _cursor(conn, source):
    r = conn.execute("SELECT cursor FROM event_cursor WHERE source = ?", (source,)).fetchone()
    return int(r[0]) if r else 0


def _set_cursor(conn, source, value):
    conn.execute("INSERT INTO event_cursor (source, cursor) VALUES (?, ?) ON CONFLICT(source) DO UPDATE SET cursor = excluded.cursor",
                 (source, int(value)))


def _src_failed_runs(conn, since):
    rows = conn.execute("SELECT id, agent, why FROM agent_task WHERE state = 'failed' AND id > ? AND id NOT IN "
                        "(SELECT task_id FROM event_task) ORDER BY id LIMIT ?", (since, MAX_EVENTS_PER_TICK)).fetchall()
    return [{"key": "task:%d" % r[0], "kind": "failed_run", "agent": r[1], "why": r[2], "pos": r[0]} for r in rows]


def _src_health(conn, since):
    try:
        rows = conn.execute("SELECT id, code, level FROM alert WHERE id > ? ORDER BY id LIMIT ?",
                            (since, MAX_EVENTS_PER_TICK)).fetchall()
    except Exception:
        return []
    return [{"key": "alert:%d" % r[0], "kind": "alert", "code": r[1], "level": r[2], "pos": r[0]} for r in rows]


def _src_mail(conn, since):
    try:
        from .mail_watch import SOURCE
        rows = conn.execute("SELECT rowid, source_key FROM notification WHERE source = ? AND rowid > ? "
                            "ORDER BY rowid LIMIT ?", (SOURCE, since, MAX_EVENTS_PER_TICK)).fetchall()
    except Exception:
        return []
    return [{"key": "mail:%s" % r[1], "kind": "mail_notice", "pos": r[0]} for r in rows]


def _src_calendar(conn, since):
    return []  # v1.1.21: local calendar rows only


READERS = {"failed_runs": _src_failed_runs, "jarvis_health": _src_health, "mail": _src_mail, "calendar": _src_calendar}


def rules(conn):
    return [dict(zip(("id", "source", "kind", "action", "agent", "task_text", "max_per_day", "enabled"), r)) for r in conn.execute(
        "SELECT id, source, kind, action, agent, task_text, max_per_day, enabled FROM event_rule WHERE enabled = 1 ORDER BY id")]


def set_rule(conn, log, values, actor):
    """CJ only. values: source, kind, action, agent (start_task), task_text (fixed), max_per_day."""
    from . import agents, control
    if actor not in control.CJ_ACTORS:
        raise ValueError("not_cj")
    if not isinstance(values, dict) or values.get("source") not in SOURCES or values.get("action") not in ACTIONS:
        raise ValueError("bad_rule")
    if values["action"] == "start_task":
        if values.get("agent") not in agents.names(conn) or not isinstance(values.get("task_text"), str) or \
                not 1 <= len(values["task_text"]) <= 2000:
            raise ValueError("bad_rule")
    if values["action"] == "notify" and values["source"] == "mail":
        raise ValueError("mail_notices_use_the_inbox_watcher")
    cap = values.get("max_per_day", 3)
    if type(cap) is not int or not 0 <= cap <= 50:
        raise ValueError("bad_rule")
    cur = conn.execute("INSERT INTO event_rule (source, kind, action, agent, task_text, max_per_day, enabled, created_by) "
                       "VALUES (?,?,?,?,?,?,1,?)", (values["source"], values.get("kind") or "*", values["action"],
                                                     values.get("agent"), values.get("task_text"), cap, actor))
    log.write("setting", "jarvis", actor, code="event_rule_set", detail="source=%s,action=%s" % (values["source"], values["action"]))
    return cur.lastrowid


def _match(rule, source, ev):
    return rule["source"] == source and rule["kind"] in ("*", ev["kind"])


def _start(conn, log, rule, now):
    from . import agents, permissions
    if not permissions.check(conn, "event_loop", "start_task", actor="scheduler", log=log):
        return "refused_permission"
    day = now.date().isoformat()
    started = conn.execute("SELECT COUNT(*) FROM event_task WHERE rule_id = ? AND day = ?", (rule["id"], day)).fetchone()[0]
    if started >= rule["max_per_day"]:
        return "refused_cap"
    if agents.stopped(conn, rule["agent"]):
        return "refused_stopped"
    from . import gmail_auth  # v1.1.26 item 1: no automatic Gmail run while authorization waits for a check
    if gmail_auth.agent_paused(conn, rule["agent"]):
        return "refused_gmail_auth"
    tid = agents.task_create(conn, log, rule["agent"], rule["task_text"], "schedule", "scheduler", now=now)
    conn.execute("INSERT INTO event_task (task_id, rule_id, day) VALUES (?,?,?)", (tid, rule["id"], day))
    log.write("run", "jarvis", "scheduler", code="event_task_started", detail="rule=%d" % rule["id"], count=tid)
    return "started"


def tick(conn, log, now=None, consumers=()):
    """One pass. Returns {"consumers": n, "events": n, "decisions": {...}}. Never raises."""
    from . import notifications, permissions
    now = now or dt.datetime.now(dt.timezone.utc)
    out = {"consumers": 0, "events": 0, "decisions": {}}
    for fn in consumers:
        try:
            fn(conn, now)
            out["consumers"] += 1
        except Exception as ex:  # one consumer never stops the loop
            log.write("run", "jarvis", "core", code="event_consumer_error", detail=type(ex).__name__)
    active = rules(conn)
    for source, reader in READERS.items():
        try:
            since = _cursor(conn, source)
            events = reader(conn, since)
        except Exception:
            continue
        for ev in events:
            _set_cursor(conn, source, ev["pos"])
            if conn.execute("SELECT 1 FROM event_seen WHERE source = ? AND key = ?", (source, ev["key"])).fetchone():
                continue
            rule = next((r for r in active if _match(r, source, ev)), None)
            action = rule["action"] if rule else "ignore"
            decision = action
            if action == "log":
                log.write("run", "jarvis", "core", code="event_logged", detail="source=%s,kind=%s" % (source, ev["kind"]))
            elif action == "notify" and not permissions.check(conn, "event_loop", "notify", actor="core", log=log):
                decision = "refused_permission"
            elif action == "notify":
                notifications.emit(conn, category="system", source="event_loop", source_key="%s:%s" % (source, ev["key"]),
                                   title="Jarvis event: %s" % ev["kind"].replace("_", " "),
                                   explanation="A %s event matched your rule %d." % (source.replace("_", " "), rule["id"]))
            elif action == "start_task":
                decision = _start(conn, log, rule, now)
            conn.execute("INSERT INTO event_seen (source, key, rule_id, decision, ts) VALUES (?,?,?,?,?)",
                         (source, ev["key"], rule["id"] if rule else None, decision, now.isoformat(timespec="seconds")))
            out["events"] += 1
            out["decisions"][decision] = out["decisions"].get(decision, 0) + 1
    return out


__all__ = ["tick", "set_rule", "rules", "json"]
