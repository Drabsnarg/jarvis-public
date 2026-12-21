"""Audit S4B-04: every way a backup can fail is recorded and alerted.

Each operational error of a backup run (local retention's listing or removal, the work-folder
cleanup, the offsite copy, the cipher, anything unexpected, and a pass that dies before it can
write its own record) ends in ONE job_run row for node "backup" with code "failed" and a reason,
and ONE open WARN alert "backup_failed". A finished encrypted copy is never deleted by a later
failure; the row names it ("kept=<date-time>").

The audit's case (codex_s4fix_backup_failure.py): PermissionError injected at the local
retention's os.listdir after a real encryption gave worker_error PermissionError, only the
("ok", "started") row and no alert. The real cipher (the pinned tool through the fixed launcher)
and a fixed TEST key are used; every folder is a disposable C: temp folder."""
import datetime as dt
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import config_dict, remove_fixture  # noqa: E402
from runtime_support import FakeClock  # noqa: E402
from test_backup import CRYPT, JOB, KEY, tmpdir  # noqa: E402
from deploy_support import jarvis_release as jr  # noqa: E402
from test_runtime_killswitch import CoreCase  # noqa: E402
from jarvis_engine import actionlog, alerts, backup, config, core  # noqa: E402


class NightlyFailures(CoreCase):
    def services_dict(self):
        return {}

    def setUp(self):
        super().setUp()
        self.reg = self.fx.load({}, jobs={"backup": JOB}, job_functions=tuple(core.JOB_FUNCTIONS))
        self.local = tmpdir()
        self.addCleanup(remove_fixture, self.local)
        self.wall = FakeClock(dt.datetime(2026, 10, 21, 1, 59).timestamp())

    def make_core(self, offsite=None):
        d = config_dict()
        d["backup"] = {"local_dir": self.local, "keep": 14, "offsite_dir": offsite}
        return self.new_core(wall=self.wall, cfg=config.load(d), backup=backup.Wiring(key=lambda: KEY, crypt=CRYPT))

    def at_two(self, c):
        c.tick()
        self.wall.advance(60)
        self.clock.advance(1)
        c.tick()
        self.assertTrue(c.settle(120))
        self.clock.advance(1)
        c.tick()  # the next tick reports a pass that could not report itself

    def outcome(self, c):
        rows = [(r["code"], r["detail"]) for r in actionlog.rows(c.conn, limit=500)
                if r["kind"] == "job_run" and r["node"] == "backup" and r["detail"] not in ("started", "busy")]
        warns = [a for a in alerts.listing(c.conn, ("open",)) if a["code"] == "backup_failed"]
        return rows, warns

    def assert_failed_once(self, c, reason, kept):
        rows, warns = self.outcome(c)
        self.assertEqual(len(rows), 1, rows)
        code, detail = rows[0]
        self.assertEqual(code, "failed", rows)
        self.assertTrue(detail.startswith(reason), detail)
        self.assertEqual((len(warns), warns[0]["level"]), (1, "warn"))
        self.assertEqual(warns[0]["tried"], detail)
        files = [n for n in os.listdir(self.local) if backup.NAME.match(n)]
        if kept:
            self.assertEqual(len(files), 1, "the finished encrypted copy was not kept")
            self.assertTrue(detail.endswith(",kept=" + files[0][len("jarvis-backup-"):-len(".jvbk")]), detail)
            self.assertEqual(backup.tag_problem(Path(self.local, files[0]).read_bytes(), KEY), "")
        else:
            self.assertNotIn("kept=", detail)
        good, attempt = backup.last(c.conn)
        self.assertIsNone(good, "a failed run is never the last good backup")
        self.assertEqual(attempt[1], "failed")
        return detail

    def test_the_audit_case_retention_access_denied(self):
        c = self.make_core()
        original = os.listdir

        def failing(path):
            if os.path.normcase(os.fspath(path)) == os.path.normcase(self.local):
                raise PermissionError("injected retention access denial")
            return original(path)
        c.tick()
        self.wall.advance(60)
        self.clock.advance(1)
        with mock.patch("os.listdir", failing):
            c.tick()
            self.assertTrue(c.settle(120))
        self.assertIsNone(c.backup_worker.error, "the pass reported its own failure")
        self.clock.advance(1)
        c.tick()
        self.assert_failed_once(c, "retention:PermissionError", kept=True)

    def test_a_retention_removal_that_fails(self):
        c = self.make_core()
        for d in range(15):  # 15 old copies: retention must delete two of them
            Path(self.local, "jarvis-backup-202610%02d-020000.jvbk" % (d + 1)).write_bytes(b"old")
        real = os.remove

        def failing(path):
            if os.path.basename(os.fspath(path)).startswith("jarvis-backup-202610"):
                raise PermissionError("injected")
            return real(path)
        with mock.patch("os.remove", failing):
            c.tick()
            self.wall.advance(60)
            self.clock.advance(1)
            c.tick()
            self.assertTrue(c.settle(120))
        rows, warns = self.outcome(c)
        self.assertEqual([r[0] for r in rows], ["failed"])
        self.assertTrue(rows[0][1].startswith("retention:PermissionError,kept="), rows)
        self.assertEqual(len(warns), 1)

    def test_a_cleanup_that_fails(self):
        c = self.make_core()
        real = os.remove

        def failing(path):
            if os.path.basename(os.fspath(path)) == backup.SNAP:
                raise PermissionError("injected")
            return real(path)
        c.tick()
        self.wall.advance(60)
        self.clock.advance(1)
        with mock.patch("os.remove", failing):
            c.tick()
            self.assertTrue(c.settle(120))
        self.assert_failed_once(c, "cleanup:PermissionError", kept=True)

    def test_an_offsite_failure(self):
        target = tmpdir("jx-bk-offtarget-")
        self.addCleanup(remove_fixture, target)
        links = tmpdir("jx-bk-offlink-")
        self.addCleanup(remove_fixture, links)
        os.mkdir(os.path.join(links, "off"))  # a junction made in-process (the core tests forbid process starts)
        jr._set_mount_point(os.path.join(links, "off"), target)
        self.assertTrue(os.path.isjunction(os.path.join(links, "off")))
        c = self.make_core(offsite=os.path.join(links, "off"))
        self.at_two(c)
        self.assert_failed_once(c, "offsite:unsafe_destination:redirected", kept=True)
        self.assertEqual(os.listdir(target), [])

    def test_an_offsite_copy_that_fails(self):
        off = tmpdir("jx-bk-off-")
        self.addCleanup(remove_fixture, off)
        c = self.make_core(offsite=off)
        real_open = open

        def failing_open(path, mode="r", *a, **kw):
            if mode == "xb" and os.path.normcase(os.path.dirname(os.fspath(path))) == os.path.normcase(off):
                raise PermissionError("injected")
            return real_open(path, mode, *a, **kw)
        with mock.patch("builtins.open", failing_open):
            self.at_two(c)
        self.assert_failed_once(c, "offsite:write_failed:PermissionError", kept=True)

    def test_the_cipher_failing(self):
        c = self.make_core()

        def broken(*a):
            raise backup.BackupFailed("crypt_failed")
        c.backup = backup.Wiring(key=lambda: KEY, crypt=broken)
        self.at_two(c)
        self.assert_failed_once(c, "crypt_failed", kept=False)

    def test_an_unexpected_exception_before_and_after_the_copy(self):
        c = self.make_core()
        with mock.patch.object(backup, "make_bundle", side_effect=RuntimeError("bug")):
            self.at_two(c)
        self.assert_failed_once(c, "unexpected:RuntimeError", kept=False)

    def test_an_unexpected_exception_after_the_copy_keeps_it(self):
        c = self.make_core()
        with mock.patch.object(backup, "retention", side_effect=KeyError("bug")):
            self.at_two(c)
        self.assert_failed_once(c, "unexpected:KeyError", kept=True)

    def test_a_pass_that_dies_before_recording_is_reported_by_the_core(self):
        c = self.make_core()
        real = backup.record
        calls = []

        def record_fails_once(*a, **kw):
            calls.append(1)
            if len(calls) == 1:
                raise MemoryError("the pass could not write its record")
            return real(*a, **kw)
        with mock.patch.object(backup, "record", record_fails_once):
            self.at_two(c)
        rows, warns = self.outcome(c)
        self.assertEqual(rows, [("failed", "worker:MemoryError")])
        self.assertEqual(len(warns), 1)


