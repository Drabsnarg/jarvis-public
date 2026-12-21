"""v1.1.32 (D146) speed: the cost of opening the guarded store, on temp data roots only.

Measured cause (70_LOGS/v1132_speed_cause.md): every dashboard GET opens the store, and every open ran
PRAGMA integrity_check (about 0.63 s on CJ's 30 MB database, and the checks do not overlap: 32 at once took a 12.6 s
median) plus migrate()'s BEGIN IMMEDIATE (the write lock), so a read waited behind any engine write.

The contract after v1.1.32 (db.py docstring):
  - integrity_check runs at the first open in each process, again whenever the database file changed on disk (identity,
    size or modified time) and at least every INTEGRITY_MAX_AGE_S; a failure refuses to open (unchanged), and the
    refusal is not remembered as "verified";
  - migrate() takes the write lock only when the schema is older than this engine (a lock-free read first);
  - the WAL switch is skipped when the file is already in WAL mode.
Every guard check (data root, pinned file, sidecars) still runs on every open."""
import contextlib
import os
import sqlite3
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import temp_home  # noqa: E402
from jarvis_engine import db  # noqa: E402


@contextlib.contextmanager
def traced():
    """Every SQL statement run on connections Store opens while active."""
    seen = []
    real = sqlite3.connect

    def connect(*a, **kw):
        conn = real(*a, **kw)
        conn.set_trace_callback(seen.append)
        return conn

    with mock.patch.object(db.sqlite3, "connect", connect):
        yield seen


def count(seen, needle):
    return sum(1 for s in seen if needle in s.lower().replace(" ", ""))


class IntegrityOncePerProcess(unittest.TestCase):
    def setUp(self):
        getattr(db, "forget_verified", lambda: None)()  # a clean process view for each test (absent before v1.1.32)

    def test_a_second_open_of_an_unchanged_file_skips_integrity_check(self):
        with temp_home() as (base, home, vols):
            store = db.Store(home, base, vols)
            with store.connect():
                pass  # creates and migrates the file; the last close checkpoints it (the file changes on disk)
            db.forget_verified() if hasattr(db, "forget_verified") else None  # as a new process would see it
            with traced() as seen:
                with store.connect():
                    pass
            self.assertEqual(count(seen, "integrity_check"), 1, "the first open in a process checks")
            with traced() as seen:
                with store.connect():
                    pass
            self.assertEqual(count(seen, "integrity_check"), 0, "an unchanged file is not re-checked")

    def test_a_changed_file_is_checked_again(self):
        with temp_home() as (base, home, vols):
            store = db.Store(home, base, vols)
            with store.connect() as c:
                c.execute("CREATE TABLE filler (x TEXT)")
                c.executemany("INSERT INTO filler VALUES (?)", [("x" * 500,) for _ in range(50)])
                c.execute("PRAGMA wal_checkpoint(TRUNCATE)")  # the main file changes on disk
            with traced() as seen:
                with store.connect():
                    pass
            self.assertEqual(count(seen, "integrity_check"), 1)

    def test_the_check_is_repeated_after_the_maximum_age(self):
        with temp_home() as (base, home, vols):
            store = db.Store(home, base, vols)
            with store.connect():
                pass
            with mock.patch.object(db, "INTEGRITY_MAX_AGE_S", 0):
                with traced() as seen:
                    with store.connect():
                        pass
            self.assertEqual(count(seen, "integrity_check"), 1)

    def test_a_corrupt_file_stays_refused(self):
        with temp_home() as (base, home, vols):
            store = db.Store(home, base, vols)
            with store.connect() as c:
                c.execute("CREATE TABLE filler (x TEXT)")
                c.executemany("INSERT INTO filler VALUES (?)", [("x" * 500,) for _ in range(400)])
                c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            with store.connect():
                pass  # verified
            raw = bytearray(Path(store.path).read_bytes())
            for i in range(3 * 4096, min(len(raw), 6 * 4096)):
                raw[i] = 0xFF
            Path(store.path).write_bytes(bytes(raw))
            for _ in range(2):
                with self.assertRaises(db.DbRefused):
                    store.open()

    def test_a_failed_check_is_not_remembered_as_verified(self):
        with temp_home() as (base, home, vols):
            store = db.Store(home, base, vols)
            with mock.patch.object(db, "_integrity_ok", return_value=False):
                with self.assertRaisesRegex(db.DbRefused, "integrity"):
                    store.open()
            with traced() as seen:
                with store.connect():
                    pass
            self.assertEqual(count(seen, "integrity_check"), 1)


