"""Try Step 3 safely: python -B 40_TESTS\\demo_step3.py [--port 8799] [--root T:\\010_AITOOLS]

Not a test module (the name does not start with "test"). It makes a DISPOSABLE data root in
%TEMP% (jx-demo-*), never C:\\Jarvis, and runs, in this one process:
- the Jarvis core with the committed registry: the real aitools-watcher (a separate process that
  only reads the AITOOLS projects and writes its summary into the disposable data root) and the
  self-check job;
- the GUI on http://127.0.0.1:<port>/ with its network view connected to that data root.
Open the page, press Network, click a node, try Pause all / Resume all. Ctrl+C stops the core,
every service, the page, and removes the disposable folder.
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
from jarvis_engine import config, core, registry  # noqa: E402
from jarvis_gui import collect, runtime, server  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=8799)
    ap.add_argument("--root", default=r"T:\010_AITOOLS")
    args = ap.parse_args(argv)
    label = collect.label_check(args.root)
    if not label["ok"]:
        print("STOP: %s is not the AITOOLS drive (label %r). Nothing was started." % (label["drive"], label["label"]))
        return 1
    base = tempfile.mkdtemp(prefix="jx-demo-")
    home = os.path.join(base, "home")
    cfg = config.load()
    reg = registry.load(agents=tuple(cfg.agents), job_functions=tuple(core.JOB_FUNCTIONS))
    keep_dashboard_off(home, base, reg)  # D37: never on a deployed Jarvis's port
    c = core.Core(home, reg, allowed_base=base, cfg=cfg)
    thread, stop = core.run_in_thread(c)
    srv = None
    try:
        view = runtime.RuntimeView(home, allowed_base=base, reg=reg, cfg=cfg)
        srv = server.GuiServer(args.port, args.root, runtime_view=view)
        print("Disposable data root: %s" % home, flush=True)
        print("Open http://127.0.0.1:%d/ and press Network. Ctrl+C stops everything." % srv.server_port, flush=True)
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
