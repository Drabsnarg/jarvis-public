"""The site-finder service (Step 5, STEP5_DESIGN sections 2-3): a worker under prospecting-manager.

It claims the manager's "search" orders one at a time and runs each through prospecting.finder with
the source its registry arguments name: `--source none` (shipped: no web search is chosen yet, so
every search fails with no_search_source and the manager escalates once) or `--source
fixture:<file>` (tests and demos). The reviewed pilot configuration constructs the scoped HTTPS source only in this service;
the common service base and watcher do not import it. The handler accepts an injected source,
writes only the guarded DB and starts no program. It stops when its stdin closes, like every service.
"""
import sys

from jarvis_engine import actionlog, config, team, pilot
from jarvis_services import base
from jarvis_services.prospecting import finder, sources, work


def handler_for(conn, source, settings, year=None):
    def handle(order, should_stop):
        a = order["args"]
        try:
            c = finder.run_search(conn, a.get("area", ""), a.get("category", ""), source, settings, year=year,
                                  work_id=order["id"], should_stop=should_stop)
        except sources.SourceError as ex:
            return False, ex.code
        if c["stopped"]:
            return False, "stopped"  # paused or stopped between sites: tried again later, not counted
        return True, "flagged=%d,checked=%d,known=%d" % (c["flagged"], c["checked"], c["known"])
    return handle


def run(ctx, ns):
    conn = ctx.store.open()
    log = actionlog.ActionLog(conn, team.MEMBERS + (ctx.name,))
    try:
        cfg = config.load(ns.config) if ns.config else config.load()
        source = sources.from_arg(ns.source)
        from jarvis_engine import release_policy
        if release_policy.INTEGRATION_PREVIEWS and ns.source=='none':
            source=pilot.Source(conn)
    except (config.ConfigError, sources.SourceError) as ex:
        log("refuse", ctx.name, "service", code="bad_setup", detail=getattr(ex, "code", "config"))
        conn.close()
        return 2
    w = work.TeamWorker(conn, log, ctx.name, handler_for(conn, source, cfg.prospecting),
                        ancestors=work.ancestors_of(conn, ctx.name), max_attempts=cfg.prospecting.max_attempts,
                        stop=ctx.stop)
    log("run", ctx.name, "service", code="ready", detail="source=" + source.name)
    while not ctx.stop.is_set():
        w.step()
        ctx.stop.wait(max(0.1, ns.poll))
    conn.close()
    return 0


def main(argv=None):
    ap = base.parser("Jarvis site-finder (Step 5)")
    ap.add_argument("--source", default="none")
    ap.add_argument("--poll", type=float, default=2.0)
    ap.add_argument("--config", default=None)
    ns = ap.parse_args(argv)
    try:
        ctx = base.Context(ns)
    except Exception as ex:  # the data root is refused: nothing can be written, so say why and stop
        print("site-finder: cannot start: %s" % type(ex).__name__, file=sys.stderr)
        return 2
    return run(ctx, ns)


if __name__ == "__main__":
    base.exit(main())
