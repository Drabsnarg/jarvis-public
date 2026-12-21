"""GUI alpha: plain-English layer (plain.py). Pure data in, sentences out; no files, no git."""
import datetime as dt
import itertools
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
from jarvis_gui import collect, plain  # noqa: E402

NOW = 2_000_000_000
HOUR = 3600
DAY = 86400
HNAME = "HANDOFF_20261018_phase1-write-status.md"
ANAME = "AUDIT_20261017_phase0-reaudit2.md"
# Words that would mean a missing field leaked into a sentence.
LEAKS = re.compile(r"\b(None|null|undefined|not found|\(empty\)|unknown)\b", re.IGNORECASE)


def H(age, name=HNAME):
    return {"name": name, "time": NOW - age}


def A(age, verdict, name=ANAME):
    return {"name": name, "time": NOW - age, "verdict": verdict}


def proj(owner="unknown", handoff=None, audit=None, **kw):
    p = {"id": "P", "kind": "workspace", "error": None, "handoff": handoff, "audit": audit,
         "turn": {"owner": owner, "reason": "r", "method": "derived from handoff/audit order"},
         "resume": {"updated": "2026-10-18", "plain_summary": collect.NOT_FOUND},
         "alerts": [], "git": {"dirty_count": 0, "ahead": 0}, "has_remote": True, "github_remote": True}
    p.update(kw)
    return p


def turn_for(handoff, audit):
    return collect.derive_turn(handoff, audit)[0]


def every_text(d):
    return [d["what"], d["move"], d["card"], d["generated_what"], d["generated_move"]] + \
           [a["text"] + " " + a["fix"] for a in d["alerts"]]


