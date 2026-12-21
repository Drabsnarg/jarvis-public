"""Step 4 component 10: the logon task scripts (STEP4_DESIGN section 8; Phase 0 f.4). Runs
40_TESTS/test_task_scripts.ps1 in Windows PowerShell 5.1 and PowerShell 7 against a disposable
jx-* root; no task is registered (the register/unregister steps are recorders)."""
import os
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from deploy_support import REPO, temp_root  # noqa: E402
from engine_support import remove_fixture  # noqa: E402
from test_deploy_ps import shells  # noqa: E402


class TaskScripts(unittest.TestCase):
    def test_in_both_shells(self):
        found = shells()
        if not found:
            self.skipTest("no PowerShell")
        for shell in found:
            with self.subTest(shell=os.path.basename(shell)):
                root = temp_root()
                try:
                    entry = Path(root, "current", "20_SRC", "jarvis_engine")
                    entry.mkdir(parents=True)
                    (entry / "run_jarvis.py").write_text("# fake\n")
                    cp = subprocess.run([shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                                         str(REPO / "40_TESTS" / "test_task_scripts.ps1"), "-Root", root,
                                         "-Python", sys.executable], capture_output=True, text=True, timeout=300)
                    print("\n  %s: %s" % (os.path.basename(shell), cp.stdout.strip().splitlines()[-1] if cp.stdout else ""))
                    self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)
                    self.assertIn("RESULT: PASS", cp.stdout)
                finally:
                    remove_fixture(root)

    def test_the_real_cmdlets_appear_only_inside_the_mains(self):
        lib = (REPO / "30_SCRIPTS" / "jarvis-task-lib.ps1").read_text(encoding="ascii")
        self.assertNotIn("Register-ScheduledTask", lib)
        self.assertNotIn("Unregister-ScheduledTask", lib)
        for name in ("jarvis-task-lib.ps1", "install-jarvis-task.ps1", "uninstall-jarvis-task.ps1"):
            self.assertTrue((REPO / "30_SCRIPTS" / name).read_bytes().isascii(), name)
        inst = (REPO / "30_SCRIPTS" / "install-jarvis-task.ps1").read_text(encoding="ascii")
        self.assertIn("-Root 'C:\\Jarvis'", inst)
        self.assertNotIn("-TestRoot", inst)


if __name__ == "__main__":
    unittest.main()
