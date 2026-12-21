"""v1.1.26 (D128) = "Functional Jarvis" Section 1, mail actually moves. Test-first: every test here fails on the
v1.1.25 code commit 6fb4226 (or errors there on a name that does not exist yet) and passes after the build.
Imports of new names are inside the tests, so each test fails on its own on the old commit.

Item 1 (deferred v1.1.25 audit LOW): a Gmail API 401 joins the auth-failure streak and scheduled Gmail attempts
  (agent schedule and event loop) pause until an auth check passes (Settings Test, or a reconnect).
Item 2: spam-filter moves ONLY high-confidence spam to Gmail Spam (add SPAM, remove INBOX) through the D118 fixed
  sweep. The judge answers spam / not_spam / unsure with a confidence; unsure is never touched; the per-run cap and
  the breaker stay, and the breaker counts only high-confidence spam.
Item 3: exact undo: the full label set of each message is journaled BEFORE the move; Undo restores exactly that set,
  per message, per batch and per run; the run report reads the journal.
Item 4: send-card readiness for CJ's real send test: the path is checked end to end up to the click; nothing is sent.
Item 5: the move-to-Spam grant lives in the central permission check (permissions.py): only spam-filter, only
  add SPAM + remove INBOX; other agents and other labels are refused; Trash and delete are impossible on this path.
"""
import datetime as dt
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_gmail_workflows as tgw  # noqa: E402  (FakeTransport)
import test_v1122_fixround as base  # noqa: E402  (SpamBase, R, SPAMMY, REAL)
from jarvis_engine import (actionlog, agent_tools, agents, agent_work, db, event_loop, grants, notifications,  # noqa: E402
                           permissions, task_record as tr)
from jarvis_engine.gmail_triage import Triage  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
ACCOUNT = "a" * 32
NOW = dt.datetime(2026, 11, 21, 20, 0, tzinfo=dt.timezone.utc)  # 15:00 EST: outside the default quiet hours
SPAM_OPS = ["classify", "label", "mark_spam", "move_spam", "read", "search", "status"]


def verdict(v, c):
    return base.R(json.dumps({"verdict": v, "confidence": c}))


def judge_for(verdicts, default=("not_spam", 0.95), calls=None):
    """A fake model for the fixed sweep: one SPAM CHECK call per message; `verdicts` maps id -> (verdict, confidence)
    or a raw reply string."""
    def model(lane, prompt, **kw):
        system = kw.get("system") or ""
        assert system.startswith("SPAM CHECK."), "only the spam judge may be called in a fixed sweep"
        row = json.loads(prompt.splitlines()[-1])
        if calls is not None:
            calls.append(row["id"])
        v = verdicts.get(row["id"], default)
        return base.R(v) if isinstance(v, str) else verdict(*v)
    return model


