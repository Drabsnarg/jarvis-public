"""Audit S4B-02: a refused switch never leaves `current` changed behind a report that says otherwise.

switch() checks EVERY write destination (the root holding `current`, the release, history.json and
history.json.tmp) before the first mutation. A failure after `current` was retargeted is handled
explicitly: `current` is put back to its previous target (or the new junction removed on a first
switch), and the refusal names the release `current` really points at afterwards.

The audit's case (codex_s4fix_edges.py): two qualified releases, then a static hard link on
history.json; the refused switch had already moved current to v1.0.1. Every root and link target
here is a disposable jx-* folder in %TEMP%."""
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from deploy_support import FixtureRepo, jarvis_release as jr, remove_root, temp_root  # noqa: E402
from engine_support import FakeVolumes  # noqa: E402


class Switch(unittest.TestCase):
    def setUp(self):
        self.repo = FixtureRepo()
        self.addCleanup(self.repo.close)
        self.repo.audit()
        self.repo.tag("v1.0.0")
        self.repo.tag("v1.0.1")
        self.root = temp_root()
        self.addCleanup(remove_root, self.root)
        self.outside = temp_root()
        self.addCleanup(remove_root, self.outside)
        self.vols = FakeVolumes()
        for tag in ("v1.0.0", "v1.0.1"):
            jr.stage(self.repo.root, tag, self.root, resolver=self.vols)
            jr.promote(self.root, tag, resolver=self.vols)
        self.history = Path(self.root, "releases", "history.json")

    def test_the_audit_case_a_linked_history_leaves_current_unchanged(self):
        jr.switch(self.root, "v1.0.0", resolver=self.vols)
        twin = Path(self.outside, "history.json")
        os.link(self.history, twin)
        before = twin.read_bytes()
        with self.assertRaisesRegex(jr.Refused, r"redirected.*nothing was changed \(current is v1\.0\.0\)"):
            jr.switch(self.root, "v1.0.1", resolver=self.vols)
        self.assertEqual(jr.current_tag(self.root), "v1.0.0", "current moved although the switch was refused")
        self.assertEqual(twin.read_bytes(), before, "the linked history was written through")

    def test_a_linked_history_tmp_is_refused_before_the_switch(self):
        jr.switch(self.root, "v1.0.0", resolver=self.vols)
        canary = Path(self.outside, "canary")
        canary.write_bytes(b"KEEP")
        os.link(canary, Path(self.root, "releases", "history.json.tmp"))
        with self.assertRaisesRegex(jr.Refused, "nothing was changed"):
            jr.switch(self.root, "v1.0.1", resolver=self.vols)
        self.assertEqual(jr.current_tag(self.root), "v1.0.0")
        self.assertEqual(canary.read_bytes(), b"KEEP")

    def test_a_failure_after_retargeting_puts_current_back_and_says_so(self):
        jr.switch(self.root, "v1.0.0", resolver=self.vols)
        with mock.patch.object(jr, "_append_history", side_effect=OSError("disk full")):
            with self.assertRaisesRegex(jr.Refused, r"current was put back to v1\.0\.0"):
                jr.switch(self.root, "v1.0.1", resolver=self.vols)
        self.assertEqual(jr.current_tag(self.root), "v1.0.0")
        self.assertEqual([e["tag"] for e in jr.read_history(self.root)], ["v1.0.0"])

    def test_when_putting_back_fails_the_refusal_names_the_real_current(self):
        jr.switch(self.root, "v1.0.0", resolver=self.vols)
        real, calls = jr._set_mount_point, []

        def first_only(link, target):
            calls.append(target)
            if len(calls) > 1:
                raise jr.Refused("could not point current back (Windows error 5)")
            return real(link, target)
        with mock.patch.object(jr, "_append_history", side_effect=OSError("disk full")), \
                mock.patch.object(jr, "_set_mount_point", first_only):
            with self.assertRaises(jr.Refused) as cm:
                jr.switch(self.root, "v1.0.1", resolver=self.vols)
        self.assertEqual(jr.current_tag(self.root), "v1.0.1")
        self.assertIn("current is v1.0.1", str(cm.exception))
        self.assertNotIn("put back to", str(cm.exception))

    def test_a_failed_first_switch_removes_only_the_junction_it_made(self):
        with mock.patch.object(jr, "_append_history", side_effect=OSError("disk full")):
            with self.assertRaisesRegex(jr.Refused, r"current was removed again \(current is none\)"):
                jr.switch(self.root, "v1.0.0", resolver=self.vols)
        self.assertFalse(os.path.lexists(os.path.join(self.root, "current")))
        self.assertTrue(jr.verify(os.path.join(self.root, "releases", "v1.0.0")) == [], "the release is untouched")

    def test_the_command_line_prints_the_refusal_with_the_real_current(self):
        jr.switch(self.root, "v1.0.0", resolver=self.vols)
        os.link(self.history, Path(self.outside, "history.json"))
        import io
        from contextlib import redirect_stdout
        out = io.StringIO()
        with redirect_stdout(out):
            rc = jr.main(["switch", "--root", self.root, "--tag", "v1.0.1"])
        self.assertEqual(rc, 1)
        self.assertRegex(out.getvalue(), r"^REFUSED: .*nothing was changed \(current is v1\.0\.0\)")


if __name__ == "__main__":
    unittest.main()
