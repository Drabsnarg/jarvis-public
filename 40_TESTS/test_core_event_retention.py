"""Long-running core diagnostics stay bounded without dropping durable audit events.

Real SQLite migrations/action-log writes run in memory; no runtime, host data or
provider is opened. Worker logging uses a connection owned by its actual thread.
"""
import sqlite3
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
from jarvis_engine import actionlog, core, db, registry, worker  # noqa: E402


class CoreEventRetention(unittest.TestCase):
    def new_core(self, events=None):
        reg = registry.Registry({}, "", "", "", "")
        return core.Core("unused", reg, events=events)

    def connection(self):
        conn = sqlite3.connect(":memory:", isolation_level=None)
        db.migrate(conn)
        return conn

    def assert_history(self, runtime, total):
        records = list(runtime.recorded)
        self.assertEqual(len(records), core.RECORDED_EVENT_LIMIT)
        self.assertEqual([r["count"] for r in records],
                         list(range(total - core.RECORDED_EVENT_LIMIT, total)))

    def test_core_retains_recent_diagnostics_and_every_durable_event_and_callback(self):
        seen = []
        runtime = self.new_core(events=lambda *args, **fields: seen.append(fields["count"]))
        conn = self.connection()
        self.addCleanup(conn.close)
        runtime.alog = actionlog.ActionLog(conn, runtime.tree.nodes())
        total = core.RECORDED_EVENT_LIMIT * 3
        for i in range(total):
            runtime.log("job_run", "jarvis", "scheduler", code="ok", count=i)
        self.assert_history(runtime, total)
        self.assertEqual(seen, list(range(total)))
        self.assertEqual(conn.execute("SELECT count FROM action_log ORDER BY id").fetchall(),
                         [(i,) for i in range(total)])

    def test_worker_retains_recent_diagnostics_and_every_durable_event(self):
        runtime = self.new_core()
        total = core.RECORDED_EVENT_LIMIT * 3
        background = worker.Worker("retention-test", self.connection)
        self.addCleanup(background.close)

        def log_pass(conn):
            log = runtime.logger_for(conn)
            for i in range(total):
                log("job_run", "jarvis", "scheduler", code="ok", count=i)
            return conn.execute("SELECT count FROM action_log ORDER BY id").fetchall()

        self.assertTrue(background.submit(log_pass))
        self.assertTrue(background.wait(10))
        self.assertIsNone(background.take_error())
        self.assert_history(runtime, total)
        self.assertEqual(background.result, [(i,) for i in range(total)])
        self.assertTrue(background.close())
        self.assertFalse(background.alive())


class RecordedConcurrentRead(unittest.TestCase):
    """L2: a reader of Core.recorded must survive appends from other threads."""

    def new_core(self):
        return core.Core("unused", registry.Registry({}, "", "", "", ""))

    def test_a_reader_is_not_disturbed_by_an_append_during_its_iteration(self):
        runtime = self.new_core()
        for i in range(3):
            runtime.log("job_run", "jarvis", "scheduler", code="ok", count=i)
        reader = iter(runtime.recorded)
        self.assertEqual(next(reader)["count"], 0)
        runtime.log("job_run", "jarvis", "scheduler", code="ok", count=3)
        self.assertEqual([r["count"] for r in reader], [1, 2])  # the state the read began with
        self.assertEqual([r["count"] for r in runtime.recorded], [0, 1, 2, 3])

    def test_two_thousand_reads_during_constant_appends_raise_nothing(self):
        runtime = self.new_core()
        conn = sqlite3.connect(":memory:", isolation_level=None, check_same_thread=False)
        self.addCleanup(conn.close)
        db.migrate(conn)
        worker_log = runtime.logger_for(conn)
        for i in range(core.RECORDED_EVENT_LIMIT):  # full from the start: each read walks the whole list
            runtime.log("job_run", "jarvis", "scheduler", code="ok", count=i)
        interval = sys.getswitchinterval()
        self.addCleanup(sys.setswitchinterval, interval)
        sys.setswitchinterval(1e-5)  # switch often, so appends land inside a read
        stop = threading.Event()
        written = []

        def append():
            n = 0
            while not stop.is_set():
                worker_log("job_run", "jarvis", "scheduler", code="ok", count=n)
                n += 1
            written.append(n)

        def read(errors):
            for _ in range(2000):
                try:
                    seen = [r["kind"] for r in runtime.recorded]
                    self.assertLessEqual(len(seen), core.RECORDED_EVENT_LIMIT)
                except RuntimeError as ex:
                    errors.append(str(ex))

        errors = []
        writer = threading.Thread(target=append)
        writer.start()
        try:
            read(errors)
        finally:
            stop.set()
            writer.join(30)
        self.assertFalse(writer.is_alive())
        self.assertEqual(errors[:1], [], "%d of 2000 reads raised" % len(errors))
        self.assertGreater(written[0], 0, "no append ran during the reads")
        self.assertEqual(len(runtime.recorded), core.RECORDED_EVENT_LIMIT)  # the cap still holds
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM action_log").fetchone()[0], written[0])  # durable rows intact


if __name__ == "__main__":
    unittest.main()
