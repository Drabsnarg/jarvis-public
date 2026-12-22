"""The Jarvis command line (STEP3_DESIGN section 9): python -B -m jarvis_engine <command>.

  status                 what is running, paused, failed or held, and the last events
  pause  [--service N]   pause everything, or one service or job (logged as CJ, from the CLI)
  stop   [--wait S]      ask the running Jarvis to end cleanly and wait until it has (45 s; D176). Held emails to
                         the trusted list are refused. It never forces anything; Jarvis starts again at the next
                         sign-in. Exit code 0: not running now; 1: still running, or it could not be asked
  resume [--service N]   resume everything, or one node (CJ only; a node under a paused parent is refused)
  ack    --id N          acknowledge alert N (stops its repeated pushes; logged as CJ, from the CLI)
  doctor [--report]      read-only health checks; exit code 0 when nothing is wrong. --report: one plain
                         page about Jarvis (the same as the dashboard's Doctor tile)
  memory status | import FILE [--source S] [--class public|sensitive] | staging | search WORDS
         | merge | merge-redacted | merge-as-is | reject --id N
                         D33 part 4: local files go to staging (secret-scanned, redacted previews); only CJ merges
  skills list | show NAME | import PATH | enable NAME --code C | disable NAME
                         D33 part 5: local skill folders or zips go into quarantine (scanned, never run);
                         only CJ enables one, bound to the check code of the content he reviewed
  training status [NODE] | on NODE | off NODE | budget NODE N | run NODE | rollback NODE --version V
                         D33 part 6: per-node training switch (off) and budget (0); runs are a stub that
                         refuses while providers are off
  connectors status | on NAME | off NAME | senders A,B
                         D33 part 8: the read-only calendar and gmail connectors for the digest; off and
                         not set up (no OAuth) as shipped
  research start "TOPIC" | status
                         D33 part 9: ask the RUNNING core to start the on-demand research agent; its brief
                         goes only to the approval queue as an idea; it never acts on anything
  local on | off | status
                         D34: switch the local AI lane (Ollama on this PC) on or off; logged as CJ
  bench LANE             D33 part 3: run the lane's fixed benchmark (40_TESTS/bench/LANE.json) through the
                         wrapper; "skipped: provider disabled" (nothing called) while its providers are off
  profile list | show | use NAME
                         D33 part 2: home (default), 24-7 or offline-only; use is logged as CJ and the
                         running core applies it; no profile turns on the team or any AI service
  test-alert             send one test email and one test push to CJ, then one test heartbeat
                         (needs no data folder; uses the secrets set-alert-secrets.ps1 stored)
  test-critical          record a real CRITICAL test alert (labelled TEST); the running core pushes and
                         emails it and repeats the push until CJ presses Acknowledge (go-live gate (a))
  backup-now             make one encrypted backup now (D30), exactly as the nightly job does
  acceptance start-fixture | stop-fixture | kill-fixture
                         go-live check (f) (S4B-05): ask the RUNNING core to start, stop, or kill as if
                         it crashed, the approved acceptance fixture (a heartbeat-only test service)
  team   status | enable | disable
                         Step 5: the website prospecting team. enable/disable only switch it on or off
                         (logged as CJ); the running core starts or stops its three helpers
  approvals list [--all] [--full] | approve --id N --code C | reject --id N --code C
                         Step 5: the approval queue. C is the item's check code from `approvals list`;
                         approving only marks an item approved: nothing is ever sent
  core   [--tick S]      run the Jarvis core loop; only from a verified release folder under
                         C:\\Jarvis\\releases (the development folder is never the runtime)

JARVIS_HOME must name the data root under C:\\Jarvis; the Step 2 guard checks it before anything is
opened. pause, resume and stop only write the durable request and its action-log row; the running core
does the stopping and starting at its next tick. Nothing here launches a program except `core`,
which starts registered services through the core's fixed launcher.
"""
import argparse
import sys

import os
import subprocess

from . import (acceptance, actionlog, alerts, approval_queue, backup, bench, config, control, core, dashboard, dataroot, db,
               heartbeat, keystore,
               profiles, registry, release, report, selfcheck, stopping, tasks, team, tree)

TASK_NAME = "JarvisEngine"


def query_task():
    """The logon task's state, read-only: "Ready", "Running", "Disabled", ... or "not installed".
    CJ's doctor only; one schtasks /Query by its absolute path, never a change."""
    exe = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "schtasks.exe")
    try:
        cp = subprocess.run([exe, "/Query", "/TN", TASK_NAME, "/FO", "LIST"], capture_output=True, text=True, timeout=20,
                            shell=False)
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    if cp.returncode != 0:
        return "not installed"
    for line in cp.stdout.splitlines():
        if line.strip().lower().startswith("status:"):
            return line.split(":", 1)[1].strip() or "unknown"
    return "unknown"

EXIT_OK, EXIT_PROBLEM, EXIT_REFUSED = 0, 1, 2


class Ctx:
    def __init__(self, environ, allowed_base, resolver, reg, cfg, code_root=None, secrets=None, task_query=None,
                 backup_wiring=None, backup_key=None):
        self.secrets = secrets if secrets is not None else keystore.AlertSecrets()  # presence only, never a value
        self.backup_wiring = backup_wiring  # None: the real one (production.py) when backup-now runs
        # presence only here; it shares the alert secrets' backend (so injected fakes cover it too)
        self.backup_key = backup_key if backup_key is not None else keystore.BackupKey(getattr(self.secrets, "backend", None))
        self.task_query = task_query or query_task
        self.home = dataroot.home_from_env(environ)
        self.allowed_base, self.resolver = allowed_base, resolver
        self.cfg = cfg if cfg is not None else config.load()
        # realpath: through C:\\Jarvis\\current to the release folder itself, so the pins resolve there
        self.code_root = os.path.realpath(code_root or registry.CODE_ROOT)
        self.reg = reg if reg is not None else registry.load(
            path=os.path.join(self.code_root, "jarvis_engine", "registry.json"), code_root=self.code_root,
            agents=tuple(self.cfg.agents), job_functions=tuple(core.JOB_FUNCTIONS))
        self.tree = tree.Tree(self.cfg, self.reg)

    def store(self):
        return db.Store(self.home, self.allowed_base, self.resolver)


def _say(out, text=""):
    print(text, file=out, flush=True)


def _ancestors(ctx):
    return lambda name: [a for a in ctx.tree.ancestors(name) if a in ctx.reg.entries]


