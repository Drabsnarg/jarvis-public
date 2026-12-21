"""D30: the nightly encrypted backup (STEP4_DESIGN section 14), on disposable temp roots only.

The real cipher is used: the pinned tool 20_SRC/jarvis_engine/backup_crypto.ps1, run through the
fixed launcher (launcher.run_tool, Windows PowerShell 5.1) with a fixed TEST key that is never a
real key. No Credential Manager, no C:\\JarvisBackup, no network. A destination's "AITOOLS" identity
is injected through FakeVolumes; no link points toward T:.

- round trip: back up a real guarded database, decrypt, unpack: the same rows, the config, the info;
- a wrong key and a changed byte are refused before anything is written;
- the guard refuses redirected, AITOOLS and unknown-volume destinations (local and offsite);
- offsite is off by default; on, it receives only the encrypted file;
- retention keeps 14; pause, no key, a bad key; the tool's pin; the key never reaches a sink;
- the core's nightly job (worker, job_run row, WARN alert on failure), backup-now and the doctor;
- test-critical: a real CRITICAL test alert through the normal router, pushed until acknowledged."""
import base64
import datetime as dt
import io
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
import zipfile
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from alert_support import FakeChannels, FakeEmail, FakePush, FakeSecretBackend  # noqa: E402
from engine_support import AITOOLS_VOL, C_VOL, FakeVolumes, config_dict, remove_fixture, temp_home  # noqa: E402
from runtime_support import FakeClock  # noqa: E402
from test_engine_dataroot import junction  # noqa: E402
from test_runtime_killswitch import CoreCase  # noqa: E402
from jarvis_engine import (actionlog, alerts, backup, cli, config, core, db, keystore, launcher,  # noqa: E402
                           registry)

KEY = base64.b64encode(bytes(range(32))).decode()        # a TEST key, never a real one
OTHER = base64.b64encode(bytes(range(1, 33))).decode()
SRC = Path(__file__).resolve().parents[1] / "20_SRC"
REG = registry.load(job_functions=tuple(core.JOB_FUNCTIONS))  # the shipped registry: the pinned tool
CRYPT = backup.tool_crypt(REG)
NOW = dt.datetime(2026, 10, 21, 2, 0, 0).astimezone()


def tmpdir(prefix="jx-bk-"):
    return tempfile.mkdtemp(prefix=prefix)


def tree(path):
    out = []
    for dirpath, dirs, files in os.walk(path):
        out += [os.path.relpath(os.path.join(dirpath, x), path) for x in dirs + files]
    return sorted(out)


def decrypt(path, key=KEY):
    out = os.path.join(tmpdir("jx-bk-dec-"), "plain.zip")
    try:
        CRYPT("decrypt", path, out, key)
        with open(out, "rb") as f:
            return f.read()
    finally:
        remove_fixture(os.path.dirname(out))


class Base(unittest.TestCase):
    def setUp(self):
        self._h = temp_home()
        self.base, self.home, self.vols = self._h.__enter__()
        self.addCleanup(self._h.__exit__, None, None, None)
        self.conn = db.Store(self.home, self.base, self.vols).open()
        self.addCleanup(self.conn.close)
        self.log = actionlog.ActionLog(self.conn, ["jarvis", "backup"])
        for i in range(25):
            self.log.write("health", "jarvis", "scheduler", code="ok", count=i)
        self.local = tmpdir()
        self.addCleanup(remove_fixture, self.local)
        self.cfg = config.BackupConfig(local_dir=self.local, keep=14, offsite_dir=None)
        self.wiring = backup.Wiring(key=lambda: KEY, crypt=CRYPT)

    def run_backup(self, now=NOW, cfg=None, wiring=None, resolver=None, is_paused=None):
        return backup.run_backup(self.conn, self.home, self.base, resolver or self.vols, cfg or self.cfg,
                                 wiring or self.wiring, str(SRC), "v9.9.9", now=now, is_paused=is_paused)

    def rows(self):
        return self.conn.execute("SELECT COUNT(*) FROM action_log").fetchone()[0]


