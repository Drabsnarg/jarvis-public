"""The core's agent work (D48): CJ's queued tasks and the agents' schedules.

Each tick (apply):
1. once at start, a task left "running" by an earlier core is marked failed ("interrupted");
2. schedules: an agent on "every N minutes" or "daily at HH:MM" gets its scheduled task queued when
   it is due, never while it is killed or paused, inside its quiet hours, or while one of its tasks
   is already queued or running (a missed slot is not caught up twice);
3. when the agents' worker is free, the next queued task (CJ's "run now" first) runs there, on its
   own DB connection, so a slow model never holds the tick. The run is agents.run with the core's
   one wrapper engine and a grants.Context whose outside effects are the core's wired ones
   (core.agent_fetch, core.label_of, the alert router). Quiet hours hold back every task but CJ's
   "run now". Without a wrapper engine (tests, the demo) a task is refused with a plain reason.
Nothing here sends or fetches by itself; a pause or the kill switch is checked inside the run.
"""
import datetime as dt

from . import actionlog, agents, alerts, grants, worker

NAME = "agents"


def _now(core):
    from . import availability
    return availability.local(core.conn,core.wall())


LOCAL_RETRY_S = 30  # v1.1.22 item 4 (D117): was 300

def setup(core):
    core.agent_worker = worker.Worker(NAME, core.store.open)
    # F1 (D108): a planned run left "running" resumes from its record unless a changing step was in flight
    from . import task_record
    for (tid,) in core.conn.execute("SELECT id FROM agent_task WHERE state = 'running'").fetchall():
        if not task_record.exists(core.conn, tid):
            continue
        rec = task_record.record(core.conn, tid)
        if rec is not None and rec["mode"] == "incremental" and rec["agent"] == "research-helper":
            # v1.1.35 (D152): a research run's record only traces its sub-agent; the run is read-only and restarts from
            # scratch, so an interrupted one fails as "interrupted" (below), as before v1.1.35
            task_record.set_state(core.conn, tid, "failed")
            continue
        # r6 (ultrareview 10): the root agent's own rows decide; a child's leftover row never fails
        # the task by itself (a child change in flight leaves the parent's manage step running too)
        r = task_record.first_unfinished([x for x in task_record.steps(core.conn, tid)
                                          if rec is None or x["agent"] == rec["agent"]])
        if r is not None and r["state"] == "running" and r["tool"] != "answer" and not task_record.read_only(r["tool"], r["op"]):
            task_record.finish_step(core.conn, tid, r["step_no"], False, {"ok": False, "why": "interrupted_change"},
                                    state="uncertain")
            task_record.set_state(core.conn, tid, "failed")
            core.conn.execute("UPDATE agent_task SET state = 'failed', why = 'uncertain_tool_completion' WHERE id = ?", (tid,))
        else:
            task_record.set_state(core.conn, tid, "waiting")
            core.conn.execute("UPDATE agent_task SET state = 'queued', why = 'resumed_after_restart', finished_ts = NULL "
                              "WHERE id = ?", (tid,))
    n = core.conn.execute("UPDATE agent_task SET state = 'failed', why = 'interrupted', finished_ts = ? "
                          "WHERE state = 'running'", (_now(core).isoformat(timespec="seconds"),)).rowcount
    if n:
        core.log("run", "jarvis", "core", code="agent_tasks_interrupted", count=n)


def _due(conn, spec, now):
    sch = spec.get("schedule") or {}
    if sch.get("kind") not in ("interval", "daily"):
        return False
    # a task the event loop started (event_task) is not a schedule run (F2 skeleton)
    last = conn.execute("SELECT ts FROM agent_task WHERE agent = ? AND source = 'schedule' AND id NOT IN "
                        "(SELECT task_id FROM event_task) ORDER BY id DESC LIMIT 1", (spec["name"],)).fetchone()
    last = dt.datetime.fromisoformat(last[0]) if last else None
    if sch["kind"] == "interval":
        return last is None or now - last >= dt.timedelta(minutes=sch["minutes"])
    h, m = map(int, sch["at"].split(":"))
    slot = now.replace(hour=h, minute=m, second=0, microsecond=0)
    return now >= slot and (last is None or last < slot)