# ================================================================ item 1: API 401 pauses scheduled Gmail attempts
class Item1Pause(base.SpamBase):
    def setUp(self):
        super().setUp()
        from jarvis_engine import gmail_auth
        self.ga = gmail_auth
        self.template("spam-filter")
        agents.edit(self.conn, self.log, self.ah, "spam-filter",
                    {"schedule": {"kind": "interval", "minutes": 15, "task": "Filter spam from my inbox"}}, "cj_gui")
        agents.create(self.conn, self.log, self.ah, {"name": "note-maker", "purpose": "Write a short note"}, "cj_gui")
        grants.give(self.conn, self.log, "note-maker", "use_ai", {}, "cj_gui")
        agents.edit(self.conn, self.log, self.ah, "note-maker",
                    {"schedule": {"kind": "interval", "minutes": 15, "task": "Write a note"}}, "cj_gui")
        self.conn.commit()

    def scheduled(self, name):
        return self.conn.execute("SELECT COUNT(*) FROM agent_task WHERE agent=? AND source='schedule'", (name,)).fetchone()[0]

    def api_401(self):
        self.ga.record_failure(self.conn, self.account, "", "api_401")

    def test_an_api_401_pauses_the_scheduled_gmail_agent_only(self):
        self.api_401()
        self.assertTrue(self.ga.scheduled_paused(self.conn, self.account))
        agent_work.schedule(self.core, NOW)
        self.assertEqual(self.scheduled("spam-filter"), 0, "no scheduled Gmail attempt while auth is failed")
        self.assertEqual(self.scheduled("note-maker"), 1, "an agent without Gmail still runs on schedule")

    def test_without_a_failure_the_gmail_agent_is_scheduled(self):
        agent_work.schedule(self.core, NOW)
        self.assertEqual(self.scheduled("spam-filter"), 1)

    def test_a_token_refusal_pauses_too(self):
        self.ga.record_failure(self.conn, self.account, "f" * 16, "token_refused")
        agent_work.schedule(self.core, NOW)
        self.assertEqual(self.scheduled("spam-filter"), 0)

    def test_an_auth_check_that_passes_lifts_the_pause(self):
        self.api_401()
        self.ga.record_success(self.conn, self.account)  # Settings -> Gmail -> Test (or any CJ Gmail call) worked
        self.assertFalse(self.ga.scheduled_paused(self.conn, self.account))
        agent_work.schedule(self.core, NOW)
        self.assertEqual(self.scheduled("spam-filter"), 1)

    def test_a_reconnect_lifts_the_pause_and_the_alert_clears_on_the_next_success(self):
        self.api_401()
        self.assertTrue(self.ga.reconnected(self.conn, self.account))
        self.assertFalse(self.ga.scheduled_paused(self.conn, self.account), "a new saved token is tried normally")
        self.assertEqual(self.ga.status(self.conn)[self.account]["state"], "failed", "the alert stays until it works")
        self.ga.record_success(self.conn, self.account)
        states = [r[0] for r in self.conn.execute("SELECT source_state FROM notification WHERE source=?",
                                                  (self.ga.SOURCE,))]
        self.assertEqual(states, ["resolved"])

    def test_a_new_failure_after_a_reconnect_pauses_again_in_the_same_streak(self):
        self.api_401()
        self.ga.reconnected(self.conn, self.account)
        self.api_401()
        self.assertTrue(self.ga.scheduled_paused(self.conn, self.account))
        alerts = [r for r in self.conn.execute("SELECT source_state FROM notification WHERE source=?", (self.ga.SOURCE,))]
        self.assertEqual(len(alerts), 1, "still one notice for the streak (existing alert behavior unchanged)")

    def test_the_event_loop_does_not_start_a_gmail_agent_while_paused(self):
        self.api_401()
        rule = {"id": 1, "agent": "spam-filter", "task_text": "Filter spam", "max_per_day": 5}
        self.assertEqual(event_loop._start(self.conn, self.log, rule, NOW), "refused_gmail_auth")
        self.assertEqual(self.scheduled("spam-filter"), 0)

    def test_status_shows_the_pause(self):
        self.api_401()
        self.assertTrue(self.ga.status(self.conn)[self.account]["paused"])

    def test_the_transport_names_an_api_401(self):
        import test_v1125 as t25
        from jarvis_engine import gmail_oauth
        from jarvis_engine.gmail_api_transport import SCOPE
        vault = gmail_oauth.GmailVault(t25.tgp.MemoryCredentials())
        vault.set_client_secret(ACCOUNT, "client-secret-fixture")
        vault.put(ACCOUNT, {"access_token": "live", "refresh_token": t25.REFRESH, "scope": SCOPE,
                            "expires_at": 9999999999})
        w = t25.Watch()
        t = gmail_oauth.GmailRestTransport(ACCOUNT, "fixture.apps.googleusercontent.com", vault, t25.Google(api=401))
        t.auth_watch = w
        with self.assertRaises(gmail_oauth.OAuthAuthFailed):
            t.identity()
        self.assertEqual(w.events, [("failed", "", "api_401")])


class Item1Reconnect(unittest.TestCase):
    def test_finishing_a_gmail_connect_lifts_the_pause(self):
        src = (REPO / "20_SRC" / "jarvis_engine" / "accounts.py").read_text(encoding="utf-8")
        self.assertIn("gmail_auth.reconnected(", src, "accounts.finish tells gmail_auth about the new Gmail token")


