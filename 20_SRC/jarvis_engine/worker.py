"""A background worker for the core (audit S4-02): outbound work off the tick thread.

The core's tick must never wait on the network: a send can take up to the transport timeout, and
meanwhile a pause, an exit or a restart would wait too. A Worker runs ONE piece of work at a time
on its own daemon thread, with its own guarded DB connection (SQLite connections belong to one
thread), opened lazily on that thread and closed when the worker ends. The core submits a pass,
waits for it only briefly, and supervises it: busy() and running_for() say whether a pass is still
in flight, so the next job slot reports "busy" (or "overrun" past its limit) instead of starting
another one. Work never launches a program; it only calls the injected channels.

Audit S4B-03: the heartbeat and the digest run on workers of their own too (offload() is the
tick's side of such a job). A pass that ends in an exception it could not log itself leaves the
error for take_error(); the core reports it at its next tick (S4B-04 for the backup).
"""
import threading
import time


class Worker:
    def __init__(self, name, open_conn, clock=time.monotonic):
        self.name, self._open, self.clock = name, open_conn, clock
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._done = threading.Event()
        self._done.set()
        self._todo = None
        self._stop = False
        self._thread = None
        self.refused = None  # why the last submit started nothing
        self.started_at = None
        self.result = None
        self.error = None
        self.unreported = False  # an error nobody has reported yet (take_error)
        self.runs = 0

    def busy(self):
        """A pass is in flight. Never without a live thread to run it (SP-02-R1)."""
        return not self._done.is_set() and self.alive()

    def alive(self):
        return self._thread is not None and self._thread.is_alive()

    def stopping(self):
        with self._lock:return self._stop

    def running_for(self):
        return (self.clock() - self.started_at) if self.busy() and self.started_at is not None else 0.0

    def submit(self, fn):
        """Start fn(conn) on the worker thread. False (nothing started; `refused` says why) if a pass
        is still running, the worker was closed or no thread could be started. SP-02-R1: True only
        with a live thread to run fn; a thread that failed to start is never kept, so the next
        submit tries a new one and close() has nothing to join."""
        with self._lock:
            if self.busy() or self._stop:
                self.refused = "closed" if self._stop else "busy"
                return False
            if not self.alive():
                t = threading.Thread(target=self._loop, name="jarvis-" + self.name, daemon=True)
                try:
                    t.start()
                except Exception as ex:
                    self.refused = "thread_start_" + type(ex).__name__
                    return False
                self._thread = t
            self._todo, self.result, self.error, self.started_at = fn, None, None, self.clock()
            self.refused = None
            self._done.clear()
            self._wake.set()
        return True

    def wait(self, timeout):
        """True once the current pass (if any) has finished, waiting at most `timeout` seconds."""
        return self._done.wait(timeout)

    def _loop(self):
        conn = None
        try:
            while True:
                self._wake.wait()
                self._wake.clear()
                if self._stop and self._done.is_set():
                    return
                fn = self._todo
                try:
                    if conn is None:
                        conn = self._open()
                    self.result = fn(conn)
                except Exception as ex:  # reported to the next job slot; never kills the core
                    self.error = type(ex).__name__
                    self.unreported = True
                finally:
                    self._todo = None
                    self.runs += 1
                    self._done.set()
                if self._stop:
                    return
        finally:
            if conn is not None:
                conn.close()

    def take_error(self):
        """The finished pass's unreported error (its exception's type name), once; else None."""
        with self._lock:
            if self.busy() or not self.unreported:
                return None
            self.unreported = False
            return self.error

    def request_stop(self):
        with self._lock:
            self._stop=True
            self._wake.set()

    def close(self, timeout=10.0):
        """End the worker after its current pass (its connection is closed then). True if the
        thread has ended within `timeout`; a pass stuck in a send ends when the send times out."""
        self.request_stop()
        if self._thread is None:
            return True
        self._thread.join(timeout)
        return not self._thread.is_alive()


def offload(core, w, pass_fn, inline, overrun_s):
    """The tick's side of a job whose pass runs on worker `w` (S4-02, S4B-03). No worker (a context
    built by hand): inline() on this thread. A pass still running: wait at most core.dispatch_wait_s,
    then report "busy" ("overrun" once it has run longer than overrun_s) and start no second one.
    Otherwise start pass_fn(conn) on the worker and wait at most core.dispatch_wait_s: its result if
    it finished, else "running" (the pass logs its own outcome on its own connection)."""
    if w is None:
        return inline()
    wait = getattr(core, "dispatch_wait_s", 2.0)
    if w.busy() and not w.wait(wait):
        s = w.running_for()
        if s > overrun_s:
            return {"code": "overrun", "detail": "running_s=%d" % s}
        return {"code": "ok", "detail": "busy"}
    if not w.submit(pass_fn):
        return {"code": "error", "detail": "submit_" + (w.refused or "refused")}
    if not w.wait(wait):
        return {"code": "ok", "detail": "running"}
    err = w.take_error()
    if err:
        return {"code": "error", "detail": err}
    return w.result or {}