def since_start(conn):
    """Go-live checks (d), (e) and (g) (S4B-05), read-only: the newest core_start's release and, since it, the AITOOLS
    watcher's drive events and every alert raised (deduplicated repeats included)."""
    row = conn.execute("SELECT id, ts, detail FROM action_log WHERE kind = 'core_start' ORDER BY id DESC LIMIT 1").fetchone()
    if row is None:
        return None
    watch = conn.execute("SELECT ts, code FROM action_log WHERE kind = 'watch' AND id > ? ORDER BY id", (row[0],)).fetchall()
    raised = conn.execute("SELECT COUNT(*) FROM action_log WHERE kind = 'alert' AND id > ?", (row[0],)).fetchone()[0]
    release = row[2][len("release="):] if (row[2] or "").startswith("release=") else "the development folder"
    return {"started": row[1], "release": release, "watch": watch, "alerts": raised}


def since_start_lines(s):
    if s is None:
        return []
    when = lambda ts: ts[:19].replace("T", " ") + " UTC"  # noqa: E731
    shown = ", ".join("%s at %s" % (code, when(ts)) for ts, code in s["watch"][-5:]) or "none"
    more = " (the last 5 of %d)" % len(s["watch"]) if len(s["watch"]) > 5 else ""
    return ["Since Jarvis started (%s, release %s): AITOOLS drive events: %d: %s%s. Alerts raised: %d."
            % (when(s["started"]), s["release"], len(s["watch"]), shown, more, s["alerts"])]


def cmd_status(ctx, args, out):
    with ctx.store().connect() as conn:
        ov = control.overview(conn, ctx.reg, ctx.tree)
        events = actionlog.rows(conn, after=max(0, actionlog.last_id(conn) - 10), limit=10)
        conn_rows = since_start(conn)
    core_line = ("running (last tick %s s ago)" % ov["core"]["age_s"]) if ov["core"]["alive"] else "not running"
    _say(out, "Jarvis: %s. Core: %s." % ("paused" if ov["engine"] != "running" else "running", core_line))
    for name, n in sorted(ov["nodes"].items()):
        extra = [x for x in ("paused" if n["paused"] else "", "failed" if n["failed"] else "",
                             "%d held" % n["held"] if n["held"] else "") if x]
        _say(out, "  %-16s %-8s %-12s restarts %d%s" % (name, n["kind"], n["state"], n["restarts"],
                                                         ("  [" + ", ".join(extra) + "]") if extra else ""))
    _say(out, "Held for your approval: %d. Open alerts: %d." % (ov["held_total"], ov["alerts_waiting"]))
    for line in since_start_lines(conn_rows):
        _say(out, line)
    if events:
        _say(out, "Last events:")
        for r in events:
            _say(out, "  %s %-13s %-16s %-7s %s" % (r["ts"][:19].replace("T", " "), r["kind"], r["node"], r["actor"], r["code"]))
    return EXIT_OK


def tray_status(conn, reg, tree_, now=None):
    """D37: what the tray icon shows, read-only. status is the dashboard tile's colour
    (selfcheck.health_tile), turned amber while Jarvis is paused or its network is stuck."""
    h = conn.execute("SELECT code, ts FROM action_log WHERE kind = 'health' ORDER BY id DESC LIMIT 1").fetchone()
    alive = control.core_alive(conn, now)[0]
    colour, text = selfcheck.health_tile(alive, h[0] if h else None, h[1] if h else None, now)
    paused = control.engine_state(conn) != "running"
    stuck = bool(alerts.network_stuck(conn)) if alive else False
    if colour == "green" and paused:
        colour, text = "amber", "Jarvis is paused (the kill switch is on)."
    elif colour == "green" and stuck:
        colour, text = "amber", "Jarvis can't send anything right now: its connections out are stuck."
    node = control.overview(conn, reg, tree_)["nodes"].get(dashboard.NODE)
    age = dashboard.beat_age_s(conn)
    from . import notifications
    from . import command_palette
    palette = command_palette.load(conn)
    return {"status": colour, "text": text, "core_running": alive, "paused": paused,
            "notifications_unread": notifications.unread_count(conn, now),
            "dashboard": None if node is None else {"state": node["state"], "paused": bool(node["paused"]),
                                                    "failed": bool(node["failed"]),
                                                    "beat_age_s": None if age is None else int(age)},
            "command_palette": {"shortcut": palette["shortcut"], "shortcut_state": palette["shortcut_state"],
                                "startup": palette["startup"]}}


def cmd_tray_status(ctx, args, out):
    """D37: one JSON line for the tray icon and the installer's health wait. Reads only."""
    import json
    with ctx.store().connect() as conn:
        _say(out, json.dumps(tray_status(conn, ctx.reg, ctx.tree), sort_keys=True))
    return EXIT_OK


def cmd_tray_shortcut_state(ctx, args, out):
    """Persist only the OS hotkey registration result; this never changes the shortcut itself."""
    import json
    from . import command_palette
    with ctx.store().connect() as conn:
        value = command_palette.shortcut_state(conn, args.state)
    _say(out, json.dumps({"shortcut_state": value["shortcut_state"]}, separators=(",", ":")))
    return EXIT_OK


def cmd_task_reminders(ctx, args, out):
    """Claim due task reminders into the shared local notification center; titles only, never notes."""
    import json
    import time
    from . import mail_watch, notifications, personal_tasks
    with ctx.store().connect() as conn:
        rows = personal_tasks.claim_notifications(conn)
        rows = notifications.ingest_task_reminders(conn, rows)
        if notifications.quiet_now(notifications.settings(conn)):
            rows = []  # Keep items in the center, but do not show a tray toast during quiet hours.
        # v1.1.20 (D103): one inbox-watcher toast (rule, sender, subject), already quiet-hours aware: a held
        # notice has no toast until the morning digest, an urgent one does.
        # The tray shows one row per tick, so a mail toast is claimed only on a tick with no task reminder.
        if not rows:
            rows = mail_watch.claim_toast(conn, time.time())
    _say(out, json.dumps(rows, ensure_ascii=False, separators=(",", ":")))
    return EXIT_OK


def cmd_local_context_mcp(ctx, args, out):
    """Serve the configured read-only MCP over stdio; EOF is the complete shutdown signal."""
    import sys
    from . import local_context_mcp, watcher_state
    with ctx.store().connect() as conn:
        context = local_context_mcp.Context(
            conn, watcher=watcher_state.summary(ctx.home, ctx.allowed_base, ctx.resolver,
                                               enabled="aitools-watcher" in ctx.reg.entries))
        try:
            local_context_mcp.serve(context, sys.stdin, sys.stdout)
        except (BrokenPipeError, KeyboardInterrupt):
            return EXIT_OK
    return EXIT_OK


def _target(ctx, args):
    return args.service or control.ALL


def cmd_pause(ctx, args, out):
    with ctx.store().connect() as conn:
        st = control.pause(conn, _target(ctx, args), "cj_cli", list(ctx.reg.entries),
                           log=actionlog.ActionLog(conn, ctx.tree.nodes()))
    _say(out, "Paused %s. The running core stops it within a second; nothing restarts until you resume."
         % ("everything" if st["target"] == control.ALL else st["target"]))
    return EXIT_OK


