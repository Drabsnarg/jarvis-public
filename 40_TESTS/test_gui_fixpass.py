"""GUI alpha: Step 1 fix pass (audit 60_AUDIT/AUDIT_20261018_step1.md, findings S1 and S2) and the
same-commit tie rule (CJ, 2026-10-18).

Every repo is a real git repo in a temp dir with commit times set exactly. Two commits can share
a %ct second, so "equal time" and "same commit" are tested apart.
"""
import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path

from test_gui_collect import LABEL_OK, git, write  # noqa: E402  (also puts 20_SRC on sys.path)
from test_gui_turn import AUDIT_NC, T0, T1, T2, T3, T4, Repo, epoch, resume  # noqa: E402
from jarvis_gui import collect, plain, server  # noqa: E402

AUDIT_READY = "# Audit\n\n## Verdict\n\n**READY.** Nothing to fix.\n"
AUDIT_NOT_READY = "# Audit\n\n## Verdict\n\n**NOT READY.** Unsaved edit.\n"
NESTED = "NEXT SINGLE ACTION AND OWNER:\n- CJ: decide the plan.\n  - Codex: supporting review after the decision.\n"
FLAT = "NEXT SINGLE ACTION AND OWNER:\n- CJ: decide the plan.\n- Codex: supporting review after the decision.\n"
NESTED_4 = "NEXT SINGLE ACTION AND OWNER:\n- CJ: decide the plan.\n    - Codex: supporting review\n      after the decision.\n"


class FixRepo(Repo):
    def head(self):
        return git(self.path, "rev-parse", "HEAD")


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def repo(self, name="r"):
        return FixRepo(self.root, name)


class S1CommittedAuditVerdict(Base):
    def test_uncommitted_verdict_edit_does_not_change_the_turn(self):
        r = self.repo()
        r.commit(T0, {"RESUME.md": resume("NEXT SINGLE ACTION AND OWNER: Codex audits it."),
                      "50_HANDOFF/HANDOFF_20261017_a.md": "# h"})
        r.commit(T1, {"60_AUDIT/AUDIT_20261017_a.md": AUDIT_READY})
        before = r.collect()
        self.assertEqual((before["audit"]["verdict"], before["turn"]["owner"]), ("READY", "CJ"))
        self.assertFalse(before["audit"]["working_differs"])
        self.assertNotIn("dirty", [a["kind"] for a in before["alerts"]])

        write(r.path / "60_AUDIT" / "AUDIT_20261017_a.md", AUDIT_NOT_READY)  # not committed
        after = r.collect()
        self.assertEqual(after["audit"]["verdict"], "READY")
        self.assertEqual(after["turn"]["owner"], "CJ")
        self.assertEqual(after["audit"]["time"], before["audit"]["time"])
        self.assertTrue(after["audit"]["verdict_from"].startswith("committed ("))
        self.assertTrue(after["audit"]["working_differs"])
        self.assertIn("dirty", [a["kind"] for a in after["alerts"]])
        self.assertNotIn("audit_problems", [a["kind"] for a in after["alerts"]])

        r.commit(T2, {})  # committing the edit (add -A) is what changes the turn
        final = r.collect()
        self.assertEqual((final["audit"]["verdict"], final["turn"]["owner"]), ("NOT READY", "Claude Code"))

    def test_crlf_working_copy_is_not_a_difference(self):
        r = self.repo()
        r.commit(T0, {"50_HANDOFF/HANDOFF_20261017_a.md": "# h"})
        r.commit(T1, {"60_AUDIT/AUDIT_20261017_a.md": AUDIT_READY})
        write(r.path / "60_AUDIT" / "AUDIT_20261017_a.md", AUDIT_READY.replace("\n", "\r\n"))
        self.assertFalse(r.collect()["audit"]["working_differs"])

    def test_never_committed_audit_keeps_the_file_policy(self):
        r = self.repo()
        r.commit(T0, {"50_HANDOFF/HANDOFF_20261017_a.md": "# h"})
        write(r.path / "60_AUDIT" / "AUDIT_20261017_b.md", AUDIT_NOT_READY)
        p = r.collect()
        self.assertFalse(p["audit"]["committed"])
        self.assertEqual(p["audit"]["verdict"], "NOT READY")
        self.assertEqual(p["audit"]["verdict_from"], "file (not committed)")

    def test_viewer_shows_the_working_copy_with_a_label(self):
        r = self.repo("proj")
        r.commit(T0, {"RESUME.md": resume("NEXT SINGLE ACTION AND OWNER: Codex audits it."),
                      "50_HANDOFF/HANDOFF_20261017_a.md": "# h"})
        r.commit(T1, {"60_AUDIT/AUDIT_20261017_a.md": AUDIT_READY})
        srv = server.GuiServer(0, self.root, label_reader=LABEL_OK)
        th = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True)
        th.start()
        try:
            def get(doc):
                c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=30)
                c.request("GET", "/api/file?project=proj&doc=" + doc)
                resp = c.getresponse()
                body = json.loads(resp.read())
                c.close()
                return resp.status, body

            status, body = get("audit")
            self.assertEqual((status, body["copy"], body["copy_note"]), (200, "same", ""))
            write(r.path / "60_AUDIT" / "AUDIT_20261017_a.md", AUDIT_NOT_READY)
            status, body = get("audit")
            self.assertEqual(status, 200)
            self.assertIn("NOT READY", body["text"])  # the viewer still shows the current file
            self.assertEqual(body["copy"], "differs")
            self.assertEqual(body["copy_note"], plain.COPY_NOTES["differs"])
            self.assertEqual(plain.banned_words(body["copy_note"]), [])
            write(r.path / "60_AUDIT" / "AUDIT_20261017_z.md", AUDIT_READY)  # newest, never committed
            self.assertEqual(get("audit")[1]["name"], "60_AUDIT/AUDIT_20261017_z.md")
            self.assertEqual(get("audit")[1]["copy"], "uncommitted")
            self.assertEqual(get("resume")[1]["copy"], "same")
        finally:
            srv.shutdown()
            srv.server_close()
            th.join(5)


