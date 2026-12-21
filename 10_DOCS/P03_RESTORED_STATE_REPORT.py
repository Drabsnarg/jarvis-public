"""P-03 restored-state report: what a data restore brought back, for CJ's separate resume decision.

Used by 10_DOCS/RECOVERY_PLAYBOOK_P03_ROLLBACK_v116.md section 7.3, on the data-restored path only.
Kept in 10_DOCS because 30_SCRIPTS must not change while the v1.1.7 candidate is open.

Compares the restored live database with the failed set the rollback retained, and with the
pre-install backup where that shows what happened after it. It decides nothing and resumes nothing.

Read-only towards Jarvis. The live database is opened with mode=ro. The failed set and the backup are
copied to a private temp folder and opened there, because opening them in place can create SQLite side
files beside them (the drill saw this). The copies hold plain Jarvis data and are deleted when the
report ends. Each retained file is hashed before and after, and the report says if any changed.

Prints names, states, counts and timestamps, plus the values of a short list of plain switches
(SHOW_VALUE). Never prints any other setting's value, a payload, a task or chat text, a grant scope, a
detail column, a token reference, a verifier or a password hash.

`comparison` says how much evidence the report had (audit N2):
  available    every section was read, and the failed set and the backup both opened.
  partial      a section could not be read, or the backup is absent or unreadable.
  unavailable  the live DB or the failed DB is absent, unreadable or damaged.
`comparison_gaps` lists what is missing. Exit 0 only for `available` with every retained file
unchanged. Anything else exits 1, and P-03 treats that as stop, stay paused, report. Even `available`
does not mean every effect is known: see `comparison_limits`. The report is advisory.

  python -I -B 10_DOCS\\P03_RESTORED_STATE_REPORT.py --failed-dir DIR --kept-dir DIR --backup-db FILE
"""
import argparse
import hashlib
import json
import re
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

DB_SET = ("jarvis.db", "jarvis.db-wal", "jarvis.db-shm")
NAME = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}$")
SHOW_VALUE = ("pause", "local:switch", "brain:mode", "brain:local_model", "brain:routine_model", "brain:claude_cap",
              "brain:keep_alive", "connector:calendar", "connector:gmail", "profile", "digest:state")
SHOW_PREFIX = ("pause:", "failed:", "brain:mode:", "team:", "agent_kill:", "agent_pause:", "agent_active:",
               "worker_lifecycle:")
# Each engine_state key lands in the first group whose test matches; the rest go to "other".
GROUPS = (
    ("authority", lambda k: k.startswith(("project_waiver:", "project_write:", "project_dispatch:"))),
    ("local_brain_provider", lambda k: k == "local:switch" or k.startswith(("brain:", "connector:"))),
    ("lifecycle_team_profile", lambda k: k == "profile" or k.startswith(
        ("pause:", "failed:", "team:", "agent_kill:", "agent_pause:", "worker_lifecycle:", "worker_config:", "worker_preset:"))),
    ("agent_versions", lambda k: k.startswith(("agent_active:", "agent_runs:"))),
    ("pending_requests", lambda k: k in ("acceptance:request", "research:request") or k.startswith(("request:", "resume_request:"))),
    ("alert_digest", lambda k: k.startswith(("alerts:", "digest:", "outbound:", "critical_wake:"))),
)
NOISE = ("core_tick", "dashboard:beat")
COMPARISON_NOTES = {
    "available": "Every section was read. This does not mean every effect is known: see comparison_limits.",
    "partial": "Some evidence is missing: see comparison_gaps. Treat every affected category as unknown.",
    "unavailable": "Effects after the backup cannot be established. Treat every category as unknown.",
}
COMPARISON_LIMITS = (
    "Row counts do not detect same-count changes or substitutions: a row changed or replaced with the total "
    "unchanged does not appear in row_counts_that_differ.",
    "Pending counts are by state, so they do not identify individual requests or show that one replaced another.",
    "This report is advisory, for CJ's separate resume decision. It authorizes nothing.",
)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def rows(conn, sql, args=()):
    return conn.execute(sql, args).fetchall()


def tables_of(conn):
    return {r[0] for r in rows(conn, "SELECT name FROM sqlite_master WHERE type='table'")}


def group_of(key):
    for name, test in GROUPS:
        if test(key):
            return name
    return "other"


def shown(key, value):
    return value if key in SHOW_VALUE or key.startswith(SHOW_PREFIX) else "(value not shown)"


def engine_state_diff(live, failed):
    """Per group: each key that differs. `restored` is what is live now, `failed` what the retained set held."""
    a = dict(rows(live, "SELECT key, value FROM engine_state"))
    b = dict(rows(failed, "SELECT key, value FROM engine_state"))
    out = {name: [] for name, _ in GROUPS}
    out["other"] = []
    for key in sorted(set(a) | set(b)):
        if key in NOISE or key == "private_access:settings" or a.get(key) == b.get(key):
            continue
        out[group_of(key)].append({"key": key, "restored": shown(key, a[key]) if key in a else "(absent)",
                                   "failed": shown(key, b[key]) if key in b else "(absent)"})
    return out


