"""v1.1.42 part B (D167/D169, ACC_PLAN section 8 B): "Jarvis may move mail to Trash" (freedoms switch trash_alone).

Switch OFF (the default): an agent's trash op is exactly as before, a preview plus an approval card.
Switch ON: an agent's trash op on ids it read in THIS run (1-25 per call, inside the per-run change cap) moves them to
Gmail Trash directly (messages.trash, never a delete), journaled as an agent batch with Undo (untrash) in Gmail Review.
Mail area Off, pause/stop and a grant without "trash" still refuse. mark_spam and propose are unchanged. Emptying
Trash, delete forever and batchDelete are never reachable; permissions still gates "permanent_delete".

Everything runs on fakes: the in-memory Gmail transport, no network, no real Gmail.
"""
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_v1120_s2 import Base  # noqa: E402
from jarvis_engine import (agent_tools, agents, autonomy, freedoms, grants, permissions)  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DELETE_LIKE = re.compile(r"delete|empty|purge|batch", re.I)


def trash_calls(transport):
    return [c for c in transport.calls if c[0] in ("trash", "untrash")]


class TrashCase(Base):
    def setUp(self):
        super().setUp()
        self.give_mail(["search", "trash", "mark_spam", "propose", "archive"], labels=(), cap=4)

    def switch(self, on):
        freedoms.set_switch(self.conn, self.log, "trash_alone", on, "cj_gui")

    def read_inbox(self):
        out = self.use({"op": "search", "filters": {"in_folder": "inbox"}, "limit": 25})
        self.assertTrue(out["ok"], out)

    def cards(self):
        return self.conn.execute("SELECT COUNT(*) FROM agent_card WHERE kind='approval'").fetchone()[0]

    def history(self):
        svc = self.access.service()
        try:
            return svc.triage.operation_history(100)
        finally:
            svc.close()

    def assert_no_delete(self):
        self.assertEqual([c for c in self.transport.calls if DELETE_LIKE.search(c[0])], [],
                         "the Gmail fake recorded no delete, empty or batch call")


class SwitchOff(TrashCase):
    def test_default_is_off_and_trash_is_a_card_as_before(self):
        self.assertFalse(freedoms.enabled(self.conn, "trash_alone"))
        self.read_inbox()
        out = self.use({"op": "trash", "ids": ["m1"]})
        self.assertTrue(out["ok"], out)
        self.assertIn("CJ must confirm", out["result"]["note"])
        self.assertIn("proposal_id", out["result"])
        self.assertEqual(trash_calls(self.transport), [], "nothing moved to Trash")
        self.assertNotIn("TRASH", self.transport.messages["m1"]["labels"])
        self.assertEqual(self.cards(), 1)
        self.assertEqual(self.history(), [], "no journaled change")

    def test_switched_on_then_off_again_is_a_card(self):
        self.switch(True)
        self.switch(False)
        self.read_inbox()
        out = self.use({"op": "trash", "ids": ["m1"]})
        self.assertIn("CJ must confirm", out["result"]["note"])
        self.assertEqual(trash_calls(self.transport), [])

    def test_unreadable_switch_falls_back_to_the_card(self):
        self.read_inbox()
        with mock.patch.object(freedoms, "enabled", side_effect=RuntimeError("db locked")):
            out = self.use({"op": "trash", "ids": ["m1"]})
        self.assertTrue(out["ok"], out)
        self.assertIn("CJ must confirm", out["result"]["note"])
        self.assertEqual(trash_calls(self.transport), [])


