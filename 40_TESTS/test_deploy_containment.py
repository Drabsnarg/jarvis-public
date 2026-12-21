"""Audit S4-01: every deploy, rollback, staging, backup and restore destination (and every folder on
the way to it) is checked BEFORE anything is created, cloned, moved, backed up or restored: the
resolved path, no link or junction on any existing component, a known volume that is not the
AITOOLS volume (by identity, injected here), fail closed. The guard is the runtime data-root guard
(jarvis_engine.dataroot), reused by 30_SCRIPTS/jarvis_release.py.

Every root, repo and redirect target here is a disposable jx-* folder in %TEMP% on C:; no link
points toward T:, and the AITOOLS identity is injected through FakeVolumes."""
import os
import sqlite3
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from deploy_support import FixtureRepo, jarvis_release as jr, remove_root, temp_root  # noqa: E402
from engine_support import AITOOLS_VOL, C_VOL, FakeVolumes  # noqa: E402
from test_engine_dataroot import junction  # noqa: E402

TOOL = Path(__file__).resolve().parents[1] / "30_SCRIPTS" / "jarvis_release.py"


def tree(path):
    out = []
    for dirpath, dirs, files in os.walk(path):
        out += [os.path.relpath(os.path.join(dirpath, x), path) for x in dirs + files]
    return sorted(out)


def make_db(path, version=5, rows=3):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE schema_version (version INTEGER NOT NULL)")
    c.execute("INSERT INTO schema_version VALUES (?)", (version,))
    c.execute("CREATE TABLE t (x)")
    c.executemany("INSERT INTO t VALUES (?)", [(i,) for i in range(rows)])
    c.commit()
    c.close()


class Base(unittest.TestCase):
    def setUp(self):
        self.root = temp_root()
        self.addCleanup(remove_root, self.root)
        self.target = temp_root()  # where a redirect would lead; must stay empty
        self.addCleanup(remove_root, self.target)

    def aitools_target(self):
        """Injected identities: the redirect target is the AITOOLS volume, everything else C:."""
        t = os.path.normcase(os.path.realpath(self.target))

        def volume(path):
            real = os.path.normcase(os.path.realpath(path))
            return AITOOLS_VOL if real == t or real.startswith(t + os.sep) else C_VOL
        return FakeVolumes(volume_fn=volume)

    def assertUntouched(self):
        self.assertEqual(tree(self.target), [], "something was written through the redirect")


class Staging(Base):
    def setUp(self):
        super().setUp()
        self.repo = FixtureRepo()
        self.addCleanup(self.repo.close)
        self.repo.audit()
        self.repo.tag("v1.0.0")

    def test_the_audit_fixture_a_releases_junction_is_refused_before_staging(self):
        """codex_s4_deploy_path_probe.py: releases is a junction to a folder injected as AITOOLS."""
        junction(Path(self.root, "releases"), self.target)
        with self.assertRaisesRegex(jr.Refused, "redirected"):
            jr.stage(self.repo.root, "v1.0.0", self.root, resolver=self.aitools_target())
        self.assertUntouched()

    def test_a_junction_anywhere_above_is_refused_with_the_real_resolver(self):
        junction(Path(self.root, "releases"), self.target)
        with self.assertRaisesRegex(jr.Refused, "redirected"):
            jr.stage(self.repo.root, "v1.0.0", self.root)
        self.assertUntouched()

    def test_a_root_on_the_aitools_volume_is_refused(self):
        vols = FakeVolumes(volume_fn=lambda p: AITOOLS_VOL)
        with self.assertRaisesRegex(jr.Refused, "aitools_volume"):
            jr.stage(self.repo.root, "v1.0.0", self.root, resolver=vols)
        self.assertEqual(tree(self.root), [])

    def test_an_unknown_volume_is_refused(self):
        for vols, why in ((FakeVolumes(volume_fn=lambda p: None), "volume_unknown"),
                          (FakeVolumes(aitools=None), "volume_list_unreadable")):
            with self.subTest(why=why), self.assertRaisesRegex(jr.Refused, why):
                jr.stage(self.repo.root, "v1.0.0", self.root, resolver=vols)
        self.assertEqual(tree(self.root), [])

    def test_promote_switch_and_history_refuse_a_redirect_made_after_staging(self):
        jr.stage(self.repo.root, "v1.0.0", self.root, resolver=FakeVolumes())
        jr.promote(self.root, "v1.0.0", resolver=FakeVolumes())
        jr.switch(self.root, "v1.0.0", resolver=FakeVolumes())
        # releases is now replaced by a junction (the real folder kept aside)
        os.rename(os.path.join(self.root, "releases"), os.path.join(self.root, "releases-real"))
        junction(Path(self.root, "releases"), self.target)
        for call in (lambda: jr.promote(self.root, "v1.0.0", resolver=FakeVolumes()),
                     lambda: jr.switch(self.root, "v1.0.0", resolver=FakeVolumes()),
                     lambda: jr.mark_failed(self.root, "v1.0.0", resolver=FakeVolumes())):
            with self.assertRaisesRegex(jr.Refused, "redirected"):
                call()
        self.assertUntouched()

    def test_a_safe_root_still_deploys(self):
        vols = FakeVolumes()
        jr.stage(self.repo.root, "v1.0.0", self.root, resolver=vols)
        final = jr.promote(self.root, "v1.0.0", resolver=vols)
        self.assertEqual(jr.switch(self.root, "v1.0.0", resolver=vols), final)
        self.assertTrue(vols.asked, "the volume identity was asked")