# ================================================================ item 2: high-confidence spam moves to Spam
class Item2Judge(unittest.TestCase):
    def test_the_sweep_verdict_parser(self):
        p = agent_tools.sweep_verdict
        self.assertEqual(p('{"verdict": "spam", "confidence": 0.97}'), ("spam", 0.97))
        self.assertEqual(p('VERDICT {"verdict": "not_spam", "confidence": 0.8}'), ("not_spam", 0.8))
        self.assertEqual(p('{"verdict": "unsure", "confidence": 0.99}'), ("unsure", 0.99))
        self.assertEqual(p('{"verdict": "spam", "confidence": 95}'), ("spam", 0.95), "a percent is read as a share")
        self.assertEqual(p("KEEP"), ("not_spam", None))
        self.assertEqual(p("JUNK"), ("spam", None), "the old reply carries no confidence")
        for bad in ("", "maybe", '{"verdict": "ham"}', '{"verdict": "spam", "confidence": "high"}',
                    '{"verdict": "spam", "confidence": 1.5e9}', '{"verdict": "spam", "confidence": true}'):
            with self.subTest(bad=bad):
                self.assertIsNone(p(bad))

    def test_high_confidence_means_spam_at_or_above_the_threshold(self):
        hc = agent_tools.high_confidence_spam
        self.assertTrue(hc(("spam", 0.9), 0.9))
        self.assertTrue(hc(("spam", 0.99), 0.9))
        self.assertFalse(hc(("spam", 0.89), 0.9))
        self.assertFalse(hc(("spam", None), 0.9))
        self.assertFalse(hc(("unsure", 1.0), 0.9), "unsure is never acted on, whatever its confidence")
        self.assertFalse(hc(("not_spam", 1.0), 0.9))
        self.assertGreaterEqual(agent_tools.MOVE_MIN_CONFIDENCE, 0.9)


