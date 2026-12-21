"""D37 / A107 B4: the unified installer (30_SCRIPTS/install-jarvis.ps1 and jarvis-install-lib.ps1).
Runs 40_TESTS/test_install_scripts.ps1 in Windows PowerShell 5.1 and PowerShell 7 against a
disposable fixture repo and a disposable "C:\\Jarvis": dry run, preflight refusals, a fresh install,
the v1.0.2 -> v1.0.3 upgrade, a failing deploy, repair and uninstall. Deploy is the real
Invoke-JarvisDeploy; task, engine, tray and health are recorders. The fixture repo must be unchanged."""
import os
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from deploy_support import REPO, FixtureRepo, remove_root, temp_root  # noqa: E402
from engine_support import remove_fixture  # noqa: E402
from test_deploy_ps import FAKE_ENGINE, TOOL, shells  # noqa: E402

PS_TEST = REPO / "40_TESTS" / "test_install_scripts.ps1"


def build_repo():
    r = FixtureRepo()
    r.write("20_SRC/jarvis_engine/run_jarvis.py", "# a stand-in entry point\n")
    r.audited = r.commit("entry point")
    r.audit()
    r.tag("v1.0.2")
    r.tag("v1.0.3")
    r.tag("v0.0.1", lightweight=True)
    r.set_tests(2, failing=1)
    r.audited = r.commit("a failing test")
    r.audit(name="AUDIT_failing.md")
    r.tag("v1.0.9", audit="AUDIT_failing.md")
    return r


class InstallScripts(unittest.TestCase):
    def test_in_both_shells(self):
        found = shells()
        if not found:
            self.skipTest("no PowerShell")
        for shell in found:
            with self.subTest(shell=os.path.basename(shell)):
                repo = build_repo()
                root, work = temp_root(), temp_root()
                try:
                    fake = os.path.join(work, "fake_engine.py")
                    Path(fake).write_text(FAKE_ENGINE, encoding="utf-8")
                    before = repo.snapshot()
                    cp = subprocess.run([shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(PS_TEST),
                                         "-Repo", repo.root, "-Root", root, "-Work", work, "-Python", sys.executable,
                                         "-ReleaseTool", str(TOOL), "-FakeEngine", fake],
                                        capture_output=True, text=True, timeout=900)
                    print("\n  %s: %s" % (os.path.basename(shell), cp.stdout.strip().splitlines()[-1] if cp.stdout else ""))
                    self.assertEqual(cp.returncode, 0, cp.stdout[-6000:] + cp.stderr[-3000:])
                    self.assertIn("RESULT: PASS", cp.stdout)
                    self.assertEqual(repo.snapshot(), before, "the repo changed")
                finally:
                    repo.close()
                    remove_root(root)
                    remove_fixture(work)

    def test_the_main_wires_the_real_effects_and_the_library_has_none(self):
        main = (REPO / "30_SCRIPTS" / "install-jarvis.ps1").read_text(encoding="ascii")
        lib = (REPO / "30_SCRIPTS" / "jarvis-install-lib.ps1").read_text(encoding="ascii")
        self.assertIn("$root = 'C:\\Jarvis'", main)
        self.assertNotIn("-TestRoot", main)
        for real in ("Register-ScheduledTask", "Unregister-ScheduledTask", "Start-Process", "Stop-Process", "Remove-Item"):
            self.assertIn(real, main)
            self.assertNotIn(real, lib, "the library only calls what it is given")
        self.assertIn("Invoke-JarvisDeploy", lib, "deploy is the deploy library's, never a copy")
        self.assertNotIn("qualify(", lib)
        for word in ("RunAs", "-Verb", "cmdkey", "CredDelete", "Remove-Item -Recurse"):
            self.assertNotIn(word, main + lib)
        self.assertIn("[switch]$Apply", main, "a dry run unless -Apply")


if __name__ == "__main__":
    unittest.main()
