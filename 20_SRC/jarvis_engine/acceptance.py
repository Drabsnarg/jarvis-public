"""CJ's deployed-host acceptance fixture (audit S4B-05; D24 Step 4 item 2, go-live gate (f)).

The registry ships one approved, pinned service, "acceptance-fixture"
(jarvis_services/acceptance_fixture.py): autostart false, the normal restart policy, and it does
nothing but write a heartbeat file in its own data folder. Only CJ drives it, with

  jarvis acceptance start-fixture | stop-fixture | kill-fixture

The command only RECORDS a request (engine_state "acceptance:request" = "<action>|<unix time>") and
an action-log row "run request_<action>" as cj_cli. The running core takes the request at its next
tick (apply()), and acts through its own paths only:
- start: supervisor.start (the fixed launcher, pin recomputed; refused and logged while paused,
  failed or held);
- stop:  a supervised stop (stdin closed, then the whole process tree); it stays stopped;
- kill:  the core ends the process it holds (its Job Object), as if it had crashed: logged
  "stop acceptance_kill", then the supervisor's normal detection, restart with backoff, the WARN
  "restarted" alert, and past max_restarts the CRITICAL "gave up" alert and a suggested fix.
A request older than MAX_AGE_S (the core was not running) is refused, never acted on later.
Nothing here starts a program itself, and no other service can be named.
"""
FIXTURE = "acceptance-fixture"
ACTIONS = ("start", "stop", "kill")
KEY = "acceptance:request"
MAX_AGE_S = 120


def request(conn, log, action, wall):
    """CJ's request (the CLI). Replaces any older request that was not taken yet."""
    if action not in ACTIONS:
        raise ValueError("unknown acceptance action")
    conn.execute("INSERT INTO engine_state (key, value, ts) VALUES (?, ?, datetime('now')) ON CONFLICT(key) DO UPDATE "
                 "SET value = excluded.value, ts = excluded.ts", (KEY, "%s|%d" % (action, int(wall))))
    log.write("run", FIXTURE, "cj_cli", code="request_" + action)


def take(conn, wall):
    """The pending request as (action, age in s), removed so it is acted on once; None if none.
    A malformed one is returned as ("invalid", None)."""
    row = conn.execute("SELECT value FROM engine_state WHERE key = ?", (KEY,)).fetchone()
    if row is None:
        return None
    conn.execute("DELETE FROM engine_state WHERE key = ?", (KEY,))
    try:
        action, at = str(row[0]).split("|")
        return (action if action in ACTIONS else "invalid"), wall - int(at)
    except ValueError:
        return "invalid", None


def apply(core):
    """Called by the core at each tick: act on CJ's pending request, if any."""
    req = take(core.conn, core.wall())
    if req is None:
        return
    action, age = req
    node = core.sup.nodes.get(FIXTURE)
    if node is None or node.entry.autostart:
        core.log("refuse", "jarvis", "core", code="acceptance_unregistered")
        return
    if action == "invalid" or age is None:
        core.log("refuse", FIXTURE, "core", code="acceptance_invalid")
        return
    if age > MAX_AGE_S or age < -MAX_AGE_S:
        core.log("refuse", FIXTURE, "core", code="acceptance_stale", detail="age_s=%d" % age)
        return
    if action == "start":
        core.sup.start(FIXTURE, "cj_cli", "acceptance")
    elif action == "stop":
        if node.state not in ("running", "backoff"):
            core.log("refuse", FIXTURE, "core", code="acceptance_not_running", detail="state=" + node.state)
            return
        core.sup.stop(FIXTURE, "cj_cli", "acceptance", then="stopped")
    else:  # kill: as if it crashed; the supervisor's own poll sees the exit
        run = node.run
        if node.state != "running" or run is None:
            core.log("refuse", FIXTURE, "core", code="acceptance_not_running", detail="state=" + node.state)
            return
        core.log("stop", FIXTURE, "cj_cli", code="acceptance_kill", detail="pid=%d" % run.pid)
        if run.job is not None:
            run.job.terminate()
        else:
            run.proc.kill()
