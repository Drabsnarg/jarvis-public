"""The money-research agent service (D23, D25 #10; D33 part 9): one on-demand job, then it ends.

Started only by the core after CJ's `jarvis research start "<topic>"`. It takes the topic from the
guarded DB, writes one structured brief (topic, ideas, sources needed, effort, risk, a fixed notice)
and puts it in the approval queue as a "research_idea" item, destination "none". Its model step goes
through the provider wrapper with NO adapter wired in this round, so it is refused and logged, the
brief stays a template and the item waits for AI. No web transport is wired either. It never acts,
buys, posts or contacts anyone, writes nothing but the guarded DB and starts no program.
"""
import sys

from jarvis_engine import actionlog, approval_queue, config, pause, research, team, wrapper
from jarvis_engine.lanes import Tagged
from jarvis_services import base

LANE, PURPOSE = "research", "research_brief"


class NoKeys:
    def present(self, provider_id):
        return False

    def read(self, provider_id):
        raise LookupError("no keys in a service")


def ideas_from_ai(conn, log, node, topic, engine, data_class):
    """A list of idea lines from the wrapper, or None (refused or unusable); logged either way."""
    ok, why = team.ai_reserve(conn, node)
    if not ok:
        log("refuse", node, "service", code="ai_cap", detail=why)
        return None
    res = wrapper.call(LANE, "List up to five practical ways to earn money from this topic, one per line, plain text, "
                             "no links: " + topic, agent=engine.cfg.root_agent, purpose=PURPOSE, engine=engine,
                       context=[Tagged("research topic", data_class)], max_tokens=400)
    if not res.ok:
        log("run", node, "service", code="ai_refused", detail=res.reason[:40])
        return None
    lines = [" ".join(x.split())[:200] for x in (res.text or "").splitlines() if x.strip()]
    return [x for x in lines if "<" not in x and "http" not in x.lower()][:5] or None


def run_once(conn, log, node, cfg, engine, now=None):
    d = research.take(conn)
    if d is None:
        log("run", node, "service", code="no_request")
        return None
    ideas = ideas_from_ai(conn, log, node, d["topic"], engine, (team.read_limits(conn, node) or {}).get(
        "data_class", "sensitive"))
    payload = research.brief(d["topic"], ideas)
    item, state = approval_queue.submit(conn, log, node, None, "none", payload, ready=bool(ideas), now=now,
                                        review_days=cfg.prospecting.review_days, action="research_idea")
    log("run", node, "service", code="ok", detail="item=%d,%s" % (item, state))
    return item, state


def main(argv=None):
    ap = base.parser("Jarvis money-research agent (on demand)")
    ap.add_argument("--config", default=None)
    ns = ap.parse_args(argv)
    try:
        ctx = base.Context(ns)
    except Exception as ex:
        print("research-agent: cannot start: %s" % type(ex).__name__, file=sys.stderr)
        return 2
    conn = ctx.store.open()
    log = actionlog.ActionLog(conn, (ctx.name, research.AGENT))
    try:
        cfg = config.load(ns.config) if ns.config else config.load()
        engine = wrapper.Engine(cfg, ctx.store, pause.PauseSwitch(ctx.store), NoKeys(), adapters={})  # nothing wired
        run_once(conn, log, ctx.name, cfg, engine)
        return 0
    except Exception as ex:
        log("run", ctx.name, "service", code="error", detail=type(ex).__name__)
        return 1
    finally:
        conn.close()


if __name__ == "__main__":
    base.exit(main())