class SwitchOn(TrashCase):
    def setUp(self):
        super().setUp()
        self.switch(True)

    def test_trashed_journaled_and_undo_restores(self):
        self.read_inbox()
        out = self.use({"op": "trash", "ids": ["m1", "m3"]})
        self.assertTrue(out["ok"], out)
        res = out["result"]
        self.assertEqual(res["op"], "trash")
        self.assertEqual([r["status"] for r in res["results"]], ["trashed", "trashed"])
        self.assertIn("30 days", res["note"])
        for ident in ("m1", "m3"):
            self.assertIn("TRASH", self.transport.messages[ident]["labels"])
        self.assertEqual(trash_calls(self.transport), [("trash", "m1"), ("trash", "m3")])
        self.assertEqual(self.cards(), 0, "no approval card")
        history = self.history()
        self.assertEqual(len(history), 1)
        rec = history[0]
        self.assertEqual((rec["kind"], rec["agent"], rec["op"], rec["operation_id"]),
                         ("agent", "spamfilter", "trash", res["operation_id"]))
        self.assertEqual([r["action"] for r in rec["results"]], ["trash", "trash"])
        for r in rec["results"]:
            self.assertFalse(set(r) & {"sender", "subject", "snippet", "body"}, "no mail text in the journal")
        # Undo exactly as the Gmail Review page does it (/api/gmail action "undo")
        svc = self.access.service()
        try:
            undone = svc.triage.untrash_operation(self.transport.account, rec["operation_id"], rec["proposal_digest"])
        finally:
            svc.close()
        self.assertEqual([r["status"] for r in undone["results"]], ["untrashed", "untrashed"])
        for ident in ("m1", "m3"):
            self.assertNotIn("TRASH", self.transport.messages[ident]["labels"])
        self.assert_no_delete()

    def test_undo_one_message_and_undo_the_whole_run(self):
        task = agents.task_create(self.conn, self.log, "spamfilter", "Tidy my inbox", "cj_gui", "cj_gui")
        self.ctx.task_id = task
        self.read_inbox()
        out = self.use({"op": "trash", "ids": ["m1", "m3"]})
        self.assertTrue(out["ok"], out)
        rec = [h for h in self.history() if h["operation_id"] == out["result"]["operation_id"]][0]
        self.assertEqual(rec["task_id"], task)
        svc = self.access.service()
        try:
            one = svc.triage.untrash_operation(self.transport.account, rec["operation_id"], rec["proposal_digest"],
                                               only_ids=["m3"])
            self.assertEqual({r["id"]: r["status"] for r in one["results"]}, {"m1": "trashed", "m3": "untrashed"})
            run = svc.triage.undo_task(self.transport.account, "spamfilter", task)
        finally:
            svc.close()
        self.assertEqual({r["id"]: r["status"] for r in run[0]["results"]}, {"m1": "untrashed", "m3": "untrashed"})
        self.assertNotIn("TRASH", self.transport.messages["m1"]["labels"])

    def test_already_in_trash_is_not_trashed_again(self):
        self.read_inbox()
        self.transport.messages["m1"]["labels"].append("TRASH")
        out = self.use({"op": "trash", "ids": ["m1"]})
        self.assertEqual(out["result"]["results"][0]["status"], "already")
        self.assertEqual(trash_calls(self.transport), [])

    def test_ids_not_read_in_this_run_are_refused(self):
        out = self.use({"op": "trash", "ids": ["m1"]})
        self.assertEqual((out["ok"], out["why"]), (False, "not_read_in_this_run"))
        self.read_inbox()
        out = self.use({"op": "trash", "ids": ["m1", "never-read"]})
        self.assertEqual((out["ok"], out["why"]), (False, "not_read_in_this_run"))
        self.assertEqual(trash_calls(self.transport), [])
        self.assertEqual(self.history(), [])

    def test_per_call_cap_1_to_25(self):
        for i in range(1, 27):
            self.transport.add("x%d" % i, subject="Offer %d" % i, labels=("INBOX",))
        self.read_inbox()
        for ids in ([], ["x%d" % i for i in range(1, 27)], ["x1", "x1"]):
            with self.subTest(n=len(ids)):
                out = self.use({"op": "trash", "ids": ids})
                self.assertEqual((out["ok"], out["why"]), (False, "bad_ids"))
        self.assertEqual(trash_calls(self.transport), [])

    def test_per_run_change_cap_counts_trash_with_other_changes(self):
        for i in range(4, 8):
            self.transport.add("x%d" % i, subject="Offer %d" % i, labels=("INBOX",))
        self.read_inbox()  # grant cap = 4
        self.assertTrue(self.use({"op": "archive", "ids": ["m1", "m2"]})["ok"])
        self.assertTrue(self.use({"op": "trash", "ids": ["m3", "x4"]})["ok"])
        out = self.use({"op": "trash", "ids": ["x5"]})
        self.assertEqual((out["ok"], out["why"]), (False, "change_cap_reached"))
        self.assertNotIn(("trash", "x5"), self.transport.calls)
        out = self.use({"op": "archive", "ids": ["x6"]})
        self.assertEqual((out["ok"], out["why"]), (False, "change_cap_reached"), "trash counted toward the cap")

    def test_mail_area_off_refuses(self):
        self.read_inbox()
        autonomy.set_level(self.conn, self.log, "mail", "off", "cj_gui")
        out = self.use({"op": "trash", "ids": ["m1"]})
        self.assertEqual((out["ok"], out["why"]), (False, "autonomy_off:mail"))
        self.assertEqual(trash_calls(self.transport), [])
        self.assertEqual(self.cards(), 0)

    def test_agents_area_off_mid_run_leaves_mail_untouched(self):
        # plan audit r7 L5: an in-flight run cannot trash once CJ turns the Agents area Off
        self.read_inbox()
        autonomy.set_level(self.conn, self.log, "agents", "off", "cj_gui")
        out = self.use({"op": "trash", "ids": ["m1"]})
        self.assertEqual(trash_calls(self.transport), [], out)
        self.assertNotIn("TRASH", self.transport.messages["m1"]["labels"])

    def test_paused_agent_refuses(self):
        self.read_inbox()
        agents.pause_by_code(self.conn, self.log, "spamfilter", "test_pause")
        out = self.use({"op": "trash", "ids": ["m1"]})
        self.assertEqual((out["ok"], out["why"]), (False, "paused"))
        self.assertEqual(trash_calls(self.transport), [])

    def test_stop_requested_refuses(self):
        self.read_inbox()
        self.ctx.should_stop = lambda: True
        out = self.use({"op": "trash", "ids": ["m1"]})
        self.assertEqual((out["ok"], out["why"]), (False, "stopped"))
        self.assertEqual(trash_calls(self.transport), [])

    def test_grant_without_trash_refuses(self):
        grants.revoke(self.conn, self.log, "spamfilter", "gmail", "cj_gui")
        self.give_mail(["search", "archive"], labels=())
        self.read_inbox()
        out = self.use({"op": "trash", "ids": ["m1"]})
        self.assertEqual((out["ok"], out["why"]), (False, "outside_scope"))
        self.assertEqual(trash_calls(self.transport), [])

    def test_switch_turned_off_mid_batch_stops_the_rest(self):
        self.read_inbox()
        real = self.transport.trash

        def trash_then_off(ident):
            real(ident)
            self.switch(False)
        self.transport.trash = trash_then_off
        out = self.use({"op": "trash", "ids": ["m1", "m3"]})
        self.assertEqual([r["status"] for r in out["result"]["results"]], ["trashed", "not_started"])
        self.assertNotIn("TRASH", self.transport.messages["m3"]["labels"])

    def test_a_trash_that_raises_is_uncertain_and_never_retried(self):
        self.read_inbox()
        calls = []

        def broken(ident):
            calls.append(ident)
            raise OSError("network dropped after dispatch")
        self.transport.trash = broken
        out = self.use({"op": "trash", "ids": ["m1"]})
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["result"]["uncertain_ids"], ["m1"])
        self.assertIn("NOT confirmed", out["result"]["note"])
        self.assertEqual(calls, ["m1"], "tried once, never retried")

    def test_mark_spam_and_propose_stay_cards(self):
        self.read_inbox()
        out = self.use({"op": "mark_spam", "ids": ["m1"]})
        self.assertTrue(out["ok"], out)
        self.assertIn("CJ must confirm", out["result"]["note"])
        out = self.use({"op": "propose", "entries": [{"id": "m3", "action": "trash"}]})
        self.assertTrue(out["ok"], out)
        self.assertIn("CJ must confirm", out["result"]["note"])
        self.assertEqual(trash_calls(self.transport), [])
        self.assertEqual([c for c in self.transport.calls if c[0] == "modify"], [])
        self.assertEqual(self.cards(), 2)

    def test_fixed_sweep_and_preview_never_trash_directly(self):
        self.read_inbox()
        for flag in ("fixed_sweep", "sweep_preview"):
            with self.subTest(flag=flag):
                setattr(self.ctx, flag, True)
                out = self.use({"op": "trash", "ids": ["m1"]})
                setattr(self.ctx, flag, False)
                self.assertTrue(out["ok"], out)
                self.assertIn("CJ must confirm", out["result"]["note"])
        self.assertEqual(trash_calls(self.transport), [])