def schedule(core, now):
    ah = agents.Home(core.home, core.allowed_base, core.resolver)
    log = actionlog.ActionLog(core.conn, core.tree.nodes())
    for name in agents.names(core.conn):
        try:
            spec = agents.get(core.conn, ah, name)
        except Exception:
            continue
        if not _due(core.conn, spec, now) or agents.stopped(core.conn, name) or agents.in_quiet(spec, now, core.conn):
            continue
        from . import gmail_auth  # v1.1.26 item 1: Gmail authorization failed: wait for an auth check, call nothing
        if gmail_auth.agent_paused(core.conn, name):
            continue
        busy = core.conn.execute("SELECT 1 FROM agent_task WHERE agent = ? AND state IN ('queued', 'running')",
                                 (name,)).fetchone()
        if busy:
            continue
        from . import permissions  # F0 (D107): a scheduled task is queued only through the one layer
        if not permissions.check(core.conn, "scheduler", "enqueue_task", actor="scheduler", log=log):
            continue
        agents.task_create(core.conn, log, name, spec["schedule"]["task"], "schedule", "scheduler", now=now)


def _context(core, conn):
    log = actionlog.ActionLog(conn, core.tree.nodes())
    return grants.Context(conn=conn, log=log, actor="core", home=core.home, allowed_base=core.allowed_base,
                          resolver=core.resolver, fetch=core.agent_fetch, label_of=core.label_of,
                          gmail=getattr(core, "gmail", None),
                          raise_alert=lambda node, code, level, tried: alerts.raise_alert(
                              conn, log, node, code, level, tried=tried, dedupe_min=0),
                          now=lambda: dt.datetime.now(dt.timezone.utc))


def run_task(core, conn, task):
    """One queued task on the agents' worker (its own connection). v1.1.29 (D140 fix B): a forced-brain failure
    inside this attempt is held (wrapper.defer_forced_alerts) and alerts only if the attempt ends the task."""
    from . import wrapper
    held = []
    try:
        with wrapper.defer_forced_alerts() as held:
            _run_task(core, conn, task)
    except Exception as ex:
        # No exception text: it may contain private paths or model arguments.
        agents.task_state(conn, task["id"], "failed", why="error_" + type(ex).__name__)
        actionlog.ActionLog(conn, core.tree.nodes()).write(
            "run", "jarvis", "core", code="agent_task_failed", detail=type(ex).__name__, count=task["id"])
    _final_alert(core, conn, task, held)


FINAL_STATES = ("failed", "refused")  # no retry follows either; "queued" means the runner tries again


def _final_alert(core, conn, task, held):
    """v1.1.29 (D140 fix B): CJ is alerted when the task finally fails, never for an attempt the runner retries or a
    task that succeeds on retry. The failed attempts stay in agent_job_attempt, the action log and call_log."""
    if not held:
        return
    row = conn.execute("SELECT state FROM agent_task WHERE id=?", (task["id"],)).fetchone()
    if not row or row[0] not in FINAL_STATES:
        return
    cfg = getattr(getattr(core, "models_engine", None), "cfg", None)
    dedupe = getattr(getattr(cfg, "alerts", None), "dedupe_min", 15)
    alerts.raise_alert(conn, actionlog.ActionLog(conn, ()), "jarvis", "brain_forced_failed", "warn",
                       tried=held[-1], dedupe_min=dedupe if isinstance(dedupe, int) else 15)


