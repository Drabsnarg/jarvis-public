"""Proposed-fix tasks (D23 "write a proposed fix as a task"; CJ's answer of 2026-10-19;
STEP4_DESIGN section 6).

When a helper is marked failed, Jarvis writes ONE plain-English task from a fixed template: what
failed, when, the helper's last log lines (its last action-log rows, put into words) and the
obvious next step. No AI. It goes to the task table (shown in the Needs-you inbox) and the action
log gets a "task" row. Jarvis never edits code or config: the task only says what CJ could do.
The task closes when CJ resumes that helper.
"""
import datetime as dt

from . import actionlog, alerts

LAST_ROWS = 6


def _row_words(r):
    k, code = r["kind"], r["code"]
    words = {
        "start": "started",
        "restart": "restarted after a short wait",
        "exit": "stopped unexpectedly (exit code %s)" % r["exit_code"],
        "stop": "was asked to stop" if code == "requested" else "was stopped (%s)" % (code or "asked to"),
        "failed": "Jarvis stopped restarting it",
        "refuse": "a start was refused (%s)" % code,
        "run": "finished a run (%s)" % code,
        "watch": "saw the AITOOLS drive as %s" % code.replace("_", " "),
        "held": "a start is waiting for your OK (%s)" % code,
        "alert": "an alert was raised (%s)" % code,
        "pause": "paused", "resume": "resumed",
        "job_run": "ran (%s)" % code,
    }
    return words.get(k, k.replace("_", " "))


def last_lines(conn, node, n=LAST_ROWS):
    rows = list(reversed(actionlog.recent(conn, node, n)))
    out = []
    for r in rows:
        when = alerts.parse(r["ts"])
        out.append("%s %s" % (when.astimezone().strftime("%H:%M:%S") if when else "?", _row_words(r)))
    return out


def propose_fix(conn, log, node, alert_id=None, why="max_restarts", wall=None):
    """Write the task for a failed helper. Returns its id."""
    name = alerts.node_name(node)
    now = alerts.utc_now(wall)
    title = "%s stopped after too many restarts" % name
    lines = ["What failed: %s kept stopping, so Jarvis stopped restarting it. It stays off until you resume it." % name,
             "When: %s" % now.astimezone().strftime("%a %d %b %Y, %H:%M"),
             "Its last log lines:"]
    lines += ["  - " + x for x in last_lines(conn, node)] or ["  - (none)"]
    lines += ["Obvious next step: open the dashboard (Network, then %s, Stats tab) to see when it started failing; "
              "if its code or its inputs changed around then, ask Claude Code to fix it, have Codex check the fix, "
              "then resume it with: %s" % (node, alerts.cli_command("resume --service %s" % node)),
              "Jarvis has not changed anything itself."]
    node_l = log.node(node)
    cur = conn.execute("INSERT INTO task (ts, node, kind, title, body, alert_id) VALUES (?, ?, 'proposed_fix', ?, ?, ?)",
                       (alerts.iso(now), node_l, title, "\n".join(lines), alert_id))
    log.write("task", node, "core", code="proposed_fix", detail=why if why == "max_restarts" else "", count=cur.lastrowid)
    return cur.lastrowid


def close_for(conn, log, node, actor="core", up_to=None):
    """CJ resumed the helper: its open tasks (those up to task id `up_to`, the newest when CJ asked)
    are done. Returns how many closed."""
    ids = [r[0] for r in conn.execute("SELECT id FROM task WHERE node = ? AND state = 'open' AND id <= ?",
                                      (node, up_to if up_to is not None else 2 ** 62))]
    for i in ids:
        conn.execute("UPDATE task SET state = 'done', closed_ts = ? WHERE id = ?",
                     (dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), i))
        log.write("task", node, actor, code="closed", count=i)
    return len(ids)


def open_tasks(conn):
    keys = ("id", "ts", "node", "kind", "title", "body", "alert_id")
    return [dict(zip(keys, r)) for r in conn.execute(
        "SELECT id, ts, node, kind, title, body, alert_id FROM task WHERE state = 'open' ORDER BY id")]
