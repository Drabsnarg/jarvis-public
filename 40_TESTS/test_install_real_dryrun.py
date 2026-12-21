"""A108-01: the REAL 30_SCRIPTS/install-jarvis.ps1 main script, not the library with injected effects.

CJ's first real dry run (-Tag v1.0.3, 2026-10-28) hit an undefined Find-JarvisEdge, printed a plan
without the shortcuts or the tray Startup item, and still ended "nothing was changed": no test had
ever run the main script. This one does, in DRY RUN only (never -Apply), in Windows PowerShell 5.1
and PowerShell 7, against this PC's real state (read only). The plan must be complete, stderr
empty, and C:\\Jarvis (its top level, releases, current, install logs), the Start menu, Desktop,
Startup, the scheduled tasks and the tray processes the same afterwards (40_TESTS/install_real_snapshot.ps1).

It handles each real state: nothing installed (-Tag plans an install; -Repair stops), an older
release (-Tag plans the upgrade; -Repair plans what is missing), the newest tag already installed
(-Tag stops with "already installed"; -Repair plans), and an installed release newer than the
available qualified tag (-Tag refuses the downgrade; -Repair plans). It runs only from a checkout on the AITOOLS
drive: from a disposable copy (deploy's D4, run-test-suite.ps1 -CopyName) the installer's own
preflight would stop at the AITOOLS-drive check, so it is skipped there. -Tag qualifies with
--remote-check, as the real installer does, so it needs GitHub to answer.
"""
import ctypes
import difflib
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from deploy_support import REPO, jarvis_release as jr  # noqa: E402
from test_deploy_ps import shells  # noqa: E402

MAIN = REPO / "30_SCRIPTS" / "install-jarvis.ps1"
SNAP = REPO / "40_TESTS" / "install_real_snapshot.ps1"


def volume_label(path):
    buf = ctypes.create_unicode_buffer(261)
    drive = os.path.splitdrive(str(path))[0] + "\\"
    ok = ctypes.windll.kernel32.GetVolumeInformationW(drive, buf, 261, None, None, None, None, 0)
    return buf.value if ok else ""


def newest_tag():
    """The newest QUALIFIED tag (checked locally; the installer checks GitHub too). D40: v1.0.4 was
    made by mistake with placeholder lines and never qualifies, so the newest tag is not enough."""
    out = subprocess.run(["git", "-C", str(REPO), "tag", "-l", "v*"], capture_output=True, text=True, check=True).stdout
    tags = [t for t in out.split() if re.fullmatch(r"v\d+\.\d+\.\d+", t)]
    for t in sorted(tags, key=lambda t: tuple(int(x) for x in t[1:].split(".")), reverse=True):
        try:
            jr.qualify(str(REPO), t)
            return t
        except jr.Refused:
            continue
    return ""


