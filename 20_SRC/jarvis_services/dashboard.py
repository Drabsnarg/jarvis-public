"""The dashboard as a supervised service (D37; 10_DOCS/INSTALLER_DESIGN.md section 2).

Runs the existing jarvis_gui server (127.0.0.1 only, the same per-start token, Host and Origin
checks, CSP and routes) under the core, with the network view connected to this service's own
--home. It reads T: only, through the same guard as before; with AITOOLS unplugged it serves the
"not mounted here" page. About Confirm/Edit stays refused here: a release folder is never the
development checkout (jarvis_gui.about.writable).

Health: every --beat seconds it makes ONE loopback request to its own /healthz and, only when
that answers 200, writes the beat (jarvis_engine.dashboard.beat). The core ends a dashboard whose
beat stopped, and the supervisor restarts it (jarvis_engine.dashboard.apply).
A busy port: one "refuse" row (port_busy) and exit PORT_BUSY_EXIT; the supervisor's backoff and
restart limit decide what follows. Closing stdin (the core's stop) shuts the server down.
"""
import http.client
import sys
import threading

from jarvis_engine import dashboard as watch
from jarvis_gui import runtime, server as gui_server, telemetry, windows_telemetry
from jarvis_services import base

PORT_BUSY_EXIT = 3
CHECK_TIMEOUT_S = 5.0


def self_check(port, timeout=CHECK_TIMEOUT_S):
    """True if this dashboard answers its own /healthz on 127.0.0.1 within `timeout`."""
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        c.request("GET", "/healthz")
        r = c.getresponse()
        r.read(256)
        return r.status == 200
    except (OSError, http.client.HTTPException):
        return False
    finally:
        c.close()


def beat_loop(ctx, port, every_s, check=self_check):
    """Until stopped: self-check, and beat only when it passed."""
    while not ctx.stop.is_set():
        if check(port):
            with ctx.store.connect() as conn:
                watch.beat(conn)
        ctx.stop.wait(max(0.2, every_s))


def serve(ctx, port, root, every_s, make_server=gui_server.GuiServer, view_factory=runtime.RuntimeView):
    view = view_factory(ctx.home, allowed_base=ctx.allowed_base, resolver=ctx.resolver)
    try:
        # One read-only, demand-sampled provider is shared by the local and optional private GUI.
        # Its bounded history is volatile; no database telemetry table grows over time.
        provider = telemetry.TelemetryProvider(windows_telemetry.production_collector())
        view.telemetry_provider = provider
        try:
            srv = make_server(port, root, runtime_view=view, telemetry_provider=provider)
        except gui_server.PortBusy:
            ctx.log("refuse", code="port_busy", detail="port=%d" % port)
            return PORT_BUSY_EXIT
        ctx.log("run", code="serving", detail="port=%d" % srv.server_port)
        t = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.5}, daemon=True)
        t.start()
        private=None
        try:
            from jarvis_gui import private_access
            from jarvis_engine import release_policy
            try:
                if release_policy.PRIVATE_ACCESS:
                    private = private_access.ListenerOwner(root, view, ctx.log)
                    view.private_listener_owner = private
                    private.reconcile()
            except (ValueError,OSError,gui_server.PortBusy):
                ctx.log('refuse',code='private_listener_unavailable',detail='local dashboard remains available')
            beat_loop(ctx, srv.server_port, every_s)
        finally:
            if private is not None:
                private.close()
            srv.shutdown()
            srv.server_close()
        return 0
    finally:
        view.close()


def main(argv=None):
    ap = base.parser("Jarvis dashboard (127.0.0.1 only; reads T: only)")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--root", default=r"T:\010_AITOOLS")
    ap.add_argument("--beat", type=float, default=watch.BEAT_EVERY_S)
    ns = ap.parse_args(argv)
    try:
        ctx = base.Context(ns)
    except Exception as ex:  # the data root is refused: nothing can be written, so say why and stop
        print("dashboard: cannot start: %s" % type(ex).__name__, file=sys.stderr)
        return 2
    try:
        return serve(ctx, ns.port, ns.root, ns.beat)
    except Exception as ex:
        try:
            ctx.log("run", code="error", detail=type(ex).__name__)
        except Exception:
            pass
        return 1


if __name__ == "__main__":
    base.exit(main())
