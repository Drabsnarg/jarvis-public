"""Entry point: python -B -m jarvis_gui [--port 8765] [--root T:\\010_AITOOLS]"""
import argparse
import sys

if sys.version_info < (3, 10):
    sys.exit("Jarvis GUI alpha needs Python 3.10 or newer; this is %s." % sys.version.split()[0])

import os  # noqa: E402

from . import __version__, collect, runtime  # noqa: E402
from .server import HOST, GuiServer, PortBusy  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(prog="jarvis_gui", description="Jarvis GUI alpha (read-only)")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--root", default=r"T:\010_AITOOLS")
    args = ap.parse_args(argv)

    if not sys.flags.dont_write_bytecode:
        print("WARNING: run with python -B so no __pycache__ is written next to the code.", flush=True)
    label = collect.label_check(args.root)
    if label["ok"]:
        print("Label check: %s is %r. OK." % (label["drive"], label["label"]), flush=True)
    else:
        print("Label check FAILED: %s is %r, expected %r. The GUI will show a red banner and read nothing."
              % (label["drive"], label["label"], collect.REQUIRED_LABEL), flush=True)
    view = None
    try:  # JARVIS_HOME connects the network view to the engine's data; without it the tree is shown, not run
        view = runtime.RuntimeView(os.environ.get("JARVIS_HOME") or None)
        print("Network view: %s" % ("connected to " + view.home if view.connected else "not connected (JARVIS_HOME is not set)"),
              flush=True)
    except Exception as ex:
        print("Network view unavailable: %s" % ex, flush=True)
    try:
        server = GuiServer(args.port, args.root, runtime_view=view)
    except PortBusy as ex:
        print("ERROR: %s Close the program using it, or start with another port (-Port / --port)." % ex,
              file=sys.stderr, flush=True)
        return 2
    print("Jarvis GUI alpha %s (read-only) serving %s on http://%s:%d/  (Ctrl+C to stop)"
          % (__version__, args.root, HOST, server.server_port), flush=True)
    try:
        server.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        print("Stopping.", flush=True)
    finally:
        server.server_close()
        if view is not None:
            view.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