class Templates(unittest.TestCase):
    def describe(self, handoff=None, audit=None, **kw):
        owner = kw.pop("owner", None) or turn_for(handoff, audit)
        return plain.describe(proj(owner, handoff, audit, **kw), NOW)

    def test_handoff_newer_than_audit(self):
        d = self.describe(H(2 * HOUR), A(DAY, "NEEDS CORRECTIONS"))
        self.assertEqual(d["what"], "Claude Code finished phase 1 write status about 2 hours ago. "
                                    "It's ready for Codex to check.")
        self.assertEqual(d["move"], "Your move: ask Codex to check the newest handoff.")
        self.assertEqual(d["turn_label"], "Codex's turn")

    def test_handoff_only(self):
        d = self.describe(H(3 * DAY))
        self.assertTrue(d["what"].startswith("Claude Code finished phase 1 write status 3 days ago."))
        self.assertEqual(d["turn_label"], "Codex's turn")

    def test_needs_corrections_and_not_ready(self):
        for v in ("NEEDS CORRECTIONS", "NOT READY"):
            with self.subTest(v=v):
                d = self.describe(H(DAY), A(HOUR, v))
                self.assertEqual(d["what"], "Codex checked phase 0 re-audit 2 about an hour ago and found problems. "
                                            "Claude Code needs to fix them next.")
                self.assertEqual(d["move"], "Your move: hand the newest audit to Claude Code.")
                self.assertEqual(d["turn_label"], "Claude Code's turn")

    def test_ready_with_minor_fixes(self):
        d = self.describe(H(DAY), A(5 * HOUR, "READY WITH MINOR FIXES"))
        self.assertEqual(d["what"], "Codex approved phase 0 re-audit 2 about 5 hours ago, with a few small "
                                    "fixes for Claude Code to make.")
        self.assertEqual(d["move"], "Your move: have Claude Code make the small fixes.")

    def test_ready(self):
        d = self.describe(H(DAY), A(HOUR, "READY"))
        self.assertEqual(d["what"], "Codex approved phase 0 re-audit 2 about an hour ago. "
                                    "It's ready for you to decide what comes next.")
        self.assertEqual(d["move"], "Your move: decide what's next.")
        self.assertEqual(d["turn_label"], "Your turn")

    def test_audit_result_unreadable(self):
        d = self.describe(None, A(HOUR, collect.UNPARSED))
        self.assertIn("The result isn't clear.", d["what"])
        self.assertTrue(d["move"].startswith("Your move: read the newest audit"))

    def test_no_activity(self):
        d = self.describe()
        self.assertEqual(d["what"], "Nothing has been handed off or checked here yet.")
        self.assertEqual(d["move"], "")
        self.assertEqual(d["turn_label"], "Idle")

    def test_shared(self):
        d = self.describe(kind="shared")
        self.assertEqual(d["what"], "Shared rules and scripts that every project uses. Nothing to do here.")
        self.assertEqual(d["move"], "")
        self.assertEqual(d["turn_label"], "Idle")

    def test_errors(self):
        cases = {"git is not installed or not on PATH": "git isn't installed or can't be found",
                 "git status timed out after 20 s": "git took too long to answer",
                 "git status failed: fatal: not a git repository": "git couldn't read its history",
                 "PermissionError: [WinError 5] Access is denied": "Windows wouldn't let Jarvis open the folder",
                 "KeyError: 'x'": "something unexpected went wrong (see Details)"}
        for err, reason in cases.items():
            with self.subTest(err=err):
                d = self.describe(error=err, alerts=[{"level": "red", "kind": "error", "text": "x", "fix": "y"}])
                self.assertEqual(d["what"], "Couldn't read this project: %s." % reason)
                self.assertEqual(d["move"], "")
                self.assertEqual(d["alerts"][0]["text"], "Couldn't read this project: %s." % reason)
                self.assertEqual(plain.banned_words(" ".join(every_text(d))), [])

    def test_tie(self):
        d = self.describe(H(HOUR), A(HOUR, "READY"))
        self.assertEqual(d["turn_label"], "Turn unclear")
        self.assertIn("at about the same time (about an hour ago)", d["what"])
        self.assertTrue(d["move"].startswith("Your move:"))

    def test_status_json_owner_without_matching_files(self):
        self.assertEqual(self.describe(None, A(HOUR, "READY"), owner="Codex")["what"],
                         "It's waiting for Codex to check the latest work.")
        self.assertEqual(self.describe(H(HOUR), None, owner="Claude Code")["move"],
                         "Your move: open Claude Code in this project.")
        self.assertEqual(self.describe(H(HOUR), None, owner="CJ")["what"], "It's waiting on you to decide what's next.")
        d = self.describe(H(HOUR), None, owner="none")
        self.assertEqual((d["move"], d["turn_label"]), ("", "Idle"))

    def test_at_most_one_move_line(self):
        for h, a, owner in itertools.product([None, H(HOUR)], [None, A(DAY, "READY"), A(60, "NOT READY")],
                                             ["Codex", "Claude Code", "CJ", "unknown", "none"]):
            d = plain.describe(proj(owner, h, a), NOW)
            self.assertLessEqual(" ".join([d["what"], d["move"]]).count("Your move:"), 1)


class PlainSummaryPriority(unittest.TestCase):
    def test_resume_field_shown_first_and_verbatim(self):
        text = "We added a terminal button. Codex checks it next."
        p = proj("Codex", H(HOUR), None, resume={"updated": "2026-10-18", "plain_summary": text})
        d = plain.describe(p, NOW)
        self.assertEqual(d["source"], "resume")
        self.assertEqual(d["what"], text)
        self.assertEqual(d["card"], "We added a terminal button.")
        self.assertEqual(d["move"], plain.MOVE_CODEX)  # generated move still offered
        self.assertTrue(d["generated_what"].startswith("Claude Code finished"))

    def test_resume_field_with_its_own_move(self):
        text = "Done with the button. Your move: click it."
        p = proj("Codex", H(HOUR), None, resume={"plain_summary": text})
        d = plain.describe(p, NOW)
        self.assertEqual((d["what"], d["move"]), (text, ""))

    def test_missing_or_empty_field_falls_back(self):
        for v in (collect.NOT_FOUND, collect.EMPTY, "", "   ", None):
            with self.subTest(v=v):
                d = plain.describe(proj("Codex", H(HOUR), None, resume={"plain_summary": v}), NOW)
                self.assertEqual(d["source"], "generated")

    def test_parsed_from_resume(self):
        r = collect.parse_resume("# RESUME\nPLAIN SUMMARY: The button works. Codex is next.\nSTAGE: BUILD\n")
        self.assertEqual(r["plain_summary"], "The button works. Codex is next.")
        r = collect.parse_resume("**PLAIN SUMMARY:**\nLine one.\nLine two.\n\nSTAGE: x\n")
        self.assertEqual(r["plain_summary"], "Line one.\nLine two.")
        self.assertEqual(collect.parse_resume("STAGE: x\n")["plain_summary"], collect.NOT_FOUND)


