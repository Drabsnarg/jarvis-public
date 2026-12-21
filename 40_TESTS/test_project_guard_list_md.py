"""F-4 (K2): list_md leaves out multiply linked files, and keeps ordinary ones.

Real NTFS hard links in a disposable jx-* folder. On Windows a DirEntry's stat always reports
st_nlink 0, so a check on that value would hide every file or none: both directions are tested.
"""
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
from jarvis_engine import project_guard as guard  # noqa: E402


class ListMdHardLinks(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="jx-listmd-")
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        self.folder = Path(self.root, "proj", "50_HANDOFF")
        self.folder.mkdir(parents=True)

    def names(self):
        return sorted(n for n, _, _ in guard.list_md(self.root, "proj", "50_HANDOFF"))

    def test_an_ordinary_file_is_still_listed_with_its_time_and_size(self):
        p = self.folder / "plain.md"
        p.write_text("hello", encoding="utf-8")
        got = guard.list_md(self.root, "proj", "50_HANDOFF")
        self.assertEqual(got, [("plain.md", os.lstat(p).st_mtime, 5)])

    def test_both_names_of_a_hard_link_are_left_out(self):
        (self.folder / "plain.md").write_text("x", encoding="utf-8")
        (self.folder / "twin_a.md").write_text("y", encoding="utf-8")
        os.link(self.folder / "twin_a.md", self.folder / "twin_b.md")
        self.assertEqual(self.names(), ["plain.md"])

    def test_a_hard_link_to_a_file_outside_the_folder_is_left_out(self):
        outside = Path(self.root, "outside.txt")
        outside.write_text("private", encoding="utf-8")
        os.link(outside, self.folder / "looks_fine.md")
        self.assertEqual(self.names(), [])

    def test_a_file_listed_again_once_its_second_name_is_gone(self):
        (self.folder / "twin_a.md").write_text("y", encoding="utf-8")
        os.link(self.folder / "twin_a.md", self.folder / "twin_b.md")
        os.remove(self.folder / "twin_b.md")
        self.assertEqual(self.names(), ["twin_a.md"])

    def test_a_file_that_vanishes_during_the_listing_is_skipped(self):
        (self.folder / "plain.md").write_text("x", encoding="utf-8")
        (self.folder / "gone.md").write_text("y", encoding="utf-8")
        real = os.lstat

        def lstat(path, *args, **kwargs):
            if os.path.basename(str(path)) == "gone.md":
                raise FileNotFoundError(path)
            return real(path, *args, **kwargs)

        with mock.patch.object(guard.os, "lstat", side_effect=lstat):
            self.assertEqual(self.names(), ["plain.md"])

    def test_a_file_whose_link_count_cannot_be_read_is_skipped(self):
        (self.folder / "plain.md").write_text("x", encoding="utf-8")
        (self.folder / "locked.md").write_text("y", encoding="utf-8")
        real = os.lstat

        def lstat(path, *args, **kwargs):
            if os.path.basename(str(path)) == "locked.md":
                raise PermissionError(path)
            return real(path, *args, **kwargs)

        with mock.patch.object(guard.os, "lstat", side_effect=lstat):
            self.assertEqual(self.names(), ["plain.md"])


if __name__ == "__main__":
    unittest.main()
