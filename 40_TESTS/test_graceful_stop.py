"""D176: `stop` asks one running core to end cleanly, and tells the truth about what happened.

The core runs in a process of its own (graceful_core.py) on a disposable home; the command is the real cli.main.
Nothing here touches C:\\Jarvis, a scheduled task or a network."""
import datetime as dt
import io
import json
import os
import sqlite3
import subprocess
import sys
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import temp_home  # noqa: E402
from runtime_support import FixtureCode, wait_dead  # noqa: E402
from jarvis_engine import actionlog, cli, control, core, dataroot, db, registry, stopping, tasks, trusted_send  # noqa: E402

HERE = Path(__file__).resolve().parent


class StopCase(unittest.TestCase):
    def setUp(self):
        self.fx = FixtureCode()
        self.addCleanup(self.fx.__exit__)
        self._home = temp_home()
        self.base, self.home, self.vols = self._home.__enter__()
        self.addCleanup(self._home.__exit__, None, None, None)

    def connect(self):
        return db.Store(self.home, self.base, self.vols).connect()

    def stop(self, wait=30):
        out = io.StringIO()
        t = time.monotonic()
        code = cli.main(["stop", "--wait", str(wait)], environ={"JARVIS_HOME": self.home}, allowed_base=self.base,
                        resolver=self.vols, out=out)
        self.took = time.monotonic() - t
        return code, out.getvalue()

    def rows(self):
        with self.connect() as conn:
            return actionlog.rows(conn, limit=1000)

    def hold(self, conn, state="held"):
        cur = conn.execute("INSERT INTO trusted_hold (created, release_at, agent, task_id, account, to_addr, subject, body, "
                           "state, state_ts) VALUES ('2026-12-22T00:00:00+00:00', 2000000000, 'a', NULL, 'me@example.com', "
                           "'you@example.com', 's', 'b', 'held', '2026-12-22T00:00:00+00:00')")
        if state != "held":
            conn.execute("UPDATE trusted_hold SET state=? WHERE id=?", (state, cur.lastrowid))
        return cur.lastrowid

    def held_state(self, ident):
        with self.connect() as conn:
            return conn.execute("SELECT state, why FROM trusted_hold WHERE id=?", (ident,)).fetchone()


