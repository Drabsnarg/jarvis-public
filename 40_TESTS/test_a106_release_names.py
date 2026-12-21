"""A1-06: the engine's own About descriptions load whatever its folder is called.

Go-live rehearsal: deploy's D4 ran the release's tests from C:\\Jarvis\\releases\\.staging-v1.0.0 and
test_real_drafts_file_covers_fourteen_projects failed with "project name not allowed": the guard
checked the engine's own folder name with the AITOOLS project-name rule (a leading dot is refused).
The drafts file is now read through a guard rooted at the engine's code root, which keeps every
G2-1 check (no link at the code root, 10_DOCS or the file; containment; the after-open handle check)
but never treats that folder's name as a project name. Real projects keep the name rule.

RunFromDottedCopy is the durable gate: it copies the code folders to a disposable C: temp folder
named like deploy's staging copy (<tmp>\\u4-v1.0.0-check\\releases\\.staging-v1.0.0) and runs a
path-sensitive subset there (SUBSET below), so this class of bug fails before a deploy does. The
full suite from such a copy is what deploy's D4 runs; it is too slow (about 11 minutes) to nest here.
Every fixture is created in a temp dir; junctions are removed with os.rmdir before cleanup.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
from jarvis_gui import about, collect, guard, plain  # noqa: E402
from test_gui_collect import LABEL_OK, git, write  # noqa: E402
from test_gui_guard import junction  # noqa: E402

CODE_ROOT = Path(__file__).resolve().parents[1]
REAL_DRAFTS = (CODE_ROOT / "10_DOCS" / "PROJECT_ABOUT.json").read_bytes()
REAL_PIDS = sorted(json.loads(REAL_DRAFTS.decode("utf-8-sig"))["projects"])
NAMES = (".staging-v1.0.0", "u4-v1.0.0-test", "u4-v1.0.0-20261024-135717", "v1.0.0", "JARVIS-ENGINE")
IN_COPY = "JARVIS_A106_IN_COPY"  # set for the child run so the gate does not copy itself again
# GUI reads (about, guard, collect, the holosphere About), the engine's code-root uses (registry,
# self-check, pin, profiles) and this module's own in-process cases.
SUBSET = ("test_a106_release_names", "test_gui_v02", "test_gui_guard", "test_gui_collect", "test_holo_about",
          "test_gui_runtime", "test_runtime_registry", "test_runtime_selfcheck", "test_runtime_pin",
          "test_profiles")
COPIED = ("10_DOCS", "20_SRC", "30_SCRIPTS", "40_TESTS")


def release(base, name):
    """<base>/<name>/10_DOCS/PROJECT_ABOUT.json holding the real drafts; returns that path."""
    path = Path(base) / name / "10_DOCS" / "PROJECT_ABOUT.json"
    write(path, REAL_DRAFTS)
    return path


class ReleaseFolderNames(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        self.releases = self.d / "Jarvis" / "releases"
        self.links = []

    def tearDown(self):
        for link in reversed(self.links):
            if os.path.lexists(link):
                os.rmdir(link)  # removes the junction only, never its target
        self.tmp.cleanup()

    def link(self, link, target):
        junction(link, target)
        self.links.append(link)

    def test_drafts_load_from_any_release_folder_name(self):
        for name in NAMES:
            with self.subTest(name=name):
                got, note = about.load_drafts(release(self.releases, name))
                self.assertEqual((note, sorted(got)), ("", REAL_PIDS))
                self.assertEqual(len(got), len(REAL_PIDS))

    def test_release_layout_gui_snapshot_shows_the_descriptions(self):
        root = self.d / "root"
        pid = REAL_PIDS[0]
        pdir = root / pid
        pdir.mkdir(parents=True)
        git(pdir, "init", "-q")
        write(pdir / "RESUME.md", "# RESUME\n")
        git(pdir, "add", "-A")
        git(pdir, "commit", "-q", "-m", "start", when="2026-10-17T10:00:00-04:00")
        want = json.loads(REAL_DRAFTS.decode("utf-8-sig"))["projects"][pid]["text"]
        for name in (".staging-v1.0.0", "v1.0.0"):
            with self.subTest(name=name):
                snap = plain.annotate(collect.build_snapshot(root, "t", label_reader=LABEL_OK,
                                                             about_path=release(self.releases, name)))
                self.assertEqual(snap["about_note"], "")
                a = {p["id"]: p["plain"]["about"] for p in snap["projects"]}[pid]
                self.assertEqual((a["text"], a["draft"], a["empty"]), (about._cap(want), True, False))

    def test_a_deployed_release_still_refuses_to_write_the_drafts(self):
        for name in (".staging-v1.0.0", "v1.0.0"):
            with self.subTest(name=name):
                path = release(self.releases, name)
                self.assertFalse(about.writable(path))
                with self.assertRaises(about.AboutRefused):
                    about.save(REAL_PIDS[0], "confirm", path=path)
                self.assertEqual(path.read_bytes(), REAL_DRAFTS)

    def test_real_projects_keep_the_project_name_rule(self):
        root = self.d / "root"
        for pid in (".staging-v1.0.0", ".git", "..", "a/b"):
            with self.subTest(pid=pid):
                with self.assertRaises(guard.Refused) as cm:
                    guard.project_dir(root, pid)
                self.assertEqual(cm.exception.reason, "project name not allowed")
        write(root / ".hidden" / "RESUME.md", "# RESUME\n")
        with self.assertRaises(guard.Refused) as cm:
            guard.read_text(root, ".hidden", "", "RESUME.md")
        self.assertEqual(cm.exception.reason, "project name not allowed")
        self.assertNotIn("10_DOCS", guard.ALLOWED)

    def test_a_path_that_is_not_plain_is_refused(self):
        path = release(self.releases, ".staging-v1.0.0")
        self.assertEqual(len(about.load_drafts(path)[0]), len(REAL_PIDS))  # control
        for bad in (Path(".staging-v1.0.0") / "10_DOCS" / "PROJECT_ABOUT.json", self.releases / ".staging-v1.0.0" / ".." / ".staging-v1.0.0"
                    / "10_DOCS" / "PROJECT_ABOUT.json"):
            with self.subTest(bad=str(bad)):
                got, note = about.load_drafts(bad)
                self.assertEqual(got, {})
                self.assertIn("not read", note)

    @unittest.skipUnless(os.name == "nt", "junctions are a Windows feature")
    def test_g2_1_links_are_still_refused_under_a_dotted_folder(self):
        outside = self.d / "outside"
        write(outside / "PROJECT_ABOUT.json", json.dumps({"projects": {"x": {"text": "outside marker",
                                                                            "source": "f", "confirmed": False}}}))
        staged = self.releases / ".staging-v1.0.0"
        staged.mkdir(parents=True)
        self.link(staged / "10_DOCS", outside)  # 10_DOCS is a junction
        got, note = about.load_drafts(staged / "10_DOCS" / "PROJECT_ABOUT.json")
        self.assertEqual(got, {})
        self.assertIn("10_DOCS is a link", note)
        real = release(self.d / "elsewhere", "v1.0.0").parents[1]
        self.link(self.releases / ".staging-v1.0.1", real)  # the code root itself is a junction
        got, note = about.load_drafts(self.releases / ".staging-v1.0.1" / "10_DOCS" / "PROJECT_ABOUT.json")
        self.assertEqual(got, {})
        self.assertIn("the engine folder is a link", note)

    @unittest.skipUnless(os.name == "nt", "junctions are a Windows feature")
    def test_current_junction_path_is_refused_and_the_resolved_path_loads(self):
        path = release(self.releases, "v1.0.0")
        current = self.d / "Jarvis" / "current"
        self.link(current, self.releases / "v1.0.0")
        got, note = about.load_drafts(current / "10_DOCS" / "PROJECT_ABOUT.json")
        self.assertEqual(got, {})
        self.assertIn("link", note)
        # what the dashboard really passes: DRAFTS_PATH comes from Path(__file__).resolve()
        resolved = (current / "10_DOCS" / "PROJECT_ABOUT.json").resolve()
        self.assertTrue(guard._same(resolved, path.resolve()))  # resolve() also expands 8.3 short names
        self.assertEqual(len(about.load_drafts(resolved)[0]), len(REAL_PIDS))

    def test_file_swapped_after_the_check_is_refused_under_a_dotted_folder(self):
        path = release(self.releases, ".staging-v1.0.0")
        outside = self.d / "outside.json"
        write(outside, REAL_DRAFTS)
        with mock.patch.object(guard, "_open", lambda p: open(outside, "rb")):
            got, note = about.load_drafts(path)
        self.assertEqual(got, {})
        self.assertIn("moved outside", note)


@unittest.skipIf(os.environ.get(IN_COPY) == "1", "already running inside the dotted copy")
class RunFromDottedCopy(unittest.TestCase):
    """The durable gate: the path-sensitive subset passes from a staging-like folder name."""

    def test_subset_passes_from_a_staging_named_copy(self):
        with tempfile.TemporaryDirectory() as d:
            copy = Path(d) / "u4-v1.0.0-check" / "releases" / ".staging-v1.0.0"
            for part in COPIED:
                shutil.copytree(CODE_ROOT / part, copy / part, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            home = Path(d) / "home"
            home.mkdir()
            env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", JARVIS_HOME=str(home), **{IN_COPY: "1"})
            env.pop("JARVIS_GUI_LIVE", None)  # as deploy's D4 runs it
            probe = subprocess.run(
                [sys.executable, "-B", "-c", "import sys; sys.path.insert(0, r'%s');"
                 " from jarvis_gui import about; d, n = about.load_drafts();"
                 " print(about.DRAFTS_PATH.parents[1].name, len(d), repr(n))" % (copy / "20_SRC")],
                cwd=str(copy / "40_TESTS"), env=env, capture_output=True, text=True, timeout=60)
            self.assertEqual(probe.stdout.strip(), ".staging-v1.0.0 %d ''" % len(REAL_PIDS), probe.stderr)
            cp = subprocess.run([sys.executable, "-B", "-m", "unittest"] + list(SUBSET), cwd=str(copy / "40_TESTS"),
                                env=env, capture_output=True, text=True, timeout=900)
            tail = cp.stderr.strip().splitlines()[-3:]
            self.assertEqual(cp.returncode, 0, cp.stderr[-4000:])
            self.assertTrue(tail and tail[-1].startswith("OK"), tail)
            self.assertTrue(any(line.startswith("Ran ") and not line.startswith("Ran 0 ") for line in tail), tail)


if __name__ == "__main__":
    unittest.main()