def engine_state_now(live):
    """Live values only, for when no failed set can be read."""
    out = {name: [] for name, _ in GROUPS}
    out["other"] = []
    for key, value in rows(live, "SELECT key, value FROM engine_state ORDER BY key"):
        if key not in NOISE and key != "private_access:settings":
            out[group_of(key)].append({"key": key, "restored": shown(key, value)})
    return out


def private_access(conn):
    r = conn.execute("SELECT value FROM engine_state WHERE key = 'private_access:settings'").fetchone()
    if not r:
        return "no settings row"
    s = json.loads(r[0])  # holds a password hash and an origin: only these two fields leave here
    return {"enabled": bool(s.get("enabled")), "port": s.get("port", 8766)}


def grants(live, failed):
    """A grant revoked after the backup is live again once restored: `revoked_later_but_live_now`."""
    sql = "SELECT id, agent, tool, given_ts, revoked_ts FROM agent_grant ORDER BY id"
    a = {r[0]: r for r in rows(live, sql)}
    out = {"live_now": [{"id": r[0], "agent": r[1], "tool": r[2]} for r in a.values() if r[4] is None]}
    if failed is None:
        return out
    b = {r[0]: r for r in rows(failed, sql)}
    out["revoked_later_but_live_now"] = [{"id": i, "agent": r[1], "tool": r[2], "revoked_ts": b[i][4]} for i, r in a.items()
                                         if r[4] is None and i in b and b[i][4] is not None]
    out["given_later_and_gone_now"] = [{"id": i, "agent": r[1], "tool": r[2], "given_ts": r[3]} for i, r in b.items()
                                       if i not in a]
    return out


def table_dict(conn, sql):
    return {str(r[0]): list(r[1:]) if len(r) > 2 else r[1] for r in rows(conn, sql)}


def pair(live, failed, sql):
    a = table_dict(live, sql)
    if failed is None:
        return {"restored": a}
    b = table_dict(failed, sql)
    return {"restored_only": {k: a[k] for k in sorted(set(a) - set(b))},
            "failed_only": {k: b[k] for k in sorted(set(b) - set(a))},
            "differs": {k: {"restored": a[k], "failed": b[k]} for k in sorted(set(a) & set(b)) if a[k] != b[k]}}


def lifecycle(live, failed):
    return {"agent_lifecycle": pair(live, failed, "SELECT name, state FROM agent_lifecycle"),
            "agent_links": pair(live, failed, "SELECT id, parent, child, active FROM agent_link"),
            "management_policy": pair(live, failed, "SELECT parent, enabled, max_children, max_depth, max_jobs_day, "
                                                    "max_queue, max_calls FROM agent_management_policy")}


def spec_schedule(agents_root, name, version):
    """kind, minutes and at from the active version file. The schedule's task text is never read out."""
    if agents_root is None or not NAME.match(name) or not str(version).isdigit():
        return "not read"
    path = Path(agents_root) / name / "versions" / ("%s.json" % version)
    try:
        with open(path, "rb") as f:
            sch = json.loads(f.read(512 * 1024)).get("schedule") or {}
    except (OSError, ValueError, AttributeError):
        return "unreadable"
    return {k: sch.get(k) for k in ("kind", "minutes", "at") if k in sch}


def schedules(live, failed, live_home, kept_dir):
    active = "SELECT key, value FROM engine_state WHERE key LIKE 'agent_active:%'"
    a = {k[13:]: v for k, v in rows(live, active)}
    b = {k[13:]: v for k, v in rows(failed, active)} if failed is not None else {}
    last = "SELECT agent, MAX(ts) FROM agent_task WHERE source = 'schedule' GROUP BY agent"
    la = dict(rows(live, last))
    lb = dict(rows(failed, last)) if failed is not None else {}
    kept_agents = Path(kept_dir) / "agents" if kept_dir else None
    agents = []
    for name in sorted(set(a) | set(b)):
        agents.append({"agent": name, "restored_version": a.get(name), "failed_version": b.get(name),
                       "restored_schedule": spec_schedule(Path(live_home) / "agents", name, a.get(name)) if name in a else None,
                       "failed_schedule": spec_schedule(kept_agents, name, b.get(name)) if name in b else None,
                       "restored_last_scheduled_task": la.get(name), "failed_last_scheduled_task": lb.get(name),
                       "ran_after_backup_and_may_repeat": bool(lb.get(name) and (not la.get(name) or lb[name] > la[name]))})
    sql = "SELECT job, next_due, last_run, runs FROM schedule_state"
    ja = {r[0]: r for r in rows(live, sql)}
    jb = {r[0]: r for r in rows(failed, sql)} if failed is not None else {}
    jobs = [{"job": j, "restored_next_due": ja[j][1] if j in ja else None, "restored_last_run": ja[j][2] if j in ja else None,
             "failed_last_run": jb[j][2] if j in jb else None,
             "ran_after_backup_and_may_repeat": bool(j in jb and (jb[j][2] or 0) > ((ja[j][2] if j in ja else 0) or 0))}
            for j in sorted(set(ja) | set(jb))]
    return {"agents": agents, "jobs": jobs}


