"""v1.1.42 part C (D167 / D169): no second card for a rule, agent or task CJ asks for in chat (switch "chat_no_card").

- The server stores where each CJ chat message came from on its chat_message row (origin): 'pc' for the PC handler,
  'phone' for a phone send without the password, 'phone_verified' with the password on that request. Only the handler
  sets it; a body field never can.
- With the switch on, ONLY an agent draft or CJ's typed /rule may skip the card (plan audit M1: tasks and /research always
  keep it), and only when every CJ message in the conversation came from the PC or the phone with a fresh password, the
  conversation has had no mail, web, fetched, tool-returned or task-report text, memory is not marked, and an agent's grants
  are a subset of agents.propose_setup's fixed outputs plus AI use. The cardless path is the card's own chat.confirm; the
  reply says "Done." and offers Undo (rule removed, agent archived).
- Otherwise the card stays exactly as today.
Fakes only: temp data root, the fake local model, a loopback server; no network, no Gmail, no real model.
"""
import http.client
import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import remove_fixture, temp_home  # noqa: E402
import test_private_access as tpa  # noqa: E402
from test_sphere_chat import ChatCase  # noqa: E402
from jarvis_engine import (agent_management, agents, chat, chat_web, freedoms, grants, local,  # noqa: E402
                           mail_rules, research_desk)
from jarvis_gui import plain, runtime, server  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
AGENT = 'Here is a draft.\nDRAFT_AGENT {"name": "%s", "purpose": "Keeps my notes tidy", "instructions": "Sort them."}'


def origins(conn):
    return [r[0] for r in conn.execute("SELECT origin FROM chat_message WHERE role = 'user' ORDER BY id")]


# ---------------------------------------------------------------- origin: set by the handler only
class PcOrigin(unittest.TestCase):
    def test_pc_handler_stores_pc_and_a_body_field_cannot_set_it(self):
        with temp_home() as (base, home, vols):
            folder = tempfile.mkdtemp(prefix="jx-nocard-")
            try:
                view = runtime.RuntimeView(home, allowed_base=base, resolver=vols)
                srv = server.GuiServer(0, folder, label_reader=lambda p: "AITOOLS", runtime_view=view, key_present=lambda p: False)
                threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
                try:
                    def post(body):
                        c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=10)
                        c.request("POST", "/api/chat", body=json.dumps(body),
                                  headers={"Host": "127.0.0.1:%d" % srv.server_port, "Content-Type": "application/json",
                                           "X-Jarvis-Token": srv.token})
                        r = c.getresponse()
                        r.read()
                        c.close()
                        return r.status
                    self.assertEqual(post({"action": "send", "text": "hello"}), 200)
                    for bad in ("phone_verified", "pc", "phone"):
                        self.assertEqual(post({"action": "send", "text": "hi", "origin": bad}), 400)
                    self.assertEqual(post({"action": "send", "text": "/rule from @a.org goes to JARVIS/A"}), 200)
                    with view._store().connect() as conn:
                        self.assertEqual(origins(conn), ["pc", "pc"])
                finally:
                    srv.shutdown()
                    srv.server_close()
            finally:
                remove_fixture(folder)

    def test_without_a_handler_origin_nothing_is_stored(self):
        with temp_home() as (base, home, vols):
            view = runtime.RuntimeView(home, allowed_base=base, resolver=vols)
            view.chat_action({"action": "send", "text": "hello"})
            with view._store().connect() as conn:
                self.assertEqual(origins(conn), [None], "no origin = the card always stays")
                with self.assertRaises(TypeError):  # plan audit r3 L6: the caller must say where it came from
                    chat.send(conn, None, "hello", "cj_gui")
                for bad in ("admin", "PC", 1, True):
                    with self.subTest(bad=bad), self.assertRaises(chat.ChatRefused):
                        chat.send(conn, None, "hello", "cj_gui", origin=bad)