class RoundTrip(Base):
    def test_whole_payload_and_manifest_limits_fail_before_encryption_and_cleanup(self):
        from jarvis_engine import backup_state
        for field in ('MAX_TOTAL','MAX_MANIFEST'):
            with self.subTest(field=field),mock.patch.object(backup_state,field,1):
                crypt=mock.Mock(side_effect=AssertionError('Oversized backup must not encrypt'))
                with self.assertRaises(backup.BackupFailed):self.run_backup(wiring=backup.Wiring(key=lambda:KEY,crypt=crypt))
                crypt.assert_not_called()
                self.assertEqual(os.listdir(self.local),[])
                self.assertEqual(os.listdir(os.path.join(self.home,'backup-work')),[])

    def test_encrypted_bundle_preserves_manager_instructions_and_protected_blobs(self):
        from jarvis_engine import dataroot
        root=dataroot.ensure_dir(self.home,'agents',self.base,self.vols)
        agent=dataroot.ensure_dir(root,'fixture',self.base,self.vols)
        versions=dataroot.ensure_dir(agent,'versions',self.base,self.vols)
        Path(versions,'1.json').write_text('Fixture instructions')
        accounts=dataroot.ensure_dir(self.home,'accounts',self.base,self.vols)
        Path(accounts,'fixture.blob').write_bytes(b'OPAQUE FIXTURE ONLY')
        path=os.path.join(self.local,self.run_backup()['file'])
        with zipfile.ZipFile(io.BytesIO(decrypt(path))) as bundle:
            self.assertEqual(bundle.read('manager/agents/fixture/versions/1.json'),b'Fixture instructions')
            self.assertEqual(bundle.read('manager/accounts/fixture.blob'),b'OPAQUE FIXTURE ONLY')
            self.assertEqual(json.loads(bundle.read('BACKUP.json'))['format'],'jarvis-backup/2')
        self.assertNotIn(b'Fixture instructions',Path(path).read_bytes())
        self.assertEqual(os.listdir(os.path.join(self.home,'backup-work')),[])

    def test_backup_then_restore_gives_back_the_same_database(self):
        before = self.rows()
        res = self.run_backup()
        self.assertTrue(backup.NAME.match(res["file"]))
        self.assertEqual(os.listdir(self.local), [res["file"]], "only the finished file; no partial")
        path = os.path.join(self.local, res["file"])
        with open(path, "rb") as f:
            data = f.read()
        self.assertEqual(data[:8], backup.MAGIC)
        self.assertEqual(backup.tag_problem(data, KEY), "", "the tag checks in Python too (cross-language)")
        z = zipfile.ZipFile(io.BytesIO(decrypt(path)))
        self.assertEqual(sorted(z.namelist()), ["BACKUP.json", "config/default_config.json", "config/registry.json",
                                                "jarvis.db"])
        info = json.loads(z.read("BACKUP.json"))
        self.assertEqual((info["schema"], info["release"]), (db.SCHEMA_VERSION, "v9.9.9"))
        out = tmpdir()
        self.addCleanup(remove_fixture, out)
        z.extract("jarvis.db", out)
        c = sqlite3.connect(os.path.join(out, "jarvis.db"))
        try:
            self.assertEqual(c.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(c.execute("SELECT COUNT(*) FROM action_log").fetchone()[0], before)
        finally:
            c.close()
        self.assertEqual(os.listdir(os.path.join(self.home, "backup-work")), [], "no plain copy is left behind")

    def test_a_wrong_key_refuses_and_writes_nothing(self):
        path = os.path.join(self.local, self.run_backup()["file"])
        with open(path, "rb") as f:
            self.assertEqual(backup.tag_problem(f.read(), OTHER), "tag_mismatch")
        out = tmpdir()
        self.addCleanup(remove_fixture, out)
        with self.assertRaisesRegex(backup.BackupFailed, "refused"):
            CRYPT("decrypt", path, os.path.join(out, "plain.zip"), OTHER)
        self.assertEqual(os.listdir(out), [])

    def test_a_changed_byte_anywhere_refuses_and_writes_nothing(self):
        path = os.path.join(self.local, self.run_backup()["file"])
        data = bytearray(Path(path).read_bytes())
        out = tmpdir()
        self.addCleanup(remove_fixture, out)
        for where in (10, 40, len(data) - 40, len(data) - 1):  # IV, ciphertext, its end, the tag
            bad = bytearray(data)
            bad[where] ^= 0x01
            p = os.path.join(out, "bad%d.jvbk" % where)
            Path(p).write_bytes(bytes(bad))
            with self.subTest(where=where):
                self.assertEqual(backup.tag_problem(bytes(bad), KEY), "tag_mismatch")
                with self.assertRaisesRegex(backup.BackupFailed, "refused"):
                    CRYPT("decrypt", p, os.path.join(out, "plain%d.zip" % where), KEY)
                self.assertFalse(os.path.exists(os.path.join(out, "plain%d.zip" % where)))

    def test_retention_keeps_the_newest_14_and_only_backup_names_are_deleted(self):
        Path(self.local, "notes.txt").write_text("CJ's own file")
        made = [self.run_backup(now=NOW + dt.timedelta(days=d))["file"] for d in range(16)]
        left = sorted(n for n in os.listdir(self.local) if n != "notes.txt")
        self.assertEqual(left, sorted(made[2:]))
        self.assertTrue(os.path.exists(os.path.join(self.local, "notes.txt")))

    def test_pause_no_key_and_a_bad_key_make_nothing(self):
        shutil.rmtree(self.local)
        cases = [({"is_paused": lambda: True}, "paused"),
                 ({"wiring": backup.Wiring(key=lambda: None, crypt=CRYPT)}, "no_key"),
                 ({"wiring": backup.Wiring(key=lambda: "bm90LTMyLWJ5dGVz", crypt=CRYPT)}, "bad_key")]
        for kw, why in cases:
            with self.subTest(why=why), self.assertRaisesRegex(backup.BackupFailed, why):
                self.run_backup(**kw)
            self.assertFalse(os.path.exists(self.local), "nothing was created")

    def test_the_key_goes_on_stdin_only_and_never_into_a_sink(self):
        seen = []

        def spy(reg, name, args, stdin_text, timeout_s):
            seen.append((list(args), stdin_text))
            return launcher.run_tool(reg, name, args, stdin_text, timeout_s=timeout_s)
        res = self.run_backup(wiring=backup.Wiring(key=lambda: KEY, crypt=backup.tool_crypt(REG, run_tool=spy)))
        self.assertEqual(len(seen), 1)
        self.assertNotIn(KEY, " ".join(seen[0][0]))
        self.assertEqual(seen[0][1], KEY)
        sinks = [os.path.join(self.home, "data", n) for n in os.listdir(os.path.join(self.home, "data"))]
        sinks.append(os.path.join(self.local, res["file"]))
        for p in sinks:
            with open(p, "rb") as f:
                blob = f.read()
            self.assertNotIn(KEY.encode(), blob, p)
            self.assertNotIn(base64.b64decode(KEY), blob, p)


class Guard(Base):
    def setUp(self):
        super().setUp()
        self.target = tmpdir("jx-bk-target-")
        self.addCleanup(remove_fixture, self.target)

    def aitools_target(self):
        t = os.path.normcase(os.path.realpath(self.target))

        def volume(path):
            real = os.path.normcase(os.path.realpath(path))
            return AITOOLS_VOL if real == t or real.startswith(t + os.sep) else C_VOL
        return FakeVolumes(volume_fn=volume)

    def test_a_redirected_local_folder_is_refused(self):
        junction(Path(self.local, "via"), self.target)
        cfg = config.BackupConfig(local_dir=os.path.join(self.local, "via", "copies"), keep=14)
        with self.assertRaisesRegex(backup.BackupFailed, "unsafe_destination:redirected"):
            self.run_backup(cfg=cfg, resolver=self.aitools_target())
        self.assertEqual(tree(self.target), [])

    def test_an_aitools_or_unknown_volume_is_refused(self):
        cfg = config.BackupConfig(local_dir=os.path.join(self.target, "copies"), keep=14)
        for resolver, why in ((self.aitools_target(), "aitools_volume"),
                              (FakeVolumes(volume_fn=lambda p: None), "volume_unknown"),
                              (FakeVolumes(aitools=None), "volume_list_unreadable")):
            with self.subTest(why=why), self.assertRaisesRegex(backup.BackupFailed, "unsafe_destination:" + why):
                self.run_backup(cfg=cfg, resolver=resolver)
        self.assertEqual(tree(self.target), [])

    def test_a_redirected_or_aitools_offsite_folder_is_refused_and_the_local_copy_stays(self):
        off_link = tmpdir("jx-bk-offlink-")
        self.addCleanup(remove_fixture, off_link)
        junction(Path(off_link, "off"), self.target)
        cfg = config.BackupConfig(local_dir=self.local, keep=14, offsite_dir=os.path.join(off_link, "off"))
        res = self.run_backup(cfg=cfg)
        self.assertEqual(res["offsite"], "failed:unsafe_destination:redirected")
        self.assertEqual(os.listdir(self.local), [res["file"]])
        cfg = config.BackupConfig(local_dir=self.local, keep=14, offsite_dir=os.path.join(self.target, "off"))
        res = self.run_backup(cfg=cfg, resolver=self.aitools_target(), now=NOW + dt.timedelta(minutes=1))
        self.assertEqual(res["offsite"], "failed:unsafe_destination:aitools_volume")
        self.assertEqual(tree(self.target), [])


class Offsite(Base):
    def test_offsite_is_off_by_default(self):
        self.assertIsNone(config.load().backup.offsite_dir)
        self.assertEqual(config.load().backup.keep, 14)
        self.assertEqual(config.load().backup.local_dir, "C:\\JarvisBackup")
        res = self.run_backup()
        self.assertEqual(res["offsite"], "off")

    def test_offsite_on_receives_only_the_encrypted_file(self):
        off = tmpdir("jx-bk-off-")
        self.addCleanup(remove_fixture, off)
        cfg = config.BackupConfig(local_dir=self.local, keep=14, offsite_dir=off)
        res = self.run_backup(cfg=cfg)
        self.assertEqual(res["offsite"], "copied")
        self.assertEqual(os.listdir(off), [res["file"]])
        a = Path(self.local, res["file"]).read_bytes()
        b = Path(off, res["file"]).read_bytes()
        self.assertEqual(a, b)
        self.assertEqual(backup.tag_problem(b, KEY), "")
        self.assertNotIn(b"SQLite format 3", b, "no plain database reached the offsite folder")


class ToolPin(unittest.TestCase):
    def test_a_changed_tool_is_refused_before_it_runs(self):
        root = tmpdir("jx-bk-code-")
        self.addCleanup(remove_fixture, root)
        os.mkdir(os.path.join(root, "jarvis_engine"))
        shutil.copy(SRC / "jarvis_engine" / "backup_crypto.ps1", os.path.join(root, "jarvis_engine"))
        doc = {"format": 2, "services": {}, "jobs": {}, "tools": {"backup-crypto": {
            "script": "jarvis_engine/backup_crypto.ps1", "sha256": REG.tools["backup-crypto"].sha256}}}
        Path(root, "registry.json").write_text(json.dumps(doc))
        reg = registry.load(os.path.join(root, "registry.json"), code_root=root)
        self.assertIsNone(registry.verify_tool(reg, "backup-crypto"))
        with open(os.path.join(root, "jarvis_engine", "backup_crypto.ps1"), "a") as f:
            f.write("\n# planted\n")
        self.assertEqual(registry.verify_tool(reg, "backup-crypto"), "changed")
        with self.assertRaisesRegex(launcher.LaunchError, "tool_changed"):
            launcher.run_tool(reg, "backup-crypto", ["-Mode", "encrypt"], KEY)
        with self.assertRaisesRegex(launcher.LaunchError, "tool_unregistered"):
            launcher.run_tool(reg, "anything-else", [], KEY)

    def test_only_the_backup_wiring_reads_the_key(self):
        users = {p.name for p in (SRC / "jarvis_engine").glob("*.py") if "BackupKey(" in p.read_text(encoding="utf-8")}
        self.assertEqual(users, {"backup.py", "keystore.py", "production.py", "cli.py"})
        self.assertNotIn("backup_key.read", (SRC / "jarvis_engine" / "cli.py").read_text(encoding="utf-8"))
        self.assertIn("BackupKey().read", (SRC / "jarvis_engine" / "production.py").read_text(encoding="utf-8"))


JOB = {"function": "backup", "daily": "02:00", "parent": "jarvis", "effects": "local"}


class NightlyJob(CoreCase):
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
        self.wall = FakeClock(dt.datetime(2026, 10, 21, 1, 59).timestamp())

    def at_two(self, c):
        c.tick()
        self.wall.advance(60)
        self.clock.advance(1)
        c.tick()
        self.assertTrue(c.settle(120))

    def job_rows(self, c):
        return [(r["actor"], r["code"], r["detail"]) for r in actionlog.rows(c.conn, limit=500)
                if r["kind"] == "job_run" and r["node"] == "backup"]

    def test_the_nightly_job_makes_a_backup_on_its_worker(self):
        c = self.new_core(wall=self.wall, cfg=self.cfg, backup=backup.Wiring(key=lambda: KEY, crypt=CRYPT))
        self.at_two(c)
        files = os.listdir(self.local)
        self.assertEqual(len(files), 1)
        rows = self.job_rows(c)
        self.assertIn(("scheduler", "ok", "started"), rows)
        self.assertIn(("scheduler", "ok", "file=%s,offsite=off" % files[0]), rows)
        good, attempt = backup.last(c.conn)
        self.assertEqual(good[1], "file=%s,offsite=off" % files[0])

    def test_a_failure_logs_and_raises_a_warn_alert(self):
        c = self.new_core(wall=self.wall, cfg=self.cfg, backup=backup.Wiring(key=lambda: None, crypt=CRYPT))
        self.at_two(c)
        self.assertEqual(os.listdir(self.local), [])
        self.assertIn(("scheduler", "failed", "no_key"), self.job_rows(c))
        open_ = [a for a in alerts.listing(c.conn, ("open",)) if a["code"] == "backup_failed"]
        self.assertEqual((len(open_), open_[0]["level"]), (1, "warn"))
        body = alerts.render(open_[0]).body
        self.assertIn("encrypted backup copy ran into a problem (no_key)", body)
        self.assertIn("otherwise no new copy was made", body)
        self.assertIn(alerts.cli_command("backup-now"), body)

    def test_pause_blocks_the_nightly_job(self):
        c = self.new_core(wall=self.wall, cfg=self.cfg, backup=backup.Wiring(key=lambda: KEY, crypt=CRYPT))
        with self.cj() as conn:
            from jarvis_engine import control
            control.pause(conn, "all", "cj_cli", list(self.reg.entries), log=actionlog.ActionLog(conn, ["jarvis", "backup"]))
        self.at_two(c)
        self.assertEqual(os.listdir(self.local), [])
        self.assertIn(("job_skip", "paused"), [(r["kind"], r["code"]) for r in actionlog.rows(c.conn, limit=500)])


class Commands(CoreCase):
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

    def cli(self, *argv, key_values=None):
        out = io.StringIO()
        secrets = keystore.AlertSecrets(FakeSecretBackend(key_values if key_values is not None else
                                                          {"Jarvis/backup/key": KEY}))
        code = cli.main(list(argv), environ={"JARVIS_HOME": self.home}, allowed_base=self.base, resolver=self.vols,
                        reg=self.reg, cfg=self.cfg, out=out, require_release=False, secrets=secrets,
                        task_query=lambda: "not installed", backup_wiring=backup.Wiring(key=lambda: KEY, crypt=CRYPT))
        return code, out.getvalue()

    def test_backup_now_and_the_doctor(self):
        code, text = self.cli("doctor")
        self.assertIn("last good backup: none yet", text)
        self.assertIn("[ok] the backup key is stored", text)
        code, text = self.cli("backup-now")
        self.assertEqual(code, 0, text)
        name = os.listdir(self.local)[0]
        self.assertIn("Backup written: %s" % name, text)
        self.assertIn("Offsite copy: off (not set up).", text)
        code, text = self.cli("doctor")
        self.assertIn("last good backup: %s" % name, text)
        self.assertRegex(text, r"\((0|1) minute\(s\) ago\)")
        code, text = self.cli("doctor", key_values={})
        self.assertIn("[PROBLEM] the backup key is stored", text)

    def test_test_critical_goes_through_the_normal_router_until_acknowledged(self):
        code, text = self.cli("test-critical")
        self.assertEqual(code, 0, text)
        self.assertIn("Recorded TEST urgent alert", text)
        self.assertIn("core is not running", text)
        code2, text2 = self.cli("test-critical")
        self.assertEqual(code2, 2)
        self.assertIn("already open", text2)
        with self.cj() as conn:
            log = actionlog.ActionLog(conn, ["jarvis"])
            a = [x for x in alerts.listing(conn, ("open",)) if x["code"] == "test_critical"][0]
            self.assertEqual(a["level"], "critical")
            wall = FakeClock(dt.datetime(2026, 10, 21, 12, 0).timestamp())
            push, email = FakePush(), FakeEmail()
            d = alerts.Dispatcher(conn, log, FakeChannels(email=email, push=push), self.cfg.alerts, wall=wall)
            d.run()
            self.assertEqual((len(push.sent), len(email.sent)), (1, 1))
            self.assertTrue(push.sent[0]["title"].startswith("Jarvis CRITICAL: TEST: urgent alert test"))
            self.assertIn("This is a TEST", email.sent[0]["body"])
            wall.advance(15 * 60)
            d.run()
            self.assertEqual(len(push.sent), 2, "repeated like a real one")
            push.acks.append({"id": "m1", "message": "ack %d %s" % (a["id"], push.sent[-1]["ack"]["token"])})
            wall.advance(30)
            d.run()
            got = alerts.get(conn, a["id"])
            self.assertEqual((got["state"], got["acked_by"]), ("acked", "cj_phone"))
            wall.advance(60 * 60)
            d.run()
            self.assertEqual(len(push.sent), 2, "no repeat after the phone acknowledgement")


if __name__ == "__main__":
    unittest.main()
