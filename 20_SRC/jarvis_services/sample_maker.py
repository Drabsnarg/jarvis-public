"""The sample-maker service (Step 5, STEP5_DESIGN sections 2-6): a worker under prospecting-manager.

It claims the manager's "build" orders one at a time: for one flagged business it writes the sample
page and screenshots (only in <data root>\\prospecting, its one fs_write folder) and puts the item in
the approval queue. Its renderer comes from `--renderer none` (shipped: no screenshots) or
`--renderer placeholder` (tests and demos). Its optional AI step goes through the provider wrapper
with NO provider adapter wired in this round, so every model call is refused and logged in the call
log, and the item waits for AI. It sends nothing, opens no connection and starts no program.
"""
import sys
import time

from jarvis_engine import actionlog, config, pause, team, wrapper
from jarvis_services import base
from jarvis_services.prospecting import sample, work


class NoKeys:
    """No key store in a service: no provider is wired here, so none is ever read."""

    def present(self, provider_id):
        return False

    def read(self, provider_id):
        raise LookupError("no keys in a service")


def handler_for(conn, log, node, files, renderer, settings, engine, data_class, wall=time.time):
    def handle(order, should_stop):
        if should_stop():
            return False, "stopped"
        pid = order["args"].get("prospect")
        if not isinstance(pid, int) or isinstance(pid, bool):
            return False, "bad_order"
        ai = lambda p: sample.ai_intro(conn, log, node, p, engine, lambda: team.ai_reserve(conn, node),  # noqa: E731
                                       data_class)
        try:
            r = sample.build(conn, log, node, pid, files, renderer, settings, ai=ai, now=wall())
        except sample.Refused as ex:
            if ex.code in ("already_queued", "not_flagged"):
                return True, "skipped_" + ex.code
            return False, ex.code
        return True, "item=%d,%s,%s" % (r["item"], r["state"], r["ai"])
    return handle


def run(ctx, ns):
    conn = ctx.store.open()
    log = actionlog.ActionLog(conn, team.MEMBERS + (ctx.name,))
    try:
        cfg = config.load(ns.config) if ns.config else config.load()
        renderer = sample.renderer_from_arg(ns.renderer)
    except (config.ConfigError, sample.Refused) as ex:
        log("refuse", ctx.name, "service", code="bad_setup", detail=getattr(ex, "code", "config"))
        conn.close()
        return 2
    limits = team.read_limits(conn, ctx.name) or {}
    engine = wrapper.Engine(cfg, ctx.store, pause.PauseSwitch(ctx.store), NoKeys(), adapters={})  # nothing wired
    files = sample.SampleFiles(ctx.home, ctx.allowed_base, ctx.resolver, fs_write=ctx.fs_write,
                               on_denied=lambda: log("policy_denial", ctx.name, "service", code="widen_fs_write",
                                                     detail="folder=prospecting"))
    w = work.TeamWorker(conn, log, ctx.name, handler_for(conn, log, ctx.name, files, renderer, cfg.prospecting, engine,
                                                         limits.get("data_class", "sensitive")),
                        ancestors=work.ancestors_of(conn, ctx.name), max_attempts=cfg.prospecting.max_attempts,
                        stop=ctx.stop)
    log("run", ctx.name, "service", code="ready", detail="renderer=" + renderer.name)
    while not ctx.stop.is_set():
        w.step()
        ctx.stop.wait(max(0.1, ns.poll))
    conn.close()
    return 0


def main(argv=None):
    ap = base.parser("Jarvis sample-maker (Step 5)")
    ap.add_argument("--renderer", default="none")
    ap.add_argument("--poll", type=float, default=2.0)
    ap.add_argument("--config", default=None)
    ns = ap.parse_args(argv)
    try:
        ctx = base.Context(ns)
    except Exception as ex:
        print("sample-maker: cannot start: %s" % type(ex).__name__, file=sys.stderr)
        return 2
    return run(ctx, ns)


if __name__ == "__main__":
    base.exit(main())
