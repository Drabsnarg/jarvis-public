"""Held approvals (D21 per-action approval; STEP3_DESIGN section 2).

Anything D21 says needs CJ's per-action approval - here: starting a program that is not in the
registry, or whose code or entry changed - is refused and recorded as a HELD item. The approval
queue that could release it is Step 5 and does not exist yet, so a held item is never run, and
nothing retries it: one item per (node, action, reason, fingerprint) is kept, a repeat of the same
request only adds a "held" row with code "repeat" to the action log (D21 case 1: not performed,
logged, not retried).

require() is the one gate for such actions. In Step 3 it always holds; it never returns True.
"""
import datetime as dt
import re

_LABEL = re.compile(r"^[A-Za-z0-9_.:,=-]{0,80}$")
ACTIONS = ("launch", "send_external", "publish", "spend", "write_outside")


def _now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def _label(v):
    return v if isinstance(v, str) and _LABEL.match(v) else "invalid"


CLOSED = "approval:closed:"  # engine_state key prefix: a held row closed by code (v1.1.22 item 5); the row itself stays


def _closed(conn):
    return {int(k[len(CLOSED):]) for (k,) in conn.execute("SELECT key FROM engine_state WHERE key LIKE ?", (CLOSED + "%",))
            if k[len(CLOSED):].isdigit()}


def held_items(conn, node=None, include_closed=False):
    """The held rows still waiting for CJ (v1.1.22 item 5: rows closed as superseded are kept in the table and
    the action log, but are not waiting for anything and are not counted)."""
    sql = "SELECT id, ts, node, action, reason, fingerprint, state FROM held_approval"
    args = ()
    if node is not None:
        sql += " WHERE node = ?"
        args = (node,)
    keys = ("id", "ts", "node", "action", "reason", "fingerprint", "state")
    rows = [dict(zip(keys, r)) for r in conn.execute(sql + " ORDER BY id", args).fetchall()]
    if include_closed:
        return rows
    closed = _closed(conn)
    return [r for r in rows if r["id"] not in closed]


def close_superseded(conn, log, reg, actor="core"):
    """v1.1.22 item 5 (D117): a held launch whose program fingerprint is no longer the registry's (a later
    release replaced that program) can never be the program Jarvis would start: it is closed as superseded,
    logged, and kept (never deleted). Rows with no program fingerprint (other held actions, unregistered
    names) and rows for the current program stay open. Returns the closed row ids."""
    from . import registry
    current = {name: registry.fingerprint(e) for name, e in reg.entries.items()}
    done = []
    for r in held_items(conn):
        fp = r["fingerprint"]
        if r["action"] != "launch" or not fp or fp.startswith("name=") or r["node"] not in current or fp == current[r["node"]]:
            continue
        conn.execute("INSERT OR REPLACE INTO engine_state (key, value, ts) VALUES (?, ?, ?)",
                     (CLOSED + str(r["id"]), "superseded", _now()))
        log("held", r["node"], actor, code="superseded", detail="id=%d" % r["id"], count=r["id"])
        done.append(r["id"])
    return done


def require(conn, log, node, action, reason, fingerprint="", actor="core"):
    """Ask for approval of one action. Without the Step 5 queue the answer is always no: the
    action is held (once) and logged, and False is returned so the caller does not perform it."""
    action = action if action in ACTIONS else "invalid"
    node_l = log.node(node) if hasattr(log, "node") else _label(node)
    reason, fingerprint = _label(reason), _label(fingerprint) if fingerprint else ""
    existing = conn.execute("SELECT id FROM held_approval WHERE node = ? AND action = ? AND reason = ? AND fingerprint = ?",
                            (node_l, action, reason, fingerprint)).fetchone()
    if existing:
        log("held", node, actor, code="repeat", detail="%s:%s" % (action, reason), count=existing[0])
        return False
    cur = conn.execute("INSERT INTO held_approval (ts, node, action, reason, fingerprint) VALUES (?, ?, ?, ?, ?)",
                       (_now(), node_l, action, reason, fingerprint))
    log("held", node, actor, code=reason, detail=action, count=cur.lastrowid)
    return False
