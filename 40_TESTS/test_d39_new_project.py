"""D39 (CJ, 2026-10-28): a real AITOOLS project with no entry in 10_DOCS/PROJECT_ABOUT.json is normal
(a new project). The dashboard's About shows the plain "No description yet." line for it, with no
error, and the live test accepts that state while still requiring a description for every project
the drafts file covers.

Every fixture is created here, in a temp dir; the label is injected (fixture roots live on C:).
"""
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
from jarvis_gui import about, collect, plain  # noqa: E402
from test_gui_collect import LABEL_OK, git, write  # noqa: E402
from test_gui_live import about_problem  # noqa: E402
from test_gui_v02 import drafts_file  # noqa: E402


class NewProjectHasNoDescriptionYet(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "root"
            for pid in ("DESCRIBED", "BRAND-NEW"):
                pdir = root / pid
                pdir.mkdir(parents=True)
                git(pdir, "init", "-q")
                write(pdir / "RESUME.md", "# RESUME - %s\n\nPROJECT: %s\nGOAL:\nSTAGE: PLANNING\n" % (pid, pid))
                git(pdir, "add", "-A")
                git(pdir, "commit", "-q", "-m", "Scaffold", when="2026-10-28T15:43:00-04:00")
            cls.path = drafts_file(d, {"DESCRIBED": {"text": "Described words.", "source": "s", "confirmed": False}})
            cls.drafts, note = about.load_drafts(cls.path)
            assert note == "" and sorted(cls.drafts) == ["DESCRIBED"], (note, cls.drafts)
            cls.snap = plain.annotate(collect.build_snapshot(root, "t", label_reader=LABEL_OK, about_path=cls.path))
        cls.projects = {p["id"]: p for p in cls.snap["projects"]}

    def test_the_new_project_shows_the_plain_line(self):
        v = self.projects["BRAND-NEW"]["plain"]["about"]
        self.assertEqual((v["text"], v["card"], v["empty"], v["draft"], v["source"]),
                         (about.NO_ABOUT, about.NO_ABOUT, True, False, about.SOURCE_NONE))

    def test_the_new_project_has_no_error(self):
        p = self.projects["BRAND-NEW"]
        self.assertFalse(p.get("error"))
        self.assertEqual(self.snap.get("errors") or [], [])
        for a in p["alerts"]:
            with self.subTest(alert=a):
                self.assertNotRegex(str(a), r"(?i)description|about")

    def test_the_plain_line_passes_the_jargon_check(self):
        self.assertEqual(plain.banned_words(about.NO_ABOUT), [])
        self.assertIsNone(re.search(r"\b(None|not found|undefined)\b", about.NO_ABOUT))

    def test_the_live_rule_accepts_the_new_project(self):
        self.assertEqual(about_problem("BRAND-NEW", self.projects["BRAND-NEW"]["plain"]["about"], self.drafts), "")
        self.assertEqual(about_problem("DESCRIBED", self.projects["DESCRIBED"]["plain"]["about"], self.drafts), "")

    def test_the_live_rule_still_demands_a_description_for_a_drafted_project(self):
        empty = plain.about_view(about.resolve("DESCRIBED", None, {}))
        self.assertEqual(about_problem("DESCRIBED", empty, self.drafts), "no description for DESCRIBED")

    def test_the_live_rule_refuses_anything_but_the_plain_line_for_an_absent_project(self):
        for bad in (dict(plain.about_view(None), text="Made-up words."),
                    dict(plain.about_view(None), draft=True),
                    plain.about_view({"text": "x", "source": about.SOURCE_DRAFT, "draft": True, "origin": "s"})):
            with self.subTest(view=bad):
                self.assertIn("not in the drafts file", about_problem("BRAND-NEW", bad, self.drafts))

    def test_an_own_resume_about_counts_as_described(self):
        own = plain.about_view(about.resolve("BRAND-NEW", "ABOUT: Its own words.\n", self.drafts))
        self.assertEqual(about_problem("BRAND-NEW", own, self.drafts), "")


if __name__ == "__main__":
    unittest.main()