class Item2Move(base.SpamBase):
    def moved(self):
        return sorted(i for i, m in self.transport.messages.items() if "SPAM" in m["labels"])

    def touched(self):
        return sorted({c[1] for c in self.transport.calls if c[0] == "modify"})

    def sweep(self, verdicts, spam=2, task="Filter spam from my inbox", default=("not_spam", 0.95), **scope):
        self.inbox(spam=spam)
        self.spam_filter(**dict({"ops": SPAM_OPS}, **scope))
        return self.run_named("spam-filter", task, judge_for(verdicts, default))

    def test_only_high_confidence_spam_moves_and_unsure_is_never_touched(self):
        tid, result = self.sweep({"s0": ("spam", 0.97), "s1": ("spam", 0.6), "p0": ("unsure", 0.99)})
        self.assertEqual(result["state"], "done", result)
        self.assertEqual(self.moved(), ["s0"])
        self.assertEqual(self.touched(), ["s0"], "low-confidence spam and unsure mail get no change at all")
        m = self.transport.messages["s0"]["labels"]
        self.assertNotIn("INBOX", m)
        self.assertIn("SPAM", m)
        moves = [c for c in self.transport.calls if c[0] == "modify" and "SPAM" in c[2]]
        self.assertEqual(moves, [("modify", "s0", ("SPAM",), ("INBOX",))], "exactly add SPAM, remove INBOX")
        rows = tr.steps(self.conn, tid)
        self.assertEqual([r["op"] for r in rows], ["search", "classify", "label", "move_spam"])

    def test_the_old_keep_junk_reply_moves_nothing(self):
        _, result = self.sweep({"s0": "JUNK", "s1": "JUNK"}, default="KEEP")
        self.assertEqual(result["state"], "done", result)
        self.assertEqual(self.touched(), [], "JUNK without a confidence is not high-confidence spam")

    def test_without_the_grant_op_nothing_moves_label_only_stays(self):
        self.inbox()
        self.spam_filter()  # the shipped label-only grant (no move_spam)
        _, result = self.run_named("spam-filter", "Filter spam from my inbox", judge_for({"s0": ("spam", 0.99)}))
        self.assertEqual(result["state"], "done", result)
        self.assertEqual(self.moved(), [])
        self.assertEqual(self.touched(), ["s0"], "labelled JARVIS/Spam only")

    def test_the_breaker_counts_only_high_confidence_spam(self):
        # 6 spammy of 14 read would trip the 30% breaker; only one is high-confidence, so it does not trip
        v = {"s%d" % i: ("spam", 0.5) for i in range(6)}
        v["s0"] = ("spam", 0.95)
        _, result = self.sweep(v, spam=6)
        self.assertEqual(result["state"], "done", result)
        self.assertEqual(self.moved(), ["s0"])
        self.assertFalse(agents.stopped(self.conn, "spam-filter"))

    def test_the_breaker_still_trips_on_high_confidence_spam(self):
        _, result = self.sweep({"s%d" % i: ("spam", 0.99) for i in range(6)}, spam=6)
        self.assertEqual(result["state"], "refused", result)  # the breaker's existing outcome (v1.1.22)
        self.assertIn("spam_breaker", result["why"] or "")
        self.assertEqual(self.touched(), [], "a tripped breaker changes nothing")

    def test_the_per_run_cap_still_holds(self):
        _, result = self.sweep({"s0": ("spam", 0.99), "s1": ("spam", 0.99), "s2": ("spam", 0.99)}, spam=3,
                               max_changes_per_run=2, breaker_pct=100)
        self.assertEqual(result["state"], "failed", result)
        self.assertEqual(result["why"], "change_cap_reached")
        self.assertEqual(self.touched(), [])

    def test_preview_moves_nothing_and_says_what_would_move(self):
        tid, result = self.sweep({"s0": ("spam", 0.99)}, task="Test without acting")
        self.assertEqual(result["state"], "done", result)
        self.assertEqual(self.touched(), [])
        text = self.ah.read(self.ah.folder("spam-filter", "output"), result["result"], 8192)
        self.assertIn("move to Gmail Spam", text)

    def test_a_move_without_confirmation_fails_the_task(self):
        self.transport.modify = lambda *a, **kw: None  # Gmail answers, but the read-back shows no change
        _, result = self.sweep({"s0": ("spam", 0.99)}, ops=["classify", "move_spam", "read", "search", "status",
                                                             "label"])
        self.assertEqual(result["state"], "failed", result)
        self.assertEqual(result["why"], "uncertain_tool_completion")

    def test_the_report_reads_the_journal_and_names_the_move(self):
        tid, result = self.sweep({"s0": ("spam", 0.99)})
        text = self.ah.read(self.ah.folder("spam-filter", "output"), result["result"], 16384)
        self.assertIn("from the account journal", text)
        self.assertIn("move_spam", text)
        self.assertIn("s0 | Prize Desk", text)
        self.assertNotIn("Nothing was deleted, sent or moved to Spam", text, "the report must not deny the move")
        self.assertIn("moved to Gmail Spam", text)