def pending(live, failed):
    sqls = {"managed_approvals_by_state": "SELECT state, COUNT(*) FROM managed_approval GROUP BY state",
            "approval_items_by_state": "SELECT state, COUNT(*) FROM approval_item GROUP BY state",
            "agent_tasks_by_state": "SELECT state, COUNT(*) FROM agent_task GROUP BY state",
            "team_work_by_state": "SELECT state, COUNT(*) FROM team_work GROUP BY state",
            "dispatch_jobs_by_state": "SELECT state, COUNT(*) FROM project_dispatch_job GROUP BY state",
            "held_by_node": "SELECT node, COUNT(*) FROM held_approval GROUP BY node"}
    return {k: {"restored": dict(rows(live, q)), "failed": dict(rows(failed, q)) if failed is not None else "not available"}
            for k, q in sqls.items()}


def alerts(live, failed):
    """An alert sent after the backup is unsent again once restored, so it may be sent a second time."""
    sql = "SELECT id, level, code, state, email_ts, push_ts FROM alert"
    a = {r[0]: r for r in rows(live, sql)}
    out = {"open_in_restored": sum(1 for r in a.values() if r[3] == "open"),
           "unsent_open_in_restored": sum(1 for r in a.values() if r[3] == "open" and not (r[4] or r[5]))}
    q = "SELECT outcome, COUNT(*) FROM alert_delivery GROUP BY outcome"
    out["delivery_by_outcome"] = {"restored": dict(rows(live, q))}
    if failed is None:
        return out
    out["delivery_by_outcome"]["failed"] = dict(rows(failed, q))
    b = {r[0]: r for r in rows(failed, sql)}
    out["sent_later_may_repeat"] = [
        {"id": i, "level": r[1], "code": r[2], "channels": [c for c, n in (("email", 4), ("push", 5)) if r[n] and not (a.get(i) and a[i][n])]}
        for i, r in b.items() if any(r[n] and not (a.get(i) and a[i][n]) for n in (4, 5))]
    return out


def row_counts(conns):
    names = sorted(set().union(*(tables_of(c) for c in conns.values() if c is not None)))
    out = {}
    for t in names:
        counts = {}
        for label, c in conns.items():
            if c is not None and t in tables_of(c):
                counts[label] = c.execute('SELECT COUNT(*) FROM "%s"' % t.replace('"', '""')).fetchone()[0]
        if len(set(counts.values())) > 1:
            out[t] = counts
    return out


def after_backup(failed, backup):
    """What the failed set recorded after the backup. Fixed words and counts only, never a detail column."""
    if failed is None or backup is None:
        return "not available: needs both the retained failed DB and the backup"
    out = {}
    for label, table, cols in (("actions", "action_log", "kind, node, code"), ("ai_calls", "call_log", "provider, outcome")):
        edge = backup.execute("SELECT COALESCE(MAX(id), 0) FROM %s" % table).fetchone()[0]
        out[label] = [list(r) for r in rows(failed, "SELECT %s, COUNT(*) FROM %s WHERE id > ? GROUP BY %s ORDER BY %s"
                                            % (cols, table, cols, cols), (edge,))]
    return out


def open_copy(folder, names, work, label):
    """Copy the named files to `work`, open the copy, and return (connection or None, status, members)."""
    members, target = {}, Path(work) / label
    target.mkdir()
    try:
        for name in names:
            src = Path(folder) / name
            if src.is_file():
                members[name] = {"size": src.stat().st_size, "sha256": sha256(src)}
                shutil.copy2(src, target / name)
    except OSError as ex:
        return None, "unreadable (%s)" % type(ex).__name__, members
    db = next((n for n in names if n.endswith(".db")), None)
    if db not in members:
        return None, "absent", members
    conn = sqlite3.connect((target / db).as_uri() + "?mode=rw", uri=True)
    try:
        check = conn.execute("PRAGMA integrity_check").fetchone()[0]
        conn.execute("SELECT MAX(version) FROM schema_version").fetchone()
    except sqlite3.Error as ex:
        conn.close()
        return None, "unreadable (%s)" % type(ex).__name__, members
    if check != "ok":
        conn.close()
        return None, "damaged (integrity_check is not ok)", members
    return conn, "readable", members


