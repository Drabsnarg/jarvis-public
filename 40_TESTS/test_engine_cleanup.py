"""Bounded fixture cleanup (engine_support.remove_fixture): retries, never follows links, refuses
anything that is not the test's own jx-* folder in %TEMP%, and reports leftovers.

Every folder here is a disposable C: temp folder made by this test. The "outside" folders that
junctions point at are siblings in %TEMP%, also made here, and their files must survive."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine_support  # noqa: E402
from engine_support import remove_fixture  # noqa: E402


def junction(link, target):
    cp = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], capture_output=True)
    if cp.returncode != 0:
        raise unittest.SkipTest("could not create a junction: %r" % cp.stderr.decode(errors="replace"))


class RemoveFixture(unittest.TestCase):
    def setUp(self):
        self.made = []

    def tearDown(self):
        for p in self.made:  # last resort for this test's own folders; links first, never followed
            if os.path.lexists(p):
                remove_fixture(p, prefix=os.path.basename(p)[:3])  # reports if it cannot

    def mk(self, prefix="jx-cleanup-"):
        d = tempfile.mkdtemp(prefix=prefix)
        self.made.append(d)
        return d

    def test_plain_tree_is_removed(self):
        d = self.mk()
        Path(d, "a", "b").mkdir(parents=True)
        Path(d, "a", "b", "f.txt").write_text("x")
        ro = Path(d, "ro.txt")
        ro.write_text("y")
        os.chmod(ro, 0o444)
        self.assertEqual(remove_fixture(d), [])
        self.assertFalse(os.path.lexists(d))

    def test_junction_is_removed_never_followed(self):
        outside = self.mk("jx-cleanup-outside-")
        Path(outside, "keep.txt").write_text("must survive")
        d = self.mk()
        junction(os.path.join(d, "link"), outside)
        Path(d, "sub").mkdir()
        junction(os.path.join(d, "sub", "deeper"), outside)
        self.assertEqual(remove_fixture(d), [])
        self.assertFalse(os.path.lexists(d))
        self.assertEqual(Path(outside, "keep.txt").read_text(), "must survive")

    def test_a_briefly_held_file_is_retried(self):
        d = self.mk()
        f = open(os.path.join(d, "held.bin"), "wb")  # Python opens without FILE_SHARE_DELETE
        sleeps = []

        def sleep(s):
            sleeps.append(s)
            if len(sleeps) == 2:
                f.close()  # released before the third try

        self.assertEqual(remove_fixture(d, sleep=sleep), [])
        self.assertFalse(os.path.lexists(d))
        self.assertEqual(sleeps, [0.1, 0.2])

    def test_a_file_held_throughout_is_reported_after_five_tries(self):
        d = self.mk()
        f = open(os.path.join(d, "held.bin"), "wb")
        sleeps = []
        try:
            left = remove_fixture(d, sleep=sleeps.append, report=False)
        finally:
            f.close()
        self.assertEqual(len(left), 1)
        self.assertEqual(left[0][0], os.path.abspath(d))
        self.assertIn("5 tries", left[0][1])
        self.assertEqual(sleeps, [0.1, 0.2, 0.4, 0.8])  # 5 tries, 4 waits, bounded
        self.assertNotIn(left[0], engine_support.LEFTOVERS)  # report=False: a deliberate leftover
        self.assertEqual(remove_fixture(d), [])  # once released it goes

    def test_refuses_anything_that_is_not_its_own_temp_folder(self):
        other = self.mk("zz-not-ours-")
        Path(other, "keep.txt").write_text("k")
        left = remove_fixture(other, report=False)
        self.assertTrue(left and left[0][1].startswith("refused"))
        self.assertTrue(Path(other, "keep.txt").exists())
        nested_parent = self.mk()
        nested = os.path.join(nested_parent, "jx-nested")
        os.mkdir(nested)
        left = remove_fixture(nested, report=False)  # right prefix, but not directly in %TEMP%
        self.assertTrue(left and "not directly in the temp folder" in left[0][1])
        self.assertTrue(os.path.isdir(nested))

    def test_refuses_a_fixture_root_that_is_itself_a_link(self):
        outside = self.mk("jx-cleanup-outside-")
        Path(outside, "keep.txt").write_text("k")
        link = os.path.join(tempfile.gettempdir(), "jx-cleanup-link-%d" % os.getpid())
        junction(link, outside)
        try:
            left = remove_fixture(link, report=False)
            self.assertTrue(left and "is a link" in left[0][1])
            self.assertTrue(Path(outside, "keep.txt").exists())
        finally:
            os.rmdir(link)

    def test_a_leftover_is_reported(self):
        import contextlib
        import io
        other = self.mk("zz-not-ours-")
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            left = remove_fixture(other)
        try:
            self.assertIn("FIXTURE LEFTOVER: %s" % os.path.abspath(other), err.getvalue())
            self.assertIn(left[0], engine_support.LEFTOVERS)
        finally:
            engine_support.LEFTOVERS.remove(left[0])

    def test_temp_home_uses_it(self):
        with engine_support.temp_home() as (base, home, vols):
            os.makedirs(home)
            self.assertTrue(os.path.basename(base).startswith("jx-engine-"))
        self.assertFalse(os.path.lexists(base))


if __name__ == "__main__":
    unittest.main()