# ================================================================ item 3: exact undo from the journal
class Item3ExactUndo(unittest.TestCase):
    def setUp(self):
        self.t = tgw.FakeTransport()
        self.t.labels.append({"id": "Label_9", "name": "Projects", "type": "user"})
        self.t.add("s0", labels=("INBOX", "UNREAD", "CATEGORY_PROMOTIONS", "Label_9"))
        self.t.add("s1", labels=("INBOX", "CATEGORY_PROMOTIONS"))
        self.t.add("s2", labels=("INBOX", "UNREAD", "CATEGORY_SOCIAL"))
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.path = str(Path(self.dir.name) / "journal.sqlite")
        self.tri = self.open()

    def open(self):
        tri = Triage(self.t, journal_path=self.path)
        self.addCleanup(tri.close)
        return tri

    def labels(self, ident):
        return set(self.t.messages[ident]["labels"])

    def move(self, ids, task=7):
        return self.tri.apply_agent(self.t.account, "spam-filter", "move_spam", ids, task=task, verify=True)

    def test_the_full_label_set_is_journaled_before_the_move(self):
        seen = {}
        real = self.t.modify

        def modify(ident, add=(), remove=()):
            journal = Triage(self.t, journal_path=self.path)  # a second reader: what is on disk right now
            try:
                rec = [r for r in journal.operations.values() if r.get("op") == "move_spam"][0]
                seen[ident] = [r.get("labels_before") for r in rec["results"] if r["id"] == ident][0]
            finally:
                journal.close()
            return real(ident, add, remove)
        self.t.modify = modify
        self.move(["s0"])
        self.assertEqual(set(seen["s0"]), {"INBOX", "UNREAD", "CATEGORY_PROMOTIONS", "Label_9"})

    def test_undo_restores_exactly_the_journaled_set_not_just_inbox(self):
        before = self.labels("s0")
        op = self.move(["s0"])
        self.assertEqual(op["results"][0]["status"], "moved_spam")
        # Gmail may drop other labels when a message enters Spam; the undo must bring them back
        self.t.messages["s0"]["labels"] = ["SPAM"]
        undone = self.tri.untrash_operation(self.t.account, op["operation_id"], op["proposal_digest"])
        self.assertEqual(undone["results"][0]["status"], "reverted")
        self.assertEqual(self.labels("s0"), before)

    def test_undo_survives_a_restart(self):
        before = self.labels("s1")
        op = self.move(["s1"])
        self.tri.close()
        again = self.open()
        again.untrash_operation(self.t.account, op["operation_id"], op["proposal_digest"])
        self.assertEqual(self.labels("s1"), before)

    def test_undo_one_message_of_a_move(self):
        b0, b1 = self.labels("s0"), self.labels("s1")
        op = self.move(["s0", "s1"])
        self.tri.untrash_operation(self.t.account, op["operation_id"], op["proposal_digest"], only_ids=["s1"])
        self.assertEqual(self.labels("s1"), b1)
        self.assertIn("SPAM", self.labels("s0"))
        self.assertNotEqual(self.labels("s0"), b0)

    def test_undo_a_whole_run_restores_every_batch_of_that_run_only(self):
        before = {i: self.labels(i) for i in ("s0", "s1", "s2")}
        label_id = self.tri._label_id("JARVIS/Spam")
        self.tri.apply_agent(self.t.account, "spam-filter", "label", ["s0", "s1"], label="JARVIS/Spam", task=7)
        self.move(["s0", "s1"], task=7)
        self.move(["s2"], task=8)
        out = self.tri.undo_task(self.t.account, "spam-filter", 7)
        self.assertEqual(len(out), 2, "both batches of run 7")
        self.assertEqual(self.labels("s0"), before["s0"])
        self.assertEqual(self.labels("s1"), before["s1"])
        self.assertNotIn(label_id, self.labels("s0"))
        self.assertIn("SPAM", self.labels("s2"), "run 8 is untouched")
        with self.assertRaises(ValueError):
            self.tri.undo_task(self.t.account, "spam-filter", 99)

    def test_undo_never_adds_trash_even_from_a_damaged_journal_row(self):
        op = self.move(["s0"])
        rec = self.tri.operations[op["proposal_id"]]
        rec["results"][0]["labels_before"] = ["INBOX", "TRASH"]
        moved = self.labels("s0")
        out = self.tri.untrash_operation(self.t.account, op["operation_id"], op["proposal_digest"])
        self.assertNotIn("TRASH", self.labels("s0"))
        # v1.1.26 r2 (audit finding 2): a damaged row fails closed: no Gmail change at all (was: plain reversal)
        self.assertEqual(self.labels("s0"), moved)
        self.assertEqual(out["results"][0]["status"], "undo_refused")

    def test_an_already_moved_message_is_not_moved_again(self):
        self.t.messages["s0"]["labels"] = ["SPAM"]
        op = self.move(["s0"])
        self.assertEqual(op["results"][0]["status"], "already")
        self.assertEqual([c for c in self.t.calls if c[0] == "modify"], [])

    def test_an_interrupted_move_reconciles_from_gmail(self):
        def boom(*a, **kw):
            raise TimeoutError("fixture")
        real = self.t.modify
        self.t.modify = boom
        op = self.move(["s0"])
        self.assertEqual(op["results"][0]["status"], "uncertain")
        real("s0", add=["SPAM"], remove=["INBOX"])  # it reached Gmail after all
        self.t.modify = real
        settled = self.tri.reconcile_pending()
        self.assertEqual(settled[0]["results"][0]["status"], "moved_spam_reconciled")