def ps(shell, *args, timeout=600):
    return subprocess.run([shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", *map(str, args)],
                          capture_output=True, text=True, timeout=timeout)


@unittest.skipUnless(os.name == "nt", "Windows only")
class RealInstallerDryRun(unittest.TestCase):
    # The skips are in setUp, not setUpClass: unittest does not count a test whose class skipped in
    # setUpClass, so the non-live run (deploy's D4, which needs the tag's exact "Tests:" count) and
    # the live run would report different totals (A108: 1004 vs 1005; UI round PART 1).
    @classmethod
    def setUpClass(cls):
        cls.why_skip = ""
        if volume_label(REPO) != "AITOOLS":
            cls.why_skip = "not a checkout on the AITOOLS drive (a disposable copy): the installer would stop at its drive check"
            return
        cls.shells = shells()
        if not cls.shells:
            cls.why_skip = "no PowerShell"
            return
        cls.tag = newest_tag()
        dirs = dict(line.split("=", 1) for line in ps(cls.shells[0], SNAP, "-Dirs").stdout.splitlines() if "=" in line)
        cls.dirs = (dirs["MENU"], dirs["DESK"], dirs["STARTUP"])

    def setUp(self):
        if self.why_skip:
            self.skipTest(self.why_skip)

    def snapshot(self):
        cp = ps(self.shells[0], SNAP, timeout=300)
        self.assertEqual(cp.returncode, 0, cp.stderr)
        self.assertEqual(cp.stderr, "")
        return cp.stdout.splitlines()

    def assert_complete_plan(self, out, deploy):
        menu, desk, startup = self.dirs
        steps = [ln.strip() for ln in out.splitlines() if re.match(r"^\s+\d+\. ", ln)]
        self.assertTrue(steps, "no plan steps:\n" + out)
        for where, names in ((menu, ("Jarvis.lnk", "Jarvis.url")), (desk, ("Jarvis.lnk", "Jarvis.url")),
                             (startup, ("Jarvis tray.lnk",))):
            paths = [os.path.join(where, n) for n in names]
            hit = [s for s in steps if any(re.match(r"^\d+\. (Write|Write the missing|Keep) " + re.escape(p) + r"( \(present\))?$", s)
                                           for p in paths)]
            self.assertEqual(len(hit), 1, "the plan must name %s exactly once:\n%s" % (" or ".join(paths), out))
        found = [ln for ln in out.splitlines() if ln.startswith("Found: ")]
        self.assertEqual(len(found), 1, out)
        for item in ("start-menu", "desktop", "tray-startup"):
            self.assertRegex(found[0], item + r" (present|absent)")
        if deploy:
            self.assertTrue(any(re.match(r"^\d+\. Deploy %s with deploy-jarvis\.ps1's steps" % re.escape(self.tag), s) for s in steps), out)

    def assert_plain_stop(self, out, stop):
        """A109-02: a stop says so right after what was found, with no plan above it."""
        lines = [ln for ln in out.splitlines() if ln.strip()]
        found = [i for i, ln in enumerate(lines) if ln.startswith("Found: ")]
        self.assertEqual(len(found), 1, out)
        self.assertTrue(lines[found[0] + 1].startswith(stop), out)
        self.assertNotIn("Plan (", out)
        self.assertNotIn("nothing installed yet", out)
        self.assertFalse([ln for ln in lines if re.match(r"^\s+\d+\. ", ln)], out)

    def run_dry(self, shell, *args):
        cp = ps(shell, MAIN, *args)
        out = cp.stdout
        self.assertEqual(cp.stderr, "", "stderr must be empty:\n" + cp.stderr)
        for bad in ("INSTALL REFUSED", "not recognized", "Index operation failed", "Exception", "APPLY"):
            self.assertNotIn(bad, out)
        self.assertIn(", root C:\\Jarvis, DRY RUN", out.splitlines()[0])
        self.assertNotIn("[STOP]", out, out)
        m = re.search(r"^Found: current release (\S+);", out, re.M)
        self.assertIsNotNone(m, out)
        return cp.returncode, out, m.group(1)

    def test_real_dry_runs_change_nothing(self):
        for shell in self.shells:
            with self.subTest(shell=os.path.basename(shell)):
                before = self.snapshot()
                # -Tag: an install, an upgrade, or (the newest tag already installed) a plain stop
                self.assertTrue(self.tag, "no release tag")
                code, out, current = self.run_dry(shell, "-Tag", self.tag)
                if current == self.tag:
                    self.assertEqual(code, 2, out)
                    self.assert_plain_stop(out, "STOPPED: Jarvis %s is already installed; run -Repair" % self.tag)
                elif tuple(int(x) for x in current[1:].split(".")) > tuple(int(x) for x in self.tag[1:].split(".")):
                    self.assertEqual(code, 2, out)
                    self.assert_plain_stop(out, "STOPPED: %s is older than the installed %s;" % (self.tag, current))
                else:
                    self.assertEqual(code, 0, out)
                    self.assertRegex(out, r"Plan \((install|upgrade)\):")
                    self.assertIn("DRY RUN: nothing was changed.", out)
                    self.assert_complete_plan(out, deploy=True)
                # -Repair: plans what is missing, or stops when nothing is installed
                code, out, current = self.run_dry(shell, "-Repair")
                if current == "none":
                    self.assertEqual(code, 2, out)
                    self.assert_plain_stop(out, "STOPPED: nothing is installed here")
                else:
                    self.assertEqual(code, 0, out)
                    self.assertIn("Plan (repair):", out)
                    self.assertIn("DRY RUN: nothing was changed.", out)
                    self.assert_complete_plan(out, deploy=False)
                after = self.snapshot()
                if after != before:
                    self.fail("the dry run changed this PC:\n" + "\n".join(difflib.unified_diff(before, after, lineterm="")))


if __name__ == "__main__":
    unittest.main()
