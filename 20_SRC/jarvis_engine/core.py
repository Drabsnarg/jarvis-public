"""The Jarvis core process (STEP3_DESIGN section 1): it hosts the supervisor, the scheduler, the
action log and the policy, on one guarded DB connection, and runs a tick loop.

Each tick:
1. reads the durable pause / failed state (control.snapshot) and applies it: anything paused is
   stopped (gracefully, then the whole tree by force) and stays down; when CJ has resumed the
   engine or a node since the last tick, the core starts what that resume covers: the node itself
   and every descendant whose EFFECTIVE (inherited) pause has now cleared and that the pause had
   stopped (audit S3-2); a descendant's own pause, failed or held state is kept;
2. supervisor.poll(): exits detected, restarts with backoff (never while paused);
3. scheduler.run_due(): jobs that are due (pause-aware);
4. the tick time and any changed service state are written for the CLI and the GUI.
Outbound alert sends run on the dispatch worker (worker.py, its own DB connection), never on the
tick: the dispatch job waits for a pass at most dispatch_wait_s, so a slow channel cannot keep the
core from applying a pause or restarting a service (audit S4-02). Audit S4B-03: the heartbeat and
the digest run on workers of their own the same way, every real transport has a hard wall-clock
deadline (outbound.py), and after the jobs the tick reads the durable pause state again, so a pause
CJ records while the tick waited on a worker is applied by that same tick.
D31 (audit S4BR-01): at most cfg.outbound.max_workers outbound workers exist at once (outbound.py);
with all of them taken a send is refused at once ("busy") and stays queued, so the tick never
waits on a stuck network. Each tick looks at that cap: full for longer than stuck_warn_min, it
records ONE "network stuck" event (a "deliver" row and the engine_state the GUI's health tile
reads) and raises ONE WARN with the number of waiting sends; both are written at once, before any
send, since the WARN itself waits in the queue. A free place again: "network_ok" and cleared.
Nothing in the core resumes anything by itself: a resume is only ever CJ's durable write
(control.resume from the CLI or the GUI), which the core then acts on.
Step 5 (STEP5_DESIGN): at start the core writes every registry node's effective limits for the
node to read (team.write_limits); each tick team.apply starts or stops the prospecting team when CJ
switched it on or off, and ends a worker its manager reported hung (the supervisor then restarts it
as after a crash). A team service is never started while the team is off (team.may_start), and a
CJ resume of a node also closes that node's open suggested-fix tasks, once, whether its process is
running, paused or failed (audit A1-03: control.resume_requests), without restarting a running one.
D33 part 2: the active profile (profiles.py) narrows which autostart services start, and its
offline switch is set on outbound.py before the first job and at every tick.
"""
import datetime as dt
import re
import threading
import types
import time
from collections import deque

from . import (acceptance, actionlog, agent_work, alerts, approvals, backup, chat, config, control, dashboard, dataroot,
               db, digest,
               heartbeat, launcher, outbound, page_requests, profiles, research, scheduler, selfcheck, supervisor, tasks,
               team, tree, worker)

JOB_FUNCTIONS = {"selfcheck": selfcheck.run,  # the core's fixed job table (registry jobs name these)
                 "alert_dispatch": alerts.dispatch_job,
                 "heartbeat": heartbeat.heartbeat_job,
                 "digest": digest.digest_job,
                 "backup": backup.backup_job}  # D30: the nightly encrypted backup

# Diagnostic copies only; the append-only SQLite action log retains every event.
RECORDED_EVENT_LIMIT = 1024
WORKERS_CLOSE_S = 10.0  # D176: one limit for all workers together at shutdown (it was 10 s for each of nine)


class RecentEvents:
    """The newest diagnostic copies. Workers append while any thread reads, and iterating a live
    deque raises RuntimeError then (L2), so every read works on a copy taken under the lock."""

    def __init__(self, limit):
        self._lock = threading.Lock()
        self._items = deque(maxlen=limit)

    def append(self, event):
        with self._lock:
            self._items.append(event)

    def snapshot(self):
        with self._lock:
            return list(self._items)

    def __iter__(self):
        return iter(self.snapshot())

    def __len__(self):
        with self._lock:
            return len(self._items)