def _run_task(core, conn, task):
    ctx = _context(core, conn)
    ctx.task_id=task['id']
    ctx.observes_quiet=not task['priority'];ctx.work_clock=core.wall
    ctx.should_stop=getattr(getattr(core,'agent_worker',None),'stopping',lambda:False)
    ah = agents.Home(core.home, core.allowed_base, core.resolver)
    from . import agent_management
    delegated = agent_management.delegation(conn,task['id'])
    if delegated:
        ctx.delegation_task=task['id']
        if not agent_management.check_job(conn,task['id']):
            agents.task_state(conn,task['id'],'cancelled',why='delegation_revoked')
            return
        parent=agents.get(conn,ah,delegated['parent'])
        ctx.tagged.append(parent['data_class'])
    if core.models_engine is None:
        agents.task_state(conn, task["id"], "refused", why="no_ai_engine")
        ctx.log.write("run", "jarvis", "core", code="agent_refused", detail="name=%s,why=no_ai_engine" % task["agent"])
        return
    recover=getattr(core.models_engine,'recover',None)
    if recover is not None:recover()  # clear abandoned local admission rows after an interrupted core
    try:
        r = agents.run(conn, ctx.log, ah, task["agent"], task["text"], core.models_engine, "core", tools=ctx, planned=True)
    except agents.AgentRefused as ex:
        agents.task_state(conn, task["id"], "failed" if ex.code in ('uncertain_tool_completion','checkpoint_configuration_changed') else 'refused', why=ex.code)
        return
    if ctx.should_stop() and not r['ok']:r=dict(r,reason='waiting_shutdown',ok=False)
    if r['reason'] in ('uncertain_tool_completion','step_check_failed','run_step_ceiling'):  # F1: the record says so; a retry changes nothing
        agents.task_state(conn,task['id'],'failed',why=r['reason'],result=r['result'],steps=r['steps'])
        return
    if r["ok"]:
        state = "done"
    elif r["reason"] in ("stopped_during_run", "paused_during_run", "killed_during_run"):
        state = "dropped"
    elif r["reason"] in ("paused", "killed", "cap", "no_ai_grant", "no_lane", "ai_budget") or \
            str(r["reason"]).startswith("refused_") or str(r["reason"]).startswith("ai_"):
        state = "refused"
    else:
        state = "failed"
    settle(conn,ctx.log,task,r,state,core.wall())


PLAN_REFUSED_TWICE = ("Stopped retrying: the AI's plan was refused twice for the same reason (%s). No tool ran; "
                      "no daily run was used.")


def _attempt_reason(result):
    """The attempt row's reason; a refused plan also keeps its code-written fault (never model text)."""
    reason = str(result['reason'])
    if reason == 'no_valid_plan' and result.get('detail'):
        return reason + ': ' + str(result['detail'])[:120]
    return reason


def _same_plan_refusal(conn, task_id, result):
    """True when the attempt just recorded and the one before it are the same plan refusal (Fix 2)."""
    rows = conn.execute('SELECT reason FROM agent_job_attempt WHERE task_id=? ORDER BY id DESC LIMIT 2', (task_id,)).fetchall()
    return len(rows) == 2 and rows[0][0] == rows[1][0] == _attempt_reason(result)


def settle(conn,log,task,result,state,epoch):
    """Retry only a failed model-only attempt. Once tools ran, completion may be uncertain."""
    steps=result.get('steps',0);reason=str(result['reason'])
    conn.execute('INSERT INTO agent_job_attempt(task_id,ts,reason,steps) VALUES (?,?,?,?)',(task['id'],epoch,_attempt_reason(result),steps))
    conn.execute('INSERT OR IGNORE INTO agent_job_retry(task_id) VALUES (?)',(task['id'],))
    from . import job_checkpoint, planner, task_record
    # F1 (D108): a planned run waiting on its provider (cap, 429, D106 fallback) resumes from its record
    safe=not steps or job_checkpoint.safe(conn,task['id']) or planner.resumable(conn,task['id'])
    if agents.task_cancelled(conn,task['id']):
        state='cancelled';reason='cancelled'
    elif reason == task_record.FIXED_MAIL_ONLY:
        state = "refused"
    elif str(reason).startswith(('spam_breaker','runaway')):
        state='refused'  # v1.1.22 (D117): code paused the agent; the task ends with the plain reason, never retried
    elif state!='done' and agents.stopped(conn,task['agent'])=='paused' and safe:
        state='queued';reason='waiting_paused'
    elif reason in ('waiting_quiet','waiting_shutdown') and safe:
        state='queued'
    elif reason=='local_busy' and safe:
        state='queued';reason='waiting_local'
        # v1.1.22 item 4: the local model is free again in seconds (agents yield to chat), so retry soon
        conn.execute('UPDATE agent_job_retry SET not_before=? WHERE task_id=?',(epoch+LOCAL_RETRY_S,task['id']))
    elif state=='failed' and reason=='no_valid_plan' and _same_plan_refusal(conn,task['id'],result):
        # v1.1.21 Fix 2 (D116): the second identical plan refusal stops the retries, with a plain reason
        state='refused';reason=PLAN_REFUSED_TWICE%str(result.get('detail') or 'no valid plan')[:90]
    elif state=='failed' and safe:
        conn.execute('UPDATE agent_job_retry SET attempts=attempts+1,not_before=? WHERE task_id=?',(epoch+300,task['id']))
        n=conn.execute('SELECT attempts FROM agent_job_retry WHERE task_id=?',(task['id'],)).fetchone()[0]
        if n<6:state='queued';reason='retry_wait:'+reason
    log.write('run','jarvis','core',code='agent_job_attempt',detail=reason[:80],count=task['id'])
    agents.task_state(conn,task['id'],state,why=reason,result=result['result'],steps=steps)
    if state=='queued':conn.execute('UPDATE agent_task SET finished_ts=NULL WHERE id=?',(task['id'],))