class BackupNow(CoreCase):
    def services_dict(self):
        return {}

    def setUp(self):
        super().setUp()
        self.reg = self.fx.load({}, jobs={"backup": JOB}, job_functions=tuple(core.JOB_FUNCTIONS))
        self.local = tmpdir()
        self.addCleanup(remove_fixture, self.local)
        d = config_dict()
        d["backup"] = {"local_dir": self.local, "keep": 14}
        self.cfg = config.load(d)

    def cli(self, *argv):
        import io
        from alert_support import FakeSecretBackend
        from jarvis_engine import cli, keystore
        out = io.StringIO()
        code = cli.main(list(argv), environ={"JARVIS_HOME": self.home}, allowed_base=self.base, resolver=self.vols,
                        reg=self.reg, cfg=self.cfg, out=out, require_release=False,
                        secrets=keystore.AlertSecrets(FakeSecretBackend({"Jarvis/backup/key": KEY})),
                        task_query=lambda: "not installed", backup_wiring=backup.Wiring(key=lambda: KEY, crypt=CRYPT))
        return code, out.getvalue()

    def test_backup_now_says_the_copy_was_kept_when_retention_fails(self):
        with mock.patch.object(backup, "retention", side_effect=PermissionError("injected")):
            code, text = self.cli("backup-now")
        self.assertEqual(code, 1, text)
        name = [n for n in os.listdir(self.local) if backup.NAME.match(n)][0]
        self.assertIn("Backup did not fully work: retention:PermissionError", text)
        self.assertIn("The encrypted copy %s was finished and kept" % name, text)
        with self.cj() as conn:
            rows = [(r["actor"], r["code"]) for r in actionlog.rows(conn, limit=100)
                    if r["kind"] == "job_run" and r["node"] == "backup"]
            warns = [a for a in alerts.listing(conn, ("open",)) if a["code"] == "backup_failed"]
        self.assertEqual((rows, len(warns)), ([("cj_cli", "failed")], 1))
        code, text = self.cli("doctor")
        self.assertIn("[PROBLEM] the last backup attempt did not fully work (retention:PermissionError", text)
        self.assertIn("its encrypted copy %s was kept" % name, text)

    def test_backup_now_reports_an_unexpected_error(self):
        with mock.patch.object(backup, "make_bundle", side_effect=RuntimeError("bug")):
            code, text = self.cli("backup-now")
        self.assertEqual(code, 1, text)
        self.assertIn("Backup failed: unexpected:RuntimeError", text)
        self.assertEqual([n for n in os.listdir(self.local)], [])


if __name__ == "__main__":
    unittest.main()
