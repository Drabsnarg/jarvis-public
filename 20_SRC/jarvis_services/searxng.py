"""v1.1.20 part A1: the registered `searxng` service runs Jarvis's built-in SearXNG.

Before starting anything it re-checks the installed tree (searxng_builtin.verify: source pin, lock,
private environment pin, shipped settings, shim). Then it starts SearXNG's own server (python -m
searx.webapp, Werkzeug, threaded) on 127.0.0.1:8891 in a Job Object of its own (kill on close: no
listener outlives this service), below-normal priority, no window, no console input, and watches it:
/healthz every 15 seconds. It writes <data root>\\searxng\\status.json (its only fs_write folder) so
the dashboard and Research Desk can show running, starting, stopped or degraded with a reason.

Degraded states never become a restart loop: not installed, a changed file, port 8891 already taken
by another program, or CJ's offline-only profile leave the service waiting with that reason; it checks
again every minute and starts SearXNG once nothing blocks it (an install needs no Jarvis restart).
Switching to offline-only while SearXNG runs ends it. If SearXNG
itself exits, or fails three health checks in a row, the service ends it and exits 1, so the
supervisor's normal restart rule applies (backoff; after the restart limit the node is marked failed
and the alert path fires). When its stdin closes (the supervisor's stop), it ends SearXNG and exits 0.
CJ's own WSL SearXNG on 8888 is never touched.
"""
import datetime as dt
import http.client
import os
import socket
import subprocess
import sys

from jarvis_services import base

HEALTH_EVERY_S = 15.0
UNHEALTHY_LIMIT = 3
START_WAIT_S = 90.0
RECHECK_S = 60.0  # while waiting (not installed, port taken, offline-only)
CREATE_NO_WINDOW, CREATE_SUSPENDED, BELOW_NORMAL = 0x08000000, 0x00000004, 0x00004000


def port_in_use(port, host="127.0.0.1"):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(0.5)
    try:
        return s.connect_ex((host, port)) == 0
    finally:
        s.close()


def healthy(port, timeout=3.0):
    """One GET to SearXNG's own /healthz on 127.0.0.1 (http.client never uses a proxy); 256 bytes at most."""
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        conn.request("GET", "/healthz", headers={"Host": "127.0.0.1:%d" % port})
        r = conn.getresponse()
        r.read(256)
        return r.status == 200
    except Exception:
        return False
    finally:
        conn.close()


def spawn(home):
    """Start SearXNG suspended, put it in its own kill-on-close Job Object, resume it."""
    from jarvis_engine import jobobject, searxng_builtin as sx
    argv, extra, cwd = sx.command(home)
    # v1.1.20 s3 item 8: inherited PYTHON* variables (PYTHONPATH, PYTHONHOME, PYTHONSTARTUP, ...) could load
    # code from outside the pinned environment; drop every one, then set only Jarvis's own (sx.command)
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PYTHON")}
    env.update(extra)
    job = jobobject.JobObject()
    try:
        proc = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, close_fds=True, shell=False,
                                creationflags=CREATE_NO_WINDOW | CREATE_SUSPENDED | BELOW_NORMAL)
    except OSError:
        job.close()
        raise
    try:
        job.assign(proc.pid)
        jobobject.resume_process(proc.pid)
    except Exception:
        try:
            proc.kill()
        except OSError:
            pass
        job.close()
        raise
    return proc, job


def offline_profile(ctx):
    """True when CJ's active profile is offline-only (D33): then nothing may leave this PC, and
    SearXNG may contact search engines on its own at start, so it is not started (or is stopped)."""
    from jarvis_engine import profiles
    try:
        with ctx.store.connect() as conn:
            return bool(profiles.PROFILES[profiles.current(conn)]["offline"])
    except Exception:
        return True  # unreadable profile: fail closed (no outbound helper)