def open_live(path):
    """The live DB, opened mode=ro, or None if it cannot be read."""
    conn = None
    try:
        conn = sqlite3.connect(Path(path).as_uri() + "?mode=ro", uri=True)
        conn.execute("SELECT COUNT(*) FROM sqlite_master").fetchone()
        return conn
    except sqlite3.Error:
        if conn is not None:
            conn.close()
        return None


def unchanged(folder, members):
    try:
        return all(sha256(Path(folder) / n) == m["sha256"] for n, m in members.items())
    except OSError:
        return False


def schedule_gaps(found):
    """A schedule file that could not be read is missing evidence, like a section error."""
    if not isinstance(found, dict):
        return []
    return ["agent %s: %s is %s" % (row["agent"], side, row[side]) for row in found["agents"]
            for side in ("restored_schedule", "failed_schedule") if row[side] in ("not read", "unreadable")]


def comparison_state(live, failed, gaps):
    if live is None or failed is None:
        return "unavailable"
    return "partial" if gaps else "available"


def exit_code(out):
    return 0 if out["comparison"] == "available" and out["retained_files_unchanged"] is True else 1


def build(live, failed, backup, a, failed_status, backup_status):
    gaps = []

    def read(name, fn, *args):
        try:
            return fn(*args)
        except Exception as ex:  # any failure here is missing evidence, never a pass and never a lost report
            gaps.append("%s could not be read (%s)" % (name, type(ex).__name__))
            return "could not be read (%s)" % type(ex).__name__

    if live is None:
        gaps.append("the live DB could not be read")
    if failed is None:
        gaps.append("the failed DB is %s" % failed_status)
    if backup is None:
        gaps.append("the backup DB is %s" % backup_status)
    out = {
        "purpose": "Report only, for CJ's separate resume decision. P-03 ends paused. This report authorizes nothing.",
        "failed_db": failed_status,
        "backup_db": backup_status,
        "comparison_limits": list(COMPARISON_LIMITS),
        "provider_settings_note": "Provider and lane enabled flags are shipped config, not database rows. A restore does not "
                                  "change them, and the 1-6 check reads them.",
        "private_access": {"restored": read("private_access restored", private_access, live),
                           "failed": read("private_access failed", private_access, failed) if failed is not None else "not available"},
        "grants_and_revocations": read("grants_and_revocations", grants, live, failed),
        "settings": read("settings", engine_state_diff, live, failed) if failed is not None
                    else read("settings", engine_state_now, live),
        "lifecycle_team_profile_tables": read("lifecycle_team_profile_tables", lifecycle, live, failed),
        "agent_schedules": read("agent_schedules", schedules, live, failed, a.home, a.kept_dir),
        "pending_requests": read("pending_requests", pending, live, failed),
        "alert_digest_delivery": read("alert_digest_delivery", alerts, live, failed),
        "other_post_backup_effects": {
            "after_backup": read("after_backup", after_backup, failed, backup),
            "row_counts_that_differ": read("row_counts_that_differ", row_counts,
                                           {"restored": live, "failed": failed, "backup": backup}),
        },
    }
    gaps.extend(schedule_gaps(out["agent_schedules"]))
    out["comparison"] = comparison_state(live, failed, gaps)
    out["comparison_note"] = COMPARISON_NOTES[out["comparison"]]
    out["comparison_gaps"] = gaps
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--live-db", default=r"C:\Jarvis\home\data\jarvis.db")
    ap.add_argument("--home", default=r"C:\Jarvis\home")
    ap.add_argument("--failed-dir", required=True, help=r"the new C:\Jarvis\backups\rolled-back_v1.1.7_* folder")
    ap.add_argument("--kept-dir", required=True, help=r"the new C:\Jarvis\home\restore-kept-* folder")
    ap.add_argument("--backup-db", required=True, help=r"the one C:\Jarvis\backups\jarvis_*_pre-v1.1.7.db file")
    a = ap.parse_args()
    backup_path = Path(a.backup_db)
    live = open_live(a.live_db)
    failed = backup = None
    with tempfile.TemporaryDirectory(prefix="jx-p03-report-") as work:
        try:
            failed, status, members = open_copy(a.failed_dir, DB_SET, work, "failed")
            backup, backup_status, backup_members = open_copy(backup_path.parent, (backup_path.name,), work, "backup")
            out = build(live, failed, backup, a, status, backup_status)
            out["failed_set_members"] = {k: v["size"] for k, v in members.items()}
            out["retained_files_unchanged"] = (unchanged(a.failed_dir, members)
                                               and unchanged(backup_path.parent, backup_members))
            print(json.dumps(out, indent=1, sort_keys=True))
        finally:
            for c in (live, failed, backup):
                if c is not None:
                    c.close()
    return exit_code(out)


if __name__ == "__main__":
    sys.exit(main())
