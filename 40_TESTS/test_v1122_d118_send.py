import json

import test_v1122_fixround as fixtures
from jarvis_engine import grants, planner, task_record


class FixedSend(fixtures.PlannedTemplates):
    def test_check_uses_the_journalled_draft_and_no_plan(self):
        grants.give(self.conn, self.log, "mail-reader", "gmail", {"ops":["draft","propose_send"]}, "cj_gui")
        task = ('Draft a new email to cj@example.test with the subject "Jarvis v1.1.22 send-card check (do not send)" '
                'and the body "Test card.", then propose that draft for sending.')
        def model(lane, prompt, **kw):
            self.assertNotIn("PLANNING.", kw["system"])
            return fixtures.R(json.dumps({"to":["cj@example.test"], "subject":"Jarvis v1.1.22 send-card check (do not send)",
                                          "body":"Test card."}))
        tid, result = self.run_named("mail-reader", task, model)
        self.assertEqual(result["state"], "done", result)
        rows = task_record.steps(self.conn, tid)
        self.assertEqual([r["op"] for r in rows], ["draft","propose_send"])
        made = rows[0]["evidence"]["draft_id"]
        self.assertEqual(rows[1]["args"]["draft_id"], made)
        self.assertEqual(self.conn.execute("SELECT draft_id FROM send_proposal").fetchall(), [(made,)])

    def test_long_result_or_damaged_old_row_cannot_redirect_discard(self):
        args = {"op":"draft","action":"create"}
        result = {"to":["x" * 75] * 28, "draft_id":"new"}
        evidence = task_record.evidence("gmail", args, {"ok":True,"result":result})
        row = dict(tool="gmail",op="draft",args=args,state="pass",agent="a",evidence=evidence)
        discard = {"op":"draft","action":"delete","draft_id":"old"}
        # v1.1.23 item 2b (audit 20261118 LOW 4): naming the older draft is refused, never moved onto the new one
        self.assertEqual(planner._draft_from_record(discard,[row],"a"), (discard, "draft_not_from_this_run"))
        unknown = {"op":"draft","action":"delete","draft_id":""}
        self.assertEqual(planner._draft_from_record(unknown,[row],"a")[0]["draft_id"], "new")
        row["evidence"] = {"view": evidence["view"]}
        self.assertTrue(planner._draft_from_record(discard,[row],"a")[1])