MAIL_WATCH_EVERY_S = 30


def _mail_watch(core, now):
    """v1.1.20 (D57/D58/D103): release the inbox-watcher's quiet-hours digest and repeat urgent mail
    notices. Local notifications only; it reads no mail. At most every 30 seconds."""
    from . import mail_watch
    import time
    t = time.monotonic()
    if t - getattr(core, "_mail_watch_last", -MAIL_WATCH_EVERY_S) < MAIL_WATCH_EVERY_S:
        return
    core._mail_watch_last = t
    # F2 skeleton: the inbox-watcher's pass is the event loop's first consumer (same throttle, same isolation)
    from . import event_loop

    def inbox_watcher(conn, when):
        try:
            mail_watch.tick(conn, when)
        except Exception as ex:  # the notification pass never stops the agents' tick
            core.log("run", "jarvis", "core", code="mailwatch_tick_error", detail=type(ex).__name__)
    try:
        tree = getattr(core, "tree", None)
        nodes = tree.nodes() if tree is not None else ["jarvis"]
        event_loop.tick(core.conn, actionlog.ActionLog(core.conn, nodes), now, consumers=(inbox_watcher,))
    except Exception as ex:
        core.log("run", "jarvis", "core", code="event_loop_error", detail=type(ex).__name__)


def apply(core):
    if getattr(core, "agent_worker", None) is None:
        return
    now = _now(core)
    schedule(core, now)
    _mail_watch(core, now)
    w = core.agent_worker
    lost = w.take_error()
    if lost:
        core.log("run", "jarvis", "core", code="agent_worker_error", detail=lost[:120])
    if w.busy():
        return
    active = getattr(core, "agent_active_task", None)
    if active is not None:
        t = agents.get_task(core.conn, active)
        if t and t["state"] == "running":
            agents.task_state(core.conn, active, "failed", why="worker_" + (lost or "incomplete"))
        core.agent_active_task = None
    task = _next_eligible(core, now)
    if task is None:
        return
    # Another core must not claim the same queue concurrently. Default is globally serial.
    core.conn.execute('BEGIN IMMEDIATE')
    try:
        if core.conn.execute("SELECT 1 FROM agent_task WHERE state='running' LIMIT 1").fetchone():
            core.conn.execute('ROLLBACK')
            return
        task = _next_eligible(core,now)
        if task is None:
            core.conn.execute('ROLLBACK')
            return
        agents.task_state(core.conn,task['id'],'running')
        core.conn.execute('COMMIT')
    except BaseException:
        core.conn.execute('ROLLBACK')
        raise
    core.agent_active_task = task["id"]
    try:
        accepted = w.submit(lambda conn, t=task: run_task(core, conn, t))
    except Exception as ex:
        accepted = False
        why = "submit_" + type(ex).__name__
    else:
        why = "submit_" + (getattr(w, "refused", None) or "refused")
    if not accepted:
        agents.task_state(core.conn, task["id"], "failed", why=why)
        core.agent_active_task = None


def _next_eligible(core, now):
    """Keep priority/age ordering among eligible tasks; one agent's hold is local to it."""
    ah = agents.Home(core.home, core.allowed_base, core.resolver)
    rows = core.conn.execute("SELECT id FROM agent_task WHERE state = 'queued' ORDER BY priority DESC, id").fetchall()
    for (task_id,) in rows:
        retry=core.conn.execute('SELECT not_before FROM agent_job_retry WHERE task_id=?',(task_id,)).fetchone()
        if retry and now.timestamp()<retry[0]:continue
        task = agents.get_task(core.conn, task_id)
        if agents.stopped(core.conn,task['agent']):
            continue
        try:
            spec = agents.get(core.conn, ah, task["agent"])
        except Exception:
            agents.task_state(core.conn, task_id, "refused", why="unknown")
            continue
        if task["priority"] or not agents.in_quiet(spec, now, core.conn):
            return task
    return None
