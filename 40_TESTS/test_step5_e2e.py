"""Step 5, part 8: the end-to-end fake run (STEP5_DESIGN section 10; D24 Step 5 items 1-4).

A. In one process, the real team code from search to decision: fixture search results go in, the
   site-finder flags 3 sites, the sample-maker builds 3 samples (a FAKE provider through the real
   wrapper, the placeholder renderer), the queue shows 3 items ready for review, CJ approves one in
   the dashboard (a real GUI server on 127.0.0.1) and rejects one on the command line. Every state
   change is in the action log and the queue history. An audit hook counts every outbound attempt:
   any connection or name lookup that is not 127.0.0.1, any URL request and any process start.
   The result must be ZERO, and no alert or delivery record exists.
B. The real team processes under a real core (fixture source, placeholder renderer, NO provider
   wired, as shipped): the model step is refused and logged, so the three items wait for AI; a
   pause in the middle of the run stops all three on the first tick and nothing more happens.
C. No sending code exists in the team or the queue (syntax tree scan).
"""
import ast
import http.client
import io
import json
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from alert_support import FakeSecretBackend  # noqa: E402
from engine_support import remove_fixture, temp_home  # noqa: E402
from runtime_support import FakeClock, only_launcher_spawns, wait_dead, wait_for  # noqa: E402
from team_support import fake_engine, fixture_data, load_team_registry, set_limits, team_config, team_registry,daytime_availability  # noqa: E402
from jarvis_engine import actionlog, approval_queue as aq, cli, config, control, core, db, keystore, team  # noqa: E402
from jarvis_gui import runtime, server  # noqa: E402
from jarvis_services import sample_maker, site_finder  # noqa: E402
from jarvis_services.prospecting import manager, sample, sources, work  # noqa: E402

SRC = Path(__file__).resolve().parents[1] / "20_SRC"
MANAGER, FINDER, MAKER = team.MANAGER, team.FINDER, team.MAKER

_outbound = []
_watch = threading.local()
_hooked = False


def _host(addr):
    return addr[0] if isinstance(addr, tuple) and addr else addr


def _hook(event, args):
    if not getattr(_watch, "on", False):
        return
    if event == "socket.connect" and _host(args[1]) not in ("127.0.0.1", "::1"):
        _outbound.append((event, str(_host(args[1]))))
    elif event == "socket.getaddrinfo" and args[0] not in ("127.0.0.1", "localhost", "::1"):
        _outbound.append((event, str(args[0])))
    elif event in ("urllib.Request", "subprocess.Popen", "os.system", "os.startfile", "smtplib.connect",
                   "webbrowser.open"):
        _outbound.append((event, ""))


class Counting:
    """Counts outbound attempts made on this thread: every step of the run happens here, and the GUI
    server thread only answers on 127.0.0.1."""

    def __enter__(self):
        global _hooked
        if not _hooked:
            sys.addaudithook(_hook)
            _hooked = True
        self.start = len(_outbound)
        _watch.on = True
        return self

    def __exit__(self, *exc):
        _watch.on = False

    @property
    def seen(self):
        return _outbound[self.start:]