class Topics(unittest.TestCase):
    CASES = [
        ("HANDOFF_20261018_phase1-write-status.md", "phase 1 write status"),
        ("AUDIT_20261017_phase0-reaudit2.md", "phase 0 re-audit 2"),
        ("HANDOFF_20261018_gui-alpha.md", "GUI alpha"),
        ("HANDOFF_20261016_v1_E_fixes.md", "v1 E fixes"),
        ("AUDIT_20261012_v1.8.1_credit_graphics_performance.md", "v1.8.1 credit graphics performance"),
        ("HANDOFF_20261013_auditC_fixes.md", "audit C fixes"),
        ("HANDOFF_20261012_audit1_fixes.md", "audit 1 fixes"),
        ("AUDIT_20261011_drive-health-report_reaudit.md", "drive health report re-audit"),
        ("HANDOFF_ProductionWindowsBaseline_v1.2.md", "Production Windows Baseline v1.2"),
        ("AUDIT_20261014_production-windows-baseline (1).md", "production windows baseline (1)"),
        ("HANDOFF_20261013_v1_B2R1_fix.md", "v1 B2R1 fix"),
        ("notes.md", "notes"),
        ("HANDOFF_20261018.md", ""),
        ("", ""),
        (None, ""),
        ("HANDOFF_20261018_staging-ref-cleanup.md", ""),  # jargon topic -> generic wording
    ]

    def test_cases(self):
        for name, want in self.CASES:
            with self.subTest(name=name):
                self.assertEqual(plain.topic_from_filename(name), want)

    def test_jargon_topic_uses_generic_words(self):
        d = plain.describe(proj("Codex", H(HOUR, "HANDOFF_20261018_head-tracking.md"), None), NOW)
        self.assertTrue(d["what"].startswith("Claude Code finished its latest work about an hour ago."))


class RelativeTime(unittest.TestCase):
    CASES = [(0, "just now"), (-50, "just now"), (89, "just now"), (90, "about 2 minutes ago"),
             (25 * 60, "about 25 minutes ago"), (59 * 60, "about 59 minutes ago"), (3600, "about an hour ago"),
             (2 * HOUR, "about 2 hours ago"), (23 * HOUR + 59 * 60, "about 23 hours ago"),
             (DAY, "about a day ago"), (35 * HOUR, "about a day ago"), (47 * HOUR, "2 days ago"),
             (9 * DAY, "9 days ago"), (13 * DAY, "13 days ago"), (14 * DAY, "about 2 weeks ago"),
             (45 * DAY, "about 6 weeks ago"), (90 * DAY, "about 3 months ago"), (400 * DAY, "over a year ago")]

    def test_cases(self):
        for age, want in self.CASES:
            with self.subTest(age=age):
                self.assertEqual(plain.relative_time(NOW - age, NOW), want)

    def test_missing_time(self):
        for t in (None, 0):
            self.assertEqual(plain.relative_time(t, NOW), "")


