"""Step 4 component 9 (Python side): qualified releases, staging checked against git, manifests,
the current junction, history, and the R3 database restore (STEP4_DESIGN section 7; Phase 0 f.3).

Every repo and every "C:\\Jarvis" here is a disposable jx-* folder in %TEMP%."""
import json
import os
import sqlite3
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from deploy_support import FixtureRepo, jarvis_release as jr, remove_root, temp_root  # noqa: E402
from engine_support import remove_fixture  # noqa: E402
from jarvis_engine import release  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.repo = FixtureRepo()
        self.addCleanup(self.repo.close)
        self.root = temp_root()
        self.addCleanup(remove_root, self.root)

    def deploy(self, tag):
        facts = jr.qualify(self.repo.root, tag)
        jr.stage(self.repo.root, tag, self.root, facts)
        jr.promote(self.root, tag)
        return jr.switch(self.root, tag)


class Qualify(Base):
    def test_a_qualified_release(self):
        top = self.repo.audit()
        self.repo.tag("v1.0.0")
        f = jr.qualify(self.repo.root, "v1.0.0")
        self.assertEqual((f["commit"], f["audited"], f["audit"], f["tests"]),
                         (top, self.repo.audited, "60_AUDIT/AUDIT_20261020_fixture.md", 2))

    def test_refusals_create_nothing(self):
        r = self.repo
        r.audit()
        r.tag("v0.0.1", lightweight=True)  # f.3 (a): a tag without its release record
        r.tag("v0.0.2", message="no audit named here")
        r.audit("NEEDS CORRECTIONS", name="AUDIT_b.md")
        r.tag("v0.0.3", audit="AUDIT_b.md")
        r.tag("v0.0.4", audit="AUDIT_missing.md")
        r.write("20_SRC/pkg/mod.py", "VALUE = 2\n")  # code changed after the READY audit
        r.commit("late change")
        r.tag("v0.0.5")
        cases = {"v0.0.1": "not an annotated tag", "v0.0.2": "must name the audit", "v0.0.3": "not READY",
                 "v0.0.4": "not in the tagged version", "v0.0.5": "code changed after the audit", "1.0": "look like"}
        for tag, why in cases.items():
            with self.subTest(tag=tag), self.assertRaisesRegex(jr.Refused, why):
                jr.qualify(r.root, tag)
        self.assertEqual(os.listdir(self.root), [])

    def test_a_moved_tag_is_refused(self):
        """f.3 (b): the local tag must equal the tag on GitHub."""
        self.repo.audit()
        self.repo.tag("v1.0.0")
        with self.assertRaisesRegex(jr.Refused, "moved tag"):
            jr.qualify(self.repo.root, "v1.0.0", remote_check=lambda tag: "0" * 40)
        self.assertTrue(jr.qualify(self.repo.root, "v1.0.0",
                                   remote_check=lambda tag: jr.git(self.repo.root, "rev-parse", "v1.0.0^{commit}").decode().strip()))

    def test_the_real_audit_files_read_as_expected(self):
        text = (Path(__file__).resolve().parents[1] / "60_AUDIT" / "AUDIT_20261019_d27-step3.md").read_text(encoding="utf-8")
        self.assertEqual(jr.audit_facts(text), ("NEEDS CORRECTIONS", "0edd6fe5846b2457369d0e59f4316a762f5041d8"))


