"""Audit S4B-06: what the doctor really shows after a restore, and the uninstall wording.

A backup's snapshot is taken BEFORE that backup's own success record is written, so a restored
database never lists the file it came from as a good backup: its "last good backup" is the newest
backup recorded before the copy was made (or "none yet"). restore-jarvis.ps1 now notes the restore
truthfully in the restored database ("run backup cj_cli restored from=<file>", stamped with the
restore time), and the doctor shows it as "last restore", without any fake backup record.

The real sequence on a disposable guarded root: two real backups (the pinned cipher, a TEST key),
decrypt the second, unpack it, the R3 restore, note-restore, then the doctor."""
import datetime as dt
import io
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from alert_support import FakeSecretBackend  # noqa: E402
from deploy_support import REPO, jarvis_release as jr  # noqa: E402
from engine_support import remove_fixture, temp_home  # noqa: E402
from test_backup import CRYPT, KEY, NOW, SRC  # noqa: E402
from jarvis_engine import actionlog, backup, cli, config, core, db, keystore, registry  # noqa: E402


class AfterRestore(unittest.TestCase):
    def setUp(self):
        self._h = temp_home()
        self.base, self.home, self.vols = self._h.__enter__()
        self.addCleanup(self._h.__exit__, None, None, None)
        self.local = tempfile.mkdtemp(prefix="jx-bk-restore-")
        self.addCleanup(remove_fixture, self.local)
        self.reg = registry.load(agents=tuple(config.load().agents), job_functions=tuple(core.JOB_FUNCTIONS))

    def backup_now(self, conn, log, when):
        res = backup.run_backup(conn, self.home, self.base, self.vols, config.BackupConfig(local_dir=self.local),
                                backup.Wiring(lambda: KEY, CRYPT), str(SRC), "v1.0.0", now=when)
        self.assertEqual(backup.record(conn, log, "cj_cli", result=res), "ok")
        return res["file"]

    def doctor(self):
        out = io.StringIO()
        cli.main(["doctor"], environ={"JARVIS_HOME": self.home}, allowed_base=self.base, resolver=self.vols, reg=self.reg,
                 out=out, require_release=False, secrets=keystore.AlertSecrets(FakeSecretBackend()),
                 task_query=lambda: "not installed")
        return out.getvalue()

    def test_the_doctor_after_a_restore_says_what_really_happened(self):
        with db.Store(self.home, self.base, self.vols).connect() as conn:
            log = actionlog.ActionLog(conn, ["jarvis", "backup"])
            first = self.backup_now(conn, log, NOW)
            second = self.backup_now(conn, log, NOW + dt.timedelta(days=1))
        self.assertIn("last good backup: %s" % second, self.doctor())
        # restore the second copy the way restore-jarvis.ps1 does (X2-X5b), on the guarded root
        work = jr.safe_makedirs(os.path.join(self.base, "restore-work", "t1"), self.base, self.vols)
        plain = os.path.join(work, "bundle.zip")
        CRYPT("decrypt", os.path.join(self.local, second), plain, KEY)
        unpacked, _v = jr.unpack_backup(plain, work, self.base, self.vols)
        jr.restore_db(self.home, unpacked, "v1.0.0", os.path.join(self.base, "backups"), self.base, self.vols)
        before = dt.datetime.now(dt.timezone.utc) - dt.timedelta(seconds=5)
        ts, detail = jr.note_restore(self.home, second, self.base, self.vols)
        self.assertEqual(detail, "from=" + second)
        self.assertGreaterEqual(dt.datetime.fromisoformat(ts), before, "stamped with the restore time")
        with db.Store(self.home, self.base, self.vols).connect() as conn:
            good, _attempt = backup.last(conn)
            self.assertEqual(good[1], "file=%s,offsite=off" % first,
                             "the copy's own history: the backup recorded before it was made")
            self.assertEqual(backup.last_restore(conn), (ts, second))
            n_ok = conn.execute("SELECT COUNT(*) FROM action_log WHERE kind = 'job_run' AND node = 'backup' AND "
                                "code = 'ok'").fetchone()[0]
            self.assertEqual(n_ok, 1, "no backup record was made up for the restored file")
        text = self.doctor()
        self.assertIn("[info] last good backup: %s" % first, text)
        self.assertIn("[info] last restore: from %s, at %s UTC" % (second, ts[:19].replace("T", " ")), text)
        self.assertNotIn("last good backup: %s" % second, text)

    def test_a_restore_of_the_first_backup_shows_none_yet(self):
        with db.Store(self.home, self.base, self.vols).connect() as conn:
            only = self.backup_now(conn, actionlog.ActionLog(conn, ["jarvis", "backup"]), NOW)
        work = jr.safe_makedirs(os.path.join(self.base, "restore-work", "t2"), self.base, self.vols)
        plain = os.path.join(work, "bundle.zip")
        CRYPT("decrypt", os.path.join(self.local, only), plain, KEY)
        with zipfile.ZipFile(plain) as z:
            self.assertIn("jarvis.db", z.namelist())
        unpacked, _v = jr.unpack_backup(plain, work, self.base, self.vols)
        jr.restore_db(self.home, unpacked, "v1.0.0", os.path.join(self.base, "backups"), self.base, self.vols)
        jr.note_restore(self.home, only, self.base, self.vols)
        text = self.doctor()
        self.assertIn("[info] last good backup: none yet", text)
        self.assertIn("[info] last restore: from %s" % only, text)

    def test_note_restore_refuses_a_redirected_data_folder_and_names_only_backup_files(self):
        with db.Store(self.home, self.base, self.vols).connect():
            pass
        ts, detail = jr.note_restore(self.home, r"C:\elsewhere\notes.txt", self.base, self.vols)
        self.assertEqual(detail, "from=other_file")
        with self.assertRaises(jr.Refused):
            jr.note_restore(os.path.join(self.base, "no-such-home"), "x", self.base, self.vols)


class UninstallWording(unittest.TestCase):
    def test_the_uninstall_script_stops_the_task_before_removing_it(self):
        """The checklist says: the script stops Jarvis at once, then removes the task."""
        text = (REPO / "30_SCRIPTS" / "uninstall-jarvis-task.ps1").read_text(encoding="ascii")
        stop, unreg = text.index("Stop-ScheduledTask"), text.index("Unregister-ScheduledTask")
        self.assertLess(stop, unreg)
        self.assertIn("Stops and unregisters the task", text)


if __name__ == "__main__":
    unittest.main()
