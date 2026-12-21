"""A108-02: CJ's first restore failed with "RESTORE FAILED (X5 restore): FAILED: PermissionError;
Jarvis is stopped". On Windows a file another program holds open cannot be moved; right after the
JarvisEngine task stops, the core's helpers (ended by Windows when the core's job closes) can still
hold jarvis.db for a moment. These tests hold the live set open on a disposable root and check that
the R3 restore waits for it, names the holder when it never lets go, puts back whatever it had
moved, and puts the previous set back on any later failure, so the live database is never left
missing or half restored. The PowerShell side (stop the holders, always start Jarvis again) is in
test_backup_scripts.ps1 (run by test_backup_ps.py)."""
import os
import sqlite3
import sys
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from deploy_support import jarvis_release as jr, remove_root, temp_root  # noqa: E402


def make_db(path, version, rows=0):
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE schema_version (version INTEGER NOT NULL)")
    c.execute("CREATE TABLE events (n INTEGER)")
    c.execute("INSERT INTO schema_version VALUES (?)", (version,))
    c.executemany("INSERT INTO events VALUES (?)", [(i,) for i in range(rows)])
    c.commit()
    c.close()


def version_of(path):
    return jr.schema(path)[1]


@unittest.skipUnless(os.name == "nt", "Windows file sharing rules")
class HeldDatabase(unittest.TestCase):
    def setUp(self):
        self.root = temp_root()
        self.addCleanup(remove_root, self.root)
        self.home = os.path.join(self.root, "home")
        self.data = os.path.join(self.home, "data")
        os.makedirs(self.data)
        self.db = os.path.join(self.data, "jarvis.db")
        make_db(self.db, 5, rows=3)
        with open(self.db + "-wal", "wb") as f:
            f.write(b"")  # a sidecar, as a running engine leaves one
        self.backups = os.path.join(self.root, "backups")
        os.makedirs(self.backups)
        self.backup = os.path.join(self.root, "restore-work", "jarvis.db")
        os.makedirs(os.path.dirname(self.backup))
        make_db(self.backup, 4)

    def restore(self, **kw):
        return jr.restore_db(self.home, self.backup, "v1.0.3", self.backups, self.root, **kw)

    def kept_folders(self):
        return [n for n in os.listdir(self.backups) if n.startswith("rolled-back_")]

    def test_a_held_database_is_waited_for(self):
        held = open(self.db, "rb")
        threading.Timer(1.5, held.close).start()
        started = time.monotonic()
        keep, version = self.restore(wait_s=15)
        self.assertGreaterEqual(time.monotonic() - started, 1.0)
        self.assertEqual(version, 4)
        self.assertEqual(version_of(self.db), 4)
        self.assertEqual(version_of(os.path.join(keep, "jarvis.db")), 5)
        self.assertTrue(os.path.exists(os.path.join(keep, "jarvis.db-wal")))

    def test_never_released_names_the_holder_and_changes_nothing(self):
        held = open(self.db, "rb")
        self.addCleanup(held.close)
        with self.assertRaises(jr.Refused) as cm:
            self.restore(wait_s=1)
        msg = str(cm.exception)
        self.assertIn("still in use by", msg)
        self.assertIn("(pid %d)" % os.getpid(), msg)
        self.assertIn("nothing was changed", msg)
        held.close()
        self.assertEqual(version_of(self.db), 5)
        self.assertTrue(os.path.exists(self.db + "-wal"))
        self.assertEqual(self.kept_folders(), [])

    def test_a_held_sidecar_puts_back_what_was_moved(self):
        held = open(self.db + "-wal", "rb")  # jarvis.db moves first, then the WAL is refused
        self.addCleanup(held.close)
        with self.assertRaises(jr.Refused):
            self.restore(wait_s=0.6)
        held.close()
        self.assertEqual(version_of(self.db), 5)
        self.assertTrue(os.path.exists(self.db + "-wal"))
        self.assertEqual(self.kept_folders(), [])

    def test_the_holder_answer_names_this_process(self):
        with open(self.db, "rb"):
            who = jr.db_holders([self.db, self.db + "-wal", self.db + "-shm"])
        self.assertTrue(any("(pid %d)" % os.getpid() in w for w in who), who)
        self.assertEqual(jr.db_holders([self.db]), [])

    def test_a_bad_backup_puts_the_previous_set_back(self):
        with open(self.backup, "wb") as f:
            f.write(b"this is not a database" * 100)
        with self.assertRaises(jr.Refused) as cm:
            self.restore(wait_s=1)
        self.assertIn("the previous database was put back", str(cm.exception))
        self.assertEqual(version_of(self.db), 5)
        self.assertTrue(os.path.exists(self.db + "-wal"))
        c = sqlite3.connect(self.db)
        try:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM events").fetchone()[0], 3)
        finally:
            c.close()

    def test_the_wait_uses_the_injected_clock(self):
        held = open(self.db, "rb")
        self.addCleanup(held.close)
        ticks, naps = [0.0], []

        def clock():
            return ticks[0]

        def sleep(s):
            naps.append(s)
            ticks[0] += s
        with self.assertRaises(jr.Refused) as cm:
            self.restore(wait_s=3, sleep=sleep, clock=clock, holders=lambda paths: ["fake.exe (pid 7)"])
        self.assertIn("fake.exe (pid 7) after 3 s", str(cm.exception))
        self.assertEqual(naps, [0.5] * 6)


class CommandLine(unittest.TestCase):
    def test_restore_db_takes_a_wait(self):
        import argparse
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), self.assertRaises(SystemExit):
            jr.main(["restore-db", "--help"])
        self.assertIn("--wait", buf.getvalue())
        self.assertTrue(argparse)


if __name__ == "__main__":
    unittest.main()
