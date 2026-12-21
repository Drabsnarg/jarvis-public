"""The loop both workers share (STEP5_DESIGN sections 3, 7): beat, check the pause, claim one order,
do it, finish it, log one "run" row.

- Beat: engine_state "team:beat:<node>" every step, so the manager can tell a hung worker.
- Pause: the durable pause of the engine, the node or any ancestor (control.paused) is read before
  claiming and passed to the work as should_stop, so in-process work stops at its next step (the
  core also stops the whole process at its first tick).
- One "run" row per finished order: code "ok" or "failed", detail "order=N,<result>" (labels only).
"""
import time

from jarvis_engine import control, team, availability


def _detail(order_id, result):
    d = "order=%d,%s" % (order_id, result)
    return d[:80].rstrip(",")


class TeamWorker:
    def __init__(self, conn, log, node, handler, ancestors=(), max_attempts=3, wall=time.time, mono=time.monotonic,
                 stop=None):
        self.conn, self.log, self.node, self.handler, self.stop = conn, log, node, handler, stop
        self.ancestors, self.max_attempts, self.wall, self.mono = tuple(ancestors), max_attempts, wall, mono

    def paused(self):
        return control.paused(self.conn, self.node, self.ancestors)

    def should_stop(self):
        """Paused, or the service is being stopped (its stdin closed)."""
        return (self.stop is not None and self.stop.is_set()) or self.paused() or availability.quiet(self.conn,self.wall())

    def step(self):
        """One pass. Returns "paused", "idle", or the order's new state."""
        team.beat(self.conn, self.node, self.wall())
        if self.paused():
            return "paused"
        if availability.quiet(self.conn,self.wall()):return 'quiet'
        order = team.claim(self.conn, self.node, self.wall())
        if order is None:
            return "idle"
        started = self.mono()
        try:
            ok, result = self.handler(order, self.should_stop)
        except Exception as ex:  # one failed order; the loop goes on
            ok, result = False, "error_" + type(ex).__name__
        if not ok and result == "stopped":  # paused or stopped mid-job: not a failed try, it waits for later
            team.release(self.conn, order["id"])
            self.log("run", self.node, "service", code="stopped", detail=_detail(order["id"], "requeued"))
            return "queued"
        state = team.finish(self.conn, order["id"], ok, result, self.wall(), self.max_attempts)
        self.log("run", self.node, "service", code="ok" if ok else "failed", detail=_detail(order["id"], result),
                 duration_ms=int((self.mono() - started) * 1000), count=order["attempts"])
        return state


def ancestors_of(conn, node):
    """The node's ancestors as the core wrote them (limits chain), for the pause check."""
    lim = team.read_limits(conn, node)
    return [n for n, _cap in lim["chain"][1:]] if lim else []