class S2Indentation(Base):
    def test_continuation_keeps_relative_indentation(self):
        v = collect.parse_resume(NESTED)["next_action"]
        self.assertEqual(v, "- CJ: decide the plan.\n  - Codex: supporting review after the decision.")
        indented = "NEXT SINGLE ACTION AND OWNER:\n  - CJ: a\n    - Codex: b\n"
        self.assertEqual(collect.parse_resume(indented)["next_action"], "- CJ: a\n  - Codex: b")

    def test_nested_owner_through_the_full_pipeline(self):
        self.assertEqual(collect.parse_owner(collect.parse_resume(NESTED)["next_action"]), "CJ")
        self.assertEqual(collect.parse_owner(collect.parse_resume(FLAT)["next_action"]), None)
        r = self.repo()
        r.commit(T0, {"50_HANDOFF/HANDOFF_20261017_a.md": "# h"})
        r.commit(T1, {"60_AUDIT/AUDIT_20261017_a.md": AUDIT_NC})
        r.commit(T2, {"RESUME.md": resume(NESTED)})
        p = r.collect()
        self.assertEqual(p["resume_owner"]["owner"], "CJ")
        self.assertEqual(p["resume_owner"]["time"], epoch(T2))
        self.assertEqual((p["turn"]["owner"], p["turn"]["source"]), ("CJ", "resume"))

    def test_owner_mark_in_a_nested_line_does_not_count(self):
        v = "- CJ: decide the plan.\n  - Codex reviews it (owner: Codex)."
        self.assertEqual(collect.parse_owner(v), "CJ")
        wrapped = "- CJ: decide the plan and hand it\n  to Codex. Owner: CJ."
        self.assertEqual(collect.parse_owner(wrapped), "CJ")  # a wrapped line is the same item

    def test_nesting_only_change_is_detected(self):
        r = self.repo()
        r.commit(T0, {"RESUME.md": resume(NESTED), "50_HANDOFF/HANDOFF_20261017_a.md": "# h"})
        r.commit(T1, {"60_AUDIT/AUDIT_20261017_a.md": AUDIT_NC})
        self.assertEqual(r.collect()["resume_owner"]["time"], epoch(T0))
        r.commit(T2, {"RESUME.md": resume(FLAT)})  # only the nesting changed
        p = r.collect()
        self.assertIsNone(p["resume_owner"]["owner"])
        self.assertIn("several top-level owners (CJ, Codex)", p["resume_owner"]["why"])
        r.commit(T3, {"RESUME.md": resume(NESTED)})  # nested again: a change at T3
        p = r.collect()
        self.assertEqual((p["resume_owner"]["owner"], p["resume_owner"]["time"]), ("CJ", epoch(T3)))
        self.assertEqual(p["resume_owner"]["sha"], r.head())
        t3_sha = r.head()
        r.commit(T4, {"RESUME.md": resume(NESTED_4)})  # deeper indent and a re-wrap: same level, same words
        p = r.collect()
        self.assertEqual((p["resume_owner"]["time"], p["resume_owner"]["sha"]), (epoch(T3), t3_sha))
        self.assertEqual(p["turn"]["owner"], "CJ")

    def test_shape(self):
        self.assertTrue(collect._same_value("- CJ: a\n  - Codex: b", "- CJ:  a\n    - Codex: b"))
        self.assertFalse(collect._same_value("- CJ: a\n  - Codex: b", "- CJ: a\n- Codex: b"))
        self.assertTrue(collect._same_value("- CJ: a long\n  item", "- CJ: a long item"))
        self.assertFalse(collect._same_value("- CJ: a", "- CJ: b"))