class Runner:
    def __init__(self, ctx, port, *, verify=None, spawn_fn=spawn, health=healthy, in_use=port_in_use,
                 offline=None, every_s=HEALTH_EVERY_S, start_wait_s=START_WAIT_S, recheck_s=RECHECK_S):
        from jarvis_engine import searxng_builtin as sx
        self.ctx, self.port = ctx, port
        self.verify = verify or (lambda: sx.verify(ctx.home))
        self.spawn_fn, self.health, self.in_use = spawn_fn, health, in_use
        self.offline = offline or (lambda: offline_profile(ctx))
        self.every_s, self.start_wait_s, self.recheck_s = every_s, start_wait_s, recheck_s
        self._last = None

    def write(self, state, reason=""):
        from jarvis_engine import searxng_builtin as sx
        self.ctx.write_json(sx.FOLDER, "status.json", {
            "state": state, "reason": reason, "port": self.port, "pid": os.getpid(),
            "checked_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")})

    def blocked(self):
        """None when SearXNG may start now, else (state, reason). Checked again every recheck_s while
        waiting, so an install, a freed port or a switch back from offline-only starts it without a
        Jarvis restart."""
        ok, why = self.verify()
        if not ok:
            return ("not_installed" if why == "not_installed" else "degraded", why)
        if self.offline():
            return ("degraded", "offline")
        if self.in_use(self.port):
            return ("degraded", "port_in_use")
        return None

    def run(self):
        while True:
            why = self.blocked()
            if why is None:
                outcome = self.serve()
                if outcome != "offline":
                    return outcome
                continue
            if why != self._last:  # write and log each new waiting reason once
                self.write(*why)
                self.ctx.log("run", code="searxng_" + why[0], detail=why[1][:120])
                self._last = why
            if self.ctx.stop.wait(self.recheck_s):
                return 0

    def serve(self):
        """Start and watch SearXNG. Returns 0 (stopped), 1 (failed: the supervisor restarts the service)
        or "offline" (CJ switched to offline-only: SearXNG was ended, the service waits)."""
        self._last = None
        self.write("starting")
        proc, job = self.spawn_fn(self.ctx.home)
        try:
            waited = 0.0
            while not self.health(self.port):
                if self.ctx.stop.is_set():
                    self.write("stopped", "service stopped")
                    return 0
                if proc.poll() is not None or waited >= self.start_wait_s:
                    self.write("stopped", "did_not_start")
                    self.ctx.log("run", code="searxng_failed", detail="did_not_start")
                    return 1
                self.ctx.stop.wait(1.0)
                waited += 1.0
            self.write("running")
            self.ctx.log("run", code="searxng_running", detail="port=%d" % self.port)
            misses = 0
            while not self.ctx.stop.wait(self.every_s):
                if proc.poll() is not None:
                    self.write("stopped", "exited")
                    self.ctx.log("run", code="searxng_failed", detail="exited")
                    return 1
                if self.offline():
                    self.ctx.log("run", code="searxng_stopped", detail="offline")
                    return "offline"
                misses = 0 if self.health(self.port) else misses + 1
                if misses >= UNHEALTHY_LIMIT:
                    self.write("stopped", "unhealthy")
                    self.ctx.log("run", code="searxng_failed", detail="unhealthy")
                    return 1
            self.write("stopped", "service stopped")
            return 0
        finally:
            try:
                job.terminate()
            except Exception:
                pass
            job.close()


def main(argv=None):
    ap = base.parser("Jarvis built-in SearXNG (127.0.0.1 only)")
    ap.add_argument("--port", type=int, default=8891)
    ns = ap.parse_args(argv)
    if ns.port in (8888, 8765, 8766, 11434) or not 1024 <= ns.port <= 65535:
        print("searxng: refused port", file=sys.stderr)
        return 2
    try:
        ctx = base.Context(ns)
    except Exception as ex:
        print("searxng: cannot start: %s" % type(ex).__name__, file=sys.stderr)
        return 2
    try:
        return Runner(ctx, ns.port).run()
    except Exception as ex:
        try:
            ctx.log("run", code="error", detail=type(ex).__name__)
        except Exception:
            pass
        return 1


if __name__ == "__main__":
    base.exit(main())
