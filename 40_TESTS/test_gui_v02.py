"""GUI v0.2 (D26): About priority and the draft tag, the stage bar, filter/search/sort, the activity
timeline from real fixture history, the all-documents list behind the guard, the feed, and escaping.

Every fixture is created here, in a temp dir; the label is injected (fixture roots live on C:).
The filter test runs static/filters.js under Node when `node` is on PATH (nothing is installed).
"""
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
from jarvis_gui import about, collect, guard, plain, server, timeline  # noqa: E402
from test_gui_collect import LABEL_OK, git, write  # noqa: E402
from test_gui_guard import junction  # noqa: E402

STATIC = Path(__file__).resolve().parents[1] / "20_SRC" / "jarvis_gui" / "static"
PAYLOAD = "<script>alert(1)</script><img src=x onerror=alert(2)> & \"quotes\""
NOW = 1_800_000_000
HOUR, DAY = 3600, 86400


def drafts_file(folder, projects):
    path = Path(folder) / "about.json"
    write(path, json.dumps({"format": "jarvis-project-about/1", "projects": projects}))
    return path


# ---------------------------------------------------------------- About

class AboutPriority(unittest.TestCase):
    DRAFTS = {"p": {"text": "Drafted words.", "source": "drafted by Claude Code from README/RESUME on 2026-10-19",
                    "confirmed": False},
              "q": {"text": "Confirmed words.", "source": "drafted", "confirmed": True}}

    def test_resume_field_beats_the_drafts(self):
        a = about.resolve("p", "# RESUME\nABOUT: Own words for p.\nSTAGE: BUILD\n", self.DRAFTS)
        self.assertEqual((a["text"], a["source"], a["draft"]), ("Own words for p.", "resume", False))

    def test_wrapped_value_and_label_end(self):
        text = "ABOUT:\n  First line\n  second line.\nSTAGE: BUILD\n"
        self.assertEqual(about.parse_about(text), "First line second line.")

    def test_lowercase_or_prose_is_not_a_field(self):
        for text in ("About: not the field\n", "- about: no\n", "version in About, later\n", "The ABOUT: x\n"):
            with self.subTest(text=text):
                self.assertEqual(about.parse_about(text), "")
        self.assertEqual(about.resolve("p", "About: no\n", self.DRAFTS)["source"], "drafted")

    def test_draft_tag_follows_confirmed(self):
        self.assertTrue(about.resolve("p", None, self.DRAFTS)["draft"])
        self.assertFalse(about.resolve("q", None, self.DRAFTS)["draft"])
        self.assertEqual(about.resolve("p", None, self.DRAFTS)["origin"], self.DRAFTS["p"]["source"])

    def test_nothing_says_no_description(self):
        a = about.resolve("zzz", "# RESUME\n", self.DRAFTS)
        self.assertEqual((a["text"], a["source"], a["draft"]), (about.NO_ABOUT, "none", False))
        v = plain.about_view(a)
        self.assertTrue(v["empty"])
        self.assertEqual(v["card"], about.NO_ABOUT)

    def test_card_is_shortened_page_is_full(self):
        long = "word " * 60
        v = plain.about_view({"text": long.strip(), "source": "drafted", "draft": True, "origin": "x"})
        self.assertTrue(v["card"].endswith("…"))
        self.assertLessEqual(len(v["card"]), plain.ABOUT_CARD_CHARS + 1)
        self.assertEqual(v["text"], long.strip())
        self.assertTrue(v["draft"])

    def test_drafts_file_is_validated_and_fails_soft(self):
        with tempfile.TemporaryDirectory() as d:
            good = drafts_file(d, {"a": {"text": "A.", "source": "s", "confirmed": False},
                                   "b": {"text": "", "source": "s", "confirmed": False},       # empty text
                                   "c": {"text": "C.", "source": "s", "confirmed": "no"},     # not a bool
                                   "d": "just a string"})
            got, note = about.load_drafts(good)
            self.assertEqual((sorted(got), note), (["a"], ""))
            bad = Path(d) / "bad.json"
            write(bad, "{not json")
            self.assertEqual(about.load_drafts(bad)[0], {})
            self.assertIn("could not be read", about.load_drafts(bad)[1])
            big = Path(d) / "big.json"
            write(big, "x" * (about.MAX_DRAFTS_BYTES + 1))
            self.assertEqual(about.load_drafts(big), ({}, "the descriptions file is too big"))
            self.assertEqual(about.load_drafts(Path(d) / "missing.json"), ({}, ""))

    def test_real_drafts_file_covers_fifteen_projects(self):
        got, note = about.load_drafts()
        self.assertEqual(note, "")
        self.assertEqual(len(got), 15)  # 14 from 2026-10-19, HEAD-TAIL from 2026-10-28 (D39)
        for pid, e in got.items():
            with self.subTest(pid=pid):
                self.assertFalse(e["confirmed"])  # drafts until CJ confirms them
                self.assertTrue(e["source"].startswith("drafted by Claude Code from "))
                self.assertLessEqual(e["text"].count(". ") + 1, 2)  # one or two sentences
                self.assertEqual(plain.banned_words(e["text"]), [])

    def test_collected_snapshot_uses_the_priority(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "root"
            for pid, resume in (("own", "# RESUME\nABOUT: Own words.\n"), ("drafted", "# RESUME\n"),
                                ("bare", "# RESUME\n")):
                pdir = root / pid
                pdir.mkdir(parents=True)
                git(pdir, "init", "-q")
                write(pdir / "RESUME.md", resume)
                git(pdir, "add", "-A")
                git(pdir, "commit", "-q", "-m", "start", when="2026-10-17T10:00:00-04:00")
            path = drafts_file(d, {"own": {"text": "Not used.", "source": "s", "confirmed": False},
                                   "drafted": {"text": "From the drafts.", "source": "s", "confirmed": False}})
            snap = plain.annotate(collect.build_snapshot(root, "t", label_reader=LABEL_OK, about_path=path))
            got = {p["id"]: p["plain"]["about"] for p in snap["projects"]}
        self.assertEqual((got["own"]["text"], got["own"]["draft"]), ("Own words.", False))
        self.assertEqual((got["drafted"]["text"], got["drafted"]["draft"]), ("From the drafts.", True))
        self.assertEqual((got["bare"]["text"], got["bare"]["empty"]), (about.NO_ABOUT, True))


# ---------------------------------------------------------------- stage bar

def proj(h=None, a=None, stage=None, error=None):
    return {"id": "x", "handoff": h, "audit": a, "resume": {"stage": stage if stage else collect.NOT_FOUND},
            "error": error}


class AboutContainment(unittest.TestCase):
    """Audit G2-1: the drafts file is read through the same guard as the documents (no reparse
    point anywhere in <project>/10_DOCS/PROJECT_ABOUT.json, containment, and the after-open handle
    check), while 10_DOCS stays out of the viewer allowlist. Real junctions live only inside a
    disposable C: temp fixture and are removed with os.rmdir before cleanup."""

    MARKER = {"p": {"text": "outside marker", "source": "fixture", "confirmed": False}}

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        self.proj = self.d / "root" / "PROJ"
        self.proj.mkdir(parents=True)
        self.outside = self.d / "outside"  # a sibling of the fixture root
        self.outside.mkdir()
        write(self.outside / "PROJECT_ABOUT.json", json.dumps({"projects": self.MARKER}))
        self.links = []

    def tearDown(self):
        for link in self.links:
            if os.path.lexists(link):
                os.rmdir(link)  # removes the junction only, never its target
        self.tmp.cleanup()

    def link(self, link, target):
        junction(link, target)
        self.links.append(link)

    def test_control_a_real_10_docs_folder_is_read(self):
        docs = self.proj / "10_DOCS"
        docs.mkdir()
        write(docs / "PROJECT_ABOUT.json", json.dumps({"projects": self.MARKER}))
        got, note = about.load_drafts(docs / "PROJECT_ABOUT.json")
        self.assertEqual((got["p"]["text"], note), ("outside marker", ""))

    def test_10_docs_junction_to_an_outside_sibling_is_refused(self):
        self.link(self.proj / "10_DOCS", self.outside)
        got, note = about.load_drafts(self.proj / "10_DOCS" / "PROJECT_ABOUT.json")
        self.assertEqual(got, {})
        self.assertIn("10_DOCS is a link", note)

    def test_project_folder_junction_is_refused(self):
        real = self.d / "elsewhere"
        (real / "10_DOCS").mkdir(parents=True)
        write(real / "10_DOCS" / "PROJECT_ABOUT.json", json.dumps({"projects": self.MARKER}))
        self.link(self.d / "root" / "LINKED", real)
        got, note = about.load_drafts(self.d / "root" / "LINKED" / "10_DOCS" / "PROJECT_ABOUT.json")
        self.assertEqual(got, {})
        self.assertIn("link", note)

    def test_file_swapped_after_the_check_is_refused(self):
        docs = self.proj / "10_DOCS"
        docs.mkdir()
        write(docs / "PROJECT_ABOUT.json", json.dumps({"projects": {"q": dict(self.MARKER["p"], text="inside")}}))
        with mock.patch.object(guard, "_open", lambda path: open(self.outside / "PROJECT_ABOUT.json", "rb")):
            got, note = about.load_drafts(docs / "PROJECT_ABOUT.json")
        self.assertEqual(got, {})
        self.assertIn("moved outside", note)

    def test_10_docs_is_still_not_served(self):
        self.assertNotIn("10_DOCS", guard.ALLOWED)
        docs = self.proj / "10_DOCS"
        docs.mkdir()
        write(docs / "PROJECT_ABOUT.json", "{}")
        with self.assertRaises(guard.Refused):
            guard.read_text(self.d / "root", "PROJ", "10_DOCS", "PROJECT_ABOUT.json")


class StageBar(unittest.TestCase):
    def label(self, **kw):
        return plain.stage(proj(**kw))["label"]

    def test_from_handoff_and_audit(self):
        self.assertEqual(self.label(h={"time": 200}, a={"time": 100, "verdict": "READY"}), "Audit")
        self.assertEqual(self.label(h={"time": 200}), "Audit")
        for v in ("NEEDS CORRECTIONS", "NOT READY", "READY WITH MINOR FIXES"):
            with self.subTest(v=v):
                self.assertEqual(self.label(h={"time": 100}, a={"time": 200, "verdict": v}), "Fix")
        self.assertEqual(self.label(h={"time": 100}, a={"time": 200, "verdict": "READY"}), "Ready")
        self.assertEqual(self.label(a={"time": 200, "verdict": "READY"}), "Ready")

    def test_from_the_notes_first_word_only(self):
        cases = {"PLANNING": "Plan", "BUILD, Step 1 of 5": "Build", "**Build** - phase 2": "Build",
                 "REVIEW pending": "Audit", "FIXING the audit findings": "Fix", "DONE": "Ready",
                 "PARKED by CJ": "Stage unknown", "v1 M1-M5 BUILT": "Stage unknown", "SORTED, awaiting audit": "Stage unknown"}
        for st, want in cases.items():
            with self.subTest(st=st):
                self.assertEqual(self.label(stage=st), want)

    def test_unclear_audit_or_tie_falls_back_to_the_notes(self):
        self.assertEqual(self.label(a={"time": 200, "verdict": collect.UNPARSED}, stage="BUILD"), "Build")
        self.assertEqual(self.label(h={"time": 200}, a={"time": 200, "verdict": "READY"}, stage="PLANNING"), "Plan")

    def test_unknown_is_never_guessed(self):
        for kw in ({}, {"stage": collect.EMPTY}, {"stage": "Hmm"}, {"error": "boom", "h": {"time": 5}},
                   {"a": {"time": 200, "verdict": collect.UNPARSED}}):
            with self.subTest(kw=kw):
                st = plain.stage(proj(**kw))
                self.assertEqual((st["known"], st["index"], st["label"]), (False, None, plain.STAGE_UNKNOWN))
                self.assertEqual(st["why"], plain.STAGE_WHY["unknown"])
        self.assertEqual(plain.stage(proj())["steps"], ["Plan", "Build", "Audit", "Fix", "Ready"])


# ---------------------------------------------------------------- chips, search, sort

def fp(pid, chips, last=None, needs=0, about_text=""):
    return {"id": pid, "plain": {"chips": chips, "last_activity": last, "needs_count": needs,
                                 "search_text": (pid + " " + about_text).casefold()}}


FIXTURE = [fp("Alpha", ["needs_me", "claude"], last=300, needs=2, about_text="Chess games report"),
           fp("beta", ["codex"], last=500, about_text="YouTube Shorts from recordings"),
           fp("Gamma", ["idle"], last=None, about_text="Empty starter project"),
           fp("delta", ["needs_me"], last=100, needs=5, about_text="Windows update baseline"),
           fp("Eps", ["unclear"], last=500, about_text="Shorts and games")]


class Chips(unittest.TestCase):
    def test_chip_rules(self):
        self.assertEqual(plain.chips("Your turn", 0), ["needs_me"])
        self.assertEqual(plain.chips("Codex's turn", 3), ["needs_me", "codex"])
        self.assertEqual(plain.chips("Claude Code's turn", 0), ["claude"])
        self.assertEqual(plain.chips("Idle", 0), ["idle"])
        self.assertEqual(plain.chips("Turn unclear", 1), ["needs_me", "unclear"])
        self.assertEqual([k for k, _ in plain.CHIPS], ["needs_me", "codex", "claude", "idle", "unclear"])

    def test_last_activity_uses_real_times_only(self):
        p = {"commits": [{"time": 50}], "handoff": {"time": 70}, "audit": {"time": 60}}
        self.assertEqual(plain.last_activity(p), 70)
        self.assertIsNone(plain.last_activity({"commits": [], "handoff": None, "audit": None}))


NODE = shutil.which("node")
NODE_SCRIPT = r"""
const F = require(process.argv[1]);
const projects = JSON.parse(process.argv[2]);
const ids = (v) => F.apply(projects, v).map((p) => p.id);
const out = {
  all: ids({}),
  needs: ids({chips: ["needs_me"]}),
  needs_or_codex: ids({chips: ["needs_me", "codex"]}),
  search_shorts: ids({query: "SHORTS"}),
  search_two_words: ids({query: "games  report"}),
  search_none: ids({query: "nothing-matches"}),
  chip_and_search: ids({chips: ["needs_me"], query: "windows"}),
  by_name: ids({sort: "name"}),
  by_needs: ids({sort: "needs"}),
  bad_view: ids({chips: ["bogus", "idle"], sort: "evil", query: 5}),
  clean: F.cleanView({chips: ["codex", "x"], sort: "nope", query: "a".repeat(300)}),
  clean_null: F.cleanView(null),
  counts: F.counts(projects)
};
process.stdout.write(JSON.stringify(out));
"""


@unittest.skipUnless(NODE, "node is not on PATH; the filter logic is then only checked in the browser")
class FiltersJs(unittest.TestCase):
    """static/filters.js itself, run by Node (already installed; nothing is installed for this)."""

    @classmethod
    def setUpClass(cls):
        cp = subprocess.run([NODE, "-e", NODE_SCRIPT, str(STATIC / "filters.js"), json.dumps(FIXTURE)],
                            capture_output=True, timeout=60)
        if cp.returncode:
            raise AssertionError(cp.stderr.decode(errors="replace"))
        cls.r = json.loads(cp.stdout)

    def test_default_sort_is_newest_first_unknown_last(self):
        self.assertEqual(self.r["all"], ["beta", "Eps", "Alpha", "delta", "Gamma"])  # 500 tie -> by name

    def test_chips_are_any_of(self):
        self.assertEqual(self.r["needs"], ["Alpha", "delta"])
        self.assertEqual(self.r["needs_or_codex"], ["beta", "Alpha", "delta"])

    def test_search_every_word_case_insensitive(self):
        self.assertEqual(self.r["search_shorts"], ["beta", "Eps"])
        self.assertEqual(self.r["search_two_words"], ["Alpha"])
        self.assertEqual(self.r["search_none"], [])
        self.assertEqual(self.r["chip_and_search"], ["delta"])

    def test_sorts(self):
        self.assertEqual(self.r["by_name"], ["Alpha", "beta", "delta", "Eps", "Gamma"])
        self.assertEqual(self.r["by_needs"], ["delta", "Alpha", "beta", "Eps", "Gamma"])

    def test_stored_view_is_cleaned(self):
        self.assertEqual(self.r["bad_view"], ["Gamma"])
        self.assertEqual(self.r["clean"]["chips"], ["codex"])
        self.assertEqual(self.r["clean"]["sort"], "activity")
        self.assertEqual(len(self.r["clean"]["query"]), 200)
        self.assertEqual(self.r["clean_null"], {"chips": [], "query": "", "sort": "activity"})
        self.assertEqual(self.r["counts"], {"needs_me": 2, "codex": 1, "claude": 1, "idle": 1, "unclear": 1})

    def test_view_is_stored_inside_try_catch(self):
        js = (STATIC / "app.js").read_text(encoding="utf-8")
        for call in ("localStorage.getItem(VIEW_KEY)", "localStorage.setItem(VIEW_KEY"):
            i = js.index(call)
            self.assertIn("try {", js[max(0, i - 40):i])


# ---------------------------------------------------------------- timeline from real history

class TimelineFromHistory(unittest.TestCase):
    """A real fixture repo; every event must map to a file or a commit that exists, and nothing else."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name) / "root"
        r = cls.root / "proj"
        r.mkdir(parents=True)
        git(r, "init", "-q")
        write(r / "README.md", "# proj\n")
        write(r / "RESUME.md", "# RESUME\nSTAGE: BUILD\n")
        git(r, "add", "-A")
        git(r, "commit", "-q", "-m", "c1 start", when="2026-10-10T10:00:00-04:00")
        write(r / "50_HANDOFF" / "HANDOFF_20261011_first-build.md", "# Handoff\n")
        write(r / "RESUME.md", "# RESUME\nSTAGE: BUILD\nNEXT SINGLE ACTION AND OWNER: Codex audits.\n")
        git(r, "add", "-A")
        git(r, "commit", "-q", "-m", "c2 Handoff: first build", when="2026-10-11T10:00:00-04:00")
        write(r / "20_SRC" / "x.py", "x = 1\n")
        git(r, "add", "-A")
        git(r, "commit", "-q", "-m", "c3 " + PAYLOAD, when="2026-10-12T10:00:00-04:00")
        write(r / "60_AUDIT" / "AUDIT_20261013_first-build.md", "# Audit\n\n## Verdict\n\nREADY\n")
        git(r, "add", "-A")
        git(r, "commit", "-q", "-m", "c4 Audit: first build", when="2026-10-13T10:00:00-04:00")
        write(r / "RESUME.md", "# RESUME\nSTAGE: READY\n")
        git(r, "add", "-A")
        git(r, "commit", "-q", "-m", "c5 RESUME only", when="2026-10-14T10:00:00-04:00")
        write(r / "50_HANDOFF" / "HANDOFF_20261015_unsaved.md", "# not committed\n")
        write(r / "50_HANDOFF" / "notes.txt", "not a handoff\n")
        cls.shas = git(r, "log", "--format=%H").split()
        cls.p = collect.collect_project(cls.root, "proj")
        cls.d = plain.describe(cls.p, NOW)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_events_are_exactly_the_real_records(self):
        ev = timeline.build(self.p)
        kinds = [(e["kind"], e["name"] or e["subject"].split(" ")[0]) for e in ev]
        self.assertEqual(kinds, [("handoff", "HANDOFF_20261015_unsaved.md"),   # file time (not committed): newest
                                 ("change", "c5"), ("audit", "AUDIT_20261013_first-build.md"), ("change", "c3"),
                                 ("handoff", "HANDOFF_20261011_first-build.md"), ("change", "c1")])
        self.assertEqual({e["sha"] for e in ev if e["sha"]}, set(self.shas) - set())  # every commit, once
        self.assertEqual(len([e for e in ev if e["kind"] == "change"]), 3)  # c2 and c4 are folded into their files

    def test_folded_commit_gives_the_detail(self):
        ev = {e["name"]: e for e in timeline.build(self.p) if e["name"]}
        self.assertEqual(ev["HANDOFF_20261011_first-build.md"]["subject"], "c2 Handoff: first build")
        self.assertFalse(ev["HANDOFF_20261015_unsaved.md"]["saved"])
        self.assertEqual(ev["HANDOFF_20261015_unsaved.md"]["subject"], "")

    def test_plain_text_and_links(self):
        tl = self.d["timeline"]
        self.assertEqual([t["text"] for t in tl], [
            "Claude Code handed off unsaved (not saved in git yet)",
            "Updated the project notes",
            "Codex checked first build and approved it",   # the newest audit only says its result
            "Saved work",
            "Claude Code handed off first build",
            "Updated the project notes"])
        self.assertEqual(tl[1]["doc"], {"kind": "resume"})
        self.assertEqual(tl[2]["doc"], {"kind": "audit", "name": "AUDIT_20261013_first-build.md"})
        self.assertIsNone(tl[3]["doc"])  # touched no document the viewer may open
        self.assertEqual(tl[3]["detail"], "c3 " + PAYLOAD)  # the note, verbatim, as data
        for t in tl:
            self.assertEqual(plain.banned_words(t["text"]), [], t["text"])

    def test_all_docs_are_listed_newest_first_and_only_md(self):
        docs = self.d["docs"]
        self.assertEqual([x["name"] for x in docs["handoff"]],
                         ["HANDOFF_20261015_unsaved.md", "HANDOFF_20261011_first-build.md"])  # notes.txt never
        self.assertEqual([x["name"] for x in docs["audit"]], ["AUDIT_20261013_first-build.md"])
        self.assertEqual([x["saved"] for x in docs["handoff"]], [False, True])
        self.assertEqual([x["newest"] for x in docs["handoff"]], [True, False])

    def test_timeline_is_capped(self):
        p = {"docs": {"handoff": [{"name": "H%03d.md" % i, "time": i, "committed": False, "sha": None}
                                  for i in range(100)], "audit": []}, "history": []}
        ev = timeline.build(p)
        self.assertEqual(len(ev), timeline.MAX_EVENTS)
        self.assertEqual(ev[0]["name"], "H099.md")

    def test_feed_merges_projects_newest_first_and_caps(self):
        snap = {"label": {"ok": True}, "error": None, "projects": []}
        for i in range(3):
            snap["projects"].append({"id": "p%d" % i, "plain": {"timeline": [
                {"kind": "change", "time": i * 100 + k, "text": "t", "detail": "", "doc": None}
                for k in range(10)]}})
        f = plain.feed(snap)
        self.assertEqual(len(f["items"]), timeline.FEED_MAX)
        times = [e["time"] for e in f["items"]]
        self.assertEqual(times, sorted(times, reverse=True))
        self.assertEqual(f["items"][0]["project"], "p2")
        self.assertEqual(plain.feed({"projects": []})["empty_text"], plain.FEED_EMPTY)


# ---------------------------------------------------------------- the all-docs list behind the guard

class AllDocsBehindTheGuard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name) / "root"
        r = cls.root / "proj"
        r.mkdir(parents=True)
        git(r, "init", "-q")
        write(r / "RESUME.md", "# RESUME\n")
        write(r / "50_HANDOFF" / "HANDOFF_a.md", "# A " + PAYLOAD + "\n")
        write(r / "50_HANDOFF" / "notes.txt", "secret-notes\n")
        write(r / "60_AUDIT" / "AUDIT_b.md", "# B\n")
        write(r / "CLAUDE.md", "rules\n")
        git(r, "add", "-A")
        git(r, "commit", "-q", "-m", "start", when="2026-10-17T10:00:00-04:00")
        outside = Path(cls.tmp.name) / "outside"
        write(outside / "x.md", "outside-text\n")
        cls.linked = True
        try:
            junction(r / "50_HANDOFF" / "LINKED.md", outside)  # a folder link with a .md name
        except unittest.SkipTest:
            cls.linked = False
        # a second project whose 60_AUDIT is itself a link: its documents are never listed
        q = cls.root / "linkedaudit"
        q.mkdir()
        git(q, "init", "-q")
        write(q / "RESUME.md", "# RESUME\n")
        git(q, "add", "-A")
        git(q, "commit", "-q", "-m", "start", when="2026-10-17T10:00:00-04:00")
        cls.audit_linked = True
        try:
            junction(q / "60_AUDIT", outside)
        except unittest.SkipTest:
            cls.audit_linked = False
        cls.srv = server.GuiServer(0, cls.root, label_reader=LABEL_OK)
        cls.thread = threading.Thread(target=cls.srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        cls.thread.join(5)
        for link in (cls.root / "proj" / "50_HANDOFF" / "LINKED.md", cls.root / "linkedaudit" / "60_AUDIT"):
            if os.path.lexists(link):
                os.rmdir(link)  # removes the junction itself, never its target
        cls.tmp.cleanup()

    def get(self, path):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_port, timeout=60)
        c.request("GET", path)
        r = c.getresponse()
        body = r.read()
        c.close()
        return r.status, body

    def test_listing_has_only_regular_md_files(self):
        p = collect.collect_project(self.root, "proj")
        self.assertEqual([d["name"] for d in p["docs"]["handoff"]], ["HANDOFF_a.md"])
        self.assertEqual([d["name"] for d in p["docs"]["audit"]], ["AUDIT_b.md"])

    def test_linked_folder_lists_nothing(self):
        if not self.audit_linked:
            self.skipTest("junction not available")
        p = collect.collect_project(self.root, "linkedaudit")
        self.assertEqual(p["docs"]["audit"], [])
        self.assertTrue(any(r.startswith("60_AUDIT") for r in p["refused"]))

    def test_named_documents_only_from_the_list(self):
        ok, body = self.get("/api/file?project=proj&doc=handoff&name=HANDOFF_a.md")
        self.assertEqual(ok, 200)
        self.assertEqual(json.loads(body)["text"], "# A " + PAYLOAD + "\n")  # verbatim data; the viewer escapes
        self.assertEqual(self.get("/api/file?project=proj&doc=audit&name=AUDIT_b.md")[0], 200)
        refused = ["/api/file?project=proj&doc=handoff&name=notes.txt",
                   "/api/file?project=proj&doc=handoff&name=LINKED.md",
                   "/api/file?project=proj&doc=handoff&name=AUDIT_b.md",          # wrong folder
                   "/api/file?project=proj&doc=audit&name=..%2F50_HANDOFF%2FHANDOFF_a.md",
                   "/api/file?project=proj&doc=handoff&name=..%5CCLAUDE.md",
                   "/api/file?project=proj&doc=handoff&name=CLAUDE.md",
                   "/api/file?project=proj&doc=handoff&name=",
                   "/api/file?project=proj&doc=handoff&name=HANDOFF_a.md&name=AUDIT_b.md",
                   "/api/file?project=proj&doc=resume&name=RESUME.md",
                   "/api/file?project=proj&doc=readme&name=README.md",
                   "/api/file?project=proj&doc=handoff&name=HANDOFF_a.md&path=x",
                   "/api/file?project=linkedaudit&doc=audit&name=x.md"]
        for path in refused:
            with self.subTest(path=path):
                status, body = self.get(path)
                self.assertEqual(status, 404)
                self.assertNotIn(b"secret-notes", body)
                self.assertNotIn(b"outside-text", body)
                self.assertNotIn(b"rules", body)

    def test_newest_without_a_name_still_works(self):
        self.assertEqual(self.get("/api/file?project=proj&doc=handoff")[0], 200)


# ---------------------------------------------------------------- escaping

class Escaping(unittest.TestCase):
    """About, timeline and feed text are data: kept verbatim in JSON and put on the page with textContent."""

    def test_payload_reaches_json_verbatim(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "root"
            r = root / "x"
            r.mkdir(parents=True)
            git(r, "init", "-q")
            write(r / "RESUME.md", "# RESUME\nABOUT: " + PAYLOAD + "\n")
            git(r, "add", "-A")
            git(r, "commit", "-q", "-m", PAYLOAD, when="2026-10-17T10:00:00-04:00")
            snap = json.loads(json.dumps(plain.annotate(collect.build_snapshot(root, "t", label_reader=LABEL_OK))))
        x = snap["projects"][0]["plain"]
        self.assertEqual(x["about"]["text"], PAYLOAD)
        self.assertEqual(x["timeline"][0]["detail"], PAYLOAD)
        self.assertEqual(snap["plain"]["feed"]["items"][0]["detail"], PAYLOAD)
        self.assertNotIn("<script>", x["timeline"][0]["text"])

    def test_new_render_functions_use_text_only(self):
        js = (STATIC / "app.js").read_text(encoding="utf-8")
        self.assertEqual(re.findall(r"\w+\.innerHTML\s*=.*", js), ["md.innerHTML = renderMarkdown(res.j.text);"])
        self.assertNotIn("insertAdjacentHTML", js)
        self.assertNotIn("outerHTML", js)
        for fn in ("aboutLine", "stageBar", "renderTimeline", "docList", "renderFeed", "renderControls", "renderGrid"):
            body = js[js.index("function %s(" % fn):]
            body = body[:body.index("\n  }\n")]
            with self.subTest(fn=fn):
                self.assertNotIn("innerHTML", body)
        self.assertIn('el("span", "tl-text", ev.text)', js)
        self.assertIn('el("span", "about-text", short ? ab.card : ab.text)', js)
        self.assertIn('el("span", "feed-text", ev.text)', js)

    def test_no_cdn_and_no_new_launcher(self):
        html = (STATIC / "index.html").read_text(encoding="utf-8")
        self.assertEqual(re.findall(r'src="([^"]+)"', html),
                         ["/brand/mark-color.svg", "/brand/mark-light.svg",  # v1.1.28 (D137): the header marks
                          "/ui.js", "/shell.js", "/filters.js", "/app.js", "/alerts.js", "/approvals.js",
                          "/doctor.js", "/calls.js", "/memory.js", "/skills.js", "/about.js",
                         "/settings.js", "/providers.js", "/agents.js", "/sphere-core.js", "/controls.js", "/agent-console.js", "/worker-console.js", "/project-dispatch.js", "/chat.js", "/system-monitor.js", "/holosphere-workspaces.js",'/voice.js',
                          "/palette.js", "/useful-now.js", "/contacts.js", "/capture.js", "/commitments.js", "/reply-drafts.js",
                          "/idea-execution.js", "/personal-tasks.js", "/local-context.js", "/notifications.js", "/search.js",
                          "/research-desk.js", "/file-inbox.js", "/automations.js", "/backup-center.js", "/mcp.js", "/control-center.js", "/help.js", "/memory-facts.js", "/camera.js",
                          "/busy.js", "/sphere.js"])  # v1.1.22 item 4: the Busy bar
        # Every current workflow is served locally; later feature assets remain subject to the same-origin checks below.
        self.assertNotRegex(html + (STATIC / "app.css").read_text(encoding="utf-8"), r"https?://")
        js = (STATIC / "app.js").read_text(encoding="utf-8") + (STATIC / "filters.js").read_text(encoding="utf-8")
        self.assertEqual(re.findall(r'method:\s*"POST"', js), ['method: "POST"'])  # only Open in terminal
        self.assertEqual(re.findall(r'fetch\("(/api/[a-z-]+)', js), ["/api/workspaces", "/api/open-terminal", "/api/workspaces"])
        self.assertEqual(re.findall(r'"(/api/[a-z-]+)\?', js), ["/api/file"])  # the viewer, by query only
        self.assertNotIn("explorer", js.lower())
        self.assertIn("navigator.clipboard.writeText", js)  # Copy path: clipboard only
        workspace = (STATIC / "holosphere-workspaces.js").read_text(encoding="utf-8")
        self.assertIn("JarvisBoardWorkspace.renderProject", workspace)
        self.assertIn("JarvisChat.mount", workspace)
        self.assertIn("project-local settings or grant editor API", workspace)
        self.assertNotIn("innerHTML", workspace)
        self.assertIn('window.JarvisBoardWorkspace = {', js)
        self.assertIn('"Open in PowerShell"', js)

    def test_reduced_motion_is_respected(self):
        css = (STATIC / "app.css").read_text(encoding="utf-8")
        self.assertIn("@media (prefers-reduced-motion: reduce)", css)
        self.assertIn("prefers-reduced-motion: reduce", (STATIC / "app.js").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(NODE, 'node is not on PATH; browser console checks still apply')
class ServedScriptSyntax(unittest.TestCase):
    def test_every_served_javascript_file_parses(self):
        # --check parses without execution, provider calls or downloads. Include ES modules.
        for path,ctype in server.STATIC_ROUTES.values():
            if not path.endswith(('.js','.mjs')):continue
            with self.subTest(script=path):
                result=subprocess.run([NODE,'--check',str(server.STATIC_DIR/path)],capture_output=True,text=True,timeout=10)
                self.assertEqual(result.returncode,0,result.stderr)
