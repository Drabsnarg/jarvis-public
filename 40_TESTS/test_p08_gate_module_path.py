"""Audit C1 of 2026-11-06: the P-08 D8 gate must not depend on the inherited module path.

When PowerShell 7's module folders come first, Windows PowerShell 5.1 resolves Microsoft.PowerShell.Utility
by name to PowerShell 7's manifest, and Get-FileHash is not found. A child started directly by pwsh did not
show this, so a test launched that way would hide it. Here Python starts the child directly, with exactly
the module path under test.

The gate is the real file, the way P-08 launches it. Only its two Python helpers are stand-ins, printing
the lines the real ones print for a D8 state. The P-08 drill runs it against the real tools.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

GATE = Path(__file__).resolve().parents[1] / "10_DOCS" / "P08_D8_GATE.ps1"
WINDIR = os.environ.get("WINDIR", r"C:\Windows")
NATIVE = os.path.join(WINDIR, "System32", "WindowsPowerShell", "v1.0", "Modules")
STAMP = "20261106-120000"

TOOL = """import sys
print({"current": "v1.1.8", "previous": "v1.1.7", "verify": "VERIFIED", "schema": "ok 22"}[sys.argv[1]])
"""
POST = """import json
print(json.dumps({"pause": "running", "core_start": {"detail": "release=v1.1.7"}}))
"""


def powershell_7_modules():
    pwsh = shutil.which("pwsh")
    if not pwsh:
        return None
    home = subprocess.run([pwsh, "-NoProfile", "-Command", "$PSHOME"], capture_output=True, text=True, timeout=60)
    folder = os.path.join(home.stdout.strip(), "Modules")
    return folder if os.path.isdir(os.path.join(folder, "Microsoft.PowerShell.Utility")) else None


@unittest.skipUnless(os.name == "nt", "Windows PowerShell only")
class GateModulePath(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pwsh_modules = powershell_7_modules()

    def setUp(self):
        # In setUp, not setUpClass, so every mode counts these tests (test_suite_count).
        if not self.pwsh_modules:
            self.skipTest("PowerShell 7 is not installed, so its module folders cannot be inherited")
        self.mixed = ";".join([self.pwsh_modules, NATIVE])
        self.root = Path(tempfile.mkdtemp(prefix="jx-gate-"))
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        for name in ("releases/v1.1.6", "releases/v1.1.7", "releases/v1.1.8", "backups", "home/data",
                     "scratch/u4-v1.1.8-" + STAMP):
            (self.root / name).mkdir(parents=True)
        manifest = self.root / "releases/v1.1.7/MANIFEST.json"
        manifest.write_bytes(b'{"tag": "v1.1.7"}\n')
        self.sha = hashlib.sha256(manifest.read_bytes()).hexdigest()
        (self.root / "releases/history.json").write_text(json.dumps(
            [{"tag": "v1.1.6", "event": "switch"}, {"tag": "v1.1.7", "event": "switch"}]))
        backup = self.root / ("backups/jarvis_%s_pre-v1.1.8.db" % STAMP)
        backup.write_bytes(b"db")
        Path(str(backup) + ".manager.zip").write_bytes(b"zip")
        (self.root / "home/data/jarvis.db").write_bytes(b"db")
        self.apply = self.root / "apply.txt"
        self.apply.write_text("DEPLOY FAILED (D8 switch): putting current back failed; Jarvis is stopped and "
                              "current is v1.1.8\nINSTALLED: NO\n")
        self.tool, self.post = self.root / "tool.py", self.root / "post.py"
        self.tool.write_text(TOOL)
        self.post.write_text(POST)

    def child(self, command, module_path, **env):
        merged = dict(os.environ, PSModulePath=module_path, **env)
        return subprocess.run(command, capture_output=True, text=True, timeout=120, env=merged)

    def gate(self, module_path, manifest=None, **env):
        return self.child(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(GATE),
                           "-Root", str(self.root), "-Tool", str(self.tool), "-Post", str(self.post),
                           "-Python", sys.executable, "-ApplyOutput", str(self.apply), "-TaskState", "Ready",
                           "-Listeners", "none", "-TargetManifest", manifest or self.sha], module_path, **env)

    def assert_passed(self, run):
        lines = run.stdout.splitlines()
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual(lines[-1], "D8 GATE PASSED", run.stdout)
        self.assertEqual(len([ln for ln in lines if ln.startswith("PASS ")]), 18, run.stdout)
        self.assertIn("PASS target manifest: " + self.sha, lines)

    def test_the_environment_really_hides_the_command(self):
        # Without this, a passing gate below would prove nothing.
        run = self.child(["powershell", "-NoProfile", "-Command",
                          "[bool](Get-Command Get-FileHash -ErrorAction SilentlyContinue)"], self.mixed)
        self.assertEqual(run.stdout.strip(), "False", run.stdout + run.stderr)

    def test_passes_with_powershell_7_folders_first(self):
        self.assert_passed(self.gate(self.mixed))

    def test_passes_with_a_native_only_path(self):
        self.assert_passed(self.gate(NATIVE))

    def test_a_wrong_manifest_still_stops_it(self):
        run = self.gate(self.mixed, manifest="0" * 64)
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertIn("STOP target manifest: " + self.sha, run.stdout.splitlines())
        self.assertNotIn("D8 GATE PASSED", run.stdout)

    def test_no_native_module_stops_it_rather_than_skipping_the_hash(self):
        run = self.gate(self.mixed, WINDIR=str(self.root / "no-such-windows"))
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertIn("STOP gate: it could not finish", run.stdout)
        self.assertNotIn("D8 GATE PASSED", run.stdout)


if __name__ == "__main__":
    unittest.main()
