"""The prospecting-manager service (Step 5, STEP5_DESIGN sections 2, 3, 7): the team's manager under
Jarvis. Every `tick_s` (config prospecting.tick_s, 30 s) it runs one planning pass
(prospecting.manager): expire old review items, hand out search and build orders, notice a hung
worker or a stuck order, and escalate repeated failures with a written suggestion. It starts no
program (the core restarts a worker it reports hung), writes only to the guarded DB, opens no
connection and sends nothing. A pass that raises is logged; three in a row end the process, so the
core's supervisor sees it and its normal restart limit applies.
"""
import sys

from jarvis_engine import actionlog, config, team
from jarvis_services import base
from jarvis_services.prospecting import manager, work

MAX_ERRORS_IN_A_ROW = 3


def run(ctx, ns):
    conn = ctx.store.open()
    log = actionlog.ActionLog(conn, team.MEMBERS + (ctx.name,))
    try:
        cfg = config.load(ns.config) if ns.config else config.load()
    except config.ConfigError:
        log("refuse", ctx.name, "service", code="bad_setup", detail="config")
        conn.close()
        return 2
    m = manager.Manager(conn, log, cfg.prospecting, ancestors=work.ancestors_of(conn, ctx.name))
    tick = ns.tick if ns.tick else cfg.prospecting.tick_s
    log("run", ctx.name, "service", code="ready", detail="tick_s=%d" % tick)
    errors = 0
    while not ctx.stop.is_set():
        try:
            m.step()
            errors = 0
        except Exception as ex:
            errors += 1
            log("run", ctx.name, "service", code="error", detail=type(ex).__name__)
            if errors >= MAX_ERRORS_IN_A_ROW:
                conn.close()
                return 1
        ctx.stop.wait(max(0.1, tick))
    conn.close()
    return 0


def main(argv=None):
    ap = base.parser("Jarvis prospecting manager (Step 5)")
    ap.add_argument("--tick", type=float, default=None)
    ap.add_argument("--config", default=None)
    ns = ap.parse_args(argv)
    try:
        ctx = base.Context(ns)
    except Exception as ex:
        print("prospecting-manager: cannot start: %s" % type(ex).__name__, file=sys.stderr)
        return 2
    return run(ctx, ns)


if __name__ == "__main__":
    base.exit(main())