class Core:
    def __init__(self, home, reg, allowed_base=dataroot.ALLOWED_BASE, resolver=None, clock=time.monotonic,
                 launch=launcher.launch, grace_s=5.0, backoff_base_s=1.0, backoff_max_s=60.0, events=None,
                 jobs=None, wall=time.time, cfg=None, alert_path_ready=None, channels=None, release=None, backup=None,
                 connectors=None, models_lister=None, models_engine=None, agent_fetch=None, label_of=None, gmail=None,
                 calendar=None):
        self.home, self.reg, self.allowed_base, self.resolver = home, reg, allowed_base, resolver
        self.release = release  # the verified release tag this core runs from (None in tests and the demo)
        self.clock, self.launch, self.grace_s, self.wall = clock, launch, grace_s, wall
        self.jobs = dict(JOB_FUNCTIONS if jobs is None else jobs)
        self.alert_path_ready = alert_path_ready  # None = not built (no heartbeat is ever sent then)
        self.channels = channels  # Step 4 alert channels (channels.py); fakes in tests, real ones only from production.py
        if alert_path_ready is None and channels is not None:
            self.alert_path_ready = lambda: alerts.path_ready(self.channels, self.conn)
        self.tick_s, self.tick_gap, self._last_tick = 1.0, 0.0, None
        self._status_seen = {}
        self.sched = None
        self.backoff = (backoff_base_s, backoff_max_s)
        self.recorded = RecentEvents(RECORDED_EVENT_LIMIT)
        self.events = events
        self.conn = None
        self.alog = None
        self.sup = None
        self._prev = None
        self._eff_prev = None  # each service's effective pause at the last tick (S3-2)
        self.names = list(reg.entries)
        self.cfg = cfg if cfg is not None else config.load()
        self.tree = tree.Tree(self.cfg, reg)
        self.backup = backup  # D30 backup.Wiring (key reader, pinned cipher tool); None = no backup possible
        self.run_rec = None  # D176: this run's id, pid and start time, written at start() so it can be asked to stop
        self.stop_requested = False  # D176: this run was asked to stop from outside (stopping.stop)
        self.connectors = connectors  # D33 part 8: read-only digest connectors (None = not connected, as shipped)
        self.project_dispatcher = None
        self.backup_worker = None  # made at start(); the backup pass runs there
        self.dispatch_worker = None  # made at start(); the alert sends run there (S4-02)
        self.heartbeat_worker = None  # made at start(); the watchdog ping runs there (S4B-03)
        self.digest_worker = None  # made at start(); the morning email runs there (S4B-03)
        self.dispatch_wait_s = 2.0  # how long the tick waits for any worker's pass
        self.dispatch_unreported = False
        self._full_since = None  # D31: when the outbound cap was last seen becoming full (self.clock)
        self._stuck = False
        self.team_on = None  # Step 5: the team switch as last applied (None = not yet)
        self.profile_on = None  # D33 part 2: the profile as last applied (None = not yet)
        # D38: the installed-model list from Ollama (production.local_model_lister; None = never asked,
        # as in tests and the demo). Asked about once a minute, only while CJ's local switch is on, on
        # its own short thread so a slow Ollama never holds the tick.
        self.models_lister = models_lister
        # D48/D49: the one wrapper engine for CJ's agents (and Jarvis Chat), the agents' public-page
        # fetch and the drive-label reader; all None in tests and the demo unless a fake is passed,
        # the real ones only from production.py (cli.cmd_core)
        self.models_engine, self.agent_fetch, self.label_of = models_engine, agent_fetch, label_of
        # Gmail workflow access (gmail_workflows.GmailAccess) for Chat and granted agents; None in
        # tests and the demo unless a fake is passed, the real one only from production.py
        self.gmail = gmail
        # Calendar access (google_calendar.CalendarAccess) for Chat; same injection rule
        self.calendar = calendar
        self.agent_worker = None
        self.chat_worker = None  # D48: Jarvis Chat's answers run there
        self.research_watch_worker = None  # read-only public watchlists, one bounded pass at a time
        self.mail_rules_worker = None  # D159: CJ's confirmed mail rules, one bounded pass at a time, off the tick thread
        self.trusted_send_worker = None  # v1.1.42 (D169): due trusted-list sends, one pass at a time, off the tick thread
        self._mail_rules_next = None  # the clock time of the next pass (None = not yet planned)
        self._mail_rules_gap = None  # seconds between passes; doubles after a Gmail failure
        self._mail_rules_runs = 0  # worker passes already judged for backoff
        self.models_every_s = 60.0
        self._models_at = None
        self._models_thread = None

    # ------------------------------------------------------------ action log (D15)
    def log(self, kind, node, actor, **fields):
        self.recorded.append(dict(fields, kind=kind, node=node, actor=actor))
        if self.alog is not None:
            self.alog.write(kind, node, actor, **fields)
        if self.events:
            self.events(kind, node, actor, **fields)

    def logger_for(self, conn):
        """log(kind, node, actor, **fields) for a worker's pass: rows go through ITS connection
        (SQLite connections belong to one thread) and into the same in-memory record as log()."""
        alog = actionlog.ActionLog(conn, self.tree.nodes())

        def log(kind, node, actor, **fields):
            self.recorded.append(dict(fields, kind=kind, node=node, actor=actor))
            alog.write(kind, node, actor, **fields)
        return log

    def workers(self):
        return [w for w in (self.dispatch_worker, self.backup_worker, self.heartbeat_worker, self.digest_worker,
                            self.agent_worker, self.chat_worker, self.research_watch_worker, self.mail_rules_worker,
                            self.trusted_send_worker) if w is not None]

    def _report_lost_passes(self):
        """A pass that ended in an exception it could not log itself: for the backup, its failed
        row and WARN alert (S4B-04); for the heartbeat or digest, one job_run row "error" for that
        job (S4B-03). The dispatch job reports its own."""
        err = self.backup_worker.take_error() if self.backup_worker is not None else None
        if err:
            backup.report_lost(self, self.conn, err)
        for w, function in ((self.heartbeat_worker, "heartbeat"), (self.digest_worker, "digest")):
            err = w.take_error() if w is not None else None
            if err:
                name = ([e.name for e in self.reg.jobs() if e.function == function] or ["jarvis"])[0]
                self.log("job_run", name, "scheduler", code="error", detail="worker:" + err)

    def _hold(self, name, action, reason, fingerprint):
        """D21: a launch that needs CJ's approval is held (Step 5's queue is absent), never run."""
        if not fingerprint and name not in self.reg.entries and re.fullmatch(r"[a-z][a-z0-9-]{0,31}", str(name)):
            fingerprint = "name=" + name  # an unregistered name is kept only if it is a plain label
        approvals.require(self.conn, self.alog, name, action, reason, fingerprint)

    def request_action(self, node, action, reason="needs_approval"):
        """Any other action D21 puts behind per-action approval: held and logged, never performed."""
        return approvals.require(self.conn, self.alog, node, action, reason)

    def _job_error(self, entry, exc):
        if entry.function == "selfcheck":
            selfcheck.job_failed(self, exc)

    def _on_restarting(self, name, rc):
        """A helper stopped without being asked and will be restarted: one WARN email per dedupe window."""
        self.alog.raise_alert(name, "service_restarted", "warn", tried="restarted_after_backoff",
                              dedupe_min=self.cfg.alerts.dedupe_min)

    def _on_failed(self, name, code):
        control.set_failed(self.conn, name)
        n, window = self.sup.restarts_in_window(name)  # S4-10: the real count, stored on the alert
        entry = self.reg.entries.get(name)
        level = "warn" if getattr(entry, "optional", False) else "critical"  # D37: an optional helper never pages CJ
        alert_id = self.alog.raise_alert(name, code, level, tried="restarts=%d,window_s=%d" % (n, window),
                                         dedupe_min=self.cfg.alerts.dedupe_min)
        tasks.propose_fix(self.conn, self.alog, name, alert_id, code)  # D23: a written suggestion, never a change

    # ------------------------------------------------------------ tree (D18, D21 inheritance)
    def ancestors(self, name):
        """The registry nodes above `name` (each can be paused on its own; agents pause with "all")."""
        return [a for a in self.tree.ancestors(name) if a in self.reg.entries]

    def is_paused(self, name):
        return control.paused(self.conn, name, self.ancestors(name))

    def fs_write_for(self, entry):
        return sorted(self.tree.effective(entry.name).fs_write - {tree.ALL})

    def request_limit(self, name, field, value, actor="service"):
        """A node asks for a new limit: only narrowing is granted; a widening is refused and logged."""
        granted, _ = self.tree.request(name, field, value)
        if not granted:
            self.log("policy_denial", name, actor, code="widen_" + field)
        return granted

    def _log_widenings(self):
        for name in self.reg.entries:
            for field, _declared, kept in self.tree.widenings(name):
                self.log("policy_denial", name, "core", code="widen_" + field, detail="kept=" + str(kept))

    # ------------------------------------------------------------ life cycle
    def start(self):
        outbound.configure(self.cfg.outbound.max_workers)  # D31
        self.store = db.Store(self.home, self.allowed_base, self.resolver)
        self.conn = self.store.open()
        self.alog = actionlog.ActionLog(self.conn, self.tree.nodes())
        self._record_run()  # D176: before anything slow, so a stop can be asked while Jarvis is still starting
        alerts.clear_network_stuck(self.conn)  # a report left by an earlier run: its workers ended with it
        self.dispatch_worker = worker.Worker("alert-dispatch", self.store.open)
        self.backup_worker = worker.Worker("backup", self.store.open)
        self.heartbeat_worker = worker.Worker("heartbeat", self.store.open)
        self.digest_worker = worker.Worker("digest", self.store.open)
        self.research_watch_worker = worker.Worker("research-watch", self.store.open)
        self.mail_rules_worker = worker.Worker("mail-rules", self.store.open)
        self.trusted_send_worker = worker.Worker("trusted-send", self.store.open)
        try:  # v1.1.42 (plan audit r2 M1): a send cut off by the last stop is uncertain, never resent
            from . import trusted_send
            trusted_send.recover(self.conn, self.alog)
        except Exception as ex:
            self.log("run", "jarvis", "core", code="trusted_send_recover_error", detail=type(ex).__name__)
        agent_work.setup(self)  # D48: CJ's agents' tasks run on a worker of their own
        chat.setup(self)  # D48: Jarvis Chat answers on a worker of its own
        watcher=self.reg.entries.get('aitools-watcher')
        from . import release_policy
        if release_policy.INTEGRATION_PREVIEWS and watcher and '--root' in watcher.args:
            from . import project_dispatch, project_process
            def volume_label(path):
                volume=dataroot.WindowsVolumes().volume_of(path)
                return volume.label if volume else ''
            project_root=watcher.args[watcher.args.index('--root')+1]
            self.project_dispatcher=project_dispatch.Dispatcher(project_root,volume_label,
                lambda p,ident: project_process.launch(self.home,self.allowed_base,self.resolver,p,ident),clock=self.wall)
            self.project_dispatcher.recover(self.conn)
        home = dataroot.check(self.home, self.allowed_base, self.resolver)
        self.sup = supervisor.Supervisor(self.reg, home, self.allowed_base, events=self.log, clock=self.clock,
                                         launch=self.launch, grace_s=self.grace_s, backoff_base_s=self.backoff[0],
                                         backoff_max_s=self.backoff[1], is_paused=self.is_paused,
                                         on_failed=self._on_failed, hold=self._hold, fs_write_for=self.fs_write_for,
                                         on_restarting=self._on_restarting)
        self.sched = scheduler.Scheduler(self.conn, self.reg, self.jobs, self.log, self.is_paused, wall=self.wall,
                                         context=self, on_error=self._job_error)
        self.log("core_start", "jarvis", "core", code=control.engine_state(self.conn),
                 detail=("release=" + self.release) if self.release else "")
        self._log_widenings()
        approvals.close_superseded(self.conn, self.alog, self.reg)  # v1.1.22 item 5: held rows for replaced programs
        team.write_limits(self.conn, self.tree, self.reg)  # Step 5: each node reads its own effective limits
        self._prev = control.snapshot(self.conn, self.names)
        self._eff_prev = self._effective_paused()
        for name, node in self.sup.nodes.items():
            if self._prev["failed"][name]:
                node.state = "failed"  # durable: it stays down until CJ resumes it
        for name, why in sorted((self.reg.load_problems or {}).items()):  # checked when the registry loaded (S3-1)
            if name in self.sup.nodes and self.sup.nodes[name].state != "failed":
                self.sup.refuse_held(self.sup.nodes[name], why, "core", detail="at=load")
        profiles.apply(self)  # D33 part 2: the outbound switch for the active profile, before anything starts
        for name, node in self.sup.nodes.items():
            if node.entry.autostart:
                if node.state == "failed":
                    self.log("refuse", name, "core", code="failed")
                elif not profiles.autostart_allowed(self.conn, name):
                    self.log("refuse", name, "core", code="profile", detail="name=" + profiles.current(self.conn))
                else:
                    self.sup.start(name, "core", "core_start")  # refused and logged if paused
        return self

    def _record_run(self):
        try:
            from . import stopping
            rec = stopping.new_run()
            stopping.write_run(self.conn, rec)
            self.run_rec = rec
        except Exception as ex:  # Jarvis still starts; it can then only be stopped the old way
            self.log("run", "jarvis", "core", code="core_run_error", detail=type(ex).__name__)
            try:  # an earlier run's record must not stay: with its old stop request it would read as "stopping"
                self.conn.execute("DELETE FROM engine_state WHERE key = 'core_run'")
            except Exception:
                pass  # trusted emails are then refused, never sent wrongly

    def _stop_asked(self):
        """D176: True once this very run was asked to stop. An unreadable answer is asked again at the next tick."""
        if not self.stop_requested and self.run_rec is not None and self.conn is not None:
            from . import stopping
            try:
                self.stop_requested = stopping.asked(self.conn, self.run_rec)
            except Exception:
                pass
        return self.stop_requested

    def _chat_report(self):
        try:
            from . import chat_report
            chat_report.report_pass(self.conn, self.alog)
        except Exception as ex:  # a report that cannot be written now is tried again on the next tick
            self.log("run", "jarvis", "core", code="chat_report_error", detail=type(ex).__name__)

    def tick(self):
        t = self.clock()
        self.tick_gap = 0.0 if self._last_tick is None else t - self._last_tick
        self._last_tick = t
        now = control.snapshot(self.conn, self.names)
        self._apply(self._prev, now)
        self._prev = now
        acceptance.apply(self)  # S4B-05: CJ's start/stop/kill request for the acceptance fixture, if any
        team.apply(self)  # Step 5: the team switched on or off by CJ; a hung worker reported by its manager
        profiles.apply(self)  # D33 part 2: offline-only before any job may send; a changed profile's services
        research.apply(self)  # D33 part 9: CJ's on-demand research request starts the agent
        dashboard.apply(self)  # D37: a running dashboard whose self-check beat stopped is ended (then restarted)
        page_requests.apply(self)  # D47: CJ's "back up now" or "send a test alert" from the dashboard, once
        agent_work.apply(self)  # D48: due schedules queued; the next queued agent task started on its worker
        chat.apply(self)  # D48: CJ's next chat message answered on the chat worker
        self._chat_report()  # D156 (B1): the one template reply for a chat-started task that ended (no model call)
        self._research_watchlists()
        self._mail_rules()
        self._trusted_sends()
        if self.project_dispatcher is not None:
            self.project_dispatcher.tick(self.conn,self.alog)
        self._refresh_models()  # D38: which models Ollama has, for the dashboard's AI brain settings
        self.sup.poll()
        self.sched.run_due()
        # S4B-03: a pause (or resume) CJ recorded while the jobs ran, for example while the tick
        # waited on a worker's slow send, is applied now rather than one tick later
        again = control.snapshot(self.conn, self.names)
        if again != self._prev:
            self._apply(self._prev, again)
            self._prev = again
        self._report_lost_passes()
        self._watch_outbound()
        self._write_status()

    def _refresh_models(self):
        if self.models_lister is None or (self._models_thread is not None and self._models_thread.is_alive()):
            return
        now = self.clock()
        if self._models_at is not None and now - self._models_at < self.models_every_s:
            return
        self._models_at = now
        from . import brain, local
        self._models_thread = threading.Thread(target=brain.models_job, args=(self.store, self.models_lister, local.on),
                                               name="ollama-models", daemon=True)
        self._models_thread.start()

    def _research_watchlists(self):
        """A due public watchlist runs off the core tick, once, without missed-run replay."""
        w = self.research_watch_worker
        if w is None or w.busy() or self.is_paused("jarvis"):
            return
        from . import research_desk
        now = dt.datetime.fromtimestamp(self.wall(), dt.timezone.utc).isoformat(timespec="seconds")
        try:
            due = self.conn.execute("SELECT 1 FROM research_watchlist WHERE enabled=1 AND next_due<=? LIMIT 1", (now,)).fetchone()
        except Exception:
            return
        if due:
            w.submit(lambda conn: research_desk.run_due_watchlist(conn, cancelled=w.stopping, clock=self.wall))

    def _mail_rules(self):
        """D159: CJ's confirmed mail rules (mail_rule_runner), as a core job of its own, off the tick thread, at most one
        pass at a time. This thread does LOCAL checks only: Gmail wired, Jarvis not paused, the interval, and
        mail_rule_runner.due() (switch on AND an active rule). With the switch off or no rule it never starts the worker and
        never touches Gmail. The pass itself re-checks every gate before its listing read and before each batch. The gap is
        INTERVAL_S, doubling after a Gmail failure (to BACKOFF_MAX_S) and reset by a clean pass; a restart repeats no move
        (the triage journal is the ledger)."""
        w = self.mail_rules_worker
        if w is None or self.gmail is None or w.busy():
            return
        from . import mail_rule_runner as mrr
        if self._mail_rules_gap is None:
            self._mail_rules_gap = mrr.INTERVAL_S
        if w.runs != self._mail_rules_runs:  # a pass finished since the last tick: judge it for backoff
            self._mail_rules_runs = w.runs
            bad = w.take_error() is not None or (isinstance(w.result, dict) and w.result.get("state") in mrr.FAIL_STATES)
            self._mail_rules_gap = min(self._mail_rules_gap * 2, mrr.BACKOFF_MAX_S) if bad else mrr.INTERVAL_S
            self._mail_rules_next = self.clock() + self._mail_rules_gap
        now = self.clock()
        if self._mail_rules_next is None:
            self._mail_rules_next = now + mrr.START_DELAY_S
        if now < self._mail_rules_next or self.is_paused("jarvis") or not mrr.due(self.conn):
            return
        self._mail_rules_next = now + self._mail_rules_gap
        gmail = self.gmail

        def one_pass(conn):
            record = self.logger_for(conn)  # rows through this worker's own connection, and into the core's record
            log = types.SimpleNamespace(write=lambda kind, node, actor, **fields: record(kind, node, actor, **fields))
            return mrr.job(conn, log, gmail, now=self.wall(), cancelled=w.stopping)
        w.submit(one_pass)

    def _trusted_sends(self):
        """v1.1.42 (D169): every tick, a due held trusted-list email is settled by trusted_send.release_due on its own
        worker (the send is a network call; the tick never waits on it). The tick reads the DB only. Pause is NOT a
        reason to skip: a row skipped while paused would send after a resume, long past its Undo window, so the pass
        runs and release_due refuses every due row while paused (no Gmail call). No Gmail wired: refused the same way.
        Stop (shutdown) ends the pass between rows (cancelled=w.stopping). Plan audit r4 M1: the pass runs while ANY row
        is held, due or not; its sweep refuses at once every held row whose re-check fails (no Gmail call). The primary
        path is the withdrawal itself (plan audit r5 M1: control.withdraws); this is the second line."""
        w = self.trusted_send_worker
        if w is None or w.busy():
            return
        from . import trusted_send
        try:
            if not trusted_send.pending(self.conn):  # plan audit r4 M1: any held row, due or not (the sweep)
                return
        except Exception:
            return  # an unreadable table is tried again next tick; nothing is sent
        gmail = self.gmail

        def pass_(conn):
            record = self.logger_for(conn)
            log = types.SimpleNamespace(write=lambda kind, node, actor, **fields: record(kind, node, actor, **fields))
            return trusted_send.release_due(conn, log, gmail, clock=self.wall, cancelled=w.stopping)
        w.submit(pass_)

    def _watch_outbound(self):
        """D31: one "network stuck" event and WARN once the outbound cap has stayed full for
        stuck_warn_min; "network_ok" once a place is free again."""
        live, cap = outbound.pressure()
        if live < cap:
            self._full_since = None
            if self._stuck:
                self._stuck = False
                alerts.clear_network_stuck(self.conn)
                self.log("deliver", "jarvis", "core", code="network_ok", detail="workers=%d" % live)
            return
        now = self.clock()
        if self._full_since is None:
            self._full_since = now
        stuck_s = now - self._full_since
        if self._stuck or stuck_s < self.cfg.outbound.stuck_warn_min * 60:
            return
        self._stuck = True
        waiting = alerts.waiting(self.conn, self.cfg.alerts, self.wall)
        alerts.set_network_stuck(self.conn, waiting, alerts.iso(alerts.utc_now(self.wall)))
        self.log("deliver", "jarvis", "core", code="network_stuck", detail="waiting=%d,workers=%d" % (waiting, live),
                 count=waiting)
        self.alog.raise_alert("jarvis", "network_stuck", "warn", tried="waiting=%d,stuck_s=%d" % (waiting, stuck_s),
                              dedupe_min=self.cfg.alerts.dedupe_min)

    def _write_status(self):
        """What the CLI and the GUI read: the tick time, and each service's state when it changes."""
        control.write_core_tick(self.conn)
        if self.run_rec is not None:
            from . import stopping
            stopping.keep_run(self.conn, self.run_rec)
        for name, st in self.sup.status().items():
            row = (st["state"], st["pid"], st["restarts"], st["last_exit"])
            if self._status_seen.get(name) != row:
                control.write_status(self.conn, name, *row)
                self._status_seen[name] = row

    def _effective_paused(self):
        """Each service's EFFECTIVE pause this tick: the engine, the node itself or any ancestor."""
        return {name: self.is_paused(name) for name in self.sup.nodes}

    def _apply(self, prev, now):
        # audit A1-03: CJ's resume closes the node's suggested-fix tasks once, whatever its process state;
        # it starts nothing by itself (a healthy running process is left alone)
        for name, up_to, token in control.resume_requests(self.conn):
            tasks.close_for(self.conn, self.alog, name, up_to=up_to)
            control.resume_request_done(self.conn, name, token)
        eff = self._effective_paused()
        was = self._eff_prev if self._eff_prev is not None else eff
        for name, node in self.sup.nodes.items():
            if node.state in ("running", "backoff") and eff[name]:
                self.sup.stop(name, "core", "paused", then="paused")
        for name, node in self.sup.nodes.items():
            node_resumed = prev["paused"].get(name) and not now["paused"].get(name)
            # CJ cleared the durable failed mark: compared with the supervisor's own state, not only with the
            # last snapshot, so a resume landing in the same tick the node failed is not missed
            failed_cleared = (prev["failed"].get(name) or node.state == "failed") and not now["failed"].get(name)
            if eff[name]:
                continue
            if node_resumed or failed_cleared:  # CJ resumed this node: clear it and try once (tasks: above)
                self.sup.clear(name)
                if not team.may_start(self, name):  # Step 5: a team service only while the team is on
                    self.log("refuse", name, "core", code="team_disabled")
                    continue
                self.sup.start(name, "core", "after_resume")
            elif was[name] and node.state == "paused":
                if not team.may_start(self, name):
                    self.sup.clear(name)
                    continue
                # S3-2: its inherited pause (engine or an ancestor) cleared. Only a node the pause
                # itself stopped or kept down is restored; its own pause or a failed/held state
                # is kept (those never reach here, or are not "paused").
                self.sup.clear(name)
                self.sup.start(name, "core", "after_resume")
        self._eff_prev = eff

    def run(self, stop, tick_s=1.0):
        """Tick until `stop` (a threading.Event) is set or this run is asked to stop (D176); always stops every
        service at the end.
        Starts the core on this thread if needed (its DB connection belongs to one thread)."""
        self.tick_s = tick_s
        try:
            if self.conn is None:
                self.start()
            while not stop.is_set() and not self._stop_asked():
                self.tick()
                stop.wait(tick_s)
        except BaseException as ex:
            # L1: the failure that ended the run stays the visible error; a failed cleanup rides on it
            self._stop_asked()  # D176: asked while this tick failed: the caller must not have it started again
            try:
                self.shutdown()
            except BaseException as cleanup:
                ex.add_note("shutdown also failed: %s: %s" % (type(cleanup).__name__, cleanup))
            raise
        self.shutdown()

    def settle(self, timeout=10.0):
        """True once no background pass is running (waits at most `timeout`)."""
        return all(w.wait(timeout) for w in self.workers())

    def shutdown(self):
        """L1: every step is tried whatever an earlier one raised, and the DB always closes. The
        first failure is raised at the end, carrying the later ones as notes.
        D176: the workers share one limit (WORKERS_CLOSE_S), and the core_stop row counts what did not end cleanly."""
        failures = []
        busy = []

        def attempt(step, *args, **kwargs):
            try:
                step(*args, **kwargs)
            except BaseException as ex:  # an interrupt must not skip the rest either; raised below
                failures.append(ex)

        def write_final_status():
            for name, st in self.sup.status().items():
                attempt(control.write_status, self.conn, name, st["state"], None, st["restarts"], st["last_exit"])

        workers = self.workers()
        for w in workers:
            attempt(w.request_stop)
        if self.project_dispatcher is not None:
            attempt(self.project_dispatcher.close, self.conn)
        def close_worker(w, left):
            if w.close(timeout=left) is False:  # its pass is still running; it is cut off when the process ends
                busy.append(w)

        end = time.monotonic() + WORKERS_CLOSE_S
        for w in workers:  # after its current pass; it closes its own connection
            attempt(close_worker, w, max(0.0, end - time.monotonic()))
        if self.sup is not None:
            attempt(self.sup.stop_all, "core", "core_stop", then="stopped")
        if self.conn is not None:
            # start() can fail after opening the DB but before creating the supervisor.
            if self.sup is not None:
                attempt(write_final_status)
            attempt(self.conn.execute, "DELETE FROM engine_state WHERE key = ?", (control.CORE_TICK_KEY,))
            self._stop_asked()  # asked while the steps above ran (after a crash, say): it must not be started again
            unclean = "failed=%d,busy=%d" % (len(failures), len(busy)) if failures or busy else ""
            attempt(self.log, "core_stop", "jarvis", "core", code="requested" if self.stop_requested else "", detail=unclean)
            attempt(self.conn.close)
            self.conn = None
        if failures:
            first = failures[0]
            for later in failures[1:]:
                first.add_note("shutdown also failed: %s: %s" % (type(later).__name__, later))
            raise first


def run_in_thread(core, tick_s=1.0):
    """(thread, stop event) running core.run; for tests and the demo."""
    stop = threading.Event()
    t = threading.Thread(target=core.run, args=(stop, tick_s), daemon=True)
    t.start()
    return t, stop
