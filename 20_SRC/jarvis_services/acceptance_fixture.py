"""The approved acceptance fixture (audit S4B-05; D24 Step 4 item 2 on the deployed host).

A tiny registered, pinned service that does nothing but heartbeat: every --beat seconds it
replaces <data root>\\acceptance\\heartbeat.json with its pid and the time, through the service
base's guarded write (its only fs_write folder). It never reads AITOOLS, never sends anything and
never starts a program. It exists so CJ can watch, on the real machine, what Jarvis does when a
helper dies: `jarvis acceptance kill-fixture` ends it on demand, the supervisor detects the exit and
restarts it, and after the normal restart limit the real alert path fires once.

It is autostart=false: it runs only after `jarvis acceptance start-fixture` (the running core starts
it through the fixed launcher) and stops with `jarvis acceptance stop-fixture`. It stops when its
stdin closes, like every service.
"""
import datetime as dt
import os
import sys

from jarvis_services import base

FOLDER = "acceptance"


def beat_loop(ctx, beat_s):
    while not ctx.stop.is_set():
        ctx.write_json(FOLDER, "heartbeat.json", {"pid": os.getpid(),
                                                  "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")})
        ctx.stop.wait(max(1.0, beat_s))
    return 0


def main(argv=None):
    ap = base.parser("Jarvis acceptance fixture (heartbeat only)")
    ap.add_argument("--beat", type=float, default=10.0)
    ns = ap.parse_args(argv)
    try:
        ctx = base.Context(ns)
    except Exception as ex:  # the data root is refused: nothing can be written, so say why and stop
        print("acceptance-fixture: cannot start: %s" % type(ex).__name__, file=sys.stderr)
        return 2
    try:
        return beat_loop(ctx, ns.beat)
    except Exception as ex:
        try:
            ctx.log("run", code="error", detail=type(ex).__name__)
        except Exception:
            pass
        return 1


if __name__ == "__main__":
    base.exit(main())
