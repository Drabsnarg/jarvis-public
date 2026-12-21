"""GUI alpha: D20 plain fields, handoff fallback, caps, escaping and the Needs-you inbox.

Every fixture is created here, in a temp dir. Item text must always come from file text.
"""
import http.client
import json
import re
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
from jarvis_gui import collect, plain, plainfields, server  # noqa: E402
from test_gui_collect import LABEL_OK, git, write  # noqa: E402

APP_JS = Path(__file__).resolve().parents[1] / "20_SRC" / "jarvis_gui" / "static" / "app.js"
PAYLOAD = "<script>alert(1)</script><img src=x onerror=alert(2)> & \"quotes\""

RESUME_FULL = """# RESUME - DEMO

PLAIN SUMMARY: We built the inbox. Your move: look at it.

DECISIONS (plain):
- D20: the GUI shows what each project needs from you.
- D21: Jarvis asks before it contacts anyone but you.
  It never reads keys outside the provider wrapper.

NEEDS FROM CJ:
- Look at the new inbox.
- Decide the tie rule:
  - keep it as is
  - or let RESUME win a same-commit tie
NEXT SINGLE ACTION AND OWNER: Codex audits. Owner: CJ to dispatch.
- this bullet belongs to the next field, not to the needs list
"""


def F(text, names=plainfields.NEEDS_NAMES):
    return plainfields.parse_list_field(text, names)


class ParserFields(unittest.TestCase):
    def test_fields_present(self):
        d = F(RESUME_FULL, plainfields.DECISIONS_NAMES)
        self.assertEqual(d["items"], ["D20: the GUI shows what each project needs from you.",
                                      "D21: Jarvis asks before it contacts anyone but you. "
                                      "It never reads keys outside the provider wrapper."])
        n = F(RESUME_FULL)
        self.assertEqual(n["items"], ["Look at the new inbox.",
                                      "Decide the tie rule: keep it as is; or let RESUME win a same-commit tie"])
        self.assertEqual((n["total"], n["more"]), (2, 0))

    def test_bullets_end_at_the_next_field_or_heading(self):
        self.assertNotIn("next field", " ".join(F(RESUME_FULL)["items"]))
        text = "NEEDS FROM CJ:\n- one\n## Heading\n- two\n"
        self.assertEqual(F(text)["items"], ["one"])
        text = "NEEDS FROM CJ:\n- one\nDECISIONS (plain):\n- d1\n"
        self.assertEqual(F(text)["items"], ["one"])
        self.assertEqual(F(text, plainfields.DECISIONS_NAMES)["items"], ["d1"])
        text = "NEEDS FROM CJ:\n- one\n\n- two\nSome plain paragraph.\n- three\n"
        self.assertEqual(F(text)["items"], ["one", "two"])

    def test_missing_field_is_none(self):
        self.assertIsNone(F("# RESUME\nSTAGE: x\n"))
        self.assertIsNone(F("# RESUME\nSTAGE: x\n", plainfields.DECISIONS_NAMES))

    def test_mixed_case_and_markdown_labels(self):
        for label in ("Needs From CJ:", "needs from cj:", "**NEEDS FROM CJ:**", "- NEEDS FROM CJ:", "## NEEDS FROM CJ:"):
            with self.subTest(label=label):
                self.assertEqual(F(label + "\n- x\n")["items"], ["x"])
        self.assertEqual(F("decisions (PLAIN):\n* y\n", plainfields.DECISIONS_NAMES)["items"], ["y"])

    def test_crlf_and_bom_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "RESUME.md"
            write(p, b"\xef\xbb\xbf" + RESUME_FULL.replace("\n", "\r\n").encode("utf-8"))
            text = collect.read_text(p)
        self.assertEqual(F(text), F(RESUME_FULL))
        self.assertEqual(F("﻿NEEDS FROM CJ:\r\n- a\r\n- b\r\n")["items"], ["a", "b"])

    def test_inline_value_numbered_items_and_code_blocks(self):
        self.assertEqual(F("NEEDS FROM CJ: look at the inbox\n- and this\n")["items"], ["look at the inbox", "and this"])
        text = "NEEDS FROM CJ:\n1. **Delete** the `temp` files:\n   ```powershell\n   Remove-Item x\n   ```\n2. Answer Q5.\n"
        self.assertEqual(F(text)["items"], ["Delete the temp files:", "Answer Q5."])

    def test_present_but_empty_means_nothing(self):
        for text in ("NEEDS FROM CJ:\n\nSTAGE: x\n", "NEEDS FROM CJ: none\n", "NEEDS FROM CJ:\n- None.\n"):
            with self.subTest(text=text):
                self.assertEqual(F(text), {"items": [], "total": 0, "more": 0})