class AuditL7(TrashCase):
    """Plan audit r1 L7: cap (above), never Starred/Important, not the fixed sweep (above), not in child or delegated
    runs, not after web or MCP text; mail text the agent read is fine."""

    def setUp(self):
        super().setUp()
        self.switch(True)
        self.transport.add("s1", subject="Starred one", labels=("INBOX", "STARRED"))
        self.transport.add("i1", subject="Important one", labels=("INBOX", "IMPORTANT"))
        self.scope = {"ops": ["search", "trash"]}

    def direct(self, args):
        try:
            return agent_tools.gmail(self.ctx, "spamfilter", self.scope, args)
        except agent_tools.ToolRefused as ex:
            return ex

    def test_starred_or_important_seen_in_the_run_is_refused(self):
        self.read_inbox()
        for ident in ("s1", "i1"):
            with self.subTest(ident=ident):
                out = self.use({"op": "trash", "ids": ["m1", ident]})
                self.assertEqual((out["ok"], out["why"]), (False, "starred_or_important"))
        self.assertEqual(trash_calls(self.transport), [])
        self.assertEqual(self.history(), [])

    def test_starred_after_the_read_is_left_alone(self):
        self.read_inbox()
        self.transport.messages["m3"]["labels"].append("STARRED")  # CJ starred it while the agent ran
        out = self.use({"op": "trash", "ids": ["m1", "m3"]})
        self.assertTrue(out["ok"], out)
        self.assertEqual([r["status"] for r in out["result"]["results"]], ["trashed", "protected"])
        self.assertEqual(out["result"]["protected_ids"], ["m3"])
        self.assertNotIn("uncertain_ids", out["result"])
        self.assertEqual(trash_calls(self.transport), [("trash", "m1")])
        self.assertNotIn("TRASH", self.transport.messages["m3"]["labels"])

    def test_child_and_delegated_runs_are_refused(self):
        self.read_inbox()
        for attr, value in (("parent_ctx", object()), ("delegation_task", 7)):
            with self.subTest(attr=attr):
                setattr(self.ctx, attr, value)
                out = self.direct({"op": "trash", "ids": ["m1"]})
                setattr(self.ctx, attr, None)
                self.assertIsInstance(out, agent_tools.ToolRefused)
                self.assertEqual(out.code, "trash_alone_not_in_child_runs")
        self.assertEqual(trash_calls(self.transport), [])

    def test_child_run_with_the_switch_off_keeps_today_card_path(self):
        self.switch(False)
        self.read_inbox()
        self.ctx.delegation_task = 7
        out = self.direct({"op": "trash", "ids": ["m1"]})
        self.assertNotIsInstance(out, agent_tools.ToolRefused)
        self.assertIn("CJ must confirm", out["note"])

    def test_after_web_or_mcp_text_it_is_refused(self):
        self.read_inbox()
        for how in ("untrusted_web", "public_tag"):
            with self.subTest(how=how):
                if how == "untrusted_web":
                    self.ctx.untrusted_web = True  # what a web fetch and an MCP result set (mcp_registry.call)
                else:
                    self.ctx.tagged.append("public")
                out = self.use({"op": "trash", "ids": ["m1"]})
                self.assertEqual((out["ok"], out["why"]), (False, "untrusted_web_cannot_authorize_action"))
                out = self.direct({"op": "trash", "ids": ["m1"]})
                self.assertIsInstance(out, agent_tools.ToolRefused)
                self.ctx.untrusted_web = False
                self.ctx.tagged[:] = [t for t in self.ctx.tagged if t != "public"]
        self.assertEqual(trash_calls(self.transport), [])

    def test_mail_text_the_agent_read_is_fine(self):
        self.read_inbox()
        self.assertTrue(self.ctx.untrusted_mail)
        out = self.use({"op": "trash", "ids": ["m1"]})
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["result"]["results"][0]["status"], "trashed")