class RealCore(StopCase):
    def launch(self, mode="plain", ready="ticked"):
        self.fx.write_registry({"svc": self.fx.service("sleeper")})
        p = subprocess.Popen([sys.executable, "-I", "-B", str(HERE / "graceful_core.py"), self.home, self.base, self.fx.root,
                              self.fx.out, mode], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True)

        def end():
            if p.poll() is None:
                p.kill()
            p.communicate()
        self.addCleanup(end)
        if ready:
            self.wait_file(ready, p)
        return p

    def wait_file(self, name, p):
        until = time.monotonic() + 60
        while not os.path.exists(os.path.join(self.fx.out, name)):
            self.assertIsNone(p.poll(), "the core ended early")
            self.assertLess(time.monotonic(), until, "no " + name)
            time.sleep(0.05)

    def test_a_real_core_stops_cleanly(self):
        p = self.launch()
        svc = self.fx.pid_file(next(n for n in self._wait_pids()))
        code, text = self.stop()
        self.assertEqual(code, 0, text)
        self.assertIn("Jarvis has stopped", text)
        self.assertEqual(p.wait(1), 0, "the command waited for the process itself")
        self.assertTrue(wait_dead(svc))
        rows = self.rows()
        self.assertEqual((rows[-1]["kind"], rows[-1]["code"], rows[-1]["detail"]), ("core_stop", "requested", ""))
        self.assertEqual([r["actor"] for r in rows if r["kind"] == "stop" and r["code"] == "requested"], ["cj_cli"])
        code, text = self.stop()
        self.assertEqual(code, 0)
        self.assertIn("not running", text)

    def _wait_pids(self):
        until = time.monotonic() + 20
        while time.monotonic() < until:
            names = [n for n in os.listdir(self.fx.out) if n.startswith("sleeper.")]
            if names:
                return names
            time.sleep(0.05)
        self.fail("the service never started")

    def test_a_new_run_ignores_the_old_request(self):
        first = self.launch()
        self.assertEqual(self.stop()[0], 0)
        first.wait(5)
        os.remove(os.path.join(self.fx.out, "ticked"))
        second = self.launch()
        time.sleep(1.5)
        self.assertIsNone(second.poll(), "an old request must not stop a later start")
        self.assertEqual(self.stop()[0], 0)
        self.assertEqual(second.wait(1), 0)

    def test_a_busy_worker_is_cut_off_at_the_shared_limit_and_counted(self):
        p = self.launch("busy")
        code, text = self.stop()
        self.assertEqual(code, 0, text)
        self.assertEqual(p.wait(1), 0)
        self.assertEqual(self.rows()[-1]["detail"], "failed=0,busy=1")

    def test_asked_while_starting(self):
        p = self.launch("slow_start", ready="starting")
        code, text = self.stop(wait=5)
        self.assertEqual(code, 1)
        self.assertIn("still starting", text)
        Path(self.fx.out, "go").write_text("1")
        self.assertEqual(p.wait(30), 0, "the request stands and is kept once the start is done")
        self.assertEqual(self.rows()[-1]["code"], "requested")

    def test_a_failed_step_after_a_request_still_ends_with_0(self):
        p = self.launch("bad_step")
        self.assertEqual(self.stop()[0], 0)
        self.assertEqual(p.wait(1), 0, "an error code would make the logon task start Jarvis again")
        self.assertEqual(self.rows()[-1]["detail"], "failed=1,busy=0")

    def test_a_tick_that_fails_after_a_request_ends_with_0(self):
        p = self.launch("bad_tick")
        Path(self.fx.out, "fail").write_text("1")
        self.wait_file("failing", p)  # the tick that will fail has begun, and only then comes the request
        self.assertEqual(self.stop()[0], 0)
        self.assertEqual(p.wait(1), 0)
        self.assertEqual(self.rows()[-1]["code"], "requested")

    def test_asked_while_a_crashed_core_shuts_down(self):
        p = self.launch("late_ask")
        Path(self.fx.out, "fail").write_text("1")
        self.wait_file("stopping", p)
        self.assertEqual(self.stop()[0], 0)
        self.assertEqual(p.wait(1), 0, "it said stopped, so the logon task must not start it again")
        self.assertEqual(self.rows()[-1]["code"], "requested")

    def test_a_second_core_is_not_overlooked(self):
        first = self.launch("slow_tick")
        os.remove(os.path.join(self.fx.out, "ticked"))
        second = self.launch("slow_tick")
        end = time.monotonic() + 60
        while True:  # the first core writes its own "ticked" again, so wait for the second one's record
            with self.connect() as conn:
                rec = stopping.read_run(conn)
            if rec and rec["pid"] == second.pid:
                break
            self.assertLess(time.monotonic(), end, "the second core never recorded its run")
            time.sleep(0.05)
        code, text = self.stop()
        self.assertEqual(code, 1, text)
        self.assertIn("another one is running", text)
        self.assertEqual(second.wait(1), 0)
        self.assertIsNone(first.poll())
        self.assertEqual(self.stop()[0], 0)
        self.assertEqual(first.wait(1), 0)

    def test_a_crash_nobody_asked_for_still_ends_with_1(self):
        p = self.launch("crash", ready=None)
        self.assertEqual(p.wait(60), 1)
        self.assertEqual(self.rows()[-1]["code"], "")