class HandoffFallback(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.p = self.root / "r"
        self.p.mkdir()
        git(self.p, "init", "-q")

    def tearDown(self):
        self.tmp.cleanup()

    def commit(self, when, files):
        for rel, text in files.items():
            write(self.p / rel, text)
        git(self.p, "add", "-A")
        git(self.p, "commit", "-q", "-m", when, when=when)

    def test_newest_handoff_only(self):
        self.commit("2026-10-17T01:00:00-04:00", {
            "RESUME.md": "# RESUME\nSTAGE: x\n",
            "50_HANDOFF/HANDOFF_20261016_old.md": "# h\n\n## Needs CJ decision\n1. OLD-ITEM\n"})
        self.commit("2026-10-17T02:00:00-04:00", {
            "50_HANDOFF/HANDOFF_20261017_new.md": "# h\n\n## Needs CJ decision\n1. NEW-ITEM\n2. **NEW-TWO**\n\n## Other\n- not a need\n"})
        p = collect.collect_project(self.root, "r")
        needs = p["fields"]["needs"]
        self.assertEqual(needs["items"], ["NEW-ITEM", "NEW-TWO"])
        self.assertEqual((needs["source"], needs["doc"]), (plainfields.SOURCE_HANDOFF, "handoff"))
        self.assertTrue(p["fields_ok"])
        d = plain.describe(p)
        self.assertEqual(d["dropdowns"]["needs"]["note"], plain.HANDOFF_NOTE)
        self.assertEqual(d["needs_badge"], "2 need you")
        # the newest handoff has no section: the older one is NOT used
        self.commit("2026-10-17T03:00:00-04:00", {"50_HANDOFF/HANDOFF_20261017_newer.md": "# h\n\nNo questions.\n"})
        p = collect.collect_project(self.root, "r")
        self.assertIsNone(p["fields"]["needs"])
        self.assertNotIn("OLD-ITEM", json.dumps(p))

    def test_resume_field_present_skips_the_handoff(self):
        self.commit("2026-10-17T01:00:00-04:00", {
            "RESUME.md": "# RESUME\nNEEDS FROM CJ: none\n",
            "50_HANDOFF/HANDOFF_20261017_new.md": "## Needs CJ decision\n1. HANDOFF-ITEM\n"})
        p = collect.collect_project(self.root, "r")
        self.assertEqual(p["fields"]["needs"]["items"], [])
        self.assertIsNone(plain.describe(p)["dropdowns"]["needs"])  # no items: no section

    def test_heading_variants(self):
        for head in ("## Needs CJ decision", "### Needs CJ decisions", "## **Needs CJ's decision**"):
            with self.subTest(head=head):
                self.assertEqual(plainfields.parse_handoff_needs(head + "\n- a\n")["items"], ["a"])
        self.assertIsNone(plainfields.parse_handoff_needs("## Needs from Codex\n- a\n"))

    def test_every_accepted_heading(self):
        """The exact list (CJ, 2026-10-18), each with case, emphasis and trailing-colon changes."""
        self.assertEqual(len(plainfields.HANDOFF_HEADINGS), 8)
        for head in plainfields.HANDOFF_HEADINGS:
            for form in ("## " + head, "### " + head.upper(), "## **" + head + "**", "## " + head.lower() + ":",
                         "# *" + head + ":*", "## __" + head + "__:", "#### " + head + " ##"):
                with self.subTest(form=form):
                    self.assertEqual(plainfields.parse_handoff_needs(form + "\n- an item\n")["items"], ["an item"])

    def test_curly_apostrophe_is_accepted(self):
        """O4 (CJ, 2026-10-19): U+2019 reads as an ASCII apostrophe, in both possessive forms."""
        q = "’"
        for head in ("## Needs CJ" + q + "s decision", "## Needs CJ" + q + "s decisions",
                     "### **needs cj" + q + "s DECISIONS**:"):
            with self.subTest(head=head):
                self.assertTrue(plainfields.is_cj_heading(head))
                self.assertEqual(plainfields.parse_handoff_needs(head + "\n- an item\n")["items"], ["an item"])
        for head in ("## Needs CJ" + q + "s decision (2)", "## Needs CJ" + q + "s decision on the tie rule",
                     "## Needs CJ" + q + "s", "## Needs Codex" + q + "s decision",
                     "## Needs CJ‘s decision"):  # a left quote is not an apostrophe
            with self.subTest(head=head):
                self.assertIsNone(plainfields.parse_handoff_needs(head + "\n- x\n"))
        self.assertEqual(len(plainfields.HANDOFF_HEADINGS), 8)

    def test_generic_headings_are_rejected(self):
        for head in ("Known issues", "Questions", "Decisions made", "Recommendations", "Known issues and limitations",
                     "Decisions", "Needs", "Open questions", "Needs from Codex"):
            with self.subTest(head=head):
                self.assertIsNone(plainfields.parse_handoff_needs("## " + head + "\n- not for CJ\n"))

    def test_suffix_and_prefix_variants_are_rejected(self):
        for head in ("Needs CJ decision (2)", "NEEDS CJ DECISION (2)", "Needs CJ decision on the tie rule",
                     "Needs CJ decisions:  later", "Questions waiting for CJ (blocking)", "Decisions for CJ and Codex",
                     "Old Needs CJ decision", "5. Needs CJ decision", "Known issues / decisions for CJ (none)"):
            with self.subTest(head=head):
                self.assertIsNone(plainfields.parse_handoff_needs("## " + head + "\n- x\n"))
        self.assertIsNone(plainfields.parse_handoff_needs("Needs CJ decision\n- x\n"))  # not a heading
        self.assertIsNone(plainfields.parse_handoff_needs("- Needs CJ decision\n- x\n"))


class NoInvention(unittest.TestCase):
    LEAK = re.compile(r"\b(None|null|undefined|not found)\b")

    def test_nothing_found_drops_the_sections(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            p = root / "r"
            p.mkdir()
            git(p, "init", "-q")
            write(p / "RESUME.md", "# RESUME\nSTAGE: x\n")
            git(p, "add", "-A")
            git(p, "commit", "-q", "-m", "x", when="2026-10-17T01:00:00-04:00")
            c = collect.collect_project(root, "r")
        self.assertEqual(c["fields"], {"decisions": None, "needs": None})
        d = plain.describe(c)
        self.assertEqual(d["dropdowns"], {"decisions": None, "needs": None})
        self.assertEqual(d["needs_badge"], "")

    def test_items_are_substrings_of_the_file(self):
        flat = " ".join(RESUME_FULL.split())
        for names in (plainfields.NEEDS_NAMES, plainfields.DECISIONS_NAMES):
            for item in F(RESUME_FULL, names)["items"]:
                for piece in re.split(r"; |: ", item):  # joins made by the parser
                    self.assertIn(piece, flat)

    def test_generated_d20_text_has_no_banned_words_or_leaks(self):
        texts = [plain.INBOX_TITLE, plain.INBOX_EMPTY, plain.HANDOFF_NOTE, plain.CANT_TELL, plain.NOTHING_TO_DO,
                 plainfields.SOURCE_RESUME, plainfields.SOURCE_HANDOFF, plain.needs_badge(1), plain.needs_badge(7),
                 plain.more_text(3), plain._could_not_read(1), plain._could_not_read(4),
                 plain.inbox({"label": {"ok": False}})["note"]]
        js = APP_JS.read_text(encoding="utf-8")
        texts += ["What happened", "Decisions made", "What it needs from you", "Open the handoff", "Open RESUME.md",
                  "Open project"]
        for t in texts[-6:]:
            self.assertIn('"%s"' % t, js)  # the frontend really uses these titles
        for t in texts:
            with self.subTest(text=t):
                self.assertTrue(t)
                self.assertEqual(plain.banned_words(t), [])
                self.assertIsNone(self.LEAK.search(t))


def proj(pid, needs=None, ok=True, error=None):
    fields = {"decisions": None, "needs": None}
    if needs is not None:
        fields["needs"] = plainfields._tag(plainfields._finish(needs), plainfields.SOURCE_RESUME, "resume")
    return {"id": pid, "error": error, "fields": fields, "fields_ok": ok}


def snap(*projects, ok=True):
    return {"label": {"ok": ok}, "error": None, "projects": list(projects)}


class Caps(unittest.TestCase):
    def test_per_project_cap(self):
        n = F("NEEDS FROM CJ:\n" + "".join("- item %d\n" % i for i in range(25)))
        self.assertEqual((len(n["items"]), n["total"], n["more"]), (20, 25, 5))
        d = plain._dropdown(dict(n, source="s", doc="resume"))
        self.assertEqual(d["more_text"], "+5 more")

    def test_inbox_cap(self):
        projects = [proj("P%d" % i, ["p%d item %d" % (i, j) for j in range(25)]) for i in range(6)]
        ib = plain.inbox(snap(*projects))
        self.assertEqual(ib["total"], 150)
        self.assertEqual(ib["shown"], 100)
        self.assertEqual(sum(len(g["items"]) for g in ib["groups"]), 100)
        self.assertEqual([len(g["items"]) for g in ib["groups"]], [20, 20, 20, 20, 20])
        self.assertEqual([g["more_text"] for g in ib["groups"]], ["+5 more"] * 5)
        self.assertEqual(ib["more_text"], "+25 more")  # P5 is past the cap
        accounted = ib["shown"] + 5 * 5 + 25
        self.assertEqual(accounted, ib["total"])

    def test_inbox_cap_cuts_inside_a_project(self):
        projects = [proj("A", ["a%d" % j for j in range(20)]) for _ in range(4)] + [proj("B", ["b%d" % j for j in range(15)])]
        ib = plain.inbox(snap(*projects))
        self.assertEqual(len(ib["groups"][-1]["items"]), 15)
        projects.append(proj("C", ["c%d" % j for j in range(10)]))
        ib = plain.inbox(snap(*projects))
        self.assertEqual(ib["shown"], 100)
        last = ib["groups"][-1]
        self.assertEqual((last["project"], len(last["items"]), last["more_text"]), ("C", 5, "+5 more"))
        self.assertEqual(ib["more_text"], "")


class InboxEmptyState(unittest.TestCase):
    def test_nothing_needs_you_only_when_all_read_and_no_items(self):
        ib = plain.inbox(snap(proj("A"), proj("B", [])))
        self.assertEqual((ib["empty_text"], ib["note"], ib["total"]), (plain.INBOX_EMPTY, "", 0))

    def test_unreadable_project_without_items(self):
        ib = plain.inbox(snap(proj("A"), proj("B", ok=False)))
        self.assertEqual(ib["empty_text"], "")
        self.assertEqual(ib["note"], "1 project couldn't be read, so its items may be missing.")
        ib = plain.inbox(snap(proj("A", error="git broke"), proj("B", ok=False), proj("C")))
        self.assertEqual(ib["note"], "2 projects couldn't be read, so their items may be missing.")

    def test_unreadable_project_with_items(self):
        ib = plain.inbox(snap(proj("A", ["do x"]), proj("B", ok=False)))
        self.assertEqual(ib["groups"][0]["items"], ["do x"])
        self.assertEqual(ib["empty_text"], "")
        self.assertIn("couldn't be read", ib["note"])

    def test_wrong_drive(self):
        ib = plain.inbox(snap(ok=False))
        self.assertEqual((ib["empty_text"], ib["groups"]), ("", []))
        self.assertTrue(ib["note"])

    def test_real_collection_counts_a_broken_project(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "broken" / ".git").mkdir(parents=True)
            write(root / "broken" / "RESUME.md", "NEEDS FROM CJ:\n- fix git\n")
            ok = root / "ok"
            ok.mkdir()
            git(ok, "init", "-q")
            write(ok / "RESUME.md", "# RESUME\nSTAGE: x\n")
            git(ok, "add", "-A")
            git(ok, "commit", "-q", "-m", "x", when="2026-10-17T01:00:00-04:00")
            s = plain.annotate(collect.build_snapshot(root, "test", label_reader=LABEL_OK))
        ib = s["plain"]["inbox"]
        self.assertEqual(ib["unreadable"], 1)
        self.assertEqual(ib["empty_text"], "")
        self.assertEqual(ib["groups"][0]["items"], ["fix git"])  # its notes were still read


class Escaping(unittest.TestCase):
    """Item text stays inert data: the parser keeps it verbatim, JSON carries it as a string, and the
    frontend inserts it with textContent (innerHTML is used only by the escaping markdown viewer)."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        p = cls.root / "x"
        p.mkdir()
        git(p, "init", "-q")
        write(p / "RESUME.md", "# RESUME\nDECISIONS (plain):\n- %s\nNEEDS FROM CJ:\n- %s\n" % (PAYLOAD, PAYLOAD))
        git(p, "add", "-A")
        git(p, "commit", "-q", "-m", "x", when="2026-10-17T01:00:00-04:00")
        cls.srv = server.GuiServer(0, cls.root, label_reader=LABEL_OK)
        cls.thread = threading.Thread(target=cls.srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        cls.thread.join(5)
        cls.tmp.cleanup()

    def test_payload_is_kept_verbatim_as_data(self):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_port, timeout=60)
        c.request("GET", "/api/workspaces")
        r = c.getresponse()
        body = r.read()
        csp = r.getheader("Content-Security-Policy")
        c.close()
        snapj = json.loads(body)
        x = snapj["projects"][0]
        self.assertEqual(x["fields"]["needs"]["items"], [PAYLOAD])
        self.assertEqual(x["plain"]["dropdowns"]["decisions"]["items"], [PAYLOAD])
        self.assertEqual(snapj["plain"]["inbox"]["groups"][0]["items"], [PAYLOAD])
        self.assertIn("script-src 'self'", csp)
        self.assertNotIn("unsafe-inline", csp)

    def test_frontend_renders_items_with_text_only(self):
        js = APP_JS.read_text(encoding="utf-8")
        self.assertEqual(re.findall(r"\w+\.innerHTML\s*=.*", js), ["md.innerHTML = renderMarkdown(res.j.text);"])
        for fn in ("renderInbox", "listDropdown"):
            body = js[js.index("function %s(" % fn):]
            body = body[:body.index("\n  }\n")]
            with self.subTest(fn=fn):
                self.assertNotIn("innerHTML", body)
                self.assertNotIn("insertAdjacentHTML", body)
                self.assertIn('el("span", "item-text", text)', body)  # el() sets textContent
        self.assertIn("e.textContent = String(text)", js)


if __name__ == "__main__":
    unittest.main()
