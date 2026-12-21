"""Audit S4B-01: the backup snapshot never reaches SQLite through a pre-existing link.

Before ANY sqlite3.connect on <JARVIS_HOME>\\backup-work\\snapshot.db, snapshot.db and each SQLite
sidecar (-wal, -shm, -journal) pass the full entry guard (regular file or absent, not a reparse
point, one name, in place, not on the AITOOLS volume). The audit's probe hard-linked
snapshot.db-shm to a canary BEFORE run_backup; SQLite then wrote its shared memory through it.
Here every sidecar (and the snapshot file itself) is linked to a canary first: the backup is
refused as unsafe_work, sqlite3.connect is never called on the snapshot, the cipher never runs and
the canary keeps its bytes. All fixtures are disposable C: temp folders; no link points at T:."""
import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import remove_fixture, temp_home  # noqa: E402
from test_backup import KEY, NOW, SRC  # noqa: E402
from jarvis_engine import backup, config, dataroot, db  # noqa: E402

CANARY = b"KEEP" * 32768  # 131,072 bytes, as in the audit's probe


class SnapshotLinks(unittest.TestCase):
    def setUp(self):
        self._h = temp_home()
        self.base, self.home, self.vols = self._h.__enter__()
        self.addCleanup(self._h.__exit__, None, None, None)
        self.conn = db.Store(self.home, self.base, self.vols).open()
        self.addCleanup(self.conn.close)
        self.local = tempfile.mkdtemp(prefix="jx-bk-snap-")
        self.addCleanup(remove_fixture, self.local)
        self.outside = tempfile.mkdtemp(prefix="jx-bk-canary-")
        self.addCleanup(remove_fixture, self.outside)
        self.work = dataroot.ensure_dir(self.home, backup.WORK, self.base, self.vols)
        self.crypt_calls = []

    def crypt(self, *args):
        self.crypt_calls.append(args)
        raise backup.BackupFailed("test_stop_after_snapshot")

    def plant(self, name):
        canary = Path(self.outside, "canary-" + name)
        canary.write_bytes(CANARY)
        os.link(canary, Path(self.work, name))
        return canary

    def connects(self):
        """Patch sqlite3.connect to record every open of a file in backup-work (and pass it on)."""
        seen, real = [], sqlite3.connect
        work = os.path.normcase(self.work)

        def spy(path, *a, **kw):
            if os.path.normcase(os.path.abspath(str(path))).startswith(work):
                seen.append(str(path))
            return real(path, *a, **kw)
        return seen, mock.patch("sqlite3.connect", spy)

    def test_a_static_link_on_the_snapshot_or_any_sidecar_is_refused_before_connect(self):
        for name in [backup.SNAP + s for s in ("",) + dataroot.SQLITE_SIDECARS]:
            with self.subTest(name=name):
                self.crypt_calls = []
                canary = self.plant(name)
                seen, patch = self.connects()
                with patch, self.assertRaises(backup.BackupFailed) as cm:
                    backup.run_backup(self.conn, self.home, self.base, self.vols,
                                      config.BackupConfig(local_dir=self.local),
                                      backup.Wiring(lambda: KEY, self.crypt), str(SRC), now=NOW)
                self.assertTrue(cm.exception.category.startswith("unsafe_work"), cm.exception.category)
                self.assertEqual(seen, [], "sqlite3.connect was reached on the snapshot")
                self.assertEqual(self.crypt_calls, [], "the cipher ran")
                self.assertEqual(canary.read_bytes(), CANARY, "the canary changed")
                self.assertTrue(Path(self.work, name).exists(), "the linked entry is left for CJ to look at")
                os.remove(Path(self.work, name))

    def test_the_snapshot_open_itself_checks_every_sidecar_before_connect(self):
        """Not only the leftover cleanup: snapshot() runs the entry guard right before its connect."""
        for suffix in dataroot.SQLITE_SIDECARS:
            with self.subTest(suffix=suffix):
                canary = self.plant(backup.SNAP + suffix)
                seen, patch = self.connects()
                with patch, self.assertRaisesRegex(backup.BackupFailed, "unsafe_work:redirected"):
                    backup.snapshot(self.conn, self.work, self.base, self.vols)
                self.assertEqual(seen, [])
                self.assertEqual(canary.read_bytes(), CANARY)
                self.assertFalse(Path(self.work, backup.SNAP).exists(), "nothing was created")
                os.remove(Path(self.work, backup.SNAP + suffix))

    def test_a_clean_snapshot_still_works_and_leaves_no_sidecar(self):
        path, version = backup.snapshot(self.conn, self.work, self.base, self.vols)
        self.assertEqual(version, db.SCHEMA_VERSION)
        c = sqlite3.connect(path)
        try:
            self.assertEqual(c.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        finally:
            c.close()
        left = sorted(os.listdir(self.work))
        self.assertEqual([n for n in left if n != backup.SNAP and not n.startswith(backup.SNAP + "-")], [])
        dataroot.check_entries(self.work, [backup.SNAP + s for s in ("",) + dataroot.SQLITE_SIDECARS],
                               self.base, self.vols)


if __name__ == "__main__":
    unittest.main()