class Answers(StopCase):
    """Every answer that needs no real core: the record in the database is written by hand."""

    def record(self, tick_age=None, pid=None, started=None, run="r1"):
        with self.connect() as conn:
            pid = os.getpid() if pid is None else pid
            started = stopping.process_started(os.getpid()) if started is None else started
            stopping.write_run(conn, {"run": run, "pid": pid, "started": started})
            if tick_age is not None:
                ts = dt.datetime.now(dt.timezone.utc) - dt.timedelta(seconds=tick_age)
                control._put(conn, control.CORE_TICK_KEY, ts.isoformat(timespec="seconds"))

    def test_no_database_makes_no_file(self):
        code, text = self.stop()
        self.assertEqual(code, 0)
        self.assertIn("not running", text)
        self.assertFalse(os.path.exists(self.home), "asking must create nothing")

    def test_never_started(self):
        with self.connect():
            pass
        self.assertEqual(self.stop()[0], 0)

    def test_a_reused_pid_is_not_jarvis(self):
        self.record(started=1.0)
        code, text = self.stop()
        self.assertEqual(code, 0)
        self.assertIn("not running", text)
        with self.connect() as conn:
            self.assertIsNone(control._get(conn, stopping.REQUEST_KEY))

    def test_an_ended_process_whose_handle_is_still_open_is_gone(self):
        p = subprocess.Popen([sys.executable, "-I", "-c", "input()"], stdin=subprocess.PIPE)
        started = stopping.process_started(p.pid)
        self.assertIsNotNone(started)
        p.communicate(b"\n")
        self.assertIsNone(stopping.process_started(p.pid))

    def test_a_fresh_tick_without_a_live_process_is_not_called_stopped(self):
        self.record(tick_age=2, started=1.0)
        code, text = self.stop()
        self.assertEqual(code, 1)
        self.assertIn("could not be asked", text)

    def test_busy_and_starting_have_their_own_words(self):
        self.record(tick_age=0)
        self.assertEqual(self.stop(wait=5)[0], 1)
        self.assertLess(self.took, 8)
        with self.connect() as conn:  # a tick left by an earlier run that crashed
            control._put(conn, control.CORE_TICK_KEY, "2026-01-01T00:00:00+00:00")
        code, text = self.stop(wait=5)
        self.assertEqual(code, 1)
        self.assertIn("still starting", text)

    def test_a_ticking_core_is_called_busy(self):
        self.record(tick_age=0)
        with self.connect() as conn:
            control._put(conn, control.CORE_TICK_KEY, control._now())
        with mock.patch.object(stopping, "alive", return_value=True), \
                mock.patch.object(stopping, "read_run", return_value={"run": "r1", "pid": 1, "started": 1.0}):
            code, text = self.stop(wait=5)
        self.assertEqual(code, 1)
        self.assertIn("still busy", text)

    def test_another_core_is_reported(self):
        self.record()
        seen = []

        def started_of(pid):  # the asked process ends after the first look; the other one, pid 4, lives
            seen.append(pid)
            if pid == 4:
                return 5.0
            if len(seen) == 1:
                return stopping.process_started(os.getpid())
            with self.connect() as conn:
                stopping.write_run(conn, {"run": "r2", "pid": 4, "started": 5.0})
            return None
        said = []
        code = stopping.stop(self.home, self.base, self.vols, said.append, 5, started_of=started_of)
        self.assertEqual(code, 1)
        self.assertIn("another one is running", said[-1])

    def test_a_locked_database_ends_inside_the_limit(self):
        self.record()
        path = os.path.join(self.home, "data", db.DB_NAME)
        lock = sqlite3.connect(path, isolation_level=None)
        self.addCleanup(lock.close)
        lock.execute("BEGIN IMMEDIATE")
        code, text = self.stop(wait=5)
        self.assertEqual(code, 1)
        self.assertIn("could not be asked", text)
        self.assertLess(self.took, 8)

    def test_a_side_file_that_vanishes_is_looked_at_again(self):
        self.record(started=1.0)
        real, calls = stopping._open_once, []

        def flaky(*a):
            calls.append(1)
            if len(calls) == 1:
                raise dataroot.DataRootRefused("unreadable", db.DB_NAME + "-wal vanished")
            return real(*a)
        with mock.patch.object(stopping, "_open_once", flaky):
            self.assertEqual(self.stop()[0], 0)

    def test_an_unfinished_restore_is_left_alone(self):
        self.record()
        Path(self.home, "manager-restore.json").write_text("{}")
        code, text = self.stop()
        self.assertEqual(code, 1)
        self.assertIn("restore", text)
        os.remove(os.path.join(self.home, "manager-restore.json"))
        with self.connect() as conn:
            self.assertIsNone(control._get(conn, stopping.REQUEST_KEY))

    def test_an_older_database_is_not_migrated(self):
        self.record(started=1.0)
        path = os.path.join(self.home, "data", db.DB_NAME)
        with mock.patch.object(db, "migrate", side_effect=AssertionError("no migration")), \
                mock.patch.object(db, "_verify_integrity", side_effect=AssertionError("no full check")):
            self.assertEqual(self.stop()[0], 0)
        self.assertTrue(os.path.isfile(path))

    def test_a_folder_outside_the_guard_is_refused(self):
        out = io.StringIO()
        code = cli.main(["stop"], environ={"JARVIS_HOME": self.home}, allowed_base=os.path.join(self.base, "other"),
                        resolver=self.vols, out=out)
        self.assertEqual(code, 1)
        self.assertIn("could not be asked", out.getvalue())

    def test_only_cj_may_ask(self):
        self.record()
        with self.assertRaises(control.ControlRefused):
            stopping.stop(self.home, self.base, self.vols, lambda t: None, 5, actor="agent")

    def test_the_wait_is_bounded(self):
        for bad in ("0", "301", "x"):
            with self.subTest(bad), mock.patch("sys.stderr", io.StringIO()), self.assertRaises(SystemExit) as ex:
                cli.main(["stop", "--wait", bad], environ={"JARVIS_HOME": self.home}, allowed_base=self.base, resolver=self.vols)
            self.assertEqual(ex.exception.code, 2)

    def test_it_needs_no_registry_and_no_configuration(self):
        with mock.patch.object(registry, "load", side_effect=AssertionError), \
                mock.patch.object(cli.config, "load", side_effect=AssertionError):
            self.assertEqual(self.stop()[0], 0)


