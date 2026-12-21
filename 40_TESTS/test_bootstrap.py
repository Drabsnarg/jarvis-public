"""D43: the downloadable bootstrap (30_SCRIPTS/Install-Jarvis.cmd + bootstrap-jarvis.ps1).

- test_bootstrap_scripts.ps1 in Windows PowerShell 5.1 and PowerShell 7: the whole flow with FAKE
  winget, git, release tool, installer and prompts (dry run, no consent, consent, the gate, the
  clone check, repair and uninstall, failures).
- The REAL bootstrap with -WhatIf, in both shells and through the real .cmd: reads only (Get-Command,
  Test-Path); nothing is asked, installed, cloned or written, and no unpacked copy is left in TEMP.
- The .cmd carries an exact copy of the .ps1; both are ASCII; neither stores or passes a password
  or token (Git Credential Manager does any sign-in itself).
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from deploy_support import remove_root, temp_root  # noqa: E402
from test_deploy_ps import shells  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
PS1 = REPO / "30_SCRIPTS" / "bootstrap-jarvis.ps1"
CMD = REPO / "30_SCRIPTS" / "Install-Jarvis.cmd"
PS_TEST = REPO / "40_TESTS" / "test_bootstrap_scripts.ps1"


def temp_leftovers():
    return sorted(p.name for p in Path(tempfile.gettempdir()).glob("jarvis-bootstrap-*.ps1"))


@unittest.skipUnless(os.name == "nt", "Windows only")
class Bootstrap(unittest.TestCase):
    def test_the_flow_with_fakes_in_both_shells(self):
        found = shells()
        if not found:
            self.skipTest("no PowerShell")
        for shell in found:
            with self.subTest(shell=os.path.basename(shell)):
                root = temp_root()
                try:
                    cp = subprocess.run([shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(PS_TEST), "-Root", root],
                                        capture_output=True, text=True, timeout=300)
                    print("\n  %s: %s" % (os.path.basename(shell), cp.stdout.strip().splitlines()[-1] if cp.stdout else ""))
                    self.assertEqual(cp.returncode, 0, cp.stdout[-5000:] + cp.stderr[-2000:])
                    self.assertIn("RESULT: PASS", cp.stdout)
                    self.assertEqual(os.listdir(root), [], "the fakes wrote nothing")
                finally:
                    remove_root(root)

    def test_the_real_dry_run_changes_nothing(self):
        before = temp_leftovers()
        source_existed = os.path.exists(r"C:\Jarvis\source")
        runs = [[s, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(PS1), "-WhatIf"] for s in shells()]
        runs.append(["cmd", "/c", str(CMD), "-WhatIf"])
        for argv in runs:
            with self.subTest(argv=os.path.basename(argv[0])):
                cp = subprocess.run(argv, capture_output=True, text=True, timeout=180, stdin=subprocess.DEVNULL)
                self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)
                self.assertEqual(cp.stderr.strip(), "")
                self.assertIn("Jarvis bootstrap: Install (dry run: -WhatIf)", cp.stdout)
                self.assertIn("DRY RUN: nothing was changed.", cp.stdout)
                self.assertNotIn("Proceed?", cp.stdout)
                self.assertRegex(cp.stdout, r"(Clone https://github\.com/Drabsnarg/Jarvis\.git into C:\\Jarvis\\source|Update the clone at C:\\Jarvis\\source)")
        self.assertEqual(temp_leftovers(), before, "no unpacked copy is left in TEMP")
        self.assertEqual(os.path.exists(r"C:\Jarvis\source"), source_existed, "no clone was made")

    def test_the_cmd_carries_the_exact_bootstrap(self):
        cp = subprocess.run([sys.executable, "-I", "-B", str(REPO / "30_SCRIPTS" / "build_install_cmd.py"), "--check"],
                            capture_output=True, text=True, timeout=60)
        self.assertEqual(cp.returncode, 0, cp.stdout)
        text = CMD.read_bytes().decode("ascii")
        marker = "#=== JARVIS BOOTSTRAP POWERSHELL ===#"
        self.assertEqual(text.count(marker), 1, "the marker appears once (the header builds it from two parts)")
        head, body = text.split(marker, 1)
        self.assertEqual(body.lstrip("\r\n").replace("\r\n", "\n"), PS1.read_text(encoding="ascii").replace("\r\n", "\n"))
        self.assertIn("exit /b %JX_RC%", head)
        self.assertIn('del "%JX_PS%"', head)
        self.assertNotRegex(head, r"https?://", "the header fetches nothing")

    def test_no_secret_is_stored_or_passed(self):
        text = PS1.read_text(encoding="ascii")
        self.assertTrue(PS1.read_bytes().isascii() and CMD.read_bytes().isascii())
        for bad in ("credential.helper", "extraheader", "GIT_ASKPASS", "Set-Content", "Out-File", "cmdkey",
                    "ConvertTo-SecureString", "Invoke-WebRequest", "Invoke-RestMethod", "DownloadString", "Start-BitsTransfer"):
            self.assertNotIn(bad, text, bad)
        self.assertNotRegex(text, r"https://[^/\s']*@", "no address with a user or password in it")
        addresses = [u for u in re.findall(r"https://[^\s'\")]+", text) if "\\" not in u]  # not the origin check's pattern
        self.assertEqual(addresses, ["https://github.com/Drabsnarg/Jarvis.git"], "the only address is the repo")
        self.assertIn("if ($MyInvocation.InvocationName -ne '.')", text)


if __name__ == "__main__":
    unittest.main()
