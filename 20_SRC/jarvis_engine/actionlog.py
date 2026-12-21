"""The action log (D15; STEP3_DESIGN section 5): what Jarvis did, separate from the call log.

One table in the guarded DB, append-only at the application/SQL level: triggers abort every
UPDATE, DELETE and an INSERT that reuses an id (REPLACE, upsert; audit S3-3). A same-user program
controlling the DB file is out of scope (D27). Every
field is a fixed or validated label or a number, never free text, so nothing secret can land in
it: `kind` and `actor` from fixed lists (an unknown actor is stored as "invalid"), `node` only if
it is a known node (else "unknown"), `code` and `detail` only if they match a short plain pattern
(else "invalid"), the numbers only if they are whole numbers.

Alert records (raise_alert) go to their own table for Step 4 to deliver; the action log gets an
"alert" row too. deliverable_alerts() is what Step 4's sender may send: nothing while paused
(D21: the kill switch stops grant (b)).
"""
import datetime as dt
import re

from . import control
from .db import ACTION_ACTORS, ACTION_KINDS

LABEL = re.compile(r"^[A-Za-z0-9_.:,=-]{0,80}$")
INVALID = "invalid"
UNKNOWN = "unknown"
ROW_KEYS = ("id", "ts", "kind", "node", "actor", "code", "detail", "exit_code", "duration_ms", "count")


def _now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds")


def _label(v):
    if v is None:
        return ""
    return v if isinstance(v, str) and LABEL.match(v) else INVALID


def _num(v):
    return v if isinstance(v, int) and not isinstance(v, bool) and -2 ** 62 < v < 2 ** 62 else None


class ActionLog:
    """Writes rows on one connection. `nodes` are the names that may appear as `node`."""

    def __init__(self, conn, nodes):
        self.conn = conn
        self.nodes = frozenset(nodes) | {"jarvis"}

    def node(self, name):
        return name if isinstance(name, str) and name in self.nodes else UNKNOWN

    def write(self, kind, node, actor, code="", detail="", exit_code=None, duration_ms=None, count=None):
        if kind not in ACTION_KINDS:
            raise ValueError("unknown action kind")
        actor = actor if actor in ACTION_ACTORS else INVALID
        cur = self.conn.execute(
            "INSERT INTO action_log (ts, kind, node, actor, code, detail, exit_code, duration_ms, count) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (_now(), kind, self.node(node), actor, _label(code), _label(detail), _num(exit_code), _num(duration_ms),
             _num(count)))
        return cur.lastrowid

    __call__ = write

    def raise_alert(self, node, code, level="critical", tried="", dedupe_min=15):
        """An alert record for the Step 4 dispatcher (alerts.py) to deliver. Returns the alert's id."""
        from . import alerts
        return alerts.raise_alert(self.conn, self, node, code, level, tried, dedupe_min=dedupe_min)


def rows(conn, after=0, limit=200, node=None):
    """Rows with id > after, oldest first, at most `limit`."""
    limit = max(1, min(int(limit), 1000))
    if node is None:
        cur = conn.execute("SELECT %s FROM action_log WHERE id > ? ORDER BY id LIMIT ?" % ", ".join(ROW_KEYS),
                           (int(after), limit))
    else:
        cur = conn.execute("SELECT %s FROM action_log WHERE id > ? AND node = ? ORDER BY id LIMIT ?"
                           % ", ".join(ROW_KEYS), (int(after), node, limit))
    return [dict(zip(ROW_KEYS, r)) for r in cur.fetchall()]


def last_id(conn):
    return conn.execute("SELECT COALESCE(MAX(id), 0) FROM action_log").fetchone()[0]


def recent(conn, node, limit=20):
    cur = conn.execute("SELECT %s FROM action_log WHERE node = ? ORDER BY id DESC LIMIT ?" % ", ".join(ROW_KEYS),
                       (node, max(1, min(int(limit), 200))))
    return [dict(zip(ROW_KEYS, r)) for r in cur.fetchall()]


def stats(conn, node):
    """Counts and durations for one node, from the action log only."""
    by_kind = dict(conn.execute("SELECT kind, COUNT(*) FROM action_log WHERE node = ? GROUP BY kind", (node,)).fetchall())
    runs = conn.execute("SELECT COUNT(*), AVG(duration_ms), MAX(duration_ms), SUM(code != 'ok') FROM action_log "
                        "WHERE node = ? AND kind IN ('job_run', 'run')", (node,)).fetchone()
    return {"by_kind": by_kind, "runs": runs[0] or 0, "avg_ms": None if runs[1] is None else round(runs[1]),
            "max_ms": runs[2], "failures": int(runs[3] or 0), "starts": by_kind.get("start", 0),
            "restarts": by_kind.get("restart", 0), "exits": by_kind.get("exit", 0)}


def deliverable_alerts(conn):
    """Alerts Step 4 may send now: undelivered ones, and none at all while the engine is paused."""
    if control.engine_state(conn) != "running":
        return []
    cur = conn.execute("SELECT id, ts, node, code, level FROM alert WHERE delivered = 0 AND state = 'open' ORDER BY id")
    return [dict(zip(("id", "ts", "node", "code", "level"), r)) for r in cur.fetchall()]
