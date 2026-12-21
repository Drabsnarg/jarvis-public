"""Step 4 component 9 (PowerShell side): runs 40_TESTS/test_deploy_scripts.ps1 in Windows
PowerShell 5.1 and PowerShell 7 against a disposable fixture repo and a disposable "C:\\Jarvis"
(STEP4_DESIGN section 7; Phase 0 f.3 (a)-(d), U4 fail-fast three ways, the first deploy).

Fixture tags: v1.0.0, v1.0.1, v1.0.4-v1.0.7 qualified (2 passing tests); v1.0.2 qualified but
one test fails; v1.0.3 says Tests: 5; v0.0.1 a plain tag. The engine is a fake that writes the
core_start row a real core writes. The fixture repo must be unchanged afterwards (f.3 (c))."""
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from deploy_support import REPO, FixtureRepo, remove_root, temp_root  # noqa: E402
from engine_support import remove_fixture  # noqa: E402

PS_TEST = REPO / "40_TESTS" / "test_deploy_scripts.ps1"
TOOL = REPO / "30_SCRIPTS" / "jarvis_release.py"
FAKE_ENGINE = r'''
import datetime, os, sqlite3, sys
sys.path.insert(0, %r)
import jarvis_release
root = sys.argv[1]
tag = jarvis_release.current_tag(root)
data = os.path.join(root, "home", "data")
os.makedirs(data, exist_ok=True)
c = sqlite3.connect(os.path.join(data, "jarvis.db"))
c.execute("CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL)")
c.execute("CREATE TABLE IF NOT EXISTS action_log (id INTEGER PRIMARY KEY, ts TEXT, kind TEXT, detail TEXT)")
if not c.execute("SELECT 1 FROM schema_version").fetchone():
    c.execute("INSERT INTO schema_version VALUES (5)")
if len(sys.argv) > 2 and sys.argv[2] == "migrate-only":  # a new release that migrates, then dies before core_start
    c.execute("INSERT INTO schema_version VALUES (6)")
    c.commit()
    c.close()
    sys.exit(0)
c.execute("INSERT INTO action_log (ts, kind, detail) VALUES (?, 'core_start', ?)",
          (datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), "release=" + tag))
c.commit()
c.close()
''' % str(REPO / "30_SCRIPTS")


def shells():
    out = []
    for name in ("powershell.exe", "pwsh.exe"):
        p = shutil.which(name)
        if p:
            out.append(p)
    return out


class DeployScripts(unittest.TestCase):
    def build_repo(self):
        r = FixtureRepo()
        r.audit()
        for t in ("v1.0.0", "v1.0.1", "v1.0.4", "v1.0.5", "v1.0.6", "v1.0.7"):
            r.tag(t)
        r.tag("v1.0.3", tests=5)
        r.tag("v0.0.1", lightweight=True)
        r.set_tests(2, failing=1)
        r.audited = r.commit("a failing test")
        r.audit(name="AUDIT_failing.md")
        r.tag("v1.0.2", audit="AUDIT_failing.md")
        return r

    def test_in_both_shells(self):
        found = shells()
        if not found:
            self.skipTest("no PowerShell")
        for shell in found:
            with self.subTest(shell=os.path.basename(shell)):
                repo = self.build_repo()
                root = temp_root()
                try:
                    fake = os.path.join(root, "fake_engine.py")
                    Path(fake).write_text(FAKE_ENGINE, encoding="utf-8")
                    before = repo.snapshot()
                    cp = subprocess.run([shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(PS_TEST),
                                         "-Repo", repo.root, "-Root", root, "-Python", sys.executable,
                                         "-ReleaseTool", str(TOOL), "-FakeEngine", fake],
                                        capture_output=True, text=True, timeout=600)
                    print("\n  %s: %s" % (os.path.basename(shell), cp.stdout.strip().splitlines()[-1] if cp.stdout else ""))
                    self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)
                    self.assertIn("RESULT: PASS", cp.stdout)
                    self.assertEqual(repo.snapshot(), before, "the repo changed")  # f.3 (c): only read
                finally:
                    repo.close()
                    remove_root(root)

    def test_scripts_are_ascii_and_the_mains_only_call_the_library(self):
        for name in ("jarvis-deploy-lib.ps1", "deploy-jarvis.ps1", "rollback-jarvis.ps1"):
            text = (REPO / "30_SCRIPTS" / name).read_bytes()
            with self.subTest(name=name):
                self.assertTrue(text.isascii(), "PowerShell 5.1 reads BOM-less files as ANSI")
        lib = (REPO / "30_SCRIPTS" / "jarvis-deploy-lib.ps1").read_text(encoding="ascii")
        body = [l for l in lib.splitlines() if l and not l.startswith((" ", "\t", "#", "<#", "#>", "function", "}", "$script:"))]
        self.assertEqual([l for l in body if not l.strip().startswith(("Functions", "only;", "Fail-fast", "first",
                                                                        "later", "preference", "The real", "instead",
                                                                        "-StopEngine", "Works"))], [])
        for name in ("deploy-jarvis.ps1", "rollback-jarvis.ps1"):
            text = (REPO / "30_SCRIPTS" / name).read_text(encoding="ascii")
            with self.subTest(name=name):
                self.assertIn("-Root 'C:\\Jarvis'", text)
                self.assertNotIn("-TestRoot", text)


if __name__ == "__main__":
    unittest.main()
