"""D37 / A107 B3: the tray icon's logic and the "Jarvis" shortcut specs. Runs
40_TESTS/test_tray_scripts.ps1 in Windows PowerShell 5.1 and PowerShell 7 on a disposable jx-*
folder. No icon is shown, no real shortcut or Startup item is made, nothing is opened."""
import os
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from deploy_support import REPO, temp_root  # noqa: E402
from engine_support import remove_fixture  # noqa: E402
from test_deploy_ps import shells  # noqa: E402

FAKE_ENTRY = "import sys\nprint('\\n'.join(sys.argv[1:]))\n"


class TrayScripts(unittest.TestCase):
    def test_in_both_shells(self):
        found = shells()
        if not found:
            self.skipTest("no PowerShell")
        for shell in found:
            with self.subTest(shell=os.path.basename(shell)):
                work = temp_root()
                try:
                    entry = Path(work, "fake_run_jarvis.py")
                    entry.write_text(FAKE_ENTRY, encoding="ascii")
                    cp = subprocess.run([shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                                         str(REPO / "40_TESTS" / "test_tray_scripts.ps1"), "-Work", work,
                                         "-Python", sys.executable, "-FakeEntry", str(entry)],
                                        capture_output=True, text=True, timeout=300)
                    print("\n  %s: %s" % (os.path.basename(shell), cp.stdout.strip().splitlines()[-1] if cp.stdout else ""))
                    self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)
                    self.assertIn("RESULT: PASS", cp.stdout)
                finally:
                    remove_fixture(work)

    def test_the_tray_ships_in_the_release_and_is_ascii(self):
        for rel in ("20_SRC/jarvis_tray/jarvis-tray.ps1", "20_SRC/jarvis_tray/jarvis-tray-lib.ps1",
                    "30_SCRIPTS/jarvis-install-lib.ps1"):
            self.assertTrue((REPO / rel).read_bytes().isascii(), rel)
        lib = (REPO / "20_SRC/jarvis_tray/jarvis-tray-lib.ps1").read_text(encoding="ascii")
        for word in ("Start-Process", "Stop-Process", "Register-ScheduledTask", "New-Object -ComObject"):
            self.assertNotIn(word, lib, "the library has no real effect of its own")


if __name__ == "__main__":
    unittest.main()