class TieRule(Base):
    def base(self, r, resume_owner="NEXT SINGLE ACTION AND OWNER: Codex audits it."):
        r.commit(T0, {"RESUME.md": resume(resume_owner), "50_HANDOFF/HANDOFF_20261017_a.md": "# h"})
        r.commit(T1, {"60_AUDIT/AUDIT_20261017_a.md": AUDIT_NC})

    def test_same_sha_resume_wins(self):
        r = self.repo()
        self.base(r)
        r.commit(T2, {"50_HANDOFF/HANDOFF_20261017_b.md": "# h2",
                      "RESUME.md": resume("NEXT SINGLE ACTION AND OWNER: Codex re-audits. Owner: CJ to dispatch.")})
        p = r.collect()
        self.assertEqual(p["resume_owner"]["sha"], r.head())
        self.assertEqual(p["handoff"]["sha"], r.head())
        self.assertEqual((p["turn"]["owner"], p["turn"]["source"]), ("CJ", "resume"))

    def test_same_sha_with_the_audit_in_that_commit_resume_wins(self):
        r = self.repo()
        self.base(r)
        r.commit(T2, {"50_HANDOFF/HANDOFF_20261017_b.md": "# h2", "60_AUDIT/AUDIT_20261017_b.md": AUDIT_READY,
                      "RESUME.md": resume("NEXT SINGLE ACTION AND OWNER: Claude Code: next step.")})
        p = r.collect()
        self.assertEqual(p["audit"]["sha"], r.head())
        self.assertEqual((p["turn"]["owner"], p["turn"]["source"]), ("Claude Code", "resume"))
        self.assertIn("and audit", p["turn"]["method"])

    def test_same_sha_but_an_audit_in_another_commit_at_that_second_is_unclear(self):
        r = self.repo()
        self.base(r)
        r.commit(T2, {"60_AUDIT/AUDIT_20261017_b.md": AUDIT_READY})
        r.commit(T2, {"50_HANDOFF/HANDOFF_20261017_b.md": "# h2",
                      "RESUME.md": resume("NEXT SINGLE ACTION AND OWNER: Owner: CJ.")})
        p = r.collect()
        self.assertEqual(p["handoff"]["sha"], p["resume_owner"]["sha"])
        self.assertNotEqual(p["audit"]["sha"], p["resume_owner"]["sha"])
        self.assertEqual(p["audit"]["time"], p["resume_owner"]["time"])
        self.assertEqual((p["turn"]["owner"], p["turn"]["source"]), ("unknown", "tie"))

    def test_different_shas_equal_time_disagree_is_unclear(self):
        r = self.repo()
        self.base(r)
        r.commit(T2, {"50_HANDOFF/HANDOFF_20261017_b.md": "# h2"})  # file order -> Codex
        r.commit(T2, {"RESUME.md": resume("NEXT SINGLE ACTION AND OWNER: Owner: CJ.")})
        p = r.collect()
        self.assertEqual(p["handoff"]["time"], p["resume_owner"]["time"])
        self.assertNotEqual(p["handoff"]["sha"], p["resume_owner"]["sha"])
        self.assertEqual((p["turn"]["owner"], p["turn"]["source"]), ("unknown", "tie"))
        self.assertEqual(plain.describe(p)["turn_label"], plain.UNCLEAR)

    def test_different_shas_equal_time_agree_keeps_the_shared_owner(self):
        r = self.repo()
        self.base(r)
        r.commit(T2, {"50_HANDOFF/HANDOFF_20261017_b.md": "# h2"})
        r.commit(T2, {"RESUME.md": resume("NEXT SINGLE ACTION AND OWNER: Codex: re-audit the fixes.")})
        p = r.collect()
        self.assertNotEqual(p["handoff"]["sha"], p["resume_owner"]["sha"])
        self.assertEqual((p["turn"]["owner"], p["turn"]["source"]), ("Codex", "files"))
        self.assertIn("agrees", p["turn"]["method"])

    def test_unrelated_resume_field_commit_never_elevates(self):
        r = self.repo()
        self.base(r, "NEXT SINGLE ACTION AND OWNER: Owner: CJ.")
        t0_sha = git(r.path, "rev-list", "--max-parents=0", "HEAD")
        # one commit: a new handoff and a RESUME edit to STAGE only; the owner text is unchanged
        r.commit(T2, {"50_HANDOFF/HANDOFF_20261017_b.md": "# h2",
                      "RESUME.md": resume("NEXT SINGLE ACTION AND OWNER: Owner: CJ.", stage="FIXING")})
        p = r.collect()
        self.assertEqual((p["resume_owner"]["sha"], p["resume_owner"]["time"]), (t0_sha, epoch(T0)))
        self.assertNotEqual(p["handoff"]["sha"], p["resume_owner"]["sha"])
        self.assertEqual((p["turn"]["owner"], p["turn"]["source"]), ("Codex", "files"))

    def test_unreadable_and_multiple_owners_fall_back_with_a_reason(self):
        cases = {
            "NEXT SINGLE ACTION AND OWNER: Write the plan (owner: the JARVIS project).":
                "marks an owner Jarvis does not know",
            "NEXT SINGLE ACTION AND OWNER:\n- CJ: play it.\n- Codex: audit it.":
                "several top-level owners (CJ, Codex)",
            "NEXT SINGLE ACTION AND OWNER: Owner: CJ. Then Owner: Codex.": "several owners (CJ, Codex)",
            "NEXT SINGLE ACTION AND OWNER: Somebody should look at it.": "names no owner Jarvis knows",
        }
        for i, (line, why) in enumerate(cases.items()):
            with self.subTest(why=why):
                r = self.repo("r%d" % i)
                r.commit(T0, {"60_AUDIT/AUDIT_20261017_a.md": AUDIT_NC})
                r.commit(T1, {"RESUME.md": resume(line), "50_HANDOFF/HANDOFF_20261017_a.md": "# h"})
                p = r.collect()
                self.assertIsNone(p["resume_owner"]["owner"])
                self.assertIn(why, p["resume_owner"]["why"])
                self.assertEqual((p["turn"]["owner"], p["turn"]["source"]), ("Codex", "files"))
                self.assertIn("not used (" + p["resume_owner"]["why"], p["turn"]["method"])

    def test_pure_rule_needs_the_sha_not_just_the_time(self):
        h = {"name": "h", "time": 300, "sha": "a" * 40}
        a = {"name": "a", "time": 200, "sha": "b" * 40, "verdict": "NEEDS CORRECTIONS"}
        same = {"owner": "CJ", "time": 300, "sha": "a" * 40, "why": ""}
        self.assertEqual(collect.decide_turn(h, a, same)["source"], "resume")
        self.assertEqual(collect.decide_turn(h, a, dict(same, sha="c" * 40))["owner"], "unknown")
        self.assertEqual(collect.decide_turn(h, a, dict(same, sha=None))["owner"], "unknown")
        self.assertEqual(collect.decide_turn(dict(h, sha=None), a, dict(same, sha=None))["owner"], "unknown")
        status = {"owner": "Codex", "reason": "s", "method": "STATUS.json"}
        self.assertEqual(collect.decide_turn(h, a, same, status)["source"], "status")  # STATUS still wins first


if __name__ == "__main__":
    unittest.main()