class Item3Dashboard(unittest.TestCase):
    def test_gmail_review_offers_undo_for_moves_and_for_a_whole_run(self):
        js = (REPO / "20_SRC" / "jarvis_gui" / "static" / "settings.js").read_text(encoding="utf-8")
        self.assertIn("'moved_spam'", js)
        self.assertIn("'moved_spam_reconciled'", js)
        self.assertIn("undo_run", js)
        self.assertIn("Undo this whole run", js)

    def test_the_undo_run_route(self):
        from jarvis_gui import runtime as gui_runtime
        import test_v1125 as t25
        with t25.temp_home() as (b, home, vols):
            view = gui_runtime.RuntimeView(home, b, vols)
            self.addCleanup(view.close)
            t = tgw.FakeTransport()
            t.add("s0", labels=("INBOX", "UNREAD"))
            tri = Triage(t, journal_path=":memory:")
            view._gmail_connector = SimpleNamespace(triage=lambda ident: tri, close=lambda: None)
            tri.close = lambda: None
            tri.apply_agent(t.account, "spam-filter", "move_spam", ["s0"], task=5, verify=True)
            out = view.gmail_action({"action": "undo_run", "account_id": ACCOUNT, "agent": "spam-filter", "task_id": 5})
            self.assertTrue(out["ok"])
            self.assertEqual(set(t.messages["s0"]["labels"]), {"INBOX", "UNREAD"})
            for bad in ({"action": "undo_run", "account_id": ACCOUNT, "agent": "spam-filter"},
                        {"action": "undo_run", "account_id": ACCOUNT, "agent": "spam-filter", "task_id": "5"},
                        {"action": "undo_run", "account_id": ACCOUNT, "agent": "spam-filter", "task_id": 5, "x": 1}):
                with self.subTest(bad=bad), self.assertRaises(gui_runtime.RuntimeRefused):
                    view.gmail_action(bad)


# ================================================================ item 4: send-card readiness, up to the click
class Item4SendCardReady(base.PlannedTemplates):
    TASK = ('Draft a new email to cj@example.test with the subject "Jarvis v1.1.26 send test" and the body '
            '"Real send test from CJ.", then propose that draft for sending. Send-card check.')

    def setUp(self):
        super().setUp()
        from jarvis_gui import runtime as gui_runtime
        self.gui = gui_runtime
        grants.give(self.conn, self.log, "mail-reader", "gmail", {"ops": ["draft", "propose_send"]}, "cj_gui")
        self.view = gui_runtime.RuntimeView(self.home, self.base, self.vols)
        self.addCleanup(self.view.close)
        self.view._send_gmail_access = self.access

    def sends(self):
        return [c for c in self.transport.calls if c[0] == "send_draft"]

    def model(self, lane, prompt, **kw):
        self.assertNotIn("PLANNING.", kw["system"])
        return base.R(json.dumps({"to": ["cj@example.test"], "subject": "Jarvis v1.1.26 send test",
                                  "body": "Real send test from CJ."}))

    def test_cj_can_send_a_card_to_his_own_address_up_to_the_click(self):
        tid, result = self.run_named("mail-reader", self.TASK, self.model)
        self.assertEqual(result["state"], "done", result)
        self.assertEqual(self.sends(), [], "the run sends nothing")
        card = self.view.send_cards()["cards"][0]
        self.assertEqual(card["state"], "pending")
        self.assertEqual(card["preview"]["to"], ["cj@example.test"], "CJ's own address, copied exactly")
        self.assertEqual((card["preview"]["subject"], card["preview"]["body"]),
                         ("Jarvis v1.1.26 send test", "Real send test from CJ."))
        self.assertRegex(card["digest"], r"^[0-9a-f]{64}$")
        self.assertGreater(card["expires"], card["created"])
        # the click itself: everything up to Gmail's send is real; the provider send is replaced by a recorder
        seen = []

        def confirm_send(svc, account, preview_id, digest, approval=None):
            seen.append((account, preview_id, digest, approval))
            return {"status": "sent", "sent_message_id": "fixture", "thread_id": "fixture", "operation_id": "fixture"}
        from jarvis_engine import gmail_workflows
        with mock.patch.object(gmail_workflows.GmailWorkflows, "confirm_send", confirm_send):
            with self.assertRaises(self.gui.RuntimeRefused):
                self.view.send_cards({"action": "confirm", "id": card["id"], "digest": "0" * 64})
            self.assertEqual(seen, [], "a wrong digest never reaches Gmail")
            done = self.view.send_cards({"action": "confirm", "id": card["id"], "digest": card["digest"]})
        self.assertEqual(done["card"]["state"], "sent")
        (account, ref, digest, approval), = seen
        self.assertEqual((ref, digest), (card["id"], card["digest"]))
        self.assertEqual((approval.kind, approval.actor, approval.ref, approval.digest),
                         ("send", "cj_gui", card["id"], card["digest"]))
        self.assertTrue(permissions.check(None, "gmail", "send", actor="cj_gui", approval=approval))
        self.assertEqual(self.sends(), [], "nothing was sent in this test")

    def test_the_dashboard_button_posts_exactly_what_the_route_accepts(self):
        js = (REPO / "20_SRC" / "jarvis_gui" / "static" / "approvals.js").read_text(encoding="utf-8")
        self.assertIn("action:'confirm'", js.replace('"', "'").replace(" ", ""))
        self.assertIn("digest", js)

    def test_a_scheduled_run_can_never_make_a_send_card(self):
        tid = agents.task_create(self.conn, self.log, "mail-reader", self.TASK, "schedule", "scheduler")
        with mock.patch("jarvis_engine.wrapper.call", self.model):
            agent_work.run_task(self.core, self.conn, agents.get_task(self.conn, tid))
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM send_proposal").fetchone()[0], 0)
        self.assertEqual(self.sends(), [])


