"""D176: the scripts ask Jarvis to stop first and still end its task. Runs 40_TESTS/test_stop_scripts.ps1 in Windows
PowerShell 5.1 and PowerShell 7 with a fake run_jarvis.py; no scheduled task is read or changed."""
import os
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from deploy_support import REPO, temp_root  # noqa: E402
from engine_support import remove_fixture  # noqa: E402
from test_deploy_ps import shells  # noqa: E402

FAKE = '''import os, sys, time
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
mode = open(os.path.join(root, "mode")).read().strip()
open(os.path.join(root, "argv.txt"), "w").write("|".join(sys.argv[1:]))
open(os.path.join(root, "pid"), "w").write(str(os.getpid()))
if mode == "usage":
    print("usage: run_jarvis.py", file=sys.stderr)
    sys.exit(2)
if mode == "hang":
    time.sleep(120)
print("Held emails to your trusted list that were refused, so they will not be sent: 2.")
if mode == "refuse":
    print("Jarvis is still busy.")
    sys.exit(1)
open(os.path.join(root, "obeyed"), "w").close()
print("Jarvis has stopped.")
'''


class StopScripts(unittest.TestCase):
    def test_in_both_shells(self):
        found = shells()
        if not found:
            self.skipTest("no PowerShell")
        for shell in found:
            with self.subTest(shell=os.path.basename(shell)):
                root = temp_root()
                try:
                    Path(root, "a folder").mkdir()
                    Path(root, "a folder", "run_jarvis.py").write_text(FAKE)
                    cp = subprocess.run([shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                                         str(REPO / "40_TESTS" / "test_stop_scripts.ps1"), "-Root", root, "-PythonW",
                                         str(Path(sys.executable).with_name("pythonw.exe"))],
                                        capture_output=True, text=True, timeout=300)
                    self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)
                    self.assertIn("RESULT: PASS", cp.stdout)
                finally:
                    remove_fixture(root)

    def test_the_command_is_the_one_the_task_is_made_with(self):
        """The stop command is read from the action jarvis-task-lib.ps1 writes: both must keep the same shape."""
        script = (". '%s'; . '%s'; $s = Get-JarvisTaskSpec -Python 'C:\\Py 3\\python.exe'; $c = Get-JarvisStopCommand "
                  "([pscustomobject]@{ Execute = $s.Execute; Arguments = $s.Argument }); $c.Python; $c.Arguments"
                  % tuple(REPO / "30_SCRIPTS" / n for n in ("jarvis-task-lib.ps1", "jarvis-stop-lib.ps1")))
        for shell in shells():
            with self.subTest(shell=os.path.basename(shell)):
                cp = subprocess.run([shell, "-NoProfile", "-Command", script], capture_output=True, text=True, timeout=60)
                self.assertEqual(cp.stdout.splitlines(), [
                    "C:\\Py 3\\python.exe",
                    '-I -B "C:\\Jarvis\\current\\20_SRC\\jarvis_engine\\run_jarvis.py" --home "C:\\Jarvis\\home" stop --wait 45'],
                    cp.stderr)

    def test_uninstall_asks_first(self):
        text = (REPO / "30_SCRIPTS" / "uninstall-jarvis-task.ps1").read_text(encoding="ascii")
        self.assertLess(text.index("Request-JarvisGracefulStop"), text.index("Stop-ScheduledTask"))
        self.assertRegex(text, r"(?s)try \{\s+\. \(Join-Path \$PSScriptRoot 'jarvis-stop-lib\.ps1'\).*?\} catch \{.*Stop-ScheduledTask")
        self.assertTrue((REPO / "30_SCRIPTS" / "jarvis-stop-lib.ps1").read_bytes().isascii())


if __name__ == "__main__":
    unittest.main()
