"""Installer unittest output parser accepts interleaved stdout, not incomplete runs."""
import subprocess
import shutil
import unittest
from pathlib import Path

LIB = Path(__file__).resolve().parents[1] / "30_SCRIPTS" / "jarvis-deploy-lib.ps1"
SCRIPT = r'''
. '%s'
function Check($Name, $Lines, [int]$Total, [int]$Skipped) {
    $result = Read-JarvisUnittestSummary -Lines $Lines
    if ($Total -lt 0) {
        if ($null -ne $result) { throw $Name }
    } else {
        if ($null -eq $result -or $result.Total -ne $Total -or $result.Skipped -ne $Skipped) { throw $Name }
    }
}
Check 'interleaved' @('Ran 5 tests in 2.064s','powershell.exe: RESULT: PASS','pwsh.exe: RESULT: PASS','OK') 5 0
Check 'skipped' @('Ran 1 test in 0.001s','OK (skipped=1)') 1 1
Check 'missing OK' @('Ran 1 test in 0.1s','output') -1 0
Check 'failed' @('Ran 1 test in 0.1s','FAILED (errors=1)') -1 0
Check 'duplicate' @('Ran 1 test in 0.1s','OK','OK') -1 0
Check 'trailing output' @('Ran 1 test in 0.1s','OK','powershell.exe: RESULT: PASS') 1 0
Check 'duplicate count' @('Ran 1 test in 0.1s','Ran 1 test in 0.1s','OK') -1 0
'PARSER PASS'
''' % str(LIB).replace("'", "''")


class UnittestSummaryParser(unittest.TestCase):
    def test_in_both_powershells(self):
        shells = ["powershell.exe"]
        if shutil.which("pwsh.exe"):
            shells.append("pwsh.exe")
        for shell in shells:
            with self.subTest(shell=shell):
                result = subprocess.run([shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", SCRIPT],
                                        capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(result.stdout.strip(), "PARSER PASS")


if __name__ == "__main__":
    unittest.main()