class Alerts(unittest.TestCase):
    def alert(self, a, **kw):
        return plain.plain_alert(a, proj(**kw))

    def test_dirty(self):
        self.assertEqual(self.alert({"level": "amber", "kind": "dirty", "count": 3})["text"],
                         "3 changed files aren't saved in git yet.")
        one = self.alert({"level": "amber", "kind": "dirty", "count": 1})
        self.assertEqual(one["text"], "1 changed file isn't saved in git yet.")
        self.assertIn("throw it away", one["fix"])

    def test_unpushed(self):
        a = self.alert({"level": "amber", "kind": "unpushed", "count": 2})
        self.assertEqual(a["text"], "2 saved changes aren't backed up to GitHub yet.")
        self.assertEqual(a["fix"], "Run end-session or git push in this project.")
        self.assertEqual(self.alert({"level": "amber", "kind": "unpushed", "count": 1}, github_remote=False)["text"],
                         "1 saved change isn't backed up to the online copy yet.")

    def test_notes_old_and_no_remote(self):
        self.assertEqual(self.alert({"level": "amber", "kind": "notes_old", "days": 9})["text"],
                         "The project notes haven't been updated in 9 days.")
        self.assertEqual(self.alert({"level": "amber", "kind": "no_remote"})["text"], "This project has no GitHub backup.")

    def test_audit_problems(self):
        a = self.alert({"level": "red", "kind": "audit_problems"}, audit=A(DAY, "NOT READY"))
        self.assertEqual(a["text"], "Codex's last check (phase 0 re-audit 2) found problems that still need fixing.")
        b = self.alert({"level": "red", "kind": "audit_problems"}, audit=A(DAY, "NOT READY"), handoff=H(HOUR))
        self.assertIn("Claude Code has sent newer work since then", b["text"])
        self.assertEqual(b["fix"], "Have Codex check the newest handoff.")

    def test_doc_refused(self):
        raw = collect.compute_alerts(proj(refused=["50_HANDOFF (50_HANDOFF is a link)"]), today=dt.date(2026, 10, 18))
        self.assertEqual([a["kind"] for a in raw], ["doc_refused"])
        a = plain.plain_alert(raw[0], proj())
        self.assertIn("is a link", a["text"])
        self.assertEqual(plain.banned_words(a["text"] + " " + a["fix"]), [])
        self.assertEqual(plain._error_reason("Refused: the project folder is a link"),
                         "the folder is a link, so Jarvis didn't open it")

    def test_every_collected_alert_maps_to_plain(self):
        p = proj(git={"dirty_count": 2, "ahead": 3, "upstream": "origin/main"}, has_remote=False,
                 resume={"updated": "2020-01-01"}, audit=A(DAY, "NOT READY"), error="boom")
        raw = collect.compute_alerts(p)
        self.assertEqual(len(raw), 6)
        p["alerts"] = raw
        d = plain.describe(p, NOW)
        self.assertEqual([a["level"] for a in d["alerts"]], [a["level"] for a in raw])
        for a in d["alerts"]:
            self.assertTrue(a["text"] and a["fix"])
            self.assertNotIn("Something needs a look", a["text"])


class TopBarAndBanner(unittest.TestCase):
    def snap(self, colors, ok=True, error=None, label="AITOOLS"):
        return {"label": {"ok": ok, "drive": "T:", "label": label}, "error": error, "root": r"T:\010_AITOOLS",
                "projects": [{"color": c} for c in colors]}

    def test_counts(self):
        self.assertEqual(plain.top_bar(self.snap(["red"] * 2 + ["amber"] * 3 + ["green"] * 9)),
                         "2 need fixing \u00b7 3 need a look \u00b7 9 all good")
        self.assertEqual(plain.top_bar(self.snap(["red", "green"])), "1 needs fixing \u00b7 1 all good")
        self.assertEqual(plain.top_bar(self.snap(["amber"])), "1 needs a look")
        self.assertEqual(plain.top_bar(self.snap(["green"] * 4)), "All 4 projects look good")
        self.assertEqual(plain.top_bar(self.snap([])), "No projects found")

    def test_wrong_drive(self):
        s = self.snap([], ok=False, error="Drive T: has label 'X'", label="X")
        self.assertEqual(plain.banner(s), "Drive T: isn't the AITOOLS drive. Nothing was read.")
        self.assertEqual(plain.top_bar(s), "Wrong drive \u00b7 nothing was read")
        s = self.snap([], ok=False, label=None)
        self.assertEqual(plain.banner(s), "The AITOOLS drive is not mounted here (nothing at T:). Nothing was read.")  # D37
        self.assertEqual(plain.banner(self.snap(["green"])), "")


class CardText(unittest.TestCase):
    def test_short_first_sentence(self):
        self.assertEqual(plain.card_text("One. Two."), "One.")

    def test_long_sentence_cut_on_a_word(self):
        long = "Claude Code finished " + "very " * 40 + "long work."
        c = plain.card_text(long)
        self.assertLessEqual(len(c), plain.CARD_CHARS + 1)
        self.assertTrue(c.endswith("\u2026"))
        self.assertFalse(c[:-1].endswith(" "))
        self.assertTrue(long.startswith(c[:-1]))

    def test_version_numbers_do_not_split(self):
        self.assertEqual(plain.card_text("Codex mostly approved v1.8.1 graphics. More."),
                         "Codex mostly approved v1.8.1 graphics.")