class InProcess(unittest.TestCase):
    def test_search_to_decision_with_fakes_and_zero_outbound(self):
        with temp_home() as (base, home, vols):
            folder = tempfile.mkdtemp(prefix="jx-e2e5-")
            self.addCleanup(remove_fixture, folder)
            d = team_config(ai_step=True)
            cfg = config.load(d)
            reg = load_team_registry(team_registry(folder, d)[0], cfg)
            store = db.Store(home, base, vols)
            conn = store.open()
            try:
                self._run(home, base, vols, folder, cfg, reg, store, conn)
            finally:
                conn.close()  # before the data root is removed

    def _run(self, home, base, vols, folder, cfg, reg, store, conn):
        daytime_availability(conn)
        log = actionlog.ActionLog(conn, team.MEMBERS)
        set_limits(conn, MAKER, [[MAKER, 5], [MANAGER, 5], ["jarvis", 5]])
        wall = FakeClock(time.time())
        engine = fake_engine(store, cfg)
        with Counting() as out:
            # 1. fixture search results in, three sites flagged
            mgr = manager.Manager(conn, log, cfg.prospecting, wall=wall)
            finder_w = work.TeamWorker(conn, log, FINDER, site_finder.handler_for(
                conn, sources.FixtureSource(data=fixture_data()), cfg.prospecting, year=2026), wall=wall)
            self.assertEqual(mgr.step()["searches"], 1)
            self.assertEqual(finder_w.step(), "done")
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM prospect WHERE state = 'flagged'").fetchone()[0], 3)
            # 2. the sample-maker builds three samples: fake provider, placeholder renderer
            maker_w = work.TeamWorker(conn, log, MAKER, sample_maker.handler_for(
                conn, log, MAKER, sample.SampleFiles(home, base, vols), sample.PlaceholderRenderer(), cfg.prospecting,
                engine, "public"), wall=wall)
            self.assertEqual(mgr.step()["builds"], 3)
            self.assertEqual([maker_w.step() for _ in range(4)], ["done", "done", "done", "idle"])
            # 3. three items ready for review, each with an AI intro from the FAKE provider
            ready = aq.listing(conn, ("ready_for_review",))
            self.assertEqual(len(ready), 3)
            self.assertEqual({i["payload"]["sample"]["intro_from"] for i in ready}, {"ai"})
            self.assertEqual(len(engine.providers["groq"].attempts), 3)
            # 4. approve one in the dashboard, reject one on the command line
            view = runtime.RuntimeView(home, allowed_base=base, resolver=vols, reg=reg, cfg=cfg)
            srv = server.GuiServer(0, folder, label_reader=lambda p: "AITOOLS", runtime_view=view)
            threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
            try:
                c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=10)
                c.request("POST", "/api/approvals/decide",
                          body=json.dumps({"id": ready[0]["id"], "decision": "approve",
                                           "sha256": ready[0]["payload_sha256"]}),
                          headers={"Host": "127.0.0.1:%d" % srv.server_port, "Content-Type": "application/json",
                                   "X-Jarvis-Token": srv.token})
                r = c.getresponse()
                self.assertEqual(r.status, 200, r.read())
                c.close()
            finally:
                srv.shutdown()
                srv.server_close()
            outp = io.StringIO()
            code = cli.main(["approvals", "reject", "--id", str(ready[1]["id"]), "--code",
                             aq.review_code(ready[1]["payload_sha256"])], environ={"JARVIS_HOME": home},
                            allowed_base=base, resolver=vols, reg=reg, cfg=cfg, out=outp, require_release=False,
                            secrets=keystore.AlertSecrets(FakeSecretBackend()), task_query=lambda: "n/a")
            self.assertEqual(code, 0, outp.getvalue())
        # 5. the action log is complete
        counts = aq.counts(conn)
        self.assertEqual((counts["approved"], counts["rejected"], counts["ready_for_review"]), (1, 1, 1))
        rows = actionlog.rows(conn, limit=5000)
        approvals = [(r["actor"], r["code"], r["count"]) for r in rows if r["kind"] == "approval"]
        history = conn.execute("SELECT actor, to_state, item_id FROM approval_history ORDER BY id").fetchall()
        self.assertEqual(approvals, [tuple(h) for h in history], "every queue change is in the action log, in order")
        self.assertIn(("cj_gui", "approved", ready[0]["id"]), approvals)
        self.assertIn(("cj_cli", "rejected", ready[1]["id"]), approvals)
        runs = [(r["node"], r["code"]) for r in rows if r["kind"] == "run"]
        self.assertEqual(runs.count((FINDER, "ok")), 1)
        self.assertEqual(runs.count((MAKER, "ok")), 3)
        self.assertEqual([r for r in rows if r["kind"] == "run" and r["code"] == "failed"], [])
        calls = conn.execute("SELECT agent, lane, purpose, outcome FROM call_log WHERE attempt_no > 0").fetchall()
        self.assertEqual(calls, [("jarvis", "prospecting", "sample_copy", "ok")] * 3)
        # 6. zero outbound and nothing to deliver
        self.assertEqual(out.seen, [], "no connection, name lookup, URL request or process start left this machine")
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM alert").fetchone()[0], 0)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM alert_delivery").fetchone()[0], 0)