# ================================================================ item 5: the grant in the central permission check
class Item5Permission(unittest.TestCase):
    CHANGE = {"add": ["SPAM"], "remove": ["INBOX"]}

    def check(self, agent="spam-filter", change=None, path="gmail", action="spam_move"):
        return permissions.check(None, path, action, actor="core", agent=agent,
                                 change=self.CHANGE if change is None else change)

    def test_spam_filter_may_move_exactly_inbox_to_spam(self):
        self.assertTrue(self.check())
        self.assertEqual(permissions.SPAM_MOVE_AGENTS, frozenset({"spam-filter"}))
        self.assertEqual(permissions.SPAM_MOVE_CHANGE, {"add": ("SPAM",), "remove": ("INBOX",)})

    def test_every_other_agent_is_refused(self):
        for agent in ("inbox-watcher", "mail-reader", "research-helper", "spam-filter2", "", None, "Spam-Filter"):
            with self.subTest(agent=agent):
                d = self.check(agent=agent)
                self.assertFalse(d)
                self.assertEqual(d.why, "permission_spam_move_scope")

    def test_every_other_label_change_is_refused(self):
        for change in ({"add": ["TRASH"], "remove": ["INBOX"]}, {"add": ["SPAM", "TRASH"], "remove": ["INBOX"]},
                       {"add": ["SPAM"], "remove": ["INBOX", "UNREAD"]}, {"add": ["SPAM"], "remove": []},
                       {"add": [], "remove": ["INBOX"]}, {"add": ["Label_9"], "remove": ["INBOX"]},
                       {"add": ["SPAM"], "remove": ["INBOX"], "delete": True}, {}, "SPAM", None):
            with self.subTest(change=change):
                d = permissions.check(None, "gmail", "spam_move", actor="core", agent="spam-filter", change=change)
                self.assertFalse(d)

    def test_the_move_is_not_on_any_other_path(self):
        for path in ("agent_tool", "chat_tool", "approval", "calendar", "gui", "subagent"):
            with self.subTest(path=path):
                self.assertFalse(self.check(path=path))

    def test_trash_and_delete_stay_always_gated(self):
        self.assertIn("permanent_delete", permissions.ALWAYS_GATED)
        self.assertFalse(permissions.check(None, "gmail", "permanent_delete", actor="core", agent="spam-filter",
                                           change=self.CHANGE))


