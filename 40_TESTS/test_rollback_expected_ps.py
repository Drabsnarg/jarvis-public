"""Item 9 of the v1.1.8 plan (PowerShell side): rollback checks its expected tags.

test_rollback_expected.ps1 runs the real library and release tool in Windows PowerShell 5.1 and
PowerShell 7 on a disposable root, with a D8 failure forced through the real switch.

rollback-jarvis.ps1 itself has C:\\Jarvis fixed in it, so it is never run from 30_SCRIPTS here. A
copy runs in a jx-* folder beside a stub library whose Invoke-JarvisRollback only reports what it
was given: the real wrapper's parameters, exit code and output, with no way to reach C:\\Jarvis.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from deploy_support import REPO, FixtureRepo, remove_root, temp_root  # noqa: E402
from test_deploy_ps import FAKE_ENGINE, TOOL, shells  # noqa: E402

PS_TEST = REPO / "40_TESTS" / "test_rollback_expected.ps1"
WRAPPER = REPO / "30_SCRIPTS" / "rollback-jarvis.ps1"
FAULTY_TOOL = r'''
import sys
sys.path.insert(0, %r)
import jarvis_release as tool
if sys.argv[1] == "switch":
    real_set, calls = tool._set_mount_point, []

    def set_once(link, target):
        calls.append(target)
        if len(calls) > 1:
            raise OSError("forced put-back failure")
        real_set(link, target)

    def no_history(*args, **kwargs):
        raise OSError("forced history write failure")

    tool._set_mount_point, tool._append_history = set_once, no_history
sys.exit(tool.main())
''' % str(REPO / "30_SCRIPTS")
STUB_LIB = r'''
. '%s'
function Invoke-JarvisRollback {
    param([string]$Root, [string]$Python, [string]$ReleaseTool, [string]$ExpectedCurrent, [string]$ExpectedTarget,
          [scriptblock]$StopEngine, [scriptblock]$StartEngine)
    Write-Host ("STUB root=$Root current=[$ExpectedCurrent] target=[$ExpectedTarget]")
    if ($ExpectedTarget -eq 'v9.9.9') { throw 'ROLLBACK FAILED (R1 expected): stub refusal' }
    $db = ''
    if ($ExpectedTarget -eq 'v8.8.8') { $db = 'restored' }
    return [pscustomobject]@{ From = $ExpectedCurrent; To = $ExpectedTarget; Started = $true; Database = $db }
}
''' % str(REPO / "30_SCRIPTS" / "jarvis-deploy-lib.ps1")


class ExpectedTags(unittest.TestCase):
    def test_in_both_shells(self):
        found = shells()
        if not found:
            self.skipTest("no PowerShell")
        for shell in found:
            with self.subTest(shell=os.path.basename(shell)):
                repo = FixtureRepo()
                root = temp_root()
                try:
                    repo.audit()
                    for tag in ("v1.0.0", "v1.0.1", "v1.0.2", "v1.0.3"):
                        repo.tag(tag)
                    fake = os.path.join(root, "fake_engine.py")
                    Path(fake).write_text(FAKE_ENGINE, encoding="utf-8")
                    faulty = os.path.join(root, "faulty_release.py")
                    Path(faulty).write_text(FAULTY_TOOL, encoding="utf-8")
                    cp = subprocess.run([shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(PS_TEST),
                                         "-Repo", repo.root, "-Root", root, "-Python", sys.executable,
                                         "-ReleaseTool", str(TOOL), "-FaultyTool", faulty, "-FakeEngine", fake],
                                        capture_output=True, text=True, timeout=600)
                    print("\n  %s: %s" % (os.path.basename(shell), cp.stdout.strip().splitlines()[-1] if cp.stdout else ""))
                    self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)
                    self.assertIn("RESULT: PASS", cp.stdout)
                finally:
                    repo.close()
                    remove_root(root)

    def test_the_scripts_are_ascii(self):
        self.assertTrue(PS_TEST.read_bytes().isascii())


class Wrapper(unittest.TestCase):
    def setUp(self):
        self.base = tempfile.mkdtemp(prefix="jx-rollback-wrap-")
        self.addCleanup(shutil.rmtree, self.base, ignore_errors=True)
        self.script = os.path.join(self.base, "rollback-jarvis.ps1")
        shutil.copyfile(WRAPPER, self.script)
        Path(self.base, "jarvis-deploy-lib.ps1").write_text(STUB_LIB, encoding="ascii")

    def run_it(self, shell, *args):
        return subprocess.run([shell, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", self.script] + list(args),
                              capture_output=True, text=True, timeout=120)

    def each_shell(self):
        found = shells()
        if not found:
            self.skipTest("no PowerShell")
        return found

    def test_the_wrapper_hands_both_tags_to_the_library_and_exits_0(self):
        for shell in self.each_shell():
            with self.subTest(shell=os.path.basename(shell)):
                cp = self.run_it(shell, "-ExpectedCurrent", "v1.1.8", "-ExpectedTarget", "v1.1.7")
                self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)
                self.assertIn("STUB root=C:\\Jarvis current=[v1.1.8] target=[v1.1.7]", cp.stdout)

    def test_the_success_line_says_the_code_only_path_ran(self):
        for shell in self.each_shell():
            with self.subTest(shell=os.path.basename(shell)):
                cp = self.run_it(shell, "-ExpectedCurrent", "v1.1.8", "-ExpectedTarget", "v1.1.7")
                self.assertIn("ROLLED BACK from v1.1.8 to v1.1.7 (started: True; database: unchanged)", cp.stdout, cp.stdout + cp.stderr)

    def test_the_success_line_says_the_data_restored_path_ran(self):
        for shell in self.each_shell():
            with self.subTest(shell=os.path.basename(shell)):
                cp = self.run_it(shell, "-ExpectedCurrent", "v1.1.8", "-ExpectedTarget", "v8.8.8")
                self.assertIn("ROLLED BACK from v1.1.8 to v8.8.8 (started: True; database: restored)", cp.stdout, cp.stdout + cp.stderr)

    def test_without_tags_the_wrapper_passes_blanks_and_never_prompts(self):
        for shell in self.each_shell():
            with self.subTest(shell=os.path.basename(shell)):
                cp = self.run_it(shell)
                self.assertIn("STUB root=C:\\Jarvis current=[] target=[]", cp.stdout, cp.stdout + cp.stderr)

    def test_a_refusal_prints_its_reason_and_exits_1(self):
        for shell in self.each_shell():
            with self.subTest(shell=os.path.basename(shell)):
                cp = self.run_it(shell, "-ExpectedCurrent", "v1.1.8", "-ExpectedTarget", "v9.9.9")
                self.assertEqual(cp.returncode, 1, cp.stdout + cp.stderr)
                self.assertIn("ROLLBACK FAILED (R1 expected): stub refusal", cp.stdout + cp.stderr)
                self.assertNotIn("ROLLED BACK", cp.stdout)


if __name__ == "__main__":
    unittest.main()