class StageAndVerify(Base):
    def test_every_file_is_checked_against_git_and_manifested(self):
        self.repo.audit()
        self.repo.tag("v1.0.0")
        before = self.repo.snapshot()
        final = self.deploy("v1.0.0")
        self.assertEqual(self.repo.snapshot(), before)  # f.3 (c): the repo is only read
        self.assertEqual(jr.verify(final), [])
        self.assertEqual(release.verify(final), [])
        m = json.loads(Path(final, "MANIFEST.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(m["files"]), ["20_SRC/pkg/__init__.py", "20_SRC/pkg/mod.py", "40_TESTS/test_tiny.py"])
        self.assertTrue(os.path.isdir(os.path.join(final, ".git")))  # a full checkout: the release's tests can run
        self.assertTrue(os.path.isfile(os.path.join(final, "60_AUDIT", "AUDIT_20261020_fixture.md")))
        self.assertEqual(jr.git(final, "rev-parse", "HEAD").decode().strip(),
                         jr.git(self.repo.root, "rev-parse", "v1.0.0^{commit}").decode().strip())
        Path(final, "20_SRC", "pkg", "mod.py").write_text("VALUE = 666\n")
        Path(final, "20_SRC", "pkg", "extra.py").write_text("")
        self.assertEqual(release.verify(final), ["changed: 20_SRC/pkg/mod.py", "added: 20_SRC/pkg/extra.py"])
        with self.assertRaisesRegex(jr.Refused, "already exists"):
            jr.stage(self.repo.root, "v1.0.0", self.root)

    def test_runtime_check_accepts_only_a_verified_release_folder(self):
        self.repo.audit()
        self.repo.tag("v1.0.0")
        final = self.deploy("v1.0.0")
        current = os.path.join(self.root, "current", "20_SRC")
        self.assertEqual(release.runtime_check(current, self.root), "v1.0.0")  # through the junction
        dev = str(Path(__file__).resolve().parents[1] / "20_SRC")
        with self.assertRaisesRegex(release.ReleaseRefused, "never the runtime"):
            release.runtime_check(dev, self.root)
        Path(final, "20_SRC", "pkg", "mod.py").write_text("VALUE = 666\n")
        with self.assertRaisesRegex(release.ReleaseRefused, "does not match its manifest"):
            release.runtime_check(current, self.root)


class Junction(Base):
    def test_switch_retargets_in_place_and_keeps_history(self):
        self.repo.audit()
        self.repo.tag("v1.0.0")
        self.repo.tag("v1.0.1")
        self.deploy("v1.0.0")
        link = os.path.join(self.root, "current")
        self.assertTrue(os.path.isjunction(link))
        self.assertEqual(jr.current_tag(self.root), "v1.0.0")
        with self.assertRaises(jr.Refused):
            jr.previous(self.root)  # only one release so far
        self.deploy("v1.0.1")
        self.assertEqual(jr.current_tag(self.root), "v1.0.1")
        self.assertTrue(os.path.isfile(os.path.join(link, "20_SRC", "pkg", "mod.py")))
        self.assertEqual([e["tag"] for e in jr.read_history(self.root)], ["v1.0.0", "v1.0.1"])
        self.assertEqual([e.get("release_class", "Full") for e in jr.read_history(self.root)], ["Full", "Full"])
        self.assertEqual(jr.previous(self.root), "v1.0.0")
        self.assertEqual(jr.record_workflow_acceptance(self.root, "v1.0.1", "ACCEPTED: visible workflow verified"), "v1.0.1")
        self.assertTrue(any(e.get("event") == "workflow_acceptance" and e.get("record") == "ACCEPTED: visible workflow verified"
                            for e in jr.read_history(self.root)))
        jr.switch(self.root, "v1.0.0", operation="rollback")  # a rollback is a switch back
        self.assertEqual(jr.current_tag(self.root), "v1.0.0")
        self.assertEqual(jr.read_history(self.root)[-1].get("operation"), "rollback")
        self.assertTrue(os.path.isdir(os.path.join(self.root, "releases", "v1.0.1")))  # never deleted


WRITER = r'''
import sqlite3, sys, os
c = sqlite3.connect(sys.argv[1], isolation_level=None)
c.execute("PRAGMA journal_mode=WAL")
c.execute("PRAGMA wal_autocheckpoint=0")
c.execute("CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY)")
c.execute("CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL)")
for _ in range(int(sys.argv[2])):
    c.execute("INSERT INTO events DEFAULT VALUES")
c.execute("INSERT INTO schema_version VALUES (?)", (int(sys.argv[3]),))
os._exit(0)  # killed: no close, so no checkpoint; the WAL stays non-empty
'''


class RestoreR3(Base):
    def test_rollback_with_an_uncheckpointed_wal(self):
        """f.3 (e): the failed set is MOVED (with its non-empty WAL) and the backup restored exactly."""
        home = os.path.join(self.root, "home")
        data = os.path.join(home, "data")
        os.makedirs(data)
        db = os.path.join(data, "jarvis.db")
        writer = os.path.join(self.root, "writer.py")
        Path(writer).write_text(WRITER)
        subprocess.run([sys.executable, "-B", writer, db, "50", "4"], check=True, timeout=60)
        backups = os.path.join(self.root, "backups")
        backup = jr.backup_db(home, os.path.join(backups, "jarvis_pre-v1.0.1.db"), self.root)
        self.assertEqual(jr.schema(backup), ("ok", 4))
        subprocess.run([sys.executable, "-B", writer, db, "500", "5"], check=True, timeout=60)  # the failed release
        self.assertGreater(os.path.getsize(db + "-wal"), 0)
        keep, version = jr.restore_db(home, backup, "v1.0.1", backups, self.root)
        self.assertEqual(version, 4)
        self.assertGreater(os.path.getsize(os.path.join(keep, "jarvis.db-wal")), 0)
        c = sqlite3.connect(db)
        try:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM events").fetchone()[0], 50)
            self.assertEqual(c.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        finally:
            c.close()
        self.assertIsNone(jr.backup_db(os.path.join(self.root, "nohome"), os.path.join(backups, "x.db"), self.root))  # first deploy


class WaitStart(Base):
    def test_waits_for_the_new_release_core_start_only(self):
        home = os.path.join(self.root, "home")
        os.makedirs(os.path.join(home, "data"))
        c = sqlite3.connect(os.path.join(home, "data", "jarvis.db"))
        c.execute("CREATE TABLE action_log (id INTEGER PRIMARY KEY, ts TEXT, kind TEXT, detail TEXT)")
        c.execute("INSERT INTO action_log (ts, kind, detail) VALUES ('2026-10-20T07:00:00+00:00', 'core_start', 'release=v1.0.0')")
        c.commit()
        c.close()
        ticks = iter(range(1000))
        self.assertFalse(jr.wait_start(home, "v1.0.1", "2026-10-20T06:00:00+00:00", 3, sleep=lambda s: None,
                                       clock=lambda: next(ticks)))
        self.assertTrue(jr.wait_start(home, "v1.0.0", "2026-10-20T06:00:00+00:00", 3, sleep=lambda s: None))
        self.assertFalse(jr.wait_start(home, "v1.0.0", "2026-10-20T08:00:00+00:00", 0, sleep=lambda s: None))


if __name__ == "__main__":
    unittest.main()
