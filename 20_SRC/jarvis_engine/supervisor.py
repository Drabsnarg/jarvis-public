"""Supervisor (D18, D23 restart rule, D25 #7; STEP3_DESIGN sections 2-4).

Starts registered services with the fixed launcher, watches each by process liveness (the core's
tick calls poll(), which asks every held process handle whether it has exited), and restarts an
exited service with backoff: 1 s, doubling, at most backoff_max_s. More than `max_restarts`
exits within `window_s` marks the node failed and calls on_failed (the alert record). A restart
needs the same program: registry.verify() recomputes the pin over the whole approved package
trees right before every start and restart (a new, removed or changed file, or a stdlib-named
module in the code root, refuses; audit S3-1), and the entry and interpreter must match what this
core first started (registry.fingerprint). Anything else is refused and handed to `hold` (a held
approval item), never run.

Pause: `is_paused(name)` is asked before every start and restart; a paused node is never started
or restarted. stop() closes the child's stdin (services exit on EOF), waits grace_s, then forces
the stop (the whole process tree through the service's Job Object when it has one).
Every start, stop, exit, restart and refusal goes to `events(kind, node, actor, **fields)`.
"""
import subprocess
import time
from dataclasses import dataclass, field

from . import launcher, registry

STATES = ("stopped", "running", "backoff", "failed", "held", "paused")


@dataclass
class Node:
    entry: object
    state: str = "stopped"
    run: object = None
    exits: list = field(default_factory=list)
    restarts: int = 0
    next_start: float = None
    delay: float = 0.0
    last_exit: int = None
    first_fp: str = None
    since: float = 0.0
    restart_times: list = field(default_factory=list)  # each restart's time, kept for the window (S4-10)


class StopUnconfirmed(RuntimeError):
    """A stop that was forced and still could not confirm the process exited. It stays held."""


def _noop(*a, **k):
    return None


