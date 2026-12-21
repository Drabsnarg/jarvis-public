"""Audit A106-01: run-test-suite.ps1 refuses a redirected TEMP. Runs 40_TESTS/test_suite_runner.ps1
in Windows PowerShell 5.1 and PowerShell 7 against a disposable jx-* root; every junction and
sentinel lives inside it, and the runner is only run with a TEMP it must refuse."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from deploy_support import REPO, remove_root  # noqa: E402
from test_deploy_ps import shells  # noqa: E402


class SuiteRunner(unittest.TestCase):
    def test_in_both_shells(self):
        found = shells()
        if not found:
            self.skipTest("no PowerShell")
        for shell in found:
            with self.subTest(shell=os.path.basename(shell)):
                root = tempfile.mkdtemp(prefix="jx-suite-")
                try:
                    cp = subprocess.run([shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                                         str(REPO / "40_TESTS" / "test_suite_runner.ps1"), "-Root", root],
                                        capture_output=True, text=True, timeout=300)
                    print("\n  %s: %s" % (os.path.basename(shell), cp.stdout.strip().splitlines()[-1] if cp.stdout else ""))
                    self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)
                    self.assertIn("RESULT: PASS", cp.stdout)
                finally:
                    remove_root(root)

    def test_scripts_are_ascii_and_the_runner_uses_the_guard(self):
        for name in ("run-test-suite.ps1", "jarvis-suite-lib.ps1"):
            self.assertTrue((REPO / "30_SCRIPTS" / name).read_bytes().isascii(), name)
        self.assertTrue((REPO / "40_TESTS" / "test_suite_runner.ps1").read_bytes().isascii())
        runner = (REPO / "30_SCRIPTS" / "run-test-suite.ps1").read_text(encoding="ascii")
        self.assertIn("New-JarvisSuiteBase", runner)
        self.assertIn("Remove-JarvisSuiteBase", runner)
        self.assertNotIn("Remove-Item -LiteralPath", runner)


if __name__ == "__main__":
    unittest.main()