class BannedWordsAndMissingFields(unittest.TestCase):
    def test_checker_whole_words_any_case(self):
        self.assertEqual(plain.banned_words("The HEAD ref is stale."), ["stale", "HEAD", "ref"])
        self.assertEqual(plain.banned_words("status.json says so"), ["STATUS.json"])
        self.assertEqual(plain.banned_words("ahead, before, prefer, refresh, heading, tracker, shape, rapid"), [])
        self.assertEqual(plain.banned_words("Verdict: unparsed"), ["verdict", "unparsed"])

    def test_rule11_jargon(self):
        """D25 #11: how the system works inside never appears in generated text."""
        self.assertEqual(plain.banned_words("The commit's blob was parsed; check the SHA and schema."),
                         ["commit", "blob", "parsed", "SHA", "schema"])
        self.assertEqual(plain.banned_words("Committed commits, parsing JSON from the API."),
                         ["commits", "committed", "parsing", "JSON", "API"])
        self.assertEqual(plain.banned_words("Fixed the dashboard so it shows whose turn it really is."), [])

    def test_no_banned_word_or_leak_in_any_generated_text(self):
        handoffs = [None, H(HOUR), H(HOUR, "HANDOFF_x.md"), {"name": HNAME}, {"time": NOW - HOUR}, {}]
        audits = [None] + [A(DAY, v) for v in collect.VERDICTS + (collect.UNPARSED,)] + \
                 [A(HOUR, "READY"), {"verdict": "READY"}, {"name": ANAME, "verdict": "NOT READY"}, {}]
        owners = ["Codex", "Claude Code", "CJ", "unknown", "none", None]
        alerts = collect.compute_alerts(proj(git={"dirty_count": 1, "ahead": 1, "upstream": "o/m"}, has_remote=False,
                                             resume={"updated": "2020-01-01"}, audit=A(DAY, "NOT READY"), error="e"))
        n = 0
        for h, a, owner, kind, err in itertools.product(handoffs, audits, owners, ["workspace", "shared"],
                                                        [None, "git status failed: fatal: bad revision 'HEAD'"]):
            p = proj(owner, h, a, kind=kind, error=err, alerts=alerts)
            p["turn"] = None if owner is None else p["turn"]
            d = plain.describe(p, NOW)
            for text in every_text(d):
                n += 1
                self.assertEqual(plain.banned_words(text), [], (text, h, a, owner))
                self.assertIsNone(LEAKS.search(text), (text, h, a, owner))
                self.assertNotIn("  ", text)
                self.assertNotIn(" .", text)
                self.assertNotIn(" ,", text)
        snap = {"label": {"ok": True}, "error": None, "projects": [{"color": c} for c in ("red", "amber", "green")]}
        self.assertEqual(plain.banned_words(plain.top_bar(snap)), [])
        self.assertGreater(n, 1000)

    def test_missing_time_drops_the_clause(self):
        d = plain.describe(proj("Codex", {"name": HNAME}, None), NOW)
        self.assertEqual(d["what"], "Claude Code finished phase 1 write status. It's ready for Codex to check.")
        d = plain.describe(proj("Claude Code", None, {"name": ANAME, "verdict": "READY WITH MINOR FIXES"}), NOW)
        self.assertEqual(d["what"], "Codex approved phase 0 re-audit 2, with a few small fixes for Claude Code to make.")

    def test_missing_name_drops_the_topic(self):
        d = plain.describe(proj("CJ", None, {"time": NOW - HOUR, "verdict": "READY"}), NOW)
        self.assertEqual(d["what"], "Codex approved the latest work about an hour ago. "
                                    "It's ready for you to decide what comes next.")

    def test_annotate_adds_plain_fields(self):
        snap = {"label": {"ok": True}, "error": None, "generated_epoch": NOW,
                "projects": [dict(proj("Codex", H(HOUR), None), color="green")]}
        plain.annotate(snap)
        self.assertEqual((snap["plain"]["top"], snap["plain"]["banner"]), ("1 project, all good", ""))
        self.assertEqual(snap["plain"]["inbox"]["title"], "Needs you")
        self.assertEqual(snap["projects"][0]["plain"]["turn_label"], "Codex's turn")


if __name__ == "__main__":
    unittest.main()