class Supervisor:
    def __init__(self, reg, home, allowed_base, events=None, clock=time.monotonic, launch=launcher.launch,
                 grace_s=5.0, backoff_base_s=1.0, backoff_max_s=60.0, is_paused=None, on_failed=None,
                 hold=None, fs_write_for=None, stderr_for=None, on_restarting=None):
        self.reg, self.home, self.allowed_base = reg, home, allowed_base
        self.events = events or _noop
        self.clock = clock
        self.launch = launch
        self.grace_s, self.backoff_base_s, self.backoff_max_s = grace_s, backoff_base_s, backoff_max_s
        self.is_paused = is_paused or (lambda name: False)
        self.on_failed = on_failed or _noop
        self.on_restarting = on_restarting or _noop  # an unexpected exit that will be restarted (Step 4: a WARN alert)
        self.hold = hold or _noop
        self.fs_write_for = fs_write_for or (lambda entry: entry.fs_write)
        self.stderr_for = stderr_for or (lambda entry: None)
        self.nodes = {e.name: Node(entry=e, since=clock()) for e in reg.services()}

    # ------------------------------------------------------------ start
    def start(self, name, actor="supervisor", code="start"):
        """Start a registered service. Returns True if it is running afterwards."""
        node = self.nodes.get(name)
        if node is None:
            self.events("refuse", name, actor, code="unregistered")
            self.hold(name, "launch", "unregistered", "")
            return False
        if node.state == "running":
            return True
        if self.is_paused(name):
            self.events("refuse", name, actor, code="paused")
            self._set(node, "paused")
            return False
        if node.state in ("failed", "held"):
            self.events("refuse", name, actor, code=node.state)
            return False
        return self._launch(node, actor, "start", code)

    def start_autostart(self, actor="supervisor", code="start"):
        return [n for n, node in self.nodes.items() if node.entry.autostart and self.start(n, actor, code)]

    def _launch(self, node, actor, kind, code):
        e = node.entry
        fp = registry.fingerprint(e)
        why = registry.verify(self.reg, e)  # the whole approved tree, recomputed right now (S3-1)
        if why is None and node.first_fp is not None and fp != node.first_fp:
            why = "changed"
        if why:
            self.refuse_held(node, why, actor, fp)
            return False
        try:
            node.run = self.launch(self.reg, e, self.home, self.allowed_base, fp, fs_write=self.fs_write_for(e),
                                   stderr=self.stderr_for(e))
        except launcher.LaunchError as ex:
            self.events("refuse", e.name, actor, code=ex.reason)
            self._set(node, "stopped")
            return False
        node.first_fp = node.first_fp or fp
        self._set(node, "running")
        self.events(kind, e.name, actor, code=code, detail="pid=%d" % node.run.pid,
                    duration_ms=int(node.delay * 1000) if kind == "restart" else None,
                    count=node.restarts if kind == "restart" else None)
        return True

    def refuse_held(self, node, why, actor, fp=None, detail=""):
        """A program that is not exactly the approved one: refused, logged, held for CJ, never run."""
        e = node.entry
        self.events("refuse", e.name, actor, code=why, detail=detail)
        self.hold(e.name, "launch", why, fp or registry.fingerprint(e))
        self._set(node, "held")

    # ------------------------------------------------------------ watch
    def poll(self):
        """One supervision pass: detect exits, run restarts that are due."""
        now = self.clock()
        for node in self.nodes.values():
            if node.state == "running" and node.run is not None:
                rc = node.run.proc.poll()
                if rc is not None:
                    self._exited(node, rc, now)
            elif node.state == "backoff" and now >= node.next_start:
                if self.is_paused(node.entry.name):
                    self.events("refuse", node.entry.name, "supervisor", code="paused")
                    self._set(node, "paused")
                    continue
                node.restarts += 1
                node.restart_times = [t for t in node.restart_times if now - t < node.entry.window_s] + [now]
                self._launch(node, "supervisor", "restart", "after_exit")

    def _exited(self, node, rc, now):
        e = node.entry
        self._release(node)
        node.last_exit = rc
        self.events("exit", e.name, "supervisor", code="exited", exit_code=rc)
        if self.is_paused(e.name):
            self._set(node, "paused")
            return
        if e.restart == "never" or (e.restart == "on-failure" and rc == 0):
            self._set(node, "stopped")
            return
        node.exits = [t for t in node.exits if now - t < e.window_s] + [now]
        if len(node.exits) > e.max_restarts:
            self._set(node, "failed")
            self.events("failed", e.name, "supervisor", code="max_restarts", count=len(node.exits))
            self.on_failed(e.name, "max_restarts")
            return
        node.delay = min(self.backoff_max_s, self.backoff_base_s * 2 ** (len(node.exits) - 1))
        node.next_start = now + node.delay
        self._set(node, "backoff")
        self.on_restarting(e.name, rc)

    # ------------------------------------------------------------ stop
    def stop(self, name, actor="supervisor", code="stop", then="stopped"):
        node = self.nodes.get(name)
        if node is None:
            return
        self._stop_many([node], actor, code, then)

    def stop_all(self, actor="supervisor", code="stop", then="stopped"):
        self._stop_many(list(self.nodes.values()), actor, code, then)

    def _stop_many(self, nodes, actor, code, then):
        running = [n for n in nodes if n.state == "running" and n.run is not None]
        failures = []
        for n in running:  # graceful: EOF on stdin for all of them first
            try:
                n.run.proc.stdin.close()
            except (OSError, ValueError, AttributeError):
                pass
            except BaseException as ex:  # M2: an interrupt here must not skip the stops below; raised at the end
                failures.append(ex)
        deadline = time.monotonic() + self.grace_s
        for n in running:  # L1: one service's failed stop never leaves the others running
            try:
                self._stop_one(n, deadline, actor, code)
            except StopUnconfirmed as ex:  # already forced: forcing again would only wait again
                failures.append(ex)
            except BaseException as ex:  # an interrupt must not skip the rest either; raised below
                failures.append(ex)
                try:
                    if n.run is not None:
                        self._force(n)
                        self._confirm_exit(n)
                        self._release(n)
                except BaseException as again:
                    failures.append(again)
        for n in nodes:
            if n.run is None and n.state in ("running", "backoff", "paused", "stopped"):  # never a process still held
                self._set(n, then)
        if failures:
            first = failures[0]
            for later in failures[1:]:
                first.add_note("stopping also failed: %s: %s" % (type(later).__name__, later))
            raise first

    def _stop_one(self, n, deadline, actor, code):
        how = "graceful"
        try:
            n.run.proc.wait(max(0.0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            how = "forced"
        tree_alive = how == "graceful" and n.run.job is not None and not self._job_empties(n.run.job)
        if how == "forced" or tree_alive:
            how = "forced"
            self._force(n)
        rc = self._confirm_exit(n)
        self._release(n)
        n.last_exit = rc
        self.events("stop", n.entry.name, actor, code=code, detail=how, exit_code=rc)

    @staticmethod
    def _confirm_exit(n):
        """The exit code, or StopUnconfirmed. A process is only let go once it has really gone: a
        live one stays held, so it is never reported stopped and the next poll still sees it."""
        rc = n.run.proc.poll()
        if rc is None:
            raise StopUnconfirmed("%s did not exit after a forced stop; it is still held" % n.entry.name)
        return rc

    @staticmethod
    def _job_empties(job):
        """After the service itself exited: does its job empty by itself (the hidden console host
        leaves a moment later) within 1 s? Anything still in it after that is a child the service
        left behind."""
        end = time.monotonic() + 1.0
        while True:
            if job.active() == 0:
                return True
            if time.monotonic() >= end:
                return False
            time.sleep(0.02)

    def _force(self, node):
        run = node.run
        if run.job is not None:
            run.job.terminate()
        else:
            try:
                run.proc.kill()
            except OSError:
                pass
        try:
            run.proc.wait(10)
        except subprocess.TimeoutExpired:
            pass

    def _release(self, node):
        run = node.run
        if run is None:
            return
        try:
            if run.proc.stdin:
                run.proc.stdin.close()
        except (OSError, ValueError):
            pass
        if run.job is not None:
            if run.proc.poll() is not None and run.job.active() > 0:
                run.job.terminate()  # the service is gone: nothing it started may outlive it
            run.job.close()
        node.run = None

    # ------------------------------------------------------------ state
    def _set(self, node, state):
        if node.state != state:
            node.state = state
            node.since = self.clock()

    def clear(self, name):
        """CJ's resume of a failed, held or paused node (control.resume): it may be started again.
        This approves nothing: a changed program is still refused and held at the next start."""
        node = self.nodes.get(name)
        if node is not None and node.state in ("failed", "held", "paused"):
            node.exits = []
            node.restart_times = []
            self._set(node, "stopped")

    def restarts_in_window(self, name):
        """(restarts made within the service's window, the window in seconds), from this
        supervisor's own record: what the "gave up" alert states (audit S4-10)."""
        node = self.nodes[name]
        now = self.clock()
        return sum(1 for t in node.restart_times if now - t < node.entry.window_s), node.entry.window_s

    def status(self):
        out = {}
        for name, n in self.nodes.items():
            out[name] = {"state": n.state, "pid": n.run.pid if n.run else None, "restarts": n.restarts,
                         "last_exit": n.last_exit}
        return out

    def pids(self):
        return [n.run.pid for n in self.nodes.values() if n.run is not None]
