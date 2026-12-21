"""A108-01: no shipped PowerShell script calls a command that exists nowhere.

install-jarvis.ps1 called Find-JarvisEdge, which no file defined, and no test noticed because the
tests drove the library with injected effects. 40_TESTS/check_ps_commands.ps1 parses every
30_SCRIPTS and 20_SRC/jarvis_tray .ps1 file with the PowerShell AST, in Windows PowerShell 5.1 and
PowerShell 7, and every command name must resolve to a function in the file's dot-sourced closure,
a cmdlet / alias / module function, or one of KNOWN (the external programs the scripts call by
name). It runs none of the scripts.
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from deploy_support import REPO  # noqa: E402
from test_deploy_ps import shells  # noqa: E402

CHECK = REPO / "40_TESTS" / "check_ps_commands.ps1"
KNOWN = ("git", "cmd", "winget")


def shipped():
    return sorted(str(p) for p in list((REPO / "30_SCRIPTS").glob("*.ps1")) + list((REPO / "20_SRC" / "jarvis_tray").glob("*.ps1")))


def check(shell, files):
    env = os.environ.copy()
    # This host's inherited PSModulePath includes PowerShell 7 module directories ahead of
    # Windows PowerShell's native modules. Keep the checker truthful by resolving standard
    # cmdlets from the shell being checked, as they do in a normal native installation.
    if os.path.basename(shell).lower() == "powershell.exe":
        native_modules = str(Path(shell).resolve().parent / "Modules")
        env["PSModulePath"] = native_modules + os.pathsep + env.get("PSModulePath", "")
    return subprocess.run([shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(CHECK),
                           "-Files", "|".join(files), "-Known", "|".join(KNOWN)], env=env,
                          capture_output=True, text=True, timeout=600)


class PsCommandsResolve(unittest.TestCase):
    def setUp(self):
        self.shells = shells()
        if not self.shells:
            self.skipTest("no PowerShell")

    def test_every_shipped_script_calls_only_defined_commands(self):
        files = shipped()
        self.assertIn(str(REPO / "30_SCRIPTS" / "install-jarvis.ps1"), files)
        self.assertIn(str(REPO / "20_SRC" / "jarvis_tray" / "jarvis-tray.ps1"), files)
        for shell in self.shells:
            with self.subTest(shell=os.path.basename(shell)):
                env = os.environ.copy()
                if os.path.basename(shell).lower() == "powershell.exe":
                    native_modules = str(Path(shell).resolve().parent / "Modules")
                    env["PSModulePath"] = native_modules + os.pathsep + env.get("PSModulePath", "")
                probe = subprocess.run([shell, "-NoProfile", "-NonInteractive", "-Command",
                                        "if (-not (Get-Command Get-FileHash -ErrorAction SilentlyContinue)) { exit 1 }"],
                                       env=env, capture_output=True, text=True, timeout=30)
                self.assertEqual(probe.returncode, 0, "Get-FileHash must resolve in this PowerShell: " + probe.stderr)
                cp = check(shell, files)
                self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)
                self.assertIn("RESULT: PASS (%d files" % len(files), cp.stdout)
                self.assertEqual(cp.stderr, "")

    def test_an_undefined_call_is_caught(self):
        # the A108-01 shape: a main script dot-sources its library and calls a function nobody defines
        with tempfile.TemporaryDirectory(prefix="jx-a108-") as d:
            Path(d, "lib.ps1").write_text("function Get-Defined { 'x' }\n", encoding="ascii")
            Path(d, "main.ps1").write_text(". (Join-Path $PSScriptRoot 'lib.ps1')\n$a = Get-Defined\n"
                                           "$b = Get-Item -LiteralPath $a -Edge (Find-Undefined)\n", encoding="ascii")
            files = [str(Path(d, "main.ps1")), str(Path(d, "lib.ps1"))]
            for shell in self.shells:
                with self.subTest(shell=os.path.basename(shell)):
                    cp = check(shell, files)
                    self.assertEqual(cp.returncode, 1, cp.stdout + cp.stderr)
                    self.assertIn("main.ps1:3 Find-Undefined", cp.stdout)
                    self.assertNotIn("Get-Defined", cp.stdout)
                    self.assertNotIn(" Get-Item", cp.stdout)
                    self.assertIn("RESULT: FAIL (1)", cp.stdout)


if __name__ == "__main__":
    unittest.main()