def cmd_resume(ctx, args, out):
    with ctx.store().connect() as conn:
        st = control.resume(conn, _target(ctx, args), "cj_cli", list(ctx.reg.entries),
                            log=actionlog.ActionLog(conn, ctx.tree.nodes()), ancestors_of=_ancestors(ctx))
    _say(out, "Resumed %s. The running core starts what this covers at its next tick."
         % ("everything" if st["target"] == control.ALL else st["target"]))
    return EXIT_OK


def cmd_ack(ctx, args, out):
    with ctx.store().connect() as conn:
        done = alerts.ack(conn, actionlog.ActionLog(conn, ctx.tree.nodes()), args.id, "cj_cli")
        a = alerts.get(conn, args.id)
    if done:
        _say(out, "Acknowledged alert %d. Jarvis stops repeating it." % args.id)
        return EXIT_OK
    _say(out, "Not acknowledged: %s." % ("there is no alert %d" % args.id if a is None else "it is already " + a["state"]))
    return EXIT_REFUSED


def cmd_test_alert(cfg, out, channels=None):
    """One test email, one test push, one test heartbeat, to CJ's own channels only. A failure
    gets its plain-English line (A107-02)."""
    from . import channels as channels_mod
    if channels is None:  # the real channels; tests always pass fakes
        from . import production
        channels = production.alert_channels(cfg)
    a = {"id": 0, "ts": alerts.iso(alerts.utc_now()), "node": "jarvis", "code": "test_alert", "level": "warn", "count": 1,
         "last_ts": None, "tried": ""}
    m = alerts.render(a, cfg.alerts.gui_url)
    results = [("email", channels.email.send(m.subject.replace("WARN", "TEST"), m.body) if channels.email else "no_channel"),
               ("push", channels.push.send(m.push_title.replace("WARN", "TEST"), m.push_body, 3, "white_check_mark")
                if channels.push else "no_channel"),
               ("heartbeat", channels.heartbeat.ping("TEST") if channels.heartbeat else "no_channel")]
    for name, outcome in results:
        why = "" if outcome == "sent" else channels_mod.explain(outcome)
        _say(out, "%-9s %s%s" % (name + ":", outcome, " - " + why if why else ""))
    ok = all(o == "sent" for _, o in results)
    _say(out, "Result: %s" % ("all three sent; check your email and phone" if ok else "not everything was sent"))
    return EXIT_OK if ok else EXIT_PROBLEM


def cmd_test_critical(ctx, args, out):
    """Go-live gate (a): a REAL persisted CRITICAL alert, labelled TEST, through the normal router."""
    with ctx.store().connect() as conn:
        log = actionlog.ActionLog(conn, ctx.tree.nodes())
        before = alerts.listing(conn, ("open",), limit=1000)
        alert_id = alerts.raise_alert(conn, log, "jarvis", "test_critical", "critical", tried="test_by_cj",
                                      dedupe_min=ctx.cfg.alerts.dedupe_min)
        alive = control.core_alive(conn)[0]
    if any(a["id"] == alert_id for a in before):
        _say(out, "A TEST urgent alert is already open (alert %d); acknowledge that one first." % alert_id)
        return EXIT_REFUSED
    _say(out, "Recorded TEST urgent alert %d." % alert_id)
    if alive:
        _say(out, "Jarvis will push it to your phone and email it within a minute, and push it again every %d minutes "
                  "until you press Acknowledge on the phone." % ctx.cfg.alerts.escalate_min)
    else:
        _say(out, "Jarvis's core is not running, so nothing is sent until it starts.")
    _say(out, "Then check: %s" % alerts.cli_command("status"))
    return EXIT_OK


def cmd_backup_now(ctx, args, out):
    """D30: one encrypted backup now, the same steps as the nightly job; logged as CJ's."""
    wiring = ctx.backup_wiring
    if wiring is None:  # the real key reader and cipher tool; tests always pass a wiring
        from . import production
        wiring = production.backup_wiring(ctx.reg)
    with ctx.store().connect() as conn:
        log = actionlog.ActionLog(conn, ctx.tree.nodes())
        try:
            tag = release.runtime_check(ctx.code_root, ctx.allowed_base)
        except release.ReleaseRefused:
            tag = None
        code, res, why = backup.attempt(conn, log, "cj_cli", lambda: backup.run_backup(
            conn, ctx.home, ctx.allowed_base, ctx.resolver, ctx.cfg.backup, wiring, ctx.reg.code_root, tag),
            ctx.cfg.alerts.dedupe_min)
    if res is None:
        kept = backup.kept_file(why)
        if kept:  # S4B-04: the copy itself was finished before the failure
            _say(out, "Backup did not fully work: %s. The encrypted copy %s was finished and kept in %s; "
                      "earlier copies are untouched." % (why.rsplit(",kept=", 1)[0], kept, ctx.cfg.backup.local_dir))
        else:
            _say(out, "Backup failed: %s. Nothing was replaced; earlier copies are untouched." % why)
        return EXIT_PROBLEM
    _say(out, "Backup written: %s (%d bytes) in %s." % (res["file"], res["bytes"], ctx.cfg.backup.local_dir))
    _say(out, "Offsite copy: %s." % {"off": "off (not set up)", "copied": "made"}.get(res["offsite"], res["offsite"]))
    return EXIT_OK if code == "ok" else EXIT_PROBLEM


_ACCEPTANCE_SAY = {
    "start": "Asked Jarvis to start the acceptance fixture. The running core starts it within a second "
             "(refused while Jarvis is paused).",
    "stop": "Asked Jarvis to stop the acceptance fixture. The running core stops it within a second; it stays off.",
    "kill": "Asked Jarvis to kill the acceptance fixture as if it had crashed. Jarvis should notice the exit and "
            "restart it within a minute. Each kill counts towards its restart limit: the kill after %d restarts in "
            "an hour makes Jarvis give up and send ONE urgent alert (push and email)."}


def cmd_acceptance(ctx, args, out, wall):
    """S4B-05: CJ's request for the acceptance fixture; the running core acts on it (acceptance.py)."""
    e = ctx.reg.entries.get(acceptance.FIXTURE)
    if e is None or e.kind != "service" or e.autostart:
        _say(out, "Refused: the acceptance fixture is not in this release's registry as approved (a service that "
                  "never starts by itself).")
        return EXIT_REFUSED
    action = args.action.split("-")[0]
    with ctx.store().connect() as conn:
        acceptance.request(conn, actionlog.ActionLog(conn, ctx.tree.nodes()), action, wall())
        alive = control.core_alive(conn)[0]
    text = _ACCEPTANCE_SAY[action]
    _say(out, text % e.max_restarts if "%d" in text else text)
    if not alive:
        _say(out, "Jarvis's core is not running, so nothing happens; this request expires in %d seconds."
             % acceptance.MAX_AGE_S)
    _say(out, "Then check: %s" % alerts.cli_command("status"))
    return EXIT_OK


