"""GUI alpha: whose turn by last content change (audit M4) and the explicit move reason (audit M2).

Every repo is a real git repo in a temp dir, with commit times set exactly, so "newer" is tested
on the same commit metadata the collector reads.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
from jarvis_gui import collect, plain  # noqa: E402
from test_gui_collect import git, write  # noqa: E402

REPO_RESUME = Path(__file__).resolve().parents[1] / "RESUME.md"
T0, T1, T2, T3, T4 = ("2026-10-17T0%d:00:00-04:00" % h for h in (1, 2, 3, 4, 5))
AUDIT_NC = "# Audit\n\n## Verdict\n\n**NEEDS CORRECTIONS.** F1.\n"
AUDIT_NC_FIXED = "# Audit\n\n## Verdict\n\n**NEEDS CORRECTIONS.** F1 (wording corrected).\n"


def resume(owner_line, stage="BUILD"):
    return "# RESUME\n\nUpdated: 2026-10-17\nSTAGE: %s\n\n%s\n" % (stage, owner_line)


def epoch(when):
    import datetime as dt
    return int(dt.datetime.fromisoformat(when).timestamp())


class Repo:
    def __init__(self, root, name):
        self.root, self.name = root, name
        self.path = root / name
        self.path.mkdir()
        git(self.path, "init", "-q")

    def commit(self, when, files):
        for rel, text in files.items():
            write(self.path / rel, text)
        git(self.path, "add", "-A")
        git(self.path, "commit", "-q", "-m", "at %s" % when, when=when)

    def collect(self):
        return collect.collect_project(self.root, self.name)


class TurnByLastChange(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def repo(self, name="r"):
        return Repo(self.root, name)

    def test_t1_t2_t3_corrected_audit_wins(self):
        """Audit added t1, RESUME owner changed t2, audit corrected t3: the audit wins."""
        r = self.repo()
        r.commit(T0, {"RESUME.md": resume("NEXT SINGLE ACTION AND OWNER: Codex audits it."),
                      "50_HANDOFF/HANDOFF_20261017_a.md": "# h"})
        r.commit(T1, {"60_AUDIT/AUDIT_20261017_a.md": AUDIT_NC})
        r.commit(T2, {"RESUME.md": resume("NEXT SINGLE ACTION AND OWNER: CJ decides. Owner: CJ.")})
        r.commit(T3, {"60_AUDIT/AUDIT_20261017_a.md": AUDIT_NC_FIXED})
        p = r.collect()
        self.assertEqual(p["audit"]["added"], epoch(T1))
        self.assertEqual(p["audit"]["time"], epoch(T3))
        self.assertEqual({k: p["resume_owner"][k] for k in ("owner", "time", "why")},
                         {"owner": "CJ", "time": epoch(T2), "why": ""})
        self.assertEqual(p["turn"]["owner"], "Claude Code")
        self.assertEqual(p["turn"]["source"], "files")
        # the old add-time rule would have let RESUME (t2) beat the audit (t1)
        self.assertGreater(epoch(T2), p["audit"]["added"])

    def test_resume_owner_newer_wins(self):
        r = self.repo()
        r.commit(T0, {"RESUME.md": resume("NEXT SINGLE ACTION AND OWNER: Codex audits it."),
                      "50_HANDOFF/HANDOFF_20261017_a.md": "# h"})
        r.commit(T1, {"60_AUDIT/AUDIT_20261017_a.md": AUDIT_NC})
        r.commit(T2, {"RESUME.md": resume("NEXT SINGLE ACTION AND OWNER:\n- CJ: answer the questions file.")})
        p = r.collect()
        self.assertEqual((p["turn"]["owner"], p["turn"]["source"]), ("CJ", "resume"))
        d = plain.describe(p)
        self.assertEqual(d["turn_label"], "Your turn")
        self.assertTrue(d["what"].endswith("It's now your turn."), d["what"])  # outcome first (rule 11)

    def test_unrelated_resume_edit_does_not_elevate(self):
        r = self.repo()
        r.commit(T0, {"RESUME.md": resume("NEXT SINGLE ACTION AND OWNER: CJ decides. Owner: CJ."),
                      "50_HANDOFF/HANDOFF_20261017_a.md": "# h"})
        r.commit(T1, {"60_AUDIT/AUDIT_20261017_a.md": AUDIT_NC})
        # T2 edits RESUME, including a prose line that mentions the field name, but not the field
        r.commit(T2, {"RESUME.md": resume("NEXT SINGLE ACTION AND OWNER: CJ decides. Owner: CJ.", stage="FIXING") +
                      "\nNote: keep NEXT SINGLE ACTION short.\n"})
        p = r.collect()
        self.assertEqual(p["resume_owner"]["time"], epoch(T0))
        self.assertEqual((p["turn"]["owner"], p["turn"]["source"]), ("Claude Code", "files"))
        self.assertIn("older", p["turn"]["method"])
        # a bullet-only change to the field (label line unchanged) does count
        r.commit(T3, {"RESUME.md": resume("NEXT SINGLE ACTION AND OWNER:\n- CJ: decide the plan.")})
        p = r.collect()
        self.assertEqual(p["resume_owner"]["time"], epoch(T3))
        self.assertEqual(p["turn"]["owner"], "CJ")

    def test_same_commit_tie_resume_wins(self):
        """Tie rule (CJ, 2026-10-18): RESUME's owner change in the newest handoff's own commit wins."""
        r = self.repo()
        r.commit(T0, {"RESUME.md": resume("NEXT SINGLE ACTION AND OWNER: Codex audits it."),
                      "50_HANDOFF/HANDOFF_20261017_a.md": "# h"})
        r.commit(T1, {"60_AUDIT/AUDIT_20261017_a.md": AUDIT_NC})
        # one commit: a new handoff (file order -> Codex) and RESUME naming CJ
        r.commit(T2, {"50_HANDOFF/HANDOFF_20261017_b.md": "# h2",
                      "RESUME.md": resume("NEXT SINGLE ACTION AND OWNER: Codex re-audits. Owner: CJ to dispatch.")})
        p = r.collect()
        self.assertEqual(p["handoff"]["time"], p["resume_owner"]["time"])
        self.assertEqual(p["handoff"]["sha"], p["resume_owner"]["sha"])
        self.assertEqual((p["turn"]["owner"], p["turn"]["source"]), ("CJ", "resume"))
        self.assertIn("same commit", p["turn"]["method"])
        d = plain.describe(p)
        self.assertEqual(d["turn_label"], "Your turn")
        self.assertEqual(plain.banned_words(d["what"] + " " + d["move"]), [])

    def test_same_commit_tie_that_agrees_keeps_the_owner(self):
        r = self.repo()
        r.commit(T0, {"RESUME.md": resume("NEXT SINGLE ACTION AND OWNER: CJ."), "60_AUDIT/AUDIT_20261017_a.md": AUDIT_NC})
        r.commit(T1, {"50_HANDOFF/HANDOFF_20261017_b.md": "# h2",
                      "RESUME.md": resume("NEXT SINGLE ACTION AND OWNER: Codex: re-audit the fixes.")})
        p = r.collect()
        self.assertEqual((p["turn"]["owner"], p["turn"]["source"]), ("Codex", "resume"))

    def test_uncommitted_resume_edit_is_ignored(self):
        r = self.repo()
        r.commit(T0, {"RESUME.md": resume("NEXT SINGLE ACTION AND OWNER: Codex audits it."),
                      "50_HANDOFF/HANDOFF_20261017_a.md": "# h"})
        r.commit(T1, {"60_AUDIT/AUDIT_20261017_a.md": AUDIT_NC})
        write(r.path / "RESUME.md", resume("NEXT SINGLE ACTION AND OWNER: CJ decides now. Owner: CJ."))
        p = r.collect()
        self.assertEqual(p["resume_owner"]["owner"], "Codex")  # the committed text, not the edit
        self.assertEqual(p["resume_owner"]["time"], epoch(T0))
        self.assertEqual(p["turn"]["owner"], "Claude Code")
        self.assertIn("dirty", [a["kind"] for a in p["alerts"]])

    def test_fresh_status_json_wins(self):
        r = self.repo()
        r.commit(T0, {"RESUME.md": resume("NEXT SINGLE ACTION AND OWNER: Codex audits it."),
                      "60_AUDIT/AUDIT_20261017_a.md": AUDIT_NC})
        r.commit(T1, {"RESUME.md": resume("NEXT SINGLE ACTION AND OWNER: Owner: CJ.")})
        self.assertEqual(r.collect()["turn"]["owner"], "CJ")
        g = collect.git_state(r.path)
        status = {"schema": "aitools-status/1", "project": "r", "generated_at": "2026-10-17T09:00:00-04:00",
                  "inputs": {"head": g["head"], "head_ref": g["head_ref"], "index": collect.index_fingerprint(r.path),
                             "loop_card": collect.loop_card_fingerprint(r.path)},
                  "turn": {"owner": "CODEX", "reason": "fixture says Codex"}}
        write(r.path / "70_LOGS" / "STATUS.json", json.dumps(status))
        p = r.collect()
        self.assertEqual((p["turn"]["owner"], p["turn"]["source"]), ("Codex", "status"))

    def test_unreadable_owner_falls_back_to_file_order(self):
        r = self.repo()
        r.commit(T0, {"60_AUDIT/AUDIT_20261017_a.md": AUDIT_NC})
        r.commit(T1, {"RESUME.md": resume("NEXT SINGLE ACTION AND OWNER:\n- CJ: play it.\n- Codex: audit it.")})
        p = r.collect()
        self.assertIsNone(p["resume_owner"]["owner"])
        self.assertEqual((p["turn"]["owner"], p["turn"]["source"]), ("Claude Code", "files"))
        self.assertIn("not used", p["turn"]["method"])

    def test_handoff_vs_audit_uses_last_change_too(self):
        """A handoff edited after the audit counts as newer (one meaning of "newer" for both)."""
        r = self.repo()
        r.commit(T0, {"50_HANDOFF/HANDOFF_20261017_a.md": "# h"})
        r.commit(T1, {"60_AUDIT/AUDIT_20261017_a.md": AUDIT_NC})
        self.assertEqual(r.collect()["turn"]["owner"], "Claude Code")
        r.commit(T2, {"50_HANDOFF/HANDOFF_20261017_a.md": "# h, answers added"})
        self.assertEqual(r.collect()["turn"]["owner"], "Codex")


class OwnerParsing(unittest.TestCase):
    CASES = [
        ("Codex combined audit per the AUDIT SCOPE. Owner: CJ to dispatch.", "CJ"),
        ("CJ runs Codex to re-audit (owner: CJ to run Codex). Codex re-audits.", "CJ"),
        ("Codex: audit Phase 1 from 50_HANDOFF/HANDOFF_x.md.", "Codex"),
        ("Claude Code - resume M6 from \"version bump\" above.", "Claude Code"),
        ("CJ reviews the handoff, then runs copy-back; Codex audits", "CJ"),
        ("- CJ: answer BUILD_QUESTIONS.md. In parallel, Codex can audit\n  the plan.", "CJ"),
        ("- Codex: audit of the fixes.\n- Still open for CJ: the decisions above.", "Codex"),
        ("- CJ: play one run.\n- Codex: audit v1.8.0.", None),
        ("Write the plan (owner: the JARVIS project).", None),
        ("Somebody should look at it.", None),
        ("**Claude**: fix F1.", "Claude Code"),
        (collect.NOT_FOUND, None),
        (collect.EMPTY, None),
        ("", None),
    ]

    def test_cases(self):
        for text, want in self.CASES:
            with self.subTest(text=text[:40]):
                self.assertEqual(collect.parse_owner(text), want)


class DecideTurnPure(unittest.TestCase):
    H = {"name": "h", "time": 100}
    A = {"name": "a", "time": 200, "verdict": "NEEDS CORRECTIONS"}

    def test_precedence(self):
        status = {"owner": "Codex", "reason": "s", "method": "STATUS.json"}
        newer = {"owner": "CJ", "time": 300, "why": ""}
        self.assertEqual(collect.decide_turn(self.H, self.A, newer, status)["owner"], "Codex")
        self.assertEqual(collect.decide_turn(self.H, self.A, newer)["owner"], "CJ")
        self.assertEqual(collect.decide_turn(self.H, self.A, dict(newer, time=199))["owner"], "Claude Code")
        self.assertEqual(collect.decide_turn(self.H, self.A, dict(newer, time=200))["owner"], "unknown")
        self.assertEqual(collect.decide_turn(self.H, self.A, dict(newer, owner="Claude Code", time=200))["owner"],
                         "Claude Code")
        self.assertEqual(collect.decide_turn(self.H, self.A, {"owner": None, "time": None, "why": "x"})["owner"],
                         "Claude Code")
        self.assertEqual(collect.decide_turn(None, None, newer)["owner"], "CJ")
        self.assertEqual(collect.decide_turn(self.H, self.A)["source"], "files")


class MoveReason(unittest.TestCase):
    """Audit M2: "Nothing for you to do" only for a confirmed idle state."""

    def test_move_view_cases(self):
        self.assertEqual(plain.move_view("Your move: x.", plain.GIVEN), {"show": True, "kind": "move", "text": "Your move: x."})
        self.assertEqual(plain.move_view("", plain.IN_SUMMARY)["show"], False)
        self.assertEqual(plain.move_view("", plain.IDLE_CONFIRMED)["text"], plain.NOTHING_TO_DO)
        for reason in (plain.UNKNOWN, plain.ERROR, "", None, plain.GIVEN):
            with self.subTest(reason=reason):
                v = plain.move_view("", reason, "Reason: y.")
                self.assertEqual(v["kind"], "unclear")
                self.assertEqual(v["text"], plain.CANT_TELL + " Reason: y.")

    def test_current_jarvis_engine_resume(self):
        summary = collect.parse_resume(collect.read_text(REPO_RESUME))["plain_summary"]
        p = {"id": "JARVIS-ENGINE", "kind": "workspace", "error": None, "alerts": [],
             "handoff": {"name": "HANDOFF_20261018_x.md", "time": 200}, "audit": None,
             "turn": {"owner": "Codex", "source": "files"}, "resume": {"plain_summary": summary}}
        v = plain.describe(p)["move_view"]
        self.assertNotEqual(v["kind"], "idle")
        self.assertEqual(v["kind"], "hidden" if "your move" in summary.lower() else "move")
        print("\n  JARVIS-ENGINE RESUME -> move section %s" % v["kind"])

    def test_unreadable_project_fixture(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "broken" / ".git").mkdir(parents=True)  # not a valid repository
            write(root / "broken" / "RESUME.md", resume("NEXT SINGLE ACTION AND OWNER: Codex."))
            p = collect.collect_project(root, "broken")
        self.assertTrue(p["error"])
        d = plain.describe(p)
        self.assertEqual(d["move_reason"], plain.ERROR)
        self.assertEqual(d["move_view"]["kind"], "unclear")
        self.assertTrue(d["move_view"]["text"].startswith(plain.CANT_TELL + " Reason: "))
        self.assertEqual(plain.banned_words(d["move_view"]["text"]), [])

    def test_only_confirmed_idle_says_nothing_to_do(self):
        base = {"id": "P", "kind": "workspace", "error": None, "alerts": [], "handoff": None, "audit": None,
                "resume": {"plain_summary": collect.NOT_FOUND}}
        cases = {("workspace", "unknown"): "unclear", ("workspace", "none"): "idle", ("shared", "unknown"): "idle"}
        for (kind, owner), want in cases.items():
            with self.subTest(kind=kind, owner=owner):
                d = plain.describe(dict(base, kind=kind, turn={"owner": owner}))
                self.assertEqual(d["move_view"]["kind"], want)
        tie = dict(base, handoff={"name": "h.md", "time": 5}, audit={"name": "a.md", "time": 5, "verdict": "READY"},
                   turn={"owner": "unknown"})
        self.assertEqual(plain.describe(tie)["move_view"]["kind"], "move")


if __name__ == "__main__":
    unittest.main()