class Item5Grant(base.SpamBase):
    def test_only_spam_filter_can_be_given_move_spam(self):
        self.template("spam-filter")
        self.template("inbox-watcher")
        g = grants.live(self.conn, "spam-filter", "gmail")[0]
        grants.give(self.conn, self.log, "spam-filter", "gmail", dict(g["scope"], ops=SPAM_OPS), "cj_gui")
        self.assertIn("move_spam", grants.live(self.conn, "spam-filter", "gmail")[0]["scope"]["ops"])
        for name in ("inbox-watcher", "mail-reader"):
            with self.subTest(name=name), self.assertRaises(grants.GrantRefused):
                grants.give(self.conn, self.log, name, "gmail",
                            {"ops": ["search", "classify", "move_spam"], "max_changes_per_run": 5}, "cj_gui")

    def test_a_smuggled_grant_row_is_still_refused_at_use(self):
        self.inbox()
        self.conn.execute("UPDATE agent_grant SET scope=? WHERE agent='mail-reader' AND tool='gmail' AND revoked_ts IS NULL",
                          (json.dumps({"ops": ["search", "classify", "move_spam"], "max_changes_per_run": 5}),))
        self.ctx.fixed_sweep = True
        self.ctx.mail_ids.add("s0")
        self.ctx.mail_flagged.add("s0")
        out = grants.use(self.ctx, "mail-reader", "gmail", {"op": "move_spam", "ids": ["s0"]})
        self.assertFalse(out["ok"])
        self.assertEqual(out["why"], "permission_spam_move_scope")
        self.assertEqual([c for c in self.transport.calls if c[0] == "modify"], [])

    def test_the_triage_refuses_another_agent_before_any_journal_or_effect(self):
        t = tgw.FakeTransport()
        t.add("s0")
        tri = Triage(t, journal_path=":memory:")
        self.addCleanup(tri.close)
        with self.assertRaises(ValueError):
            tri.apply_agent(t.account, "inbox-watcher", "move_spam", ["s0"], task=1)
        self.assertEqual(tri.operations, {})
        self.assertEqual([c for c in t.calls if c[0] == "modify"], [])

    def test_trash_and_delete_are_impossible_through_the_agent_path(self):
        t = tgw.FakeTransport()
        t.add("s0")
        tri = Triage(t, journal_path=":memory:")
        self.addCleanup(tri.close)
        for op in ("trash", "delete", "mark_spam", "move_trash"):
            with self.subTest(op=op), self.assertRaises(ValueError):
                tri.apply_agent(t.account, "spam-filter", op, ["s0"], task=1)
        self.assertNotIn("trash", agent_tools.SPAM_CHANGE_OPS)
        src = (REPO / "20_SRC" / "jarvis_engine" / "gmail_triage.py").read_text(encoding="utf-8")
        body = src.split("def apply_agent", 1)[1].split("\n    def ", 1)[0]
        self.assertNotIn(".trash(", body)
        self.assertNotIn("delete", body.replace("deleted", ""))
        self.assertNotIn("TRASH", body)

    def test_a_move_outside_the_fixed_sweep_is_refused(self):
        self.inbox()
        self.spam_filter(ops=SPAM_OPS)
        self.ctx.mail_ids.add("s0")
        self.ctx.mail_flagged.add("s0")
        out = grants.use(self.ctx, "spam-filter", "gmail", {"op": "move_spam", "ids": ["s0"]})
        self.assertFalse(out["ok"])
        self.assertEqual(out["why"], "fixed_sweep_only")
        self.assertTrue(tr.planned_mail_change("gmail", {"op": "move_spam"}), "D118: planned runs refuse it too")

    def test_the_shipped_template_does_not_turn_the_move_on(self):
        self.template("spam-filter")
        self.assertNotIn("move_spam", grants.live(self.conn, "spam-filter", "gmail")[0]["scope"]["ops"])

    def test_the_agent_card_has_the_move_switch(self):
        js = (REPO / "20_SRC" / "jarvis_gui" / "static" / "agent-console.js").read_text(encoding="utf-8")
        self.assertIn("Move high-confidence spam to Gmail Spam", js)
        self.assertIn("move_spam", js)


if __name__ == "__main__":
    unittest.main()