class PhoneOrigin(unittest.TestCase):
    setUp = tpa.PrivateAccess.setUp
    request = tpa.PrivateAccess.request
    login = tpa.PrivateAccess.login

    def post(self, body, password=None):
        if password is not None:
            body = dict(body, step_up_password=password)
        status, _h, raw = self.request("/api/chat", "POST", body)
        try:
            return status, json.loads(raw or b"{}")
        except ValueError:
            return status, {}

    def test_phone_without_password_is_phone_with_password_is_verified(self):
        self.login()
        self.assertEqual(self.post({"action": "send", "text": "from the phone"})[0], 200)
        self.assertEqual(self.post({"action": "send", "text": "with the password"}, tpa.PASSWORD)[0], 200)
        self.assertEqual(origins(self.conn), ["phone", "phone_verified"])

    def test_a_wrong_password_refuses_the_send_and_counts(self):
        self.login()
        self.assertEqual(self.post({"action": "send", "text": "wrong one"}, "not the password")[0], 403)
        self.assertEqual(self.post({"action": "send", "text": "wrong two"}, "not the password")[0], 403)
        self.assertEqual(self.post({"action": "send", "text": "wrong three"}, "not the password")[0], 401,
                         "the same limit as every step-up: the third wrong one ends the session")
        self.assertEqual(origins(self.conn), [])

    def test_phone_confirm_of_an_agent_or_rule_card_needs_the_password(self):
        """D170: an agent or mail-rule card needs a fresh password, inside the 10-minute window too (test_v1142_window)."""
        self.login()
        self.assertEqual(self.post({"action": "send", "text": "/rule from @school.org goes to JARVIS/School"})[0], 200)
        rid = self.conn.execute("SELECT id FROM chat_message WHERE draft_state = 'waiting'").fetchone()[0]
        status, data = self.post({"action": "confirm", "id": rid})
        self.assertEqual((status, data.get("step_up_required")), (403, True))
        self.assertEqual(mail_rules.rules(self.conn), [])

    def test_a_body_field_cannot_claim_verified(self):
        self.login()
        self.assertNotEqual(self.post({"action": "send", "text": "x", "origin": "phone_verified"})[0], 200)
        self.assertNotEqual(self.post({"action": "send", "text": "x", "stepped_up": True})[0], 200)
        self.assertEqual(origins(self.conn), [])

    def test_undo_from_the_phone_is_free(self):  # v1.1.42 (plan audit r1 L5, D170): Undo only takes away
        self.login()
        status, data = self.post({"action": "undo", "id": 1})
        self.assertEqual((status, data.get("step_up_required")), (409, None), "admitted, then refused: nothing to undo")
        status, _ = self.post({"action": "undo", "id": 1}, tpa.PASSWORD)
        self.assertEqual(status, 409, "admitted, then refused: there is nothing to undo")