class AuditR2L11(TrashCase):
    """Plan audit r2 L11: trash alone skips what the spam path protects (agent_tools.SPAM_PROTECTED, i.e. the classify()
    keep-signals important / receipt / reply_needed / keep), judged fresh from Gmail at trash time."""

    def setUp(self):
        super().setUp()
        self.switch(True)
        self.transport.add("r1", sender="Shop <orders@shop.example.test>", subject="Your receipt for order 1234",
                           labels=("INBOX",))
        self.transport.add("p1", sender="Friend <friend@example.test>", subject="Lunch tomorrow?",
                           labels=("INBOX", "UNREAD", "CATEGORY_PERSONAL"))  # reply_needed
        self.transport.add("ok1", sender="Promo <promo@ads.example.test>", subject="Big sale",
                           labels=("INBOX", "CATEGORY_PROMOTIONS"))

    def test_same_names_as_the_spam_path(self):
        from jarvis_engine import gmail_triage
        self.assertEqual(gmail_triage.TRASH_PROTECTED_CLASSES, frozenset(agent_tools.SPAM_PROTECTED))

    def test_receipt_and_reply_needed_are_left_alone(self):
        self.read_inbox()
        out = self.use({"op": "trash", "ids": ["r1", "p1", "ok1"]})
        self.assertTrue(out["ok"], out)
        self.assertEqual({r["id"]: r["status"] for r in out["result"]["results"]},
                         {"r1": "protected", "p1": "protected", "ok1": "trashed"})
        self.assertEqual(trash_calls(self.transport), [("trash", "ok1")])
        self.assertNotIn("uncertain_ids", out["result"])

    def test_sender_allow_rule_makes_it_important_and_protected(self):
        self.read_inbox()
        with mock.patch("jarvis_engine.gmail_triage.classify", wraps=__import__(
                "jarvis_engine.gmail_triage", fromlist=["classify"]).classify) as spy:
            real = spy._mock_wraps
            spy.side_effect = lambda message, rules=None: real(message, {"allowlist": ["promo@ads.example.test"]})
            out = self.use({"op": "trash", "ids": ["ok1"]})
        self.assertEqual(out["result"]["results"][0]["status"], "protected")
        self.assertEqual(trash_calls(self.transport), [])

    def test_classified_fresh_at_trash_time(self):
        self.read_inbox()
        self.transport.messages["ok1"]["subject"] = "Invoice attached"  # became a receipt after the read
        out = self.use({"op": "trash", "ids": ["ok1"]})
        self.assertEqual(out["result"]["results"][0]["status"], "protected")
        self.assertEqual(trash_calls(self.transport), [])