class BackupAndRestore(Base):
    def test_a_backup_into_a_redirected_backups_folder_is_refused(self):
        make_db(os.path.join(self.root, "home", "data", "jarvis.db"))
        junction(Path(self.root, "backups"), self.target)
        with self.assertRaisesRegex(jr.Refused, "redirected"):
            jr.backup_db(os.path.join(self.root, "home"), os.path.join(self.root, "backups", "b.db"), self.root,
                         resolver=self.aitools_target())
        self.assertUntouched()

    def test_a_backup_file_that_already_exists_or_has_a_sidecar_is_refused(self):
        make_db(os.path.join(self.root, "home", "data", "jarvis.db"))
        os.makedirs(os.path.join(self.root, "backups"))
        Path(self.root, "backups", "b.db-journal").write_bytes(b"x")
        with self.assertRaises(jr.Refused):
            jr.backup_db(os.path.join(self.root, "home"), os.path.join(self.root, "backups", "b.db"), self.root,
                         resolver=FakeVolumes())
        self.assertFalse(os.path.exists(os.path.join(self.root, "backups", "b.db")))

    def test_a_backup_outside_the_root_is_refused(self):
        make_db(os.path.join(self.root, "home", "data", "jarvis.db"))
        with self.assertRaisesRegex(jr.Refused, "outside_base"):
            jr.backup_db(os.path.join(self.root, "home"), os.path.join(self.target, "b.db"), self.root,
                         resolver=FakeVolumes())
        self.assertUntouched()

    def test_a_restore_into_a_redirected_data_folder_is_refused_and_moves_nothing(self):
        backup = os.path.join(self.root, "backups", "b.db")
        make_db(backup)
        make_db(os.path.join(self.target, "jarvis.db"), version=6)
        os.makedirs(os.path.join(self.root, "home"))
        junction(Path(self.root, "home", "data"), self.target)
        with self.assertRaisesRegex(jr.Refused, "redirected"):
            jr.restore_db(os.path.join(self.root, "home"), backup, "v1.0.1", os.path.join(self.root, "backups"), self.root,
                          resolver=self.aitools_target())
        self.assertEqual(tree(self.target), ["jarvis.db"])
        self.assertEqual(sorted(os.listdir(os.path.join(self.root, "backups"))), ["b.db"], "nothing was moved aside")

    def test_a_restore_whose_backups_folder_is_redirected_is_refused(self):
        make_db(os.path.join(self.root, "home", "data", "jarvis.db"), version=6)
        make_db(os.path.join(self.target, "b.db"))
        junction(Path(self.root, "backups"), self.target)
        with self.assertRaisesRegex(jr.Refused, "redirected"):
            jr.restore_db(os.path.join(self.root, "home"), os.path.join(self.root, "backups", "b.db"), "v1.0.1",
                          os.path.join(self.root, "backups"), self.root, resolver=self.aitools_target())
        self.assertEqual(tree(self.target), ["b.db"])
        self.assertTrue(os.path.exists(os.path.join(self.root, "home", "data", "jarvis.db")))

    def test_a_safe_restore_still_works(self):
        backup = os.path.join(self.root, "backups", "b.db")
        make_db(backup, rows=7)
        make_db(os.path.join(self.root, "home", "data", "jarvis.db"), version=6)
        keep, v = jr.restore_db(os.path.join(self.root, "home"), backup, "v1.0.1", os.path.join(self.root, "backups"),
                                self.root, resolver=FakeVolumes())
        self.assertEqual(v, 5)
        self.assertTrue(os.path.exists(os.path.join(keep, "jarvis.db")))


class GuardCommand(Base):
    def run_tool(self, *args):
        cp = subprocess.run([sys.executable, "-I", "-B", str(TOOL)] + list(args), capture_output=True, text=True,
                            timeout=60)
        return cp.returncode, cp.stdout.strip()

    def test_guard_and_mkdir_refuse_a_redirect_and_pass_a_plain_root(self):
        self.assertEqual(self.run_tool("guard", "--root", self.root), (0, "SAFE " + self.root))
        code, out = self.run_tool("mkdir", "--root", self.root, "--path", os.path.join(self.root, "scratch", "u4"))
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.isdir(os.path.join(self.root, "scratch", "u4")))
        junction(Path(self.root, "scratch2"), self.target)
        code, out = self.run_tool("mkdir", "--root", self.root, "--path", os.path.join(self.root, "scratch2", "u4"))
        self.assertEqual(code, 1)
        self.assertIn("REFUSED", out)
        self.assertIn("redirected", out)
        self.assertUntouched()
        code, out = self.run_tool("guard", "--root", os.path.join(self.root, "scratch2"))
        self.assertEqual((code, "redirected" in out), (1, True), out)


if __name__ == "__main__":
    unittest.main()