# ---------------------------------------------------------------- the cardless path
class NoCard(ChatCase):
    def setUp(self):
        super().setUp()
        self.conn = self.c.conn
        self.ah = agents.Home(self.home, self.base, self.vols)
        local.switch(self.conn, self.log, True, "cj_cli")

    def on(self):
        freedoms.set_switch(self.conn, self.log, "chat_no_card", True, "cj_gui")

    def say(self, text, origin="pc"):
        """Send as the runtime does (with the agents home) and let the core answer when the model must."""
        mid = chat.send(self.conn, self.log, text, "cj_gui", origin=origin, ah=self.ah)
        self.c.tick()
        self.assertTrue(self.c.settle(10))
        return mid, [m for m in chat.history(self.conn) if m["reply_to"] == mid][-1]

    def agent(self, name, origin="pc"):
        self.fake.text = AGENT % name
        return self.say("Make me an agent that keeps my notes tidy", origin)[1]

    # -- the switch and the origins
    def test_switch_off_keeps_the_card(self):
        r = self.agent("tidy-one")
        self.assertEqual((r["draft_state"], r["draft"]["kind"]), ("waiting", "agent"))
        self.assertNotIn("tidy-one", agents.names(self.conn))
        self.assertNotIn("no_card", r["draft"])

    def test_pc_makes_the_agent_at_once_through_the_cards_own_confirm(self):
        self.on()
        with mock.patch.object(chat, "_confirm_configuration", wraps=chat._confirm_configuration) as made, \
                mock.patch.object(chat, "confirm", wraps=chat.confirm) as button:
            r = self.agent("tidy-two")
        made.assert_called_once()
        self.assertEqual(made.call_args[0][4], "cj_gui")
        button.assert_not_called()  # the one cardless function, not a second click path
        self.assertIn("Only AI use is granted", r["text"], "the Done reply lists the tools given")
        detail = self.conn.execute("SELECT detail FROM action_log WHERE code = 'chat_no_card'").fetchone()[0]
        self.assertEqual(detail, "cardless=1,kind=agent,origin=pc")
        self.assertEqual(r["draft_state"], "done")
        self.assertIn("Done.", r["text"])
        self.assertEqual(r["draft"]["no_card"]["made"], "tidy-two")
        self.assertFalse(r["draft"]["no_card"]["undone"])
        self.assertIn("tidy-two", agents.names(self.conn))
        self.assertEqual([g["tool"] for g in grants.live(self.conn, "tidy-two")], ["use_ai"])
        with self.assertRaises(chat.ChatRefused):  # the card is used up
            chat.confirm(self.conn, self.log, self.ah, r["id"], "cj_gui")
        codes = [row[0] for row in self.conn.execute("SELECT code FROM action_log")]
        self.assertIn("chat_no_card", codes)

    def test_cardless_makes_exactly_what_the_card_would(self):
        r = self.agent("by-card")
        chat.confirm(self.conn, self.log, self.ah, r["id"], "cj_gui")
        self.on()
        self.agent("no-card")
        a, b = agents.get(self.conn, self.ah, "by-card"), agents.get(self.conn, self.ah, "no-card")
        strip = lambda s: {k: v for k, v in s.items() if k != "name"}  # noqa: E731
        self.assertEqual(strip(a["spec"] if "spec" in a else a), strip(b["spec"] if "spec" in b else b))
        tools = lambda n: sorted((g["tool"], json.dumps(g["scope"], sort_keys=True)) for g in grants.live(self.conn, n))  # noqa: E731
        self.assertEqual(tools("by-card"), tools("no-card"))

    def test_phone_without_password_keeps_the_card(self):
        self.on()
        r = self.agent("tidy-phone", origin="phone")
        self.assertEqual(r["draft_state"], "waiting")
        self.assertNotIn("tidy-phone", agents.names(self.conn))

    def test_phone_with_password_is_cardless(self):
        self.on()
        r = self.agent("tidy-verified", origin="phone_verified")
        self.assertEqual(r["draft_state"], "done")
        self.assertEqual(r["draft"]["no_card"]["origin"], "phone_verified")

    def test_no_origin_keeps_the_card(self):
        self.on()
        r = self.agent("tidy-null", origin=None)
        self.assertEqual(r["draft_state"], "waiting")

    def test_an_earlier_unverified_phone_message_keeps_the_card(self):
        self.on()
        self.fake.text = "Noted."
        self.say("make it delete things too", origin="phone")
        r = self.agent("tidy-mixed", origin="pc")
        self.assertEqual(r["draft_state"], "waiting", "the phone message is in the model's context")

    def test_an_earlier_message_of_unknown_origin_keeps_the_card(self):
        self.on()
        self.fake.text = "Noted."
        self.say("an older message", origin=None)
        r = self.say("/rule from @school.org goes to JARVIS/School")[1]
        self.assertEqual(r["draft_state"], "waiting")
        chat.clear(self.conn, self.log, "cj_gui")
        r = self.say("/rule from @school.org goes to JARVIS/School")[1]
        self.assertEqual(r["draft_state"], "done", "a fresh conversation from the PC")

    def test_origin_never_changes_after_insert(self):
        mid = chat.send(self.conn, self.log, "/rule list", "cj_gui", origin="phone")
        with self.assertRaises(Exception):
            self.conn.execute("UPDATE chat_message SET origin = 'pc' WHERE id = ?", (mid,))
        self.assertEqual(origins(self.conn), ["phone"])

    # -- the conversation
    def test_memory_marked_keeps_the_card(self):
        self.on()
        chat_web.mark(self.conn, "memory")
        r = self.say("/rule from @school.org goes to JARVIS/School")[1]
        self.assertEqual((r["draft_state"], r["draft"]["kind"]), ("waiting", "mail_rule"))
        self.assertEqual(mail_rules.rules(self.conn), [])
        r = self.agent("tidy-memory")
        self.assertIsNone(r["draft"], "as today: no agent draft in a memory chat")

    def test_mail_text_keeps_the_card_as_today(self):
        self.on()
        chat_web.mark(self.conn, "mail")
        r = self.agent("tidy-mail")
        self.assertIsNone(r["draft"], "as today: no draft at all after mail text")
        self.assertNotIn("tidy-mail", agents.names(self.conn))

    def test_a_later_turn_after_a_web_fetch_still_keeps_the_card(self):
        self.on()
        with mock.patch.object(research_desk, "web_fetch", return_value={"url": "https://public.example.org/a", "text": "Page"}):
            self.say("/fetch https://public.example.org/a")
        self.fake.text = "Fine."
        self.say("thanks")
        r = self.say("/rule from @school.org goes to JARVIS/School")[1]
        self.assertEqual((r["draft"]["kind"], r["draft_state"]), ("mail_rule", "waiting"))
        self.assertEqual(mail_rules.rules(self.conn), [])
        r = self.agent("tidy-web")
        self.assertIsNone(r["draft"], "as today: a model draft is refused after web text")

    def test_a_failed_fetch_still_counts_as_outside_text(self):
        self.on()
        with mock.patch.object(research_desk, "web_fetch", side_effect=research_desk.ResearchUnavailable("blocked", "No.")):
            self.say("/fetch https://public.example.org/a")
        r = self.say("/rule from @school.org goes to JARVIS/School")[1]
        self.assertEqual(r["draft_state"], "waiting")

    def test_a_tool_use_in_the_conversation_keeps_the_card(self):
        self.on()
        chat._put(self.conn, chat.OUTSIDE_KEY, "1")  # answer() writes this when the model asks for any tool
        r = self.say("/rule from @school.org goes to JARVIS/School")[1]
        self.assertEqual(r["draft_state"], "waiting")
        chat.clear(self.conn, self.log, "cj_gui")
        self.assertIsNone(chat._state(self.conn, chat.OUTSIDE_KEY), "Clear starts a clean conversation")
        r = self.say("/rule from @school.org goes to JARVIS/School")[1]
        self.assertEqual(r["draft_state"], "done")

    def test_a_task_report_in_the_conversation_keeps_the_card(self):
        self.on()
        agents.create(self.conn, self.log, self.ah, {"name": "planner"}, "cj_gui")
        self.fake.text = 'Sure.\nDRAFT_TASK {"agent": "planner", "text": "Plan Friday"}'
        r = self.say("Have planner plan Friday")[1]
        tid = chat.confirm(self.conn, self.log, self.ah, r["id"], "cj_gui")
        agents.task_state(self.conn, tid, "done", result="All planned.")
        from jarvis_engine import chat_report
        self.assertEqual(chat_report.report_pass(self.conn, self.log), 1)
        r = self.say("/rule from @school.org goes to JARVIS/School")[1]
        self.assertEqual(r["draft_state"], "waiting")

    # -- grants and kinds
    def test_propose_setup_grants_are_allowed_and_match_the_card(self):
        self.fake.text = ('Draft.\nDRAFT_AGENT {"name": "web-card", "purpose": "Research public grants on the web", '
                          '"instructions": "Search and summarize."}')
        r = self.say("Make a research agent")[1]
        chat.confirm(self.conn, self.log, self.ah, r["id"], "cj_gui")
        self.on()
        self.fake.text = self.fake.text.replace("web-card", "web-reader")
        r = self.say("Make a research agent")[1]
        self.assertTrue(r["draft"]["grants"], "propose_setup gave it its fixed tools")
        self.assertEqual(r["draft_state"], "done")
        self.assertIn("It also has these tools", r["text"])
        tools = lambda n: sorted((g["tool"], json.dumps(g["scope"], sort_keys=True)) for g in grants.live(self.conn, n))  # noqa: E731
        self.assertEqual(tools("web-card"), tools("web-reader"))

    def test_other_grants_keep_the_card(self):
        self.on()
        r = self.say("/agent template spam-filter")[1]
        self.assertEqual((r["draft"]["kind"], r["draft_state"]), ("agent", "waiting"), "limits, labels and spam moves ask")
        base = {"role": "jarvis", "draft_state": "waiting", "reply_to": None}
        for g in ([{"tool": "write_output", "scope": {"x": 1}}], [{"tool": "gmail", "scope": {"ops": ["read", "trash"]}}],
                  [{"tool": "use_ai", "scope": {}, "per_hour": 999}], [{"tool": "run_code", "scope": {}}], "web_search",
                  [["web_search", {}]]):
            with self.subTest(g=g):
                reply = dict(base, draft={"kind": "agent", "spec": {"name": "x"}, "grants": g})
                self.assertEqual(chat.no_card_refusal(self.conn, reply), "grants")

    def test_cardless_grant_set_is_pinned(self):
        self.assertEqual(sorted(chat._fixed_grants()), [
            ("gmail", '{"ops": ["classify", "propose", "read", "scan", "search", "status", "thread"]}'),
            ("use_ai", "{}"),
            ("web_fetch", '{"domains": [], "follow_search_results": true}'),
            ("web_search", "{}"),
            ("write_output", "{}")])

    def test_sending_trash_and_mail_changes_are_never_cardless(self):
        self.on()
        base = {"role": "jarvis", "draft_state": "waiting", "reply_to": None}
        changing = ("send_to_trusted", "send_to_me", "trash", "move_spam", "mark_spam", "label", "unlabel", "archive",
                    "mark_read", "draft", "propose_send")
        for op in changing:
            ops = sorted(["classify", "propose", "read", "scan", "search", "status", "thread", op])
            for g in ([{"tool": "gmail", "scope": {"ops": ops}}], [{"tool": "gmail", "scope": {"ops": [op]}}],
                      [{"tool": op, "scope": {}}]):
                with self.subTest(op=op, g=g):
                    reply = dict(base, draft={"kind": "agent", "spec": {"name": "x"}, "grants": g})
                    self.assertEqual(chat.no_card_refusal(self.conn, reply), "grants")
        for kind in ("gmail_send", "gmail_actions", "mail_rescue", "calendar_op", "web_query", "no_think", "task"):
            with self.subTest(kind=kind):
                reply = dict(base, draft={"kind": kind})
                self.assertIn(chat.no_card_refusal(self.conn, reply), ("kind", "task_kind"))

    def test_a_live_agent_made_by_an_agent_keeps_the_model_drafts_card(self):
        self.on()
        agents.create(self.conn, self.log, self.ah, {"name": "kid"}, "cj_gui")
        self.conn.execute("INSERT INTO agent_lifecycle VALUES ('kid', 'active', 'parent-agent', '2026-12-14T00:00:00+00:00') "
                          "ON CONFLICT(name) DO UPDATE SET created_by = excluded.created_by, state = 'active'")
        r = self.agent("tidy-after-kid")
        self.assertEqual(r["draft_state"], "waiting")
        self.conn.execute("UPDATE agent_lifecycle SET state = 'archived' WHERE name = 'kid'")
        r = self.agent("tidy-kid-gone")
        self.assertEqual(r["draft_state"], "done", "only a live agent-made agent counts")

    def test_every_production_chat_send_passes_the_handlers_origin(self):
        """Plan audit r3 L6: the runtime hands the handler's origin to every chat.send / record_answered it makes."""
        import re
        calls = []
        for f in (REPO / "20_SRC").rglob("*.py"):
            text = f.read_text(encoding="utf-8", errors="replace")
            calls += [(f.name, text[m.start():m.start() + 220]) for m in re.finditer(r"chat\.(send|record_answered)\(", text)]
        self.assertGreaterEqual(len(calls), 3)
        for name, call in calls:
            with self.subTest(f=name, call=call[:60]):
                self.assertIn("origin=origin", call)

    def test_no_insert_or_replace_on_chat_messages(self):
        import re
        for f in (REPO / "20_SRC").rglob("*.py"):
            text = f.read_text(encoding="utf-8", errors="replace")
            with self.subTest(f=f.name):
                self.assertIsNone(re.search(r"(INSERT\s+OR\s+REPLACE|REPLACE)\s+INTO\s+chat_message", text, re.I))

    def test_a_task_always_keeps_the_card(self):
        self.on()
        agents.create(self.conn, self.log, self.ah, {"name": "planner"}, "cj_gui")
        self.fake.text = 'Sure.\nDRAFT_TASK {"agent": "planner", "text": "Plan Friday"}'
        r = self.say("Have planner plan Friday")[1]
        self.assertEqual((r["draft"]["kind"], r["draft_state"]), ("task", "waiting"))
        self.assertEqual(agents.tasks(self.conn, "planner"), [])

    def test_research_keeps_the_card(self):
        self.on()
        r = self.say("/research grants for small businesses in New York")[1]
        self.assertEqual((r["draft"]["kind"], r["draft_state"]), ("task", "waiting"))

    def test_guided_agent_without_tools_is_cardless(self):
        self.on()
        for text in ("create an agent", "tidy-guided", "Keeps my notes tidy", "Sort the notes by date.", "skip", "local",
                     "sensitive"):
            _, r = self.say(text)
        self.assertEqual(r["draft"]["kind"], "agent")
        self.assertEqual(r["draft_state"], "done")
        self.assertIn("tidy-guided", agents.names(self.conn))

    # -- rules, tasks and Undo
    def test_rule_is_saved_at_once_and_undo_removes_it(self):
        self.on()
        r = self.say("/rule from @school.org goes to JARVIS/School")[1]
        self.assertEqual(r["draft_state"], "done")
        self.assertTrue(r["text"].startswith("Done."), r["text"])
        self.assertNotIn("Nothing is saved until you confirm", r["text"])
        self.assertEqual([x["id"] for x in mail_rules.rules(self.conn)], ["r1"])
        rules_before = self.conn.execute("SELECT COUNT(*) FROM action_log").fetchone()[0]
        note = chat.undo(self.conn, self.log, r["id"], "cj_gui")
        self.assertEqual(mail_rules.rules(self.conn), [])
        self.assertIn("Only the rule", note)
        self.assertIn("Undo in Gmail Review", note)
        codes = [c for (c,) in self.conn.execute("SELECT code FROM action_log WHERE id > ?", (rules_before,))]
        self.assertEqual(sorted(codes), ["chat_no_card_undone", "mail_rule_removed"], "the rule only: no mail is touched")
        row = [m for m in chat.history(self.conn) if m["id"] == r["id"]][0]
        self.assertIn("Undo in Gmail Review", row["text"])
        self.assertTrue(row["draft"]["no_card"]["undone"])
        with self.assertRaises(chat.ChatRefused):  # once only
            chat.undo(self.conn, self.log, r["id"], "cj_gui")

    def test_the_phone_may_undo(self):
        self.on()
        r = self.say("/rule from @school.org goes to JARVIS/School", origin="phone_verified")[1]
        self.assertEqual(r["draft_state"], "done")
        chat.undo(self.conn, self.log, r["id"], "cj_phone")
        self.assertEqual(mail_rules.rules(self.conn), [])

    def test_agent_undo_archives_it(self):
        self.on()
        r = self.agent("tidy-undo")
        chat.undo(self.conn, self.log, r["id"], "cj_gui")
        self.assertEqual(agent_management.lifecycle(self.conn, "tidy-undo"), "archived")
        self.assertEqual(grants.live(self.conn, "tidy-undo"), [])

    def test_undo_is_only_for_cj_and_only_for_cardless_replies(self):
        r = self.agent("tidy-card")
        chat.confirm(self.conn, self.log, self.ah, r["id"], "cj_gui")
        with self.assertRaises(chat.ChatRefused):
            chat.undo(self.conn, self.log, r["id"], "cj_gui")
        self.on()
        r = self.agent("tidy-guard")
        for actor in ("agent", "core", "chat", "cj_phone "):
            with self.subTest(actor=actor), self.assertRaises(chat.ChatRefused):
                chat.undo(self.conn, self.log, r["id"], actor)
        for bad in (None, "1", True, 999999):
            with self.subTest(bad=bad), self.assertRaises(chat.ChatRefused):
                chat.undo(self.conn, self.log, bad, "cj_gui")
        self.assertEqual(agent_management.lifecycle(self.conn, "tidy-guard"), "active")

    def test_a_refused_confirm_leaves_the_card(self):
        self.on()
        with mock.patch.object(mail_rules, "confirm", side_effect=mail_rules.RuleRefused("changed", "It changed.")):
            r = self.say("/rule from @school.org goes to JARVIS/School")[1]
        self.assertEqual(r["draft_state"], "waiting")
        self.assertNotIn("no_card", r["draft"])

    def test_runtime_undo_action(self):
        self.on()
        view = runtime.RuntimeView(self.home, allowed_base=self.base, resolver=self.vols)
        st = view.chat_action({"action": "send", "text": "/rule from @school.org goes to JARVIS/School"}, origin="pc")
        self.assertTrue(st["message"].startswith("Done."), st)
        rid = [m for m in chat.history(self.conn) if m["reply_to"] == st["id"]][0]["id"]
        st = view.chat_action({"action": "undo", "id": rid})
        self.assertIn("Undone", st["message"])
        self.assertEqual(mail_rules.rules(self.conn), [])
        with self.assertRaises(runtime.RuntimeRefused) as cm:
            view.chat_action({"action": "undo", "id": rid})
        self.assertEqual(cm.exception.code, 409)
        with self.assertRaises(runtime.RuntimeRefused):
            view.chat_action({"action": "undo", "id": rid, "actor": "cj_gui"})


class Page(unittest.TestCase):
    def test_page_offers_undo_in_plain_words(self):
        js = (REPO / "20_SRC" / "jarvis_gui" / "static" / "chat.js").read_text(encoding="utf-8")
        self.assertIn('action: "undo"', js)
        self.assertIn("d.no_card", js)
        for t in runtime.RuntimeView.CHAT_REFUSED.values():
            self.assertEqual(plain.banned_words(t), [], t)


if __name__ == "__main__":
    unittest.main()