class NoDeletePath(TrashCase):
    def setUp(self):
        super().setUp()
        self.switch(True)

    def test_no_delete_op_exists(self):
        self.read_inbox()
        for op in ("empty_trash", "delete", "delete_forever", "batch_delete", "batchDelete", "permanent_delete"):
            with self.subTest(op=op):
                out = self.use({"op": op, "ids": ["m1"]})
                self.assertEqual((out["ok"], out["why"]), (False, "bad_op"))
        self.assertTrue(self.use({"op": "trash", "ids": ["m1"]})["ok"])
        self.assert_no_delete()

    def test_permanent_delete_stays_always_gated(self):
        self.assertIn("permanent_delete", permissions.ALWAYS_GATED)
        for path in ("approval", "calendar", "mcp"):
            with self.subTest(path=path):
                self.assertFalse(permissions.check(self.conn, path, "permanent_delete", actor="core"))
        self.assertFalse(permissions.check(self.conn, "gmail", "permanent_delete", actor="core"))
        self.assertFalse(permissions.check(self.conn, "agent_tool", "tool:permanent_delete", actor="core"))

    def test_the_trash_path_and_transport_hold_no_delete_call(self):
        transport = (ROOT / "20_SRC" / "jarvis_engine" / "gmail_api_transport.py").read_text(encoding="utf-8")
        self.assertNotIn("batchDelete", transport)
        self.assertNotRegex(transport, r"messages\(\)\s*\.\s*delete\(")
        self.assertNotRegex(transport, r"threads\(\)\s*\.\s*delete\(")
        import inspect
        from jarvis_engine import gmail_triage
        src = inspect.getsource(gmail_triage.Triage.trash_agent)
        self.assertEqual(set(re.findall(r"self\.transport\.(\w+)\(", src)), {"get", "trash"},
                         "the direct trash path calls only get and trash on Gmail")


class DashboardText(unittest.TestCase):
    def test_gmail_review_undo_says_30_days(self):
        js = (ROOT / "20_SRC" / "jarvis_gui" / "static" / "settings.js").read_text(encoding="utf-8")
        self.assertTrue("Gmail empties Trash after 30 days, so Undo works for 30 days" in js)

    def test_run_report_names_trash_moves(self):
        class Tools:
            mail_seen, mail_proposals, mail_notices, mail_names = {}, [], [], {}
            mail_changes = [{"operation_id": "op1", "op": "trash", "label": None,
                             "results": [{"id": "m1", "status": "trashed"}]}]
        text = agents.mail_report(Tools)
        self.assertIn("Gmail Trash", text)
        self.assertIn("30 days", text)
        self.assertNotIn("moved to Spam or Trash.", text)


if __name__ == "__main__":
    unittest.main()