class CheckpointRecheck(unittest.TestCase):
    """Full suite run 1 (2026-12-01, 70_LOGS/v1132_full_clean.txt): a write, then the last connection's close
    checkpoints the WAL into the main file; the next open saw a changed file and ran the FULL check again (~0.58 s on
    the seeded store, test_v1132_chat_speed failed 2 of 3 alone). The same file (same identity) changed only in size
    or time is re-checked for STRUCTURE (integrity_check with ignore_check_constraints, ~0.09 s; it still finds damaged
    pages); the full check (CHECK constraints too) stays for the first open, a replaced file and the maximum age; the
    constraints are on again before the connection is used."""

    def setUp(self):
        getattr(db, "forget_verified", lambda: None)()

    def verified_store(self, home, base, vols):
        store = db.Store(home, base, vols)
        with store.connect():
            pass
        db.forget_verified()
        with store.connect():
            pass  # verified (full) for this unchanged file
        return store

    def test_a_checkpointed_file_gets_the_structure_check_with_constraints_back_on(self):
        with temp_home() as (base, home, vols):
            store = self.verified_store(home, base, vols)
            with store.connect() as c:
                c.execute("CREATE TABLE filler (x TEXT)")
                c.executemany("INSERT INTO filler VALUES (?)", [("x" * 500,) for _ in range(50)])
                c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            full_at = [v[1] for v in db._verified.values()]
            with traced() as seen:
                with store.connect() as c:
                    on = c.execute("PRAGMA ignore_check_constraints").fetchone()[0]
            self.assertEqual([v[1] for v in db._verified.values()], full_at, "a checkpoint never postpones the full check")
            self.assertEqual(count(seen, "integrity_check"), 1)
            self.assertEqual(count(seen, "ignore_check_constraints=on"), 1, "structure check only")
            self.assertEqual(on, 0, "CHECK constraints are enforced again")

    def test_a_replaced_file_gets_the_full_check(self):
        with temp_home() as (base, home, vols):
            store = self.verified_store(home, base, vols)
            copy = store.path + ".copy"
            src = sqlite3.connect(store.path)
            dst = sqlite3.connect(copy)
            src.backup(dst)
            dst.close()
            src.close()
            os.replace(copy, store.path)  # a new file under the same name (a restore)
            with traced() as seen:
                with store.connect():
                    pass
            self.assertEqual(count(seen, "integrity_check"), 1)
            self.assertEqual(count(seen, "ignore_check_constraints=on"), 0, "a replaced file gets the full check")

    def test_the_maximum_age_gets_the_full_check(self):
        with temp_home() as (base, home, vols):
            store = self.verified_store(home, base, vols)
            with mock.patch.object(db, "INTEGRITY_MAX_AGE_S", 0):
                with traced() as seen:
                    with store.connect():
                        pass
            self.assertEqual(count(seen, "ignore_check_constraints=on"), 0)
            self.assertEqual(count(seen, "integrity_check"), 1)


class NoWriteLockOnOpen(unittest.TestCase):
    def setUp(self):
        getattr(db, "forget_verified", lambda: None)()

    def test_an_open_does_not_wait_for_another_writer_when_the_schema_is_current(self):
        with temp_home() as (base, home, vols):
            store = db.Store(home, base, vols)
            with store.connect():
                pass
            other = sqlite3.connect(store.path, isolation_level=None, check_same_thread=False)
            other.execute("BEGIN IMMEDIATE")  # an engine write in progress
            other.execute("CREATE TABLE writer_busy (i)")
            box = {}

            def opener():
                t = time.perf_counter()
                try:
                    with store.connect() as c:
                        box["v"] = c.execute("SELECT MAX(version) FROM schema_version").fetchone()[0]
                except Exception as ex:  # noqa: BLE001  (reported below)
                    box["err"] = repr(ex)
                box["s"] = time.perf_counter() - t

            th = threading.Thread(target=opener, daemon=True)
            th.start()
            th.join(3.0)
            finished = not th.is_alive()
            other.execute("ROLLBACK")
            other.close()
            th.join(35)
            self.assertTrue(finished, "the open waited for the other writer (%s)" % box)
            self.assertEqual(box.get("v"), db.SCHEMA_VERSION, box)

    def test_an_older_schema_still_migrates(self):
        with temp_home() as (base, home, vols):
            store = db.Store(home, base, vols)
            with store.connect() as c:
                c.execute("DELETE FROM schema_version WHERE version = ?", (db.SCHEMA_VERSION,))
            with mock.patch.object(db, "MIGRATIONS", [m for m in db.MIGRATIONS if m[0] < db.SCHEMA_VERSION] + [
                    (db.SCHEMA_VERSION, ["CREATE TABLE IF NOT EXISTS v1132_probe (i INTEGER)"])]):
                with store.connect() as c:
                    self.assertEqual(c.execute("SELECT MAX(version) FROM schema_version").fetchone()[0], db.SCHEMA_VERSION)
                    self.assertEqual(c.execute("SELECT COUNT(*) FROM sqlite_master WHERE name='v1132_probe'").fetchone()[0], 1)

    def test_the_wal_switch_is_skipped_when_already_wal(self):
        with temp_home() as (base, home, vols):
            store = db.Store(home, base, vols)
            with store.connect():
                pass
            with traced() as seen:
                with store.connect() as c:
                    self.assertEqual(c.execute("PRAGMA journal_mode").fetchone()[0], "wal")
            self.assertEqual(count(seen, "journal_mode=wal"), 0)


class OpenCost(unittest.TestCase):
    """A realistic action log (CHECK constraints on every row are most of integrity_check's cost)."""

    def setUp(self):
        getattr(db, "forget_verified", lambda: None)()

    def test_opens_after_the_first_are_fast_even_32_at_once(self):
        with temp_home() as (base, home, vols):
            store = db.Store(home, base, vols)
            with store.connect() as c:
                c.execute("CREATE TABLE bulk (a TEXT CHECK (a IN ('x','y','z')), b TEXT CHECK (length(b) < 999))")
                c.execute("BEGIN")
                c.executemany("INSERT INTO bulk VALUES ('x', ?)", [("p" * 80,) for _ in range(150000)])
                c.execute("COMMIT")
                c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            with store.connect():
                pass  # the one check for this file in this process
            times = []

            def one():
                t = time.perf_counter()
                with store.connect() as c:
                    c.execute("SELECT 1").fetchone()
                times.append(time.perf_counter() - t)
            ths = [threading.Thread(target=one) for _ in range(32)]
            for th in ths:
                th.start()
            for th in ths:
                th.join(60)
            times.sort()
            median = times[len(times) // 2]
            print("V1132 OPEN x32 median %.1f ms max %.1f ms" % (median * 1000, times[-1] * 1000))
            self.assertEqual(len(times), 32)
            self.assertLess(median, 0.5, "32 concurrent opens: median %.3f s" % median)


if __name__ == "__main__":
    unittest.main()
