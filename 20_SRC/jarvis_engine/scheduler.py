"""The scheduler (STEP3_DESIGN section 6): interval and daily jobs, run by the core's tick.

- A job is a registry entry of kind "job" naming a function from the core's fixed table.
- `every_s`: due every so many seconds; first due at the first tick that sees it.
  `daily`: due at HH:MM local time each day; first due at the next such time.
- State is persisted in schedule_state (next_due, last_run, runs, failures, skipped, total_ms), so a
  restarted core keeps the schedule.
- Missed runs (the core was down, or busy): a due job runs ONCE, and its job_run row carries
  `count` = how many whole slots were missed besides this one. Missed slots are never replayed.
- Pause-aware: a due job while it (or the engine, or an ancestor) is paused is not run; one
  job_skip row (code "paused") is written for that slot and the next slot is set. Only a job
  declared runs_while_paused (which the registry allows only with effects "none") runs anyway.
- A function returns {"code": ..., "detail": ...} with short labels; an exception counts as a failure
  (code "error"), is never re-raised into the core and is not retried before its next slot.
- A job may ask to be tried again sooner: {"retry_s": N} (30..3600) moves its next due time to at
  most N seconds from now (the digest uses it for a held or failed send, audit S4-06).
- A backward clock jump does not postpone jobs (audit S4-05). In a running core, the wall time is
  compared with how much MONOTONIC time has passed since the last pass; if the wall clock is behind
  that by more than CLOCK_SLACK_S, every due time is moved back by the same amount, so intervals
  keep their real length. After a restart (no monotonic history), a saved due time more than one
  whole interval (or day) ahead of now is reset. Either way one job_skip row "clock_moved_back".
"""
import datetime as dt
import time

CLOCK_SLACK_S = 60.0


def next_daily(hhmm, after_epoch):
    """The first local HH:MM strictly after `after_epoch`, as Unix seconds."""
    h, m = (int(x) for x in hhmm.split(":"))
    base = dt.datetime.fromtimestamp(after_epoch)
    cand = base.replace(hour=h, minute=m, second=0, microsecond=0)
    while cand.timestamp() <= after_epoch:
        cand += dt.timedelta(days=1)
    return cand.timestamp()


class Scheduler:
    def __init__(self, conn, reg, functions, log, is_paused, wall=time.time, context=None, on_error=None,
                 mono=time.monotonic):
        self.conn, self.reg, self.functions, self.log = conn, reg, dict(functions), log
        self.is_paused, self.wall, self.context, self.mono = is_paused, wall, context, mono
        self._anchor = None  # (monotonic, wall) at the last pass
        self.on_error = on_error  # (entry, exception): e.g. the self-check's degraded health row (S3-4)

    def _row(self, name):
        r = self.conn.execute("SELECT next_due, last_run, runs, failures, skipped, total_ms, last_outcome "
                              "FROM schedule_state WHERE job = ?", (name,)).fetchone()
        keys = ("next_due", "last_run", "runs", "failures", "skipped", "total_ms", "last_outcome")
        return dict(zip(keys, r)) if r else None

    def _first_due(self, e, now):
        return now if e.every_s else self._daily(e.daily, now)

    def _daily(self,hhmm,epoch):
        from . import availability,home_time
        return home_time.next_daily(hhmm,epoch,availability.settings(self.conn)['home_timezone'])

    def _after(self, e, due, now):
        """(next due after `now`, whole slots missed between `due` and now)."""
        if e.every_s:
            missed = int((now - due) // e.every_s)
            return now + e.every_s, max(0, missed)
        missed = int((now - due) // 86400)
        return self._daily(e.daily, now), max(0, missed)

    def state(self, name):
        return self._row(name)

    def _clock_back(self, now):
        """Seconds the wall clock moved back since the last pass (0 if it did not)."""
        m = self.mono()
        back = 0.0
        if self._anchor is not None:
            expected = self._anchor[1] + (m - self._anchor[0])
            if now < expected - CLOCK_SLACK_S:
                back = expected - now
        self._anchor = (m, now)
        return back

    def _rebase(self, e, row, now, back):
        """The job's due time after a backward clock jump (S4-05), or None if unchanged."""
        due = row["next_due"]
        new = None
        if back:
            new = due - back
        if (new if new is not None else due) - now > (e.every_s or 86400) + CLOCK_SLACK_S:
            new = now if e.every_s else self._daily(e.daily, now)
        return new

    def run_due(self):
        """Run every job that is due now. Returns the names that ran."""
        now = self.wall()
        back = self._clock_back(now)
        ran = []
        for e in self.reg.jobs():
            row = self._row(e.name)
            if row is None:
                row = {"next_due": self._first_due(e, now)}
                self.conn.execute("INSERT INTO schedule_state (job, next_due) VALUES (?, ?)", (e.name, row["next_due"]))
            new = self._rebase(e, row, now, back)
            if new is not None and new != row["next_due"]:
                self.conn.execute("UPDATE schedule_state SET next_due = ? WHERE job = ?", (new, e.name))
                self.log("job_skip", e.name, "scheduler", code="clock_moved_back", detail="by_s=%d" % (row["next_due"] - new))
                row["next_due"] = new
            if now < row["next_due"]:
                continue
            nxt, missed = self._after(e, row["next_due"], now)
            if self.is_paused(e.name) and not e.runs_while_paused:
                self.conn.execute("UPDATE schedule_state SET next_due = ?, skipped = skipped + 1 WHERE job = ?",
                                  (nxt, e.name))
                self.log("job_skip", e.name, "scheduler", code="paused", count=missed)
                continue
            started = time.monotonic()
            try:
                out = self.functions[e.function](self.context) or {}
                code, detail = str(out.get("code", "ok")), str(out.get("detail", ""))
                retry = out.get("retry_s")
                if isinstance(retry, int) and not isinstance(retry, bool) and 30 <= retry <= 3600:
                    nxt = min(nxt, now + retry)
            except Exception as ex:  # a job never takes the core down
                code, detail = "error", type(ex).__name__
                if self.on_error is not None:
                    try:
                        self.on_error(e, ex)
                    except Exception:
                        pass
            ms = int((time.monotonic() - started) * 1000)
            self.conn.execute("UPDATE schedule_state SET next_due = ?, last_run = ?, runs = runs + 1, "
                              "failures = failures + ?, total_ms = total_ms + ?, last_outcome = ? WHERE job = ?",
                              (nxt, now, 0 if code == "ok" else 1, ms, code, e.name))
            self.log("job_run", e.name, "scheduler", code=code, detail=detail, duration_ms=ms, count=missed)
            ran.append(e.name)
        return ran
