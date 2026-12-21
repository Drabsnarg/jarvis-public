"""Partial startup and failed shutdown bookkeeping still release the core DB.

Real migrated SQLite in memory; injected setup/status/log failures. No services,
credentials, runtime folders or outside network are accessed.
"""
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
from jarvis_engine import actionlog, core, db, registry, supervisor  # noqa: E402


class CoreCleanup(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:", isolation_level=None)
        self.addCleanup(self.conn.close)
        db.migrate(self.conn)
        self.runtime = core.Core("unused", registry.Registry({}, "", "", "", ""))

    def assert_closed(self):
        with self.assertRaises(sqlite3.ProgrammingError):
            self.conn.execute("SELECT 1")
        self.assertIsNone(self.runtime.conn)

    def test_failed_setup_before_supervisor_preserves_error_and_closes_db(self):
        store = SimpleNamespace(open=lambda: self.conn)
        with mock.patch.object(core.db, "Store", return_value=store), \
                mock.patch.object(core.agent_work, "setup", side_effect=RuntimeError("setup probe")):
            with self.assertRaisesRegex(RuntimeError, "setup probe"):
                self.runtime.run(threading.Event())
        self.assertIsNone(self.runtime.sup)
        self.assert_closed()
        self.runtime.shutdown()  # repeat cleanup of a partially initialized core is safe

    def prepare_shutdown(self):
        self.runtime.conn = self.conn
        self.runtime.alog = actionlog.ActionLog(self.conn, self.runtime.tree.nodes())
        self.runtime.sup = mock.Mock()
        self.runtime.sup.status.return_value = {}

    def test_failed_status_snapshot_still_closes_db_and_reports_error(self):
        self.prepare_shutdown()
        self.runtime.sup.status.side_effect = RuntimeError("status probe")
        with self.assertRaisesRegex(RuntimeError, "status probe"):
            self.runtime.shutdown()
        self.assert_closed()

    def test_failed_stop_log_still_closes_db_and_reports_error(self):
        self.prepare_shutdown()
        with mock.patch.object(self.runtime, "log", side_effect=RuntimeError("log probe")):
            with self.assertRaisesRegex(RuntimeError, "log probe"):
                self.runtime.shutdown()
        self.assert_closed()


class FakeStdin:
    def close(self):
        pass


class RaisingStdin:
    """A stdin whose close raises `error`, the first `times` times (None: every time)."""

    def __init__(self, error, times=1):
        self.error, self.times = error, times

    def close(self):
        if self.times is None or self.times > 0:
            if self.times:
                self.times -= 1
            raise self.error


class FakeProc:
    """A running service: it exits when waited on, unless told to fail."""

    def __init__(self, wait_error=None):
        self.stdin, self.rc, self.wait_error, self.killed = FakeStdin(), None, wait_error, False

    def wait(self, timeout=None):
        if self.wait_error and not self.killed:
            raise self.wait_error
        self.rc = 0
        return 0

    def poll(self):
        return self.rc

    def kill(self):
        self.killed = True


def supervised(events, procs):
    """A real Supervisor holding fake running services, one per (name, proc)."""
    entries = [SimpleNamespace(name=name) for name in procs]
    sup = supervisor.Supervisor(SimpleNamespace(services=lambda: entries), "unused", "unused", events=events, grace_s=0.0)
    for name, proc in procs.items():
        sup.nodes[name].state = "running"
        sup.nodes[name].run = SimpleNamespace(pid=1, proc=proc, job=None)
    return sup


class CoreShutdownIsFailureSafe(unittest.TestCase):
    """L1: every step is tried, whatever an earlier one raised, and the DB always closes."""

    def setUp(self):
        self.conn = sqlite3.connect(":memory:", isolation_level=None)
        self.addCleanup(self.conn.close)
        db.migrate(self.conn)
        self.runtime = core.Core("unused", registry.Registry({}, "", "", "", ""))
        self.runtime.conn = self.conn
        self.runtime.alog = actionlog.ActionLog(self.conn, self.runtime.tree.nodes())
        self.runtime.sup = mock.Mock()
        self.runtime.sup.status.return_value = {}

    def assert_closed(self):
        with self.assertRaises(sqlite3.ProgrammingError):
            self.conn.execute("SELECT 1")
        self.assertIsNone(self.runtime.conn)

    def kinds(self):
        return [r["kind"] for r in self.runtime.recorded]

    def test_failed_stop_all_still_does_the_bookkeeping_and_closes_db(self):
        self.runtime.sup.stop_all.side_effect = RuntimeError("stop_all probe")
        with self.assertRaisesRegex(RuntimeError, "stop_all probe"):
            self.runtime.shutdown()
        self.assertIn("core_stop", self.kinds())
        self.assert_closed()

    def test_failed_dispatcher_close_still_stops_services_and_closes_db(self):
        self.runtime.project_dispatcher = mock.Mock()
        self.runtime.project_dispatcher.close.side_effect = RuntimeError("dispatcher probe")
        with self.assertRaisesRegex(RuntimeError, "dispatcher probe"):
            self.runtime.shutdown()
        self.runtime.sup.stop_all.assert_called_once()
        self.assert_closed()

    def test_failed_worker_close_still_closes_the_other_workers(self):
        first, second = mock.Mock(), mock.Mock()
        first.close.side_effect = RuntimeError("worker probe")
        self.runtime.dispatch_worker, self.runtime.backup_worker = first, second
        with self.assertRaisesRegex(RuntimeError, "worker probe"):
            self.runtime.shutdown()
        second.close.assert_called_once()
        self.runtime.sup.stop_all.assert_called_once()
        self.assert_closed()

    def test_failed_status_write_still_tries_the_other_services(self):
        self.runtime.sup.status.return_value = {"one": {"state": "stopped", "restarts": 0, "last_exit": 0},
                                                "two": {"state": "stopped", "restarts": 0, "last_exit": 0}}
        seen = []

        def write(conn, name, *rest):
            seen.append(name)
            raise RuntimeError("status write probe")

        with mock.patch.object(core.control, "write_status", side_effect=write):
            with self.assertRaisesRegex(RuntimeError, "status write probe"):
                self.runtime.shutdown()
        self.assertEqual(seen, ["one", "two"])
        self.assertIn("core_stop", self.kinds())
        self.assert_closed()

    def test_interrupt_during_stop_all_still_closes_db(self):
        self.runtime.sup.stop_all.side_effect = KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            self.runtime.shutdown()
        self.assert_closed()

    def test_failed_db_close_still_clears_the_connection(self):
        conn = mock.Mock()
        conn.close.side_effect = sqlite3.OperationalError("close probe")
        self.runtime.conn = conn
        with self.assertRaisesRegex(sqlite3.OperationalError, "close probe"):
            self.runtime.shutdown()
        self.assertIsNone(self.runtime.conn)

    def test_the_first_failure_is_raised_and_every_later_one_is_reported_with_it(self):
        self.runtime.sup.stop_all.side_effect = RuntimeError("first probe")
        with mock.patch.object(self.runtime, "log", side_effect=ValueError("second probe")):
            with self.assertRaisesRegex(RuntimeError, "first probe") as caught:
                self.runtime.shutdown()
        self.assertIn("second probe", " ".join(caught.exception.__notes__))
        self.assert_closed()

    def test_failed_start_stays_the_visible_error_when_shutdown_fails_too(self):
        runtime = core.Core("unused", registry.Registry({}, "", "", "", ""))
        store = SimpleNamespace(open=lambda: self.conn)
        with mock.patch.object(core.db, "Store", return_value=store), \
                mock.patch.object(core.agent_work, "setup", side_effect=RuntimeError("start probe")), \
                mock.patch.object(runtime, "log", side_effect=ValueError("bookkeeping probe")):
            with self.assertRaisesRegex(RuntimeError, "start probe") as caught:
                runtime.run(threading.Event())
        self.assertIn("bookkeeping probe", " ".join(caught.exception.__notes__))
        self.assertIsNone(runtime.conn)
        with self.assertRaises(sqlite3.ProgrammingError):
            self.conn.execute("SELECT 1")

    def test_failed_shutdown_after_a_clean_run_is_still_raised(self):
        stop = threading.Event()
        stop.set()
        self.runtime.sup.stop_all.side_effect = RuntimeError("stop_all probe")
        with self.assertRaisesRegex(RuntimeError, "stop_all probe"):
            self.runtime.run(stop)
        self.assert_closed()


class SupervisorStopsEveryService(unittest.TestCase):
    """L1: one service whose stop fails never leaves the others running."""

    def test_a_failed_stop_event_still_stops_the_other_services(self):
        procs = {"one": FakeProc(), "two": FakeProc(), "three": FakeProc()}
        seen = []

        def events(kind, node, actor, **fields):
            seen.append(node)
            if node == "one":
                raise RuntimeError("event probe")

        sup = supervised(events, procs)
        with self.assertRaisesRegex(RuntimeError, "event probe"):
            sup.stop_all("core", "core_stop", then="stopped")
        self.assertEqual(seen, ["one", "two", "three"])
        self.assertEqual([p.rc for p in procs.values()], [0, 0, 0])
        self.assertEqual({n.state for n in sup.nodes.values()}, {"stopped"})
        self.assertEqual([n.run for n in sup.nodes.values()], [None, None, None])

    def test_a_service_that_cannot_be_waited_on_is_forced_and_the_others_still_stop(self):
        bad = FakeProc(wait_error=OSError("wait probe"))
        procs = {"bad": bad, "good": FakeProc()}
        sup = supervised(lambda *a, **k: None, procs)
        with self.assertRaisesRegex(OSError, "wait probe"):
            sup.stop_all("core", "core_stop", then="stopped")
        self.assertTrue(bad.killed)
        self.assertEqual(procs["good"].rc, 0)
        self.assertEqual({n.state for n in sup.nodes.values()}, {"stopped"})

    def test_an_interrupt_during_one_stop_still_stops_the_others(self):
        procs = {"one": FakeProc(wait_error=KeyboardInterrupt()), "two": FakeProc()}
        sup = supervised(lambda *a, **k: None, procs)
        with self.assertRaises(KeyboardInterrupt):
            sup.stop_all("core", "core_stop", then="stopped")
        self.assertTrue(procs["one"].killed)
        self.assertEqual(procs["two"].rc, 0)
        self.assertEqual({n.state for n in sup.nodes.values()}, {"stopped"})

    def test_a_service_that_cannot_be_stopped_is_not_reported_stopped(self):
        stuck = FakeProc()
        stuck.kill = mock.Mock(side_effect=PermissionError("kill probe"))
        stuck.wait = mock.Mock(side_effect=OSError("wait probe"))
        procs = {"stuck": stuck, "good": FakeProc()}
        sup = supervised(lambda *a, **k: None, procs)
        with self.assertRaisesRegex(OSError, "wait probe"):
            sup.stop_all("core", "core_stop", then="stopped")
        self.assertEqual(sup.nodes["stuck"].state, "running")
        self.assertIsNotNone(sup.nodes["stuck"].run)
        self.assertEqual(sup.nodes["good"].state, "stopped")

    def test_an_interrupt_at_stdin_close_still_stops_every_service(self):
        """M2: the first close raises; the later services still get their close, wait and force."""
        procs = {"one": FakeProc(), "two": FakeProc(), "three": FakeProc()}
        procs["one"].stdin = RaisingStdin(KeyboardInterrupt())
        sup = supervised(lambda *a, **k: None, procs)
        with self.assertRaises(KeyboardInterrupt):
            sup.stop_all("core", "core_stop", then="stopped")
        self.assertEqual([p.rc for p in procs.values()], [0, 0, 0])
        self.assertEqual({n.state for n in sup.nodes.values()}, {"stopped"})
        self.assertEqual([n.run for n in sup.nodes.values()], [None, None, None])

    def test_an_unexpected_error_at_stdin_close_still_stops_every_service(self):
        procs = {"one": FakeProc(), "two": FakeProc()}
        procs["one"].stdin = RaisingStdin(RuntimeError("close probe"))
        sup = supervised(lambda *a, **k: None, procs)
        with self.assertRaisesRegex(RuntimeError, "close probe"):
            sup.stop_all("core", "core_stop", then="stopped")
        self.assertEqual([p.rc for p in procs.values()], [0, 0])

    def test_the_first_close_failure_is_raised_and_the_later_ones_ride_on_it(self):
        procs = {"one": FakeProc(), "two": FakeProc(), "three": FakeProc()}
        procs["one"].stdin = RaisingStdin(KeyboardInterrupt())
        procs["two"].stdin = RaisingStdin(RuntimeError("second probe"))
        sup = supervised(lambda *a, **k: None, procs)
        with self.assertRaises(KeyboardInterrupt) as caught:
            sup.stop_all("core", "core_stop", then="stopped")
        self.assertIn("second probe", " ".join(caught.exception.__notes__))
        self.assertEqual([p.rc for p in procs.values()], [0, 0, 0])

    def test_a_broken_pipe_at_stdin_close_is_ordinary(self):
        procs = {"one": FakeProc(), "two": FakeProc()}
        procs["one"].stdin = RaisingStdin(BrokenPipeError("pipe probe"))
        sup = supervised(lambda *a, **k: None, procs)
        sup.stop_all("core", "core_stop", then="stopped")
        self.assertEqual([p.rc for p in procs.values()], [0, 0])
        self.assertEqual({n.state for n in sup.nodes.values()}, {"stopped"})

    def test_a_stdin_that_fails_every_time_never_skips_the_others(self):
        procs = {"one": FakeProc(), "two": FakeProc()}
        procs["one"].stdin = RaisingStdin(KeyboardInterrupt(), times=None)
        sup = supervised(lambda *a, **k: None, procs)
        with self.assertRaises(KeyboardInterrupt):
            sup.stop_all("core", "core_stop", then="stopped")
        self.assertEqual(procs["two"].rc, 0)
        self.assertEqual(sup.nodes["two"].state, "stopped")

    def test_a_single_stop_has_the_same_close_guard(self):
        procs = {"one": FakeProc()}
        procs["one"].stdin = RaisingStdin(KeyboardInterrupt())
        sup = supervised(lambda *a, **k: None, procs)
        with self.assertRaises(KeyboardInterrupt):
            sup.stop("one", "core", "paused", then="paused")
        self.assertEqual(procs["one"].rc, 0)
        self.assertEqual(sup.nodes["one"].state, "paused")

    def test_locked_database_during_stop_is_the_reachable_route(self):
        """The audit's route (read, not reproduced there): the stop event goes through Core.log to
        SQLite, and a locked DB raises. Real file DB, real lock, real Supervisor and Core.log."""
        base = tempfile.mkdtemp(prefix="jx-core-cleanup-")
        self.addCleanup(shutil.rmtree, base, ignore_errors=True)
        path = os.path.join(base, "locked.db")
        conn = sqlite3.connect(path, timeout=0, isolation_level=None)
        self.addCleanup(conn.close)
        db.migrate(conn)
        runtime = core.Core("unused", registry.Registry({}, "", "", "", ""))
        runtime.conn = conn
        runtime.alog = actionlog.ActionLog(conn, runtime.tree.nodes())
        procs = {"one": FakeProc(), "two": FakeProc()}
        runtime.sup = supervised(runtime.log, procs)
        blocker = sqlite3.connect(path, timeout=0, isolation_level=None)
        self.addCleanup(blocker.close)
        blocker.execute("BEGIN EXCLUSIVE")
        with self.assertRaisesRegex(sqlite3.OperationalError, "locked"):
            runtime.shutdown()
        self.assertEqual([p.rc for p in procs.values()], [0, 0])
        self.assertIsNone(runtime.conn)
        with self.assertRaises(sqlite3.ProgrammingError):
            conn.execute("SELECT 1")


def unstoppable():
    """L1: a live process no force can end: kill is denied, and every wait times out."""
    proc = FakeProc()
    proc.kill = mock.Mock(side_effect=PermissionError("kill probe"))
    proc.wait = mock.Mock(side_effect=subprocess.TimeoutExpired("service", 0))
    return proc


class UnconfirmedExitStaysHeld(unittest.TestCase):
    """L1: no reference is dropped and no "stopped" reported without a confirmed exit."""

    def setUp(self):
        self.seen = []

    def events(self, kind, node, actor, **fields):
        self.seen.append((kind, node))

    def assert_held(self, sup, name):
        self.assertEqual(sup.nodes[name].state, "running")
        self.assertIsNotNone(sup.nodes[name].run)
        self.assertEqual(sup.pids(), [1])
        self.assertEqual(sup.status()[name]["state"], "running")
        self.assertNotIn(("stop", name), self.seen)

    def test_kill_denied_plus_wait_timeout_stays_held_with_a_stop_failure(self):
        procs = {"stuck": unstoppable(), "good": FakeProc()}
        sup = supervised(self.events, procs)
        with self.assertRaisesRegex(supervisor.StopUnconfirmed, "stuck"):
            sup.stop_all("core", "core_stop", then="stopped")
        procs["stuck"].kill.assert_called()
        self.assert_held(sup, "stuck")
        self.assertEqual(procs["good"].rc, 0)
        self.assertEqual(sup.nodes["good"].state, "stopped")
        self.assertIn(("stop", "good"), self.seen)

    def test_a_single_stop_reports_it_too(self):
        procs = {"stuck": unstoppable()}
        sup = supervised(self.events, procs)
        with self.assertRaises(supervisor.StopUnconfirmed):
            sup.stop("stuck", "core", "paused", then="paused")
        self.assert_held(sup, "stuck")

    def test_the_failed_stop_path_also_needs_a_confirmed_exit(self):
        """wait raises something else first, so the catch path forces it: same rule there."""
        proc = unstoppable()
        proc.wait.side_effect = [OSError("wait probe"), subprocess.TimeoutExpired("service", 0)]
        sup = supervised(self.events, {"stuck": proc})
        with self.assertRaisesRegex(OSError, "wait probe") as caught:
            sup.stop_all("core", "core_stop", then="stopped")
        self.assertIn("StopUnconfirmed", " ".join(caught.exception.__notes__))
        self.assert_held(sup, "stuck")

    def test_a_job_that_cannot_end_it_keeps_the_job_and_the_reference(self):
        proc = FakeProc()
        proc.wait = mock.Mock(side_effect=subprocess.TimeoutExpired("service", 0))
        job = mock.Mock()
        sup = supervised(self.events, {"stuck": proc})
        sup.nodes["stuck"].run.job = job
        with self.assertRaises(supervisor.StopUnconfirmed):
            sup.stop_all("core", "core_stop", then="stopped")
        job.terminate.assert_called()
        job.close.assert_not_called()
        self.assert_held(sup, "stuck")

    def test_it_is_forced_once_not_twice(self):
        proc = unstoppable()
        sup = supervised(self.events, {"stuck": proc})
        with self.assertRaises(supervisor.StopUnconfirmed):
            sup.stop_all("core", "core_stop", then="stopped")
        self.assertEqual(proc.kill.call_count, 1)

    def test_a_held_service_that_exits_later_is_seen_by_the_next_poll(self):
        proc = unstoppable()
        sup = supervised(self.events, {"stuck": proc})
        sup.nodes["stuck"].entry.restart, sup.nodes["stuck"].entry.window_s = "never", 60
        with self.assertRaises(supervisor.StopUnconfirmed):
            sup.stop_all("core", "core_stop", then="stopped")
        proc.rc = 9
        sup.poll()
        self.assertIsNone(sup.nodes["stuck"].run)
        self.assertEqual(sup.nodes["stuck"].last_exit, 9)
        self.assertEqual(sup.nodes["stuck"].state, "stopped")
        self.assertIn(("exit", "stuck"), self.seen)

    def test_shutdown_keeps_it_visible_and_still_closes_the_db(self):
        conn = sqlite3.connect(":memory:", isolation_level=None)
        self.addCleanup(conn.close)
        db.migrate(conn)
        runtime = core.Core("unused", registry.Registry({}, "", "", "", ""))
        runtime.conn = conn
        runtime.alog = actionlog.ActionLog(conn, runtime.tree.nodes())
        runtime.sup = supervised(self.events, {"stuck": unstoppable()})
        with self.assertRaises(supervisor.StopUnconfirmed):
            runtime.shutdown()
        self.assertIsNone(runtime.conn)
        self.assert_held(runtime.sup, "stuck")


if __name__ == "__main__":
    unittest.main()
