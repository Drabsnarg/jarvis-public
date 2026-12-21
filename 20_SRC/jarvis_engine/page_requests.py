"""CJ's one-off asks from the dashboard (D47): "back up now" and "send a test alert".

The dashboard never sends or backs up anything itself (D17, D21): it writes CJ's durable request
here (engine_state "request:<what>", actor cj_gui, logged), and the core carries it out on its next
tick, once: a backup pass on the backup worker exactly as the nightly job runs it (logged as CJ's),
or one WARN "test_alert" through the normal alert router, which sends only to CJ's own channels
under the usual limits. A request made while Jarvis is paused waits until it is resumed (a pause
stops both), and a second request before the first ran is the same request.
"""
import datetime as dt

from . import control

WHATS = ("backup_now", "test_alert")
PREFIX = "request:"


def ask(conn, log, what, actor):
    if actor not in control.CJ_ACTORS:
        raise control.ControlRefused("not_cj")
    if what not in WHATS:
        raise control.ControlRefused("unknown")
    conn.execute("INSERT INTO engine_state (key, value, ts) VALUES (?, ?, datetime('now')) ON CONFLICT(key) DO UPDATE "
                 "SET value = excluded.value, ts = excluded.ts",
                 (PREFIX + what, "%s,%s" % (actor, dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"))))
    log.write("setting", "jarvis", actor, code="request_" + what)
    return what


def waiting(conn):
    return sorted(k[len(PREFIX):] for (k,) in conn.execute("SELECT key FROM engine_state WHERE key LIKE ?", (PREFIX + "%",))
                  if k[len(PREFIX):] in WHATS)


def apply(core):
    """Each tick: carry out what CJ asked for, once (never while Jarvis is paused)."""
    for what in waiting(core.conn):
        if control.engine_state(core.conn) != 'running' and what!='backup_now':continue
        actor = (core.conn.execute("SELECT value FROM engine_state WHERE key = ?", (PREFIX + what,)).fetchone()
                 or [""])[0].split(",")[0]
        actor = actor if actor in control.CJ_ACTORS else "cj_gui"
        core.conn.execute("DELETE FROM engine_state WHERE key = ?", (PREFIX + what,))
        if what == "test_alert":
            core.alog.raise_alert("jarvis", "test_alert", "warn", tried="asked_from_dashboard", dedupe_min=0)
            core.log("run", "jarvis", "core", code="test_alert_raised")
        elif what == "backup_now":
            from . import backup
            if core.backup is None:
                core.log("refuse", "jarvis", "core", code="backup_not_set_up")
                continue
            w = core.backup_worker
            if w is not None and w.busy():
                core.log("refuse", "jarvis", "core", code="backup_busy")
                continue
            if w is None:
                backup.backup_pass(core, core.conn, actor=actor)
            elif not w.submit(lambda conn, a=actor: backup.backup_pass(core, conn, actor=a)):
                core.log("refuse", "jarvis", "core", code="backup_not_started", detail="submit_" + (w.refused or "refused"))
                continue
            core.log("run", "jarvis", "core", code="backup_requested")