class HeldEmails(StopCase):
    def test_refused_and_counted_when_jarvis_is_not_running(self):
        with self.connect() as conn:
            ident = self.hold(conn)
            undone = self.hold(conn, "undone")
        code, text = self.stop()
        self.assertEqual(code, 0)
        self.assertIn("will not be sent: 1.", text)
        self.assertEqual(self.held_state(ident), ("refused", "stopped"))
        self.assertEqual(self.held_state(undone)[0], "undone")
        row = [r for r in self.rows() if r["kind"] == "stop"][-1]
        self.assertEqual((row["code"], row["detail"], row["count"]), ("requested", "not_running", 1))

    def test_refused_while_jarvis_runs_too(self):
        with self.connect() as conn:
            ident = self.hold(conn)
            stopping.write_run(conn, {"run": "r1", "pid": os.getpid(), "started": stopping.process_started(os.getpid())})
        code, text = self.stop(wait=5)
        self.assertEqual(code, 1)
        self.assertIn("will not be sent: 1.", text)
        self.assertEqual(self.held_state(ident), ("refused", "stopped"))

    def test_no_new_email_is_held_after_the_request(self):
        with self.connect() as conn:
            stopping.write_run(conn, {"run": "r1", "pid": 1, "started": 1.0})
            self.assertFalse(trusted_send._stopping(conn))
            control._put(conn, stopping.REQUEST_KEY, "r0")
            self.assertFalse(trusted_send._stopping(conn), "a request for an earlier run stops nothing")
            control._put(conn, stopping.REQUEST_KEY, "r1")
            self.assertTrue(trusted_send._stopping(conn))
            stopping.write_run(conn, {"run": "r2", "pid": 1, "started": 1.0})
            self.assertFalse(trusted_send._stopping(conn), "the next start may hold again")


class CoreSide(StopCase):
    def core(self, **kw):
        reg = self.fx.load({})
        return core.Core(self.home, reg, allowed_base=self.base, resolver=self.vols, **kw)

    def test_a_run_that_cannot_be_recorded_still_starts(self):
        with self.connect() as conn:  # an earlier run that was stopped on request
            stopping.write_run(conn, {"run": "r0", "pid": 1, "started": 1.0})
            control._put(conn, stopping.REQUEST_KEY, "r0")
        c = self.core()
        with mock.patch.object(stopping, "process_started", side_effect=ImportError("probe")):
            c.start()
        self.addCleanup(c.shutdown)
        c.tick()
        self.assertFalse(c._stop_asked())
        self.assertFalse(trusted_send._stopping(c.conn), "nobody asked this run to stop")
        self.assertIn("core_run_error", [r["code"] for r in actionlog.rows(c.conn)])

    def test_an_unreadable_answer_is_not_a_request(self):
        c = self.core()
        c.start()
        self.addCleanup(c.shutdown)
        with mock.patch.object(stopping, "asked", side_effect=sqlite3.OperationalError("probe")):
            self.assertFalse(c._stop_asked())

    def test_the_record_comes_back_only_after_the_other_core_is_gone(self):
        c = self.core()
        c.start()
        self.addCleanup(c.shutdown)
        live = {"run": "other", "pid": os.getpid(), "started": stopping.process_started(os.getpid())}
        stopping.write_run(c.conn, live)
        c.tick()
        self.assertEqual(stopping.read_run(c.conn)["run"], "other")
        stopping.write_run(c.conn, dict(live, started=1.0))
        c.tick()
        self.assertEqual(stopping.read_run(c.conn), c.run_rec)

    def test_all_workers_share_one_limit(self):
        c = self.core()
        c.start()
        waits = []

        def close(timeout):
            waits.append(timeout)
            time.sleep(min(timeout, 0.3))
            return False
        fakes = [SimpleNamespace(request_stop=lambda: None, close=close) for _ in range(9)]
        real = c.workers()
        with mock.patch.object(c, "workers", return_value=fakes), mock.patch.object(core, "WORKERS_CLOSE_S", 0.5):
            t = time.monotonic()
            c.shutdown()
            self.assertLess(time.monotonic() - t, 3)
        for w in real:
            w.close(5)
        self.assertEqual(len(waits), 9)
        self.assertEqual(waits[-1], 0.0)

    def test_the_log_words(self):
        row = {"kind": "stop", "code": "requested", "exit_code": None}
        self.assertEqual(tasks._row_words(row), "was asked to stop")
        self.assertEqual(tasks._row_words(dict(row, code="paused")), "was stopped (paused)")


if __name__ == "__main__":
    unittest.main()