def _age(ts):
    age = selfcheck.row_age_s(ts)
    if age is None:
        return "an unknown time"
    h = int(age // 3600)
    return "%d hour(s) ago" % h if h else "%d minute(s) ago" % int(age // 60)


def cmd_doctor_report(ctx, args, out):
    try:
        where = "release " + release.runtime_check(ctx.code_root, ctx.allowed_base)
    except release.ReleaseRefused:
        where = None
    with ctx.store().connect() as conn:
        lines = report.build(conn, ctx.reg, ctx.tree, ctx.cfg, where=where,
                             extra=[("Version", "The logon task %s is: %s." % (TASK_NAME, ctx.task_query()))])
    _say(out, "Jarvis report (read-only)")
    _say(out, report.text(lines))
    return EXIT_OK


class _CfgOnly:
    """What a skipped benchmark needs: the config, and no way to call anything."""

    def __init__(self, cfg):
        self.cfg = cfg


def cmd_bench(ctx, args, out, engine=None):
    import re as _re
    if not _re.fullmatch(r"[a-z][a-z0-9_-]{0,31}", args.lane or ""):
        _say(out, "Refused: that is not a lane name.")
        return EXIT_REFUSED
    path = os.path.join(os.path.dirname(ctx.code_root), "40_TESTS", "bench", args.lane + ".json")
    try:
        doc = bench.load(path)
    except bench.BenchError:
        _say(out, "Refused: there is no benchmark for the %s lane (%s)." % (args.lane, path))
        return EXIT_REFUSED
    if doc["lane"] != args.lane:
        _say(out, "Refused: that benchmark file is for another lane.")
        return EXIT_REFUSED
    from . import local as local_mod
    with ctx.store().connect() as conn:
        local_on = local_mod.on(conn)
    if bench.skip_reason(ctx.cfg, args.lane, local_on) is not None:
        engine = _CfgOnly(ctx.cfg)  # skipped: nothing is built and nothing is called
    elif engine is None:  # a provider is on: the real wrapper engine (the one production composition point)
        from . import production, pause as pause_mod
        store = ctx.store()
        engine = production.real_engine(ctx.cfg, store, pause_mod.PauseSwitch(store), keystore.KeyStore())
    result = bench.run(doc, engine, local_on=local_on)
    where = bench.save(result, ctx.home, ctx.allowed_base, ctx.resolver)
    _say(out, bench.summary(result))
    for c in result["cases"]:
        _say(out, "  %-20s %s%s" % (c["id"], "passed" if c["passed"] else "FAILED",
                                    "" if c["passed"] else " (" + ", ".join(c["failed"]) + ")"))
    _say(out, "Saved to %s." % where)
    return EXIT_OK if result["skipped"] or result["passed"] == result["total"] else EXIT_PROBLEM


def cmd_memory(ctx, args, out):
    """D33 part 4: memory import staging and CJ's decisions (logged as cj_cli)."""
    from . import memory as mem
    with ctx.store().connect() as conn:
        log = actionlog.ActionLog(conn, ctx.tree.nodes())
        try:
            if args.action == "import":
                n, flagged = mem.import_file(conn, log, args.arg, source=args.source, data_class=args.cls, actor="cj_cli")
                _say(out, "Staged %d item(s) from %s; %d hold something that looks like a secret (shown redacted). "
                          "Nothing is in Jarvis's memory until you merge it." % (n, args.arg, flagged))
                return EXIT_OK
            if args.action in ("merge", "merge-redacted", "merge-as-is", "reject"):
                if args.id is None:
                    _say(out, "Refused: give the staging item with --id (see: memory staging).")
                    return EXIT_REFUSED
                state = mem.decide(conn, log, args.id, args.action.replace("-", "_"), "cj_cli")
                _say(out, "Item %d %s." % (args.id, "is now in Jarvis's memory" if state == "merged" else "was rejected"))
                return EXIT_OK
            if args.action == "search":
                rows = mem.search(conn, args.arg or "", "sensitive", k=10)
                _say(out, "%d match(es)." % len(rows))
                for r in rows:
                    _say(out, "  #%d [%s] %s: %s" % (r["id"], r["data_class"], r["source"], r["item"].text[:160]))
                return EXIT_OK
            if args.action == "staging":
                rows = mem.staging(conn)
                _say(out, "%d item(s) wait for your OK." % len(rows))
                for r in rows:
                    flags = ", ".join("%s x%d" % kv for kv in sorted(r["findings"].items()))
                    _say(out, "  #%d [%s] %s%s: %s" % (r["id"], r["data_class"], r["source"],
                                                      " (looks like: %s)" % flags if flags else "", r["preview"][:160]))
                return EXIT_OK
            c = mem.counts(conn)
            backend = mem.ensure_index(conn)
        except mem.MemoryRefused as ex:
            _say(out, "Refused: %s." % {
                "not_a_local_path": "give a full path to a file on this PC (like C:\\notes\\file.md)",
                "unsupported_type": "only .txt, .md, .jsonl and .csv files can be imported",
                "link": "that path goes through a link, so it was not read", "missing": "there is no such file",
                "too_big": "the file is bigger than 5 MB", "flagged_needs_choice":
                    "that item looks like it holds a secret: use merge-redacted or merge-as-is",
                "already_decided": "that item was already decided", "not_found": "there is no staging item with that number",
            }.get(ex.code, ex.code))
            return EXIT_REFUSED
    _say(out, "Memory: %d item(s); %d waiting in staging; %d merged and %d rejected so far. Search uses %s." % (
        c["memories"], c["staged"], c["merged"], c["rejected"],
        "SQLite full-text search (FTS5)" if backend == "fts5" else "Jarvis's own word index (FTS5 is not available)"))
    return EXIT_OK


def cmd_skills(ctx, args, out):
    """D33 part 5: the skills library. Nothing here runs a skill."""
    from . import skills as sk
    words = {"not_a_local_path": "give a full path to a folder or .zip on this PC",
             "link": "that path (or something inside it) is a link, so nothing was read",
             "missing": "there is no such folder or file", "not_a_folder_or_zip": "give a folder or a .zip file",
             "bad_name": "a file name inside is not allowed", "too_big": "the skill is too big (500 files, 10 MB)",
             "file_too_big": "a file inside is bigger than 2 MB", "zip_bomb": "the zip expands far more than it should",
             "bad_zip": "that is not a readable zip", "no_skill_md": "there is no SKILL.md at its top",
             "no_front_matter": "SKILL.md has no front matter (name and description)",
             "bad_skill_name": "the skill's name must be lower-case letters, digits and hyphens",
             "bad_description": "the skill's description is missing or too long", "not_found": "there is no such skill",
             "changed": "that check code is not this skill's current content; list it again"}
    with ctx.store().connect() as conn:
        log = actionlog.ActionLog(conn, ctx.tree.nodes())
        try:
            if args.action == "import":
                name, state, findings = sk.import_source(conn, log, args.arg or "", actor="cj_cli")
                _say(out, "Skill %s: %s. %s Nothing in it has been run." % (
                    name, "unchanged" if state == "unchanged" else "imported into quarantine",
                    ("The scan found: %s." % ", ".join("%s (%s)" % (k.replace("_", " "), ", ".join(v[:3]))
                                                       for k, v in sorted(findings.items()))) if findings
                    else "The scan found nothing to flag."))
                return EXIT_OK
            if args.action in ("enable", "disable"):
                if args.action == "enable" and not args.code:
                    _say(out, "Refused: give the skill's check code with --code (from: skills list).")
                    return EXIT_REFUSED
                state = sk.decide(conn, log, args.arg or "", args.action, args.code, "cj_cli")
                _say(out, "Skill %s is now %s. %s" % (args.arg, state, "It is marked usable; Jarvis still never runs "
                                                      "skill files." if state == "enabled" else ""))
                return EXIT_OK
            if args.action == "show":
                text = sk.skill_md(conn, args.arg or "")
                if text is None:
                    raise sk.SkillRefused("not_found")
                _say(out, text)
                return EXIT_OK
            rows = sk.listing(conn, log)
        except sk.SkillRefused as ex:
            _say(out, "Refused: %s." % words.get(ex.code, ex.code))
            return EXIT_REFUSED
    _say(out, "%d skill(s)." % len(rows))
    for r in rows:
        _say(out, "  %-24s %-11s check code %s  %s%s" % (r["name"], r["state"], r["check_code"], r["description"][:60],
                                                          ("  [scan: %s]" % ", ".join(sorted(r["findings"])))
                                                          if r["findings"] else ""))
    return EXIT_OK


def cmd_training(ctx, args, out):
    """D33 part 6: the per-node training switch, budget, (stub) runs and rollback."""
    from . import training as tr
    known = tr.nodes(ctx.reg, ctx.cfg)
    words = {"not_cj": "only CJ may do that", "unknown_node": "there is no node by that name",
             "bad_value": "give a whole number from 0 to 1000", "switched_off": "training is switched off for it",
             "budget_used": "its training budget for today is used up (it is 0 until you set one)",
             "providers_off": "no allowed AI service is on (training may use only free online services or local AI)",
             "no_such_version": "there is no finished run with that version"}
    with ctx.store().connect() as conn:
        log = actionlog.ActionLog(conn, ctx.tree.nodes())
        try:
            node = args.node
            if args.action == "status":
                for n in ([node] if node else known):
                    if n not in known:
                        raise tr.TrainingRefused("unknown_node")
                    s = tr.state(conn, n)
                    _say(out, "  %-22s %-3s budget %d run(s)/day, active version %s" % (
                        n, "on" if s["on"] else "off", s["budget"], s["active_version"] or "none"))
                return EXIT_OK
            if not node:
                _say(out, "Refused: name the node.")
                return EXIT_REFUSED
            if args.action in ("on", "off"):
                tr.switch(conn, log, node, args.action == "on", "cj_cli", known)
                _say(out, "Training for %s is now %s." % (node, args.action))
            elif args.action == "budget":
                tr.set_budget(conn, log, node, args.n if args.n is not None else -1, "cj_cli", known)
                _say(out, "Training budget for %s: %d run(s) per day." % (node, args.n))
            elif args.action == "run":
                v = tr.run(conn, log, node, ctx.cfg, "cj_cli", known)
                _say(out, "Training run for %s made version %d (nothing to optimise yet)." % (node, v))
            else:
                tr.revert_to(conn, log, node, args.version, "cj_cli", known)
                _say(out, "Training for %s rolled back to version %d." % (node, args.version))
        except tr.TrainingRefused as ex:
            _say(out, "Refused: %s." % words.get(ex.code, ex.code))
            return EXIT_REFUSED
    return EXIT_OK


def cmd_connectors(ctx, args, out):
    from . import connectors as cn
    with ctx.store().connect() as conn:
        log = actionlog.ActionLog(conn, ctx.tree.nodes())
        try:
            if args.action in ("on", "off"):
                cn.switch(conn, log, args.arg or "", args.action == "on", "cj_cli")
            elif args.action == "senders":
                cn.set_senders(conn, log, (args.arg or "").split(","), "cj_cli")
            st, keys = cn.status(conn), cn.senders(conn)
        except cn.ConnectorRefused as ex:
            _say(out, "Refused: %s." % {"bad_request": "name calendar or gmail",
                                         "bad_sender": "give up to 20 email addresses separated by commas"}.get(ex.code,
                                                                                                                 ex.code))
            return EXIT_REFUSED
    for n in cn.NAMES:
        _say(out, "  %-9s %s" % (n, st[n]))
    _say(out, "  key senders: %s" % (", ".join(keys) or "none"))
    _say(out, "No connector is set up in this release (no sign-in has been done), so the morning email says "
              "\"Calendar/Email: not connected.\"")
    return EXIT_OK


def cmd_research(ctx, args, out, wall):
    from . import research as rs
    with ctx.store().connect() as conn:
        if args.action == "start":
            if rs.AGENT not in ctx.reg.entries:
                _say(out, "Refused: the research agent is not in this release's registry.")
                return EXIT_REFUSED
            try:
                topic = rs.request(conn, actionlog.ActionLog(conn, ctx.tree.nodes()), args.topic, "cj_cli", wall())
            except rs.ResearchRefused:
                _say(out, "Refused: give a topic of 3-200 characters.")
                return EXIT_REFUSED
            _say(out, "Asked Jarvis to research \"%s\". The running Jarvis starts the research agent within a second "
                      "(not while paused); its brief lands in Approvals as an idea. It never acts, buys, posts or "
                      "contacts anyone." % topic)
            return EXIT_OK
        ideas = approval_queue.counts(conn, "research_idea")
        p = rs.pending(conn)
    _say(out, "Research ideas: %d waiting for your review, %d waiting for AI, %d approved, %d rejected. %s" % (
        ideas["ready_for_review"], ideas["waiting_for_ai"], ideas["approved"], ideas["rejected"],
        "A request is waiting for the running Jarvis." if p else "No request is waiting."))
    return EXIT_OK


def cmd_local(ctx, args, out):
    """D34: the local model lane's only control."""
    from . import local as local_mod
    with ctx.store().connect() as conn:
        if args.action in ("on", "off"):
            local_mod.switch(conn, actionlog.ActionLog(conn, ctx.tree.nodes()), args.action == "on", "cj_cli")
        on = local_mod.on(conn)
    local = [p for p in ctx.cfg.providers.values() if p.kind == "local"]
    _say(out, "Local AI is switched %s. %s" % ("on" if on else "off", (
        "It answers only from this PC (%s), with no daily limit; a pause still stops it." % ", ".join(
            "%s at %s" % (p.model, p.base_url) for p in local)) if local else "No local AI service is set up."))
    if on and args.action == "on":
        _say(out, "If Ollama is not installed and running, every local call fails cleanly and is logged.")
    return EXIT_OK


def cmd_agent(ctx, args, out, engine=None):
    """D44: CJ's own agents (agents.py holds the command). A run uses the real wrapper engine, the one
    production composition point, like bench; tests pass their own."""
    from . import agents

    def factory():
        if engine is not None:
            return engine
        from . import production, pause as pause_mod
        store = ctx.store()
        return production.real_engine(ctx.cfg, store, pause_mod.PauseSwitch(store), keystore.KeyStore())
    return agents.cli_command(ctx, args, lambda text: _say(out, text), EXIT_OK, EXIT_REFUSED, factory)


def cmd_brain(ctx, args, out):
    """D38: the AI brain selector (brain.py holds the command, so this file names no model service)."""
    from . import brain
    return brain.cli_command(ctx, args, lambda text: _say(out, text), EXIT_OK, EXIT_REFUSED)


def cmd_profile(ctx, args, out):
    with ctx.store().connect() as conn:
        if args.action == "use":
            try:
                name = profiles.use(conn, actionlog.ActionLog(conn, ctx.tree.nodes()), args.name, "cj_cli")
            except profiles.ProfileRefused as ex:
                _say(out, "Refused: %s." % ("there is no profile by that name (see: profile list)"
                                            if ex.code == "unknown_profile" else "only CJ may do that"))
                return EXIT_REFUSED
            _say(out, "Switched to the \"%s\" profile: %s The running Jarvis applies it within a second. It does not "
                      "turn on the website team or any AI service." % (name, profiles.PROFILES[name]["text"]))
            return EXIT_OK
        rows = profiles.listing(conn)
    for r in rows:
        if args.action == "show" and not r["active"]:
            continue
        _say(out, "%s %-13s %s" % ("*" if r["active"] else " ", r["name"], r["text"]))
    return EXIT_OK


def cmd_doctor(ctx, args, out):
    if getattr(args, "report", False):
        return cmd_doctor_report(ctx, args, out)
    problems = 0

    def line(ok, text):
        nonlocal problems
        problems += 0 if ok else 1
        _say(out, "  [%s] %s" % ("ok" if ok else "PROBLEM", text))

    from . import channels as channels_mod
    _say(out, "Jarvis doctor (read-only):")
    line(True, "data folder %s is allowed" % dataroot.check(ctx.home, ctx.allowed_base, ctx.resolver))
    with ctx.store().connect() as conn:
        line(selfcheck.db_ok(conn), "database check")
        ov = control.overview(conn, ctx.reg, ctx.tree)
        hb = selfcheck.heartbeat_payload(conn)
        hb_code, hb_ts = heartbeat.last(conn)
        crit = [a for a in alerts.listing(conn, ("open",), limit=500) if a["level"] == "critical"]
        open_tasks = tasks.open_tasks(conn)
        good, attempt = backup.last(conn)
        restored = backup.last_restore(conn)
        from . import gmail_auth
        gmail_states = gmail_auth.status(conn)
    for e in ctx.reg.services():
        line(registry.program_ok(ctx.reg, e), "%s: its code matches the committed registry" % e.name)
    for name, n in sorted(ov["nodes"].items()):
        if n["failed"]:
            line(False, "%s stopped after too many restarts; resume it when it is fixed" % name)
    for name in keystore.ALERT_SECRETS:  # Step 4: presence only, the value is never read here
        try:
            have = ctx.secrets.present(name)
        except keystore.KeyStoreUnavailable:
            have = False
        line(have, "alert secret %s is stored (set-alert-secrets.ps1)" % name)
    if ov["core"]["alive"]:
        why = channels_mod.explain(hb_code) if hb_code not in (None, "sent_ok", "sent_paused", "sent_test") else ""
        line(hb_code in ("sent_ok", "sent_paused"), "the last watchdog heartbeat went out (%s)%s" % (
            hb_code or "none yet", ": " + why if why else ""))
    try:
        have_key = ctx.backup_key.present()
    except keystore.KeyStoreUnavailable:
        have_key = False
    line(have_key, "the backup key is stored (set-backup-key.ps1)")
    # v1.1.25 item 1: the last Gmail call's authorization outcome (recorded by the Gmail transport; no Google call here)
    if not gmail_states:
        _say(out, "  [info] Gmail authorization: no Gmail call recorded yet")
    for st in gmail_states.values():
        if st.get("state") == "failed":
            line(False, "Gmail authorization failed since %s (%s refused call(s)). %s." % (
                (st.get("since") or "")[:19].replace("T", " ") + " UTC", st.get("failures") or 0, gmail_auth.FIX))
        else:
            line(True, "Gmail authorization works (confirmed %s)" % (
                (st.get("last") or "")[:19].replace("T", " ") + " UTC"))
    if attempt is not None and attempt[1] in ("failed", "partial"):
        kept = backup.kept_file(attempt[2])
        line(False, "the last backup attempt did not fully work (%s, %s)%s" % (
            attempt[2], _age(attempt[0]), "; its encrypted copy %s was kept" % kept if kept else ""))
    _say(out, "  [info] last good backup: %s" % (
        "%s, %s (%s)" % (good[1][5:].split(",")[0], good[0][:19].replace("T", " ") + " UTC", _age(good[0]))
        if good else "none yet"))
    if restored:  # S4B-06: what restore-jarvis.ps1 noted; the backup history above is the copy's own
        _say(out, "  [info] last restore: from %s, at %s (%s)" % (
            restored[1], restored[0][:19].replace("T", " ") + " UTC", _age(restored[0])))
    try:
        where = "release " + release.runtime_check(ctx.code_root, ctx.allowed_base)
    except release.ReleaseRefused:
        where = "the development folder (the logon task runs only a deployed release)"
    _say(out, "  [info] this code runs from %s" % where)
    _say(out, "  [info] logon task %s: %s" % (TASK_NAME, ctx.task_query()))
    _say(out, "  [info] Jarvis is %s; the core is %s" % ("paused" if ov["engine"] != "running" else "running",
                                                      "running" if ov["core"]["alive"] else "not running"))
    _say(out, "  [info] %d item(s) held for your approval; %d open alert(s), %d urgent; %d suggested fix(es)"
         % (ov["held_total"], ov["alerts_waiting"], len(crit), len(open_tasks)))
    _say(out, "  [info] watchdog heartbeat now: %s; last one: %s%s" % (
        hb["status"] if hb else "none (the last health check did not pass)", hb_code or "none yet",
        (" at " + hb_ts[:19].replace("T", " ") + " UTC") if hb_ts else ""))
    _say(out, "Result: %s" % ("nothing wrong" if not problems else "%d problem(s)" % problems))
    return EXIT_OK if not problems else EXIT_PROBLEM


def cmd_team(ctx, args, out):
    """Step 5: the prospecting team's state, or CJ switching it on or off (the core acts)."""
    if not team.members(ctx.reg):
        _say(out, "Refused: the website prospecting team is not in this release's registry.")
        return EXIT_REFUSED
    with ctx.store().connect() as conn:
        log = actionlog.ActionLog(conn, ctx.tree.nodes())
        if args.action in ("enable", "disable"):
            on = args.action == "enable"
            team.set_enabled(conn, log, on, "cj_cli")
            if on:
                _say(out, "Switched the website prospecting team on. The running Jarvis starts its three helpers within a "
                          "second (not while it or the team is paused). Nothing is ever sent to anyone: everything waits "
                          "in your approval queue.")
            else:
                _say(out, "Switched the website prospecting team off. The running Jarvis stops its three helpers within a "
                          "second, and nothing starts them again until you switch the team on.")
            return EXIT_OK
        st = team.status(conn)
        ov = control.overview(conn, ctx.reg, ctx.tree)
    p, w, q = st["prospects"], st["orders"], st["queue"]
    _say(out, "Website prospecting team: %s." % ("on" if st["enabled"] else "off (switch it on with: team enable)"))
    for name in team.members(ctx.reg):
        n = ov["nodes"][name]
        _say(out, "  %-20s %-12s%s" % (name, "paused" if n["paused"] else n["state"], "  [failed]" if n["failed"] else ""))
    _say(out, "Sites checked: %d, weak: %d, not answering: %d. Work: %d waiting, %d running, %d done, %d given up."
         % (p["flagged"] + p["not_weak"], p["flagged"], p["unreachable"], w["queued"], w["claimed"], w["done"], w["failed"]))
    _say(out, "Approval queue: %d waiting for your review, %d waiting for AI, %d approved, %d rejected, %d set aside."
         % (q["ready_for_review"], q["waiting_for_ai"], q["approved"], q["rejected"], q["held"]))
    return EXIT_OK


APPROVAL_WORDS = {"new": "new", "waiting_for_ai": "waiting for AI", "ready_for_review": "waiting for you",
                  "approved": "approved", "rejected": "rejected", "held": "set aside"}
REFUSED_WORDS = {"not_found": "there is no item with that number",
                 "already_decided": "that item was already decided",
                 "changed": "that check code is not this item's (or the item changed since it was listed); list it again",
                 "expired": "that item waited too long and was set aside, so it was not approved",
                 "not_ready": "that item is not waiting for your review"}


def cmd_approvals(ctx, args, out):
    """Step 5: list the approval queue, or CJ's approve / reject of one item (logged as cj_cli)."""
    with ctx.store().connect() as conn:
        if args.action == "list":
            items = approval_queue.listing(conn, None if args.all else ("ready_for_review",), 1000)
            counts = approval_queue.counts(conn)
        else:
            if args.id is None or not args.code:
                _say(out, "Refused: give the item with --id and its check code with --code (from: approvals list).")
                return EXIT_REFUSED
            check = lambda payload: approval_queue.files_ok(ctx.home, ctx.allowed_base, ctx.resolver, payload)  # noqa: E731
            try:
                state = approval_queue.decide(conn, actionlog.ActionLog(conn, ctx.tree.nodes()), args.id,
                                              args.action, args.code, "cj_cli", files_check=check)
            except approval_queue.QueueRefused as ex:
                _say(out, "Refused: %s." % REFUSED_WORDS.get(ex.code, "that is not allowed"))
                return EXIT_REFUSED
            _say(out, ("Approved item %d. Nothing was sent: it is only marked approved for you to send yourself later."
                       if state == "approved" else "Rejected item %d.") % args.id)
            return EXIT_OK
    _say(out, "Approval queue: %d waiting for your review (%d in all). Approving only marks an item approved; Jarvis "
              "never sends anything to a business." % (counts["ready_for_review"], sum(counts.values())))
    for it in items:
        pl = it["payload"] if isinstance(it["payload"], dict) else {}
        biz = pl.get("business") or {}
        _say(out, "")
        _say(out, "#%d  %s  %s  (%s)" % (it["id"], APPROVAL_WORDS.get(it["state"], it["state"]), biz.get("name", "?"),
                                       biz.get("website", "?")))
        if it["state"] == "ready_for_review":
            _say(out, "    check code %s, decide by %s" % (approval_queue.review_code(it["payload_sha256"]),
                                                          (it["expires_ts"] or "?")[:16].replace("T", " ") + " UTC"))
        for why in pl.get("flagged_because") or []:
            _say(out, "    - " + why)
        draft = pl.get("draft") or {}
        _say(out, "    draft: " + draft.get("subject", ""))
        if args.full:
            for line in (draft.get("body") or "").splitlines():
                _say(out, "      " + line)
    return EXIT_OK


def cmd_core(ctx, args, out, stop=None, require_release=True, channels=None):
    import threading
    tag = None
    lister = None
    engine = fetch = label_of = gmail = calendar = None
    if require_release:
        tag = release.runtime_check(ctx.code_root, ctx.allowed_base)
        if channels is None:  # the real runtime: the one production composition point (never in tests)
            from . import production, pause as pause_mod
            channels = production.alert_channels(ctx.cfg)
            if ctx.backup_wiring is None:
                ctx.backup_wiring = production.backup_wiring(ctx.reg)
            lister = production.local_model_lister(ctx.cfg, ctx.store())  # D38: 127.0.0.1 only, local switch on only
            store = ctx.store()  # D48/D49: the agents' and the chat's one wrapper engine, the fetch, the label reader
            engine = production.real_engine(ctx.cfg, store, pause_mod.PauseSwitch(store), keystore.KeyStore())
            fetch, label_of = production.public_fetch(), production.label_reader()
            gmail = production.gmail_access(ctx.home, ctx.allowed_base, ctx.resolver)
            calendar = production.calendar_access(ctx.home, ctx.allowed_base, ctx.resolver)
    c = core.Core(ctx.home, ctx.reg, allowed_base=ctx.allowed_base, resolver=ctx.resolver, cfg=ctx.cfg,
                  channels=channels, release=tag, backup=ctx.backup_wiring, models_lister=lister,
                  models_engine=engine, agent_fetch=fetch, label_of=label_of, gmail=gmail, calendar=calendar)
    stop = stop or threading.Event()
    _say(out, "Jarvis core starting on %s (Ctrl+C stops it and every service)." % ctx.home)
    try:
        c.run(stop, tick_s=args.tick)
    except KeyboardInterrupt:
        _say(out, "Stopping.")
    except Exception as ex:
        if not c.stop_requested:
            raise
        # D176: CJ or an installer asked for this stop. An error code would make the logon task start Jarvis again;
        # what did not end cleanly is counted in the core_stop row.
        _say(out, "Stopped as asked, but not every step was clean (%s)." % type(ex).__name__)
    return EXIT_OK


def _wait_s(text):
    n = int(text)
    if not stopping.WAIT_MIN_S <= n <= stopping.WAIT_MAX_S:
        raise argparse.ArgumentTypeError("a whole number of seconds from %d to %d" % (stopping.WAIT_MIN_S, stopping.WAIT_MAX_S))
    return n


def main(argv=None, environ=None, allowed_base=dataroot.ALLOWED_BASE, resolver=None, reg=None, cfg=None,
         out=None, stop=None, require_release=True, code_root=None, channels=None, secrets=None, task_query=None,
         backup_wiring=None, backup_key=None, wall=None, bench_engine=None, agent_engine=None):
    """require_release=False, `channels` and `wall` exist for tests and the demo only (Python
    callers); the command line always runs the core from a verified release with the real channels."""
    import time
    wall = wall or time.time
    out = out or sys.stdout
    ap = argparse.ArgumentParser(prog="python -B -m jarvis_engine", description="Jarvis engine control")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    for name in ("pause", "resume"):
        p = sub.add_parser(name)
        p.add_argument("--service", default=None)
    p = sub.add_parser("stop")
    p.add_argument("--wait", type=_wait_s, default=stopping.WAIT_DEFAULT_S)
    p = sub.add_parser("ack")
    p.add_argument("--id", type=int, required=True)
    p = sub.add_parser("doctor")
    p.add_argument("--report", action="store_true")
    p = sub.add_parser("memory")
    p.add_argument("action", choices=["status", "import", "staging", "search", "merge", "merge-redacted",
                                      "merge-as-is", "reject"])
    p.add_argument("arg", nargs="?", default=None)
    p.add_argument("--source", default=None)
    p.add_argument("--class", dest="cls", choices=["public", "sensitive"], default="sensitive")
    p.add_argument("--id", type=int, default=None)
    p = sub.add_parser("skills")
    p.add_argument("action", choices=["list", "show", "import", "enable", "disable"])
    p.add_argument("arg", nargs="?", default=None)
    p.add_argument("--code", default=None)
    p = sub.add_parser("training")
    p.add_argument("action", choices=["status", "on", "off", "budget", "run", "rollback"])
    p.add_argument("node", nargs="?", default=None)
    p.add_argument("n", nargs="?", type=int, default=None)
    p.add_argument("--version", type=int, default=None)
    p = sub.add_parser("connectors")
    p.add_argument("action", choices=["status", "on", "off", "senders"])
    p.add_argument("arg", nargs="?", default=None)
    p = sub.add_parser("research")
    p.add_argument("action", choices=["start", "status"])
    p.add_argument("topic", nargs="?", default="")
    from . import agents as agents_mod, brain as brain_mod
    brain_mod.add_cli(sub)
    agents_mod.add_cli(sub)
    p = sub.add_parser("local")
    p.add_argument("action", choices=["on", "off", "status"])
    p = sub.add_parser("bench")
    p.add_argument("lane")
    p = sub.add_parser("profile")
    p.add_argument("action", choices=["list", "show", "use"])
    p.add_argument("name", nargs="?", default=None)
    sub.add_parser("tray-status")
    p = sub.add_parser("tray-shortcut-state")
    p.add_argument("state", choices=["active", "conflict", "disabled"])
    sub.add_parser("task-reminders")
    sub.add_parser("local-context-mcp")
    sub.add_parser("test-alert")
    sub.add_parser("test-critical")
    sub.add_parser("backup-now")
    p = sub.add_parser("acceptance")
    p.add_argument("action", choices=["start-fixture", "stop-fixture", "kill-fixture"])
    p = sub.add_parser("team")
    p.add_argument("action", choices=["status", "enable", "disable"])
    p = sub.add_parser("approvals")
    p.add_argument("action", choices=["list", "approve", "reject"])
    p.add_argument("--id", type=int, default=None)
    p.add_argument("--code", default=None)
    p.add_argument("--all", action="store_true")
    p.add_argument("--full", action="store_true")
    p = sub.add_parser("core")
    p.add_argument("--tick", type=float, default=1.0)
    args = ap.parse_args(argv)
    if args.cmd == "test-alert":
        try:
            return cmd_test_alert(cfg if cfg is not None else config.load(), out, channels)
        except config.ConfigError as ex:
            _say(out, "Refused: %s" % ex)
            return EXIT_REFUSED
    if args.cmd == "stop":  # D176: before the registry and the configuration load, so a problem there cannot block it
        return stopping.stop(dataroot.home_from_env(environ), allowed_base, resolver, lambda text: _say(out, text), args.wait)
    try:
        ctx = Ctx(environ, allowed_base, resolver, reg, cfg, code_root, secrets, task_query, backup_wiring, backup_key)
        dataroot.check(ctx.home, ctx.allowed_base, ctx.resolver)
        if args.cmd == "core":
            return cmd_core(ctx, args, out, stop, require_release, channels)
        if args.cmd == "acceptance":
            return cmd_acceptance(ctx, args, out, wall)
        if args.cmd == "research":
            return cmd_research(ctx, args, out, wall)
        if args.cmd == "bench":
            return cmd_bench(ctx, args, out, bench_engine)
        if args.cmd == "agent":
            return cmd_agent(ctx, args, out, agent_engine)
        return {"status": cmd_status, "tray-status": cmd_tray_status, "tray-shortcut-state": cmd_tray_shortcut_state, "task-reminders": cmd_task_reminders, "local-context-mcp": cmd_local_context_mcp, "pause": cmd_pause, "resume": cmd_resume, "doctor": cmd_doctor,
                "ack": cmd_ack, "test-critical": cmd_test_critical, "backup-now": cmd_backup_now,
                "team": cmd_team, "approvals": cmd_approvals, "profile": cmd_profile,
                "local": cmd_local, "brain": cmd_brain, "memory": cmd_memory,
                "skills": cmd_skills, "training": cmd_training,
                "connectors": cmd_connectors}[args.cmd](ctx, args, out)
    except dataroot.DataRootRefused as ex:
        _say(out, "Refused: the data folder is not allowed (%s). Set JARVIS_HOME to a folder under %s."
             % (ex.category, allowed_base))
        return EXIT_REFUSED
    except control.ControlRefused as ex:
        why = {"parent_paused": "its parent (or all of Jarvis) is still paused; resume that first",
               "unknown_target": "there is no service or job by that name", "not_cj": "only CJ may do that"}
        _say(out, "Refused: %s." % why.get(ex.code, ex.code))
        return EXIT_REFUSED
    except (registry.RegistryError, config.ConfigError, db.DbRefused, release.ReleaseRefused) as ex:
        _say(out, "Refused: %s" % ex)
        return EXIT_REFUSED
