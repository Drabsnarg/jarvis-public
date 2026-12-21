"""P-03 post-checks: read-only report on the Jarvis database after a rollback.

Used by 10_DOCS/RECOVERY_PLAYBOOK_P03_ROLLBACK_v116.md sections 4, 6 and 7 and by
10_DOCS/RECOVERY_PLAYBOOK_P07_FAILED_APPLY.md. Kept in 10_DOCS because 30_SCRIPTS must not change
while the v1.1.7 candidate is open.

Opens the database with mode=ro. Starts, stops and writes nothing. Prints states, counts, node names
and timestamps, plus the private-access enabled flag and port. It never prints any other setting's
value, a payload, a token reference, a verifier or a hash.

  python -I -B 10_DOCS\\P03_POST_CHECKS.py [--t0 ISO] [--db FILE]
"""
import argparse
import datetime as dt
import json
import sqlite3
from pathlib import Path

COUNTS = {
    "approvals_by_state": ("managed_approval", "state"),
    "agent_tasks_by_state": ("agent_task", "state"),
    "team_work_by_state": ("team_work", "state"),
    "dispatch_jobs_by_state": ("project_dispatch_job", "state"),
    "accounts_by_status": ("connected_account", "status"),
}


def node_restrictions(conn, tables, t0):
    """What can keep a node down whatever the global switch says. A global resume clears none of
    these (control.py:129-132), so a passing paused check says nothing about them."""
    state = dict(conn.execute("SELECT key, value FROM engine_state WHERE key LIKE 'failed:%' OR key LIKE 'pause:%' "
                              "OR key LIKE 'team:%' OR key LIKE 'agent_kill:%' OR key LIKE 'agent_pause:%' "
                              "OR key LIKE 'worker_lifecycle:%' OR key = 'profile'").fetchall())
    out = {
        "failed_marks": sorted(k[7:] for k, v in state.items() if k.startswith("failed:") and v == "failed"),
        "own_pauses": sorted(k[6:] for k, v in state.items() if k.startswith("pause:") and v != "running"),
        "agents_killed": sorted(k[11:] for k, v in state.items() if k.startswith("agent_kill:") and v == "killed"),
        "agents_paused": sorted(k[12:] for k, v in state.items() if k.startswith("agent_pause:") and v != "running"),
        "workers_not_active": sorted(k[17:] for k, v in state.items() if k.startswith("worker_lifecycle:") and v != "active"),
        "teams": {k[5:]: v for k, v in state.items() if k.startswith("team:")},
        "profile": state.get("profile", "default (no row)"),
    }
    out["held_by_node"] = (dict(conn.execute("SELECT node, COUNT(*) FROM held_approval GROUP BY node").fetchall())
                           if "held_approval" in tables else "no table")
    out["runtime_status"] = (dict(conn.execute("SELECT node, state FROM runtime_status").fetchall())
                             if "runtime_status" in tables else "no table")
    out["agents_not_active"] = (dict(conn.execute("SELECT name, state FROM agent_lifecycle WHERE state != 'active'").fetchall())
                                if "agent_lifecycle" in tables else "no table")
    if t0 is not None:
        rows = conn.execute("SELECT node, code, COUNT(*) FROM action_log WHERE kind = 'refuse' AND ts >= ? "
                            "GROUP BY node, code ORDER BY node, code", (t0,)).fetchall()
        out["refusals_since_t0"] = [{"node": r[0], "code": r[1], "count": r[2]} for r in rows]
    return out


def report(conn, t0):
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    out = {"schema_version": conn.execute("SELECT MAX(version) FROM schema_version").fetchone()[0]}

    row = conn.execute("SELECT value FROM engine_state WHERE key = 'pause'").fetchone()
    out["pause"] = row[0] if row else "running (no row)"

    row = conn.execute("SELECT ts, code, detail FROM action_log WHERE kind = 'core_start' "
                       "ORDER BY id DESC LIMIT 1").fetchone()
    out["core_start"] = {"ts": row[0], "code": row[1], "detail": row[2]} if row else None
    if t0 is not None:
        out["core_start_after_t0"] = bool(row and row[0] >= t0)

    row = conn.execute("SELECT value FROM engine_state WHERE key = 'core_tick'").fetchone()
    age = None
    if row:
        age = (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(row[0])).total_seconds()
    out["core_tick_age_s"] = None if age is None else round(age, 1)

    row = conn.execute("SELECT ts, actor, code FROM action_log WHERE kind = 'resume' AND node = 'jarvis' "
                       "ORDER BY id DESC LIMIT 1").fetchone()
    out["latest_resume"] = {"ts": row[0], "actor": row[1], "code": row[2]} if row else None

    for key, (table, column) in COUNTS.items():
        out[key] = (dict(conn.execute("SELECT %s, COUNT(*) FROM %s GROUP BY %s" % (column, table, column)).fetchall())
                    if table in tables else "no table")
    out["accounts_with_token_ref"] = (
        conn.execute("SELECT COUNT(*) FROM connected_account WHERE token_ref IS NOT NULL").fetchone()[0]
        if "connected_account" in tables else "no table")
    out["google_connections_unused"] = (
        conn.execute("SELECT COUNT(*) FROM google_connection WHERE used = 0").fetchone()[0]
        if "google_connection" in tables else "no table")
    out["project_waivers"] = conn.execute(
        "SELECT COUNT(*) FROM engine_state WHERE key LIKE 'project_waiver:%'").fetchone()[0]

    # The settings row also holds a password hash and an origin: only these two fields leave this
    # function. With no row the code's defaults apply: disabled, port 8766 (private_access.py:23).
    row = conn.execute("SELECT value FROM engine_state WHERE key = 'private_access:settings'").fetchone()
    settings = json.loads(row[0]) if row else {}
    out["private_access_enabled"] = bool(settings.get("enabled")) if row else "no settings row"
    out["private_access_port"] = settings.get("port", 8766)
    out["node_restrictions"] = node_restrictions(conn, tables, t0)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=r"C:\Jarvis\home\data\jarvis.db")
    ap.add_argument("--t0", default=None)
    a = ap.parse_args()
    conn = sqlite3.connect(Path(a.db).as_uri() + "?mode=ro", uri=True)
    try:
        print(json.dumps(report(conn, a.t0), indent=1, sort_keys=True))
    finally:
        conn.close()


if __name__ == "__main__":
    main()
