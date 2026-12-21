"""Try everything from the full roadmap run safely: python -B 40_TESTS\\demo_fullrun.py [--port 8799]

Not a test module. Like demo_step3.py, it makes a DISPOSABLE data root in %TEMP% (jx-demo-*), never
C:\\Jarvis, and runs in this one process the Jarvis core with the committed registry (the real
watcher, read-only) and the dashboard on http://127.0.0.1:<port>/. Before that it fills the data root
with MADE-UP data for every new panel (fullrun_fixtures.seed): three website samples and one research
idea in Approvals, memory items waiting in staging (one with a fake key, shown redacted), a skill in
quarantine, and a few AI calls answered by a fake local model in the Calls panel. Nothing is sent and
nothing leaves the PC. Try: Approvals, Doctor (profiles), AI calls, Memory, Skills, Network (the
team, the local AI node and its switch, Training in a node's Supervise tab), Holosphere, and a
project page's Confirm/Edit for a drafted description (it writes JARVIS-ENGINE\\10_DOCS\\
PROJECT_ABOUT.json only when run from the development checkout). Ctrl+C stops everything and removes
the disposable folder.
"""
import argparse
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "20_SRC"))
from engine_support import keep_dashboard_off, remove_fixture  # noqa: E402
from fullrun_fixtures import demo_engine, seed  # noqa: E402
from jarvis_engine import config, core, db, registry  # noqa: E402
from jarvis_gui import collect, runtime, server  # noqa: E402


def chat_sample(store):
    """Made-up chat lines, and one question whose answer stays half-written (the chat worker is
    switched off in this demo process only, so the streamed text is what the page shows)."""
    import json
    from jarvis_engine import actionlog, chat
    chat.apply = lambda core_: None  # this demo only: nothing answers the waiting question
    with store.connect() as conn:
        log = actionlog.ActionLog(conn, ())
        q = chat.send(conn, log, "How is Jarvis doing today?", "cj_gui", origin=None)
        conn.execute("UPDATE chat_message SET state = 'done' WHERE id = ?", (q,))
        conn.execute("INSERT INTO chat_message (ts, role, text, state, reply_to) VALUES (?, 'jarvis', ?, 'done', ?)",
                     (chat._now(), "All quiet: every service is running, one backup finished overnight and two website "
                                   "samples wait for your review.", q))
        mid = chat.send(conn, log, "What should I look at first?", "cj_gui", origin=None)
        conn.execute("INSERT INTO engine_state (key, value, ts) VALUES (?, ?, datetime('now'))",
                     (chat.STREAM_KEY, json.dumps({"reply_to": mid, "text": "Start with the two website samples in "
                                                                          "Approvals: the plumber's page is"})))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=8799)
    ap.add_argument("--root", default=r"T:\010_AITOOLS")
    ap.add_argument("--chat-sample", action="store_true",
                    help="A109 screenshots: a short made-up chat with one reply held mid-stream (it never finishes)")
    args = ap.parse_args(argv)
    label = collect.label_check(args.root)
    if not label["ok"]:
        print("STOP: %s is not the AITOOLS drive (label %r). Nothing was started." % (label["drive"], label["label"]))
        return 1
    base = tempfile.mkdtemp(prefix="jx-demo-")
    home = os.path.join(base, "home")
    print("Filling a disposable data root with made-up data: %s" % seed(home, base), flush=True)
    cfg = config.load()
    reg = registry.load(agents=tuple(cfg.agents), job_functions=tuple(core.JOB_FUNCTIONS))
    keep_dashboard_off(home, base, reg)  # D37: never on a deployed Jarvis's port
    if args.chat_sample:
        chat_sample(db.Store(home, base))
    c = core.Core(home, reg, allowed_base=base, cfg=cfg, models_engine=demo_engine(db.Store(home, base)))  # fake local model only
    thread, stop = core.run_in_thread(c)
    srv = None
    try:
        view = runtime.RuntimeView(home, allowed_base=base, reg=reg, cfg=cfg)
        srv = server.GuiServer(args.port, args.root, runtime_view=view)
        print("Disposable data root: %s" % home, flush=True)
        print("Open http://127.0.0.1:%d/ . Ctrl+C stops everything." % srv.server_port, flush=True)
        srv.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        print("Stopping.", flush=True)
    finally:
        stop.set()
        thread.join(60)
        if srv is not None:
            srv.server_close()
        left = remove_fixture(base)
        print("Removed %s" % base if not left else "Could not remove %s: %s" % left[0], flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
