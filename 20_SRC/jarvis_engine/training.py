"""The training / optimization switch (D7, D18; D33 part 6; 10_DOCS/FULLRUN_DESIGN.md part 6).

Per node (the root and every registry service and job): a switch, default OFF, and its own budget
of runs per day, default 0, separate from every call cap and from Claude's. Only CJ changes them
(cj_cli, cj_gui), logged as "setting training" rows. A run may use only a free cloud provider or the
local lane, never Claude. Runs are versioned in training_run (append-only); rollback (CJ only) points
the active version back at an earlier done one. The run engine is a STUB: it refuses, logged, while
the switch is off, the budget is used up or no allowed provider is available (always, in this
round). No optimiser is built.
"""
import datetime as dt

from . import control, local

ON, BUDGET, ACTIVE = "training:", "training_budget:", "training_active:"
ALLOWED_KINDS = ("free_cloud", "local")  # never Claude (D7)


class TrainingRefused(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _get(conn, key, default=None):
    r = conn.execute("SELECT value FROM engine_state WHERE key = ?", (key,)).fetchone()
    return r[0] if r else default


def _put(conn, key, value):
    conn.execute("INSERT INTO engine_state (key, value, ts) VALUES (?, ?, datetime('now')) ON CONFLICT(key) DO UPDATE "
                 "SET value = excluded.value, ts = excluded.ts", (key, value))


def nodes(reg, cfg):
    return [cfg.root_agent] + sorted(reg.entries)


def state(conn, node):
    try:
        budget = int(_get(conn, BUDGET + node, "0"))
    except ValueError:
        budget = 0
    active = _get(conn, ACTIVE + node)
    return {"node": node, "on": _get(conn, ON + node) == "on", "budget": max(0, budget),
            "active_version": int(active) if active and active.isdigit() else None,
            "runs_today": runs_today(conn, node)}


def runs_today(conn, node):
    day = dt.datetime.now(dt.timezone.utc).date().isoformat()
    return conn.execute("SELECT COUNT(*) FROM training_run WHERE node = ? AND state = 'done' AND substr(ts, 1, 10) = ?",
                        (node, day)).fetchone()[0]


def _check(actor, node, known):
    if actor not in control.CJ_ACTORS:
        raise TrainingRefused("not_cj")
    if node not in known:
        raise TrainingRefused("unknown_node")


def switch(conn, log, node, on, actor, known):
    _check(actor, node, known)
    if not isinstance(on, bool):
        raise TrainingRefused("bad_value")
    _put(conn, ON + node, "on" if on else "off")
    log.write("setting", node, actor, code="training", detail="on" if on else "off")
    return on


def set_budget(conn, log, node, runs, actor, known):
    _check(actor, node, known)
    if not isinstance(runs, int) or isinstance(runs, bool) or not 0 <= runs <= 1000:
        raise TrainingRefused("bad_value")
    _put(conn, BUDGET + node, str(runs))
    log.write("setting", node, actor, code="training_budget", detail="runs=%d" % runs)
    return runs


def allowed_provider(conn, cfg):
    """The first provider a run could use (free cloud or local, enabled and switched on), or None."""
    local_on = local.on(conn)
    for pid, p in cfg.providers.items():
        if p.kind in ALLOWED_KINDS and p.enabled and (p.kind != "local" or local_on):
            return pid
    return None


def _row(conn, node, state_, actor, detail, version=None, provider=None):
    conn.execute("INSERT INTO training_run (ts, node, version, state, actor, detail, provider) VALUES (?, ?, ?, ?, ?, ?, ?)",
                 (dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), node, version, state_, actor, detail,
                  provider))


def run(conn, log, node, cfg, actor, known):
    """One training run (the stub). Returns the new version, or raises TrainingRefused (logged)."""
    _check(actor, node, known)
    st = state(conn, node)
    why = None
    if not st["on"]:
        why = "switched_off"
    elif st["runs_today"] >= st["budget"]:
        why = "budget_used"
    else:
        provider = allowed_provider(conn, cfg)
        if provider is None:
            why = "providers_off"
    if why:
        _row(conn, node, "refused", actor, why)
        log.write("run", node, actor, code="training_refused", detail=why)
        raise TrainingRefused(why)
    version = (conn.execute("SELECT MAX(version) FROM training_run WHERE node = ? AND state = 'done'",
                            (node,)).fetchone()[0] or 0) + 1
    _row(conn, node, "done", actor, "stub_no_change", version, provider)  # no optimiser is built yet
    _put(conn, ACTIVE + node, str(version))
    log.write("run", node, actor, code="training_done", detail="version=%d,no_change" % version)
    return version


def revert_to(conn, log, node, version, actor, known):
    _check(actor, node, known)
    ok = conn.execute("SELECT 1 FROM training_run WHERE node = ? AND state = 'done' AND version = ?",
                      (node, version)).fetchone()
    if not ok:
        raise TrainingRefused("no_such_version")
    _row(conn, node, "rollback", actor, "to=%d" % version, version)
    _put(conn, ACTIVE + node, str(version))
    log.write("run", node, actor, code="training_rollback", detail="version=%d" % version)
    return version


def history(conn, node):
    keys = ("id", "ts", "version", "state", "actor", "detail", "provider")
    return [dict(zip(keys, r)) for r in conn.execute(
        "SELECT id, ts, version, state, actor, detail, provider FROM training_run WHERE node = ? ORDER BY id", (node,))]