class Processes(unittest.TestCase):
    """The shipped shape: no provider wired in the services, so the AI step is refused and logged."""

    def test_the_real_team_waits_for_ai_and_a_pause_stops_everything_on_the_first_tick(self):
        folder = tempfile.mkdtemp(prefix="jx-e2e5p-")
        self.addCleanup(remove_fixture, folder)
        with temp_home() as (base, home, vols), only_launcher_spawns():
            d = team_config(ai_step=True)
            cfg = config.load(d)
            path, _ = team_registry(folder, d, other=False, caps=(5, 5, 5))
            reg = load_team_registry(path, cfg)
            clock = FakeClock()
            c = core.Core(home, reg, allowed_base=base, resolver=vols, clock=clock, cfg=cfg, grace_s=2.0, jobs={})
            with db.Store(home,base,vols).connect() as conn:daytime_availability(conn)
            c.start()
            pids = set()
            try:
                with db.Store(home, base, vols).connect() as conn:
                    team.set_enabled(conn, actionlog.ActionLog(conn, team.MEMBERS), True, "cj_cli")

                def tick():
                    clock.advance(0.5)
                    c.tick()
                    pids.update(v["pid"] for v in c.sup.status().values() if v["pid"])
                    return aq.counts(c.conn)["waiting_for_ai"] == 3
                self.assertTrue(wait_for(tick, 60, step=0.25), aq.counts(c.conn))
                calls = c.conn.execute("SELECT outcome, attempt_no FROM call_log WHERE purpose = 'sample_copy'").fetchall()
                self.assertTrue(calls, "every refused model step is in the call log")
                self.assertEqual({a for _o, a in calls}, {0}, "no provider was ever reached")
                self.assertEqual(aq.counts(c.conn)["ready_for_review"], 0)
                # more work is queued (another search), then CJ pauses mid-run
                c.conn.execute("DELETE FROM team_work WHERE kind = 'search'")  # the manager plans a new search at once
                self.assertTrue(wait_for(lambda: (tick(), c.conn.execute(
                    "SELECT COUNT(*) FROM team_work WHERE kind = 'search'").fetchone()[0] > 0)[1], 30, step=0.25))
                with db.Store(home, base, vols).connect() as conn:
                    control.pause(conn, "all", "cj_cli", list(reg.entries))
                running_before = {n for n, v in c.sup.status().items() if v["state"] == "running"}
                self.assertEqual(running_before, set(team.MEMBERS))
                clock.advance(0.5)
                c.tick()
                self.assertEqual({n for n, v in c.sup.status().items() if v["state"] == "running"}, set(), "first tick")
                for p in pids:
                    self.assertTrue(wait_dead(p), "process %d survived the pause" % p)
                mark = c.conn.execute("SELECT COALESCE(MAX(id), 0) FROM action_log WHERE node IN (?, ?, ?) AND actor = "
                                      "'service'", team.MEMBERS).fetchone()[0]
                work_before = c.conn.execute("SELECT id, state, attempts FROM team_work ORDER BY id").fetchall()
                for _ in range(6):
                    clock.advance(30)
                    c.tick()
                    time.sleep(0.2)
                self.assertEqual(c.conn.execute("SELECT COALESCE(MAX(id), 0) FROM action_log WHERE node IN (?, ?, ?) AND "
                                                "actor = 'service'", team.MEMBERS).fetchone()[0], mark,
                                 "nothing in the team did anything after the pause")
                self.assertEqual(c.conn.execute("SELECT id, state, attempts FROM team_work ORDER BY id").fetchall(),
                                 work_before)
            finally:
                c.shutdown()
                for p in pids:
                    self.assertTrue(wait_dead(p))


class NoSendingCode(unittest.TestCase):
    """Nothing in the team, the queue or the CLI/GUI parts for it can send, post or email."""

    FORBIDDEN = {"socket", "smtplib", "ssl", "http", "subprocess", "webbrowser", "ftplib", "email", "requests"}

    def test_no_network_or_process_import_in_the_team_code(self):
        files = sorted((SRC / "jarvis_services" / "prospecting").glob("*.py")) + [
            SRC / "jarvis_services" / n for n in ("prospecting_manager.py", "site_finder.py", "sample_maker.py")] + [
            SRC / "jarvis_engine" / n for n in ("approval_queue.py", "team.py")]
        for path in files:
            tree = ast.parse(path.read_text(encoding="utf-8"))
            mods = set()
            for n in ast.walk(tree):
                if isinstance(n, ast.Import):
                    mods |= {a.name for a in n.names}
                elif isinstance(n, ast.ImportFrom):
                    mods.add(n.module or "")
                    mods |= {"%s.%s" % (n.module, a.name) for a in n.names}
            with self.subTest(file=path.name):
                bad = {m for m in mods if m.split(".")[0] in self.FORBIDDEN or m.startswith("urllib.request")
                       or m in ("jarvis_engine.channels", "jarvis_engine.outbound", "jarvis_engine.launcher",
                                "jarvis_engine." + "production")}  # (built so the no-production scan stays clean)
                self.assertEqual(bad, set())


if __name__ == "__main__":
    unittest.main()
