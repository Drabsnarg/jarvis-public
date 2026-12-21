"""Audit S4-03 (PowerShell side): runs 40_TESTS/test_deploy_recovery.ps1 in Windows PowerShell 5.1
and PowerShell 7. A failed start, thrown or timed out, goes through one checked recovery path:
mark failed, stop, put back the pre-deploy database if a migration ran (R3), switch back, start,
verify core_start; every step's result is checked and the message reports what really happened
(a migrating release, a thrown start, a failed switch back, a failed recovery start, a failed
restore, a failed stop, a first deploy, and the hand rollback). The release-tool steps are fakes."""
import os
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from deploy_support import REPO  # noqa: E402
from test_deploy_ps import shells  # noqa: E402

PS_TEST = REPO / "40_TESTS" / "test_deploy_recovery.ps1"


class Recovery(unittest.TestCase):
    def test_in_both_shells(self):
        found = shells()
        if not found:
            self.skipTest("no PowerShell")
        for shell in found:
            with self.subTest(shell=os.path.basename(shell)):
                cp = subprocess.run([shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(PS_TEST)],
                                    capture_output=True, text=True, timeout=300)
                print("\n  %s: %s" % (os.path.basename(shell), cp.stdout.strip().splitlines()[-1] if cp.stdout else ""))
                self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)
                self.assertIn("RESULT: PASS", cp.stdout)

    def test_the_script_is_ascii(self):
        self.assertTrue(PS_TEST.read_bytes().isascii())


if __name__ == "__main__":
    unittest.main()
