"""v1.1.42 part E (D170; ACC_PLAN section 8 part E as revised by plan audits r1 M6, r2 M2, r3 L4/L10, r4 L5).

The phone password, once entered fresh, is remembered for THAT session for 10 minutes, fixed from entry. The window
admits only actions on items CJ is shown (approvals, previewed send cards, memory items, chat cards of the window
kinds), scans and pause/stop. Everything else that asks for the password asks for a fresh one every time. Undo is free.
The engine (freedoms, autonomy) accepts a phone raise only with step_up == "fresh".

Real loopback private server behind a fake HTTPS proxy (the test_private_access fixture); no Tailscale.
"""
import json
import sqlite3
import unittest
import engine_support  # noqa: F401  (must come before jarvis_engine: fixture paths)
from jarvis_engine import autonomy, freedoms
from jarvis_gui import phone_policy as pp, private_access as access, server
import test_private_access as tpa

PASSWORD = tpa.PASSWORD
TEN = 10 * 60


class WindowCase(unittest.TestCase):
    setUp = tpa.PrivateAccess.setUp
    request = tpa.PrivateAccess.request
    login = tpa.PrivateAccess.login

    def post(self, path, body, password=None):
        if password is not None:
            body = dict(body, step_up_password=password)
        status, _h, raw = self.request(path, "POST", body)
        try:
            data = json.loads(raw or b"{}")
        except ValueError:
            data = {}
        return status, data

    def rows(self):
        return [d for (d,) in self.conn.execute("SELECT detail FROM action_log WHERE code='phone_action' ORDER BY id")]

    def fresh(self):
        """A correct fresh password on a real step-up action: opens (or restarts) this session's window."""
        status, data = self.post("/api/runtime/resume", {"target": "all"}, PASSWORD)
        self.assertEqual(status, 200, data)
        self.assertTrue(self.rows()[-1].endswith("step_up=yes"))

    def card(self, kind):
        """A chat card whose STORED kind is `kind` (draft_kind reads it back). Already decided ('done'), so an admitted
        confirm is refused cleanly by the engine afterwards (no_draft) and nothing is made."""
        cur = self.conn.execute("INSERT INTO chat_message (ts, role, text, state, draft, draft_state) VALUES "
                                "('2026-12-15T00:00:00', 'jarvis', 'fixture card', 'done', ?, 'done')",
                                (json.dumps({"kind": kind}),))
        self.conn.commit()
        return cur.lastrowid

    def admitted_by_window(self, path, body):
        before = len(self.rows())
        status, data = self.post(path, body)
        refused = status == 403 and data.get("step_up_required") is True
        rows = self.rows()
        return (not refused and len(rows) == before + 1 and rows[-1].endswith("step_up=window")), status, data

    def asks_fresh(self, path, body):
        before = len(self.rows())
        status, data = self.post(path, body)
        return (status, data.get("step_up_required"), data.get("fresh"), len(self.rows()) - before) == (403, True, True, 0)

    def window_left(self):
        status, _h, raw = self.request("/private-window")
        self.assertEqual(status, 200)
        return json.loads(raw)["seconds_left"]


# A shown memory item decision: admitted by the window, harmless here (nothing to decide -> the runtime refuses).
SHOWN = ("/api/memory/decide", {"id": 999, "decision": "reject"})


class TenMinutes(WindowCase):
    def test_no_window_before_a_fresh_password(self):
        self.login()
        self.assertEqual(self.window_left(), 0)
        status, data = self.post(*SHOWN)
        self.assertEqual((status, data.get("step_up_required")), (403, True))

    def test_window_admits_for_ten_minutes_and_not_after(self):
        self.login()
        self.fresh()
        self.assertEqual(self.window_left(), TEN)
        self.assertTrue(self.admitted_by_window(*SHOWN)[0])
        self.now += TEN - 1
        self.assertEqual(self.window_left(), 1)
        self.assertTrue(self.admitted_by_window(*SHOWN)[0])
        self.now += 1
        self.assertEqual(self.window_left(), 0)
        status, data = self.post(*SHOWN)
        self.assertEqual((status, data.get("step_up_required")), (403, True))

    def test_fixed_from_entry_not_extended_by_use(self):
        self.login()
        self.fresh()
        for _ in range(5):
            self.now += 100
            self.assertTrue(self.admitted_by_window(*SHOWN)[0])
        self.now += 100  # 600 seconds after the password, whatever was done in between
        self.assertEqual(self.window_left(), 0)
        self.assertFalse(self.admitted_by_window(*SHOWN)[0])

    def test_a_fresh_password_restarts_the_ten_minutes(self):
        self.login()
        self.fresh()
        self.now += 500
        self.fresh()
        self.now += 500  # 1000 after the first, 500 after the second
        self.assertEqual(self.window_left(), 100)
        self.assertTrue(self.admitted_by_window(*SHOWN)[0])

    def test_wrong_password_inside_the_window_is_refused(self):
        self.login()
        self.fresh()
        status, _ = self.post(SHOWN[0], SHOWN[1], "wrong disposable passphrase")
        self.assertEqual(status, 403)
        self.assertTrue(self.rows()[-1].endswith("step_up=yes"), "the wrong one was not admitted")


class PerSessionAndEarlyEnds(WindowCase):
    def test_per_session_only(self):
        self.login()
        self.fresh()
        mine = self.cookie
        self.login()  # a new sign-in (another session cookie) is not elevated
        self.assertNotEqual(self.cookie, mine)
        self.assertEqual(self.window_left(), 0)
        self.assertFalse(self.admitted_by_window(*SHOWN)[0])
        self.cookie = mine
        self.assertTrue(self.admitted_by_window(*SHOWN)[0])

    def test_forget_now_ends_it_and_is_free(self):
        self.login()
        self.fresh()
        status, _h, raw = self.request("/forget", "POST", {})
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw)["seconds_left"], 0)
        self.assertEqual(self.window_left(), 0)
        self.assertFalse(self.admitted_by_window(*SHOWN)[0])
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM action_log WHERE code='phone_forget_now'").fetchone()[0], 1)
        self.assertEqual(self.request("/api/runtime")[0], 200, "Forget now keeps the session")

    def test_forget_now_needs_the_app_token(self):
        self.login()
        self.fresh()
        self.assertEqual(self.request("/forget", "POST", {}, token=False)[0], 403)
        self.assertEqual(self.window_left(), TEN)

    def test_sign_out_ends_it(self):
        self.login()
        self.fresh()
        old = self.cookie
        self.assertEqual(self.request("/logout", "POST", {})[0], 303)
        self.cookie = old
        self.assertEqual(self.request("/api/runtime")[0], 401)
        self.login()
        self.assertEqual(self.window_left(), 0)

    def test_sign_out_everywhere_ends_it(self):
        self.login()
        self.fresh()
        cfg = access.settings(self.conn)
        token = self.cookie.split("=", 1)[1]
        self.assertEqual(self.srv.sessions.window_left(token, cfg), TEN)
        self.assertEqual(self.request("/logout-all", "POST", {})[0], 303)
        self.assertEqual(self.srv.sessions.window_left(token, cfg), 0)

    def test_settings_revision_change_ends_it(self):
        self.login()
        self.fresh()
        token = self.cookie.split("=", 1)[1]
        access.configure(self.conn, self.log, dict(self.cfg, password="", revision=1), "cj_gui")
        self.assertEqual(self.srv.sessions.window_left(token, access.settings(self.conn)), 0)
        self.assertEqual(self.request("/api/runtime")[0], 401)

    def test_session_end_ends_it(self):
        s = access.Sessions(clock=lambda: self.now)
        cfg = access.settings(self.conn)
        token, code = s.login(PASSWORD, cfg)
        self.assertEqual(s.step_up(token, PASSWORD, cfg), 200)
        self.assertEqual(s.window_left(token, cfg), TEN)
        s.tokens[next(iter(s.tokens))][0] = self.now + 5  # the session itself ends in 5 seconds
        self.now += 5
        self.assertEqual(s.window_left(token, cfg), 0)
        self.assertFalse(s.authorized(token, cfg))


class WhatTheWindowAdmits(WindowCase):
    def test_admits_only_shown_items_scans_and_pause_stop(self):
        self.login()
        self.fresh()
        admitted = [
            ("/api/approvals/decide", {"id": 999, "decision": "reject", "sha256": "0" * 64}),
            ("/api/send", {"action": "confirm", "id": 999, "digest": "0" * 64}),
            ("/api/send", {"action": "reject", "id": 999}),
            ("/api/memory/decide", {"id": 999, "decision": "merge"}),
            ("/api/gmail", {"action": "scan_start", "account_id": "not-an-account"}),  # refused by the runtime: no scan
            ("/api/calendar", {"action": "undo", "id": 999}),
            ("/api/chat", {"action": "dismiss", "id": 999}),
        ]  # agent pause / kill ON / task cancel are FREE since D173 (DesignR2TakingPowerAwayIsFree below)
        for kind in sorted(pp.WINDOW_CHAT_KINDS):
            admitted.append(("/api/chat", {"action": "confirm", "id": self.card(kind)}))
        for path, body in admitted:
            with self.subTest(path=path, body=body):
                ok, status, data = self.admitted_by_window(path, body)
                self.assertTrue(ok, (status, data))

    def test_everything_else_asks_a_fresh_password_inside_the_window(self):
        self.login()
        self.post("/api/autonomy", {"area": "agents", "level": "off"})
        self.fresh()
        fresh_only = [
            ("/api/autonomy", {"area": "agents", "level": "on"}),           # an area ON
            ("/api/runtime/resume", {"target": "all"}),                     # Start again
            ("/api/control", {"action": "backup_now"}),
            ("/api/skills/decide", {"name": "x", "action": "enable", "sha256": "0" * 64}),
            ("/api/gmail", {"action": "mail_rules_switch", "enabled": True, "per_run": 5}),
            ("/api/gmail", {"action": "watch_rules", "values": {}}),
            ("/api/send", {"action": "auto_send_settings", "enabled": True, "per_run": 1}),
            ("/api/agents", {"action": "create", "spec": {}}),
            ("/api/agents", {"action": "grant", "name": "x", "tool": "gmail", "scope": {}}),
            ("/api/agents", {"action": "pause", "name": "x", "paused": False}),   # resume an agent
            ("/api/agents", {"action": "kill", "name": "x", "on": False}),
            ("/api/agents", {"action": "management", "name": "x", "op": "create", "args": {"spec": {}}}),
            ("/api/chat", {"action": "clear"}),
            ("/api/chat", {"action": "confirm", "id": self.card("agent")}),
            ("/api/chat", {"action": "confirm", "id": self.card("mail_rule")}),
            ("/api/chat", {"action": "confirm", "id": self.card("something_new")}),
            ("/api/chat", {"action": "confirm", "id": 987654}),            # no such card: no stored kind
            ("/api/calendar", {"action": "confirm", "preview_id": "x", "digest": "y"}),
            ("/api/memory/write", {"action": "add"}),
            ("/api/automations", {"action": "enable", "id": 1}),
        ]
        for path, body in fresh_only:
            with self.subTest(path=path, body=body):
                self.assertTrue(self.asks_fresh(path, body), self.post(path, body))
        self.assertEqual(autonomy.levels(self.conn)["agents"], "off")

    def test_the_kind_is_the_stored_one_never_the_body(self):
        self.login()
        self.fresh()
        rid = self.card("agent")
        self.assertTrue(self.asks_fresh("/api/chat", {"action": "confirm", "id": rid, "kind": "task"}))
        self.assertTrue(self.asks_fresh("/api/chat", {"action": "confirm", "id": str(self.card("task"))}),
                        "a string id reads no stored kind")

    def test_undo_is_free_without_any_window(self):
        self.login()
        for path, body in (("/api/chat", {"action": "undo", "id": 1}),
                           # bodies the runtime refuses at its key check: admission is what is tested, Gmail is never reached
                           ("/api/gmail", {"action": "undo", "operation_id": "x"}),
                           ("/api/gmail", {"action": "undo_messages", "operation_id": "x"}),
                           ("/api/gmail", {"action": "undo_run", "agent": "a"})):
            with self.subTest(path=path, body=body):
                status, data = self.post(path, body)
                self.assertNotEqual(data.get("step_up_required"), True, (status, data))
                self.assertTrue(self.rows()[-1].endswith("step_up=no"))

    def test_pause_and_areas_off_stay_free(self):
        self.login()
        self.assertEqual(self.post("/api/runtime/pause", {"target": "all"})[0], 200)
        self.assertEqual(self.post("/api/autonomy", {"area": "mail", "level": "off"})[0], 200)
        self.assertTrue(all(r.endswith("step_up=no") for r in self.rows()))

    def test_a_chat_message_inside_the_window_is_not_phone_verified(self):
        self.login()
        self.fresh()
        self.assertEqual(self.post("/api/chat", {"action": "send", "text": "inside the window"})[0], 200)
        self.assertEqual(self.post("/api/chat", {"action": "send", "text": "with the password"}, PASSWORD)[0], 200)
        got = [o for (o,) in self.conn.execute("SELECT origin FROM chat_message WHERE role='user' ORDER BY id")]
        self.assertEqual(got, ["phone", "phone_verified"])
        self.assertEqual([r.rsplit("step_up=", 1)[1] for r in self.rows()[-2:]], ["no", "yes"])

    def test_rows_say_yes_window_no(self):
        self.login()
        self.post("/api/runtime/pause", {"target": "all"})
        self.fresh()
        self.admitted_by_window(*SHOWN)
        self.assertEqual([r.rsplit("step_up=", 1)[1] for r in self.rows()], ["no", "yes", "window"])
        dump = json.dumps(self.conn.execute("SELECT * FROM action_log").fetchall())
        self.assertNotIn(PASSWORD, dump)


class PolicyTable(unittest.TestCase):
    def test_window_kinds_are_exactly_the_plan_list(self):
        self.assertEqual(pp.WINDOW_CHAT_KINDS, {"gmail_send", "gmail_actions", "mail_rescue", "calendar_op", "task",
                                                "web_query", "no_think"})

    def test_window_rules_name_only_step_up_routes(self):
        for path in pp.WINDOW_ACTIONS:
            self.assertIn(path, server.POST_ROUTES)
            self.assertNotIn(path, pp.PC_ONLY_ROUTES)

    def test_default_deny(self):
        for path in server.POST_ROUTES:
            with self.subTest(path=path):
                self.assertFalse(pp.window_admits(path, {"action": "x"}, "agent"))
                self.assertFalse(pp.window_admits(path, ["x"], None))
        self.assertFalse(pp.window_admits("/api/freedoms", {"action": "switch", "on": True}))
        self.assertFalse(pp.window_admits("/api/skills/decide", {"name": "x", "action": "enable"}))
        self.assertFalse(pp.window_admits("/api/chat", {"action": "confirm", "id": 1}, None))
        self.assertFalse(pp.window_admits("/api/send", {"action": "auto_send_settings"}))
        self.assertTrue(pp.window_admits("/api/approvals/decide", {"id": 1, "decision": "approve"}))
        self.assertTrue(pp.window_admits("/api/memory/decide", {"id": 1, "decision": "merge"}))

    def test_undo_is_free_in_the_table(self):
        r = server.POST_ROUTES
        self.assertEqual(pp.classify("/api/chat", {"action": "undo", "id": 1}, r), pp.FREE)
        for action in ("undo", "undo_messages", "undo_run", "cancel_scan"):
            self.assertEqual(pp.classify("/api/gmail", {"action": action}, r), pp.FREE)
        self.assertEqual(pp.classify("/api/gmail", {"action": "scan_start"}, r), pp.STEP_UP)
        self.assertEqual(pp.classify("/api/gmail", {"action": "mail_rules_switch"}, r), pp.STEP_UP)
        self.assertEqual(pp.classify("/api/gmail", {"action": "connect"}, r), pp.PC_ONLY)


class DesignR2TakingPowerAwayIsFree(WindowCase):
    """v1.1.42 design review r2 M-new-4 (D173): what only takes power away needs no password from the phone, with no
    10-minute window; turning it back on still asks a fresh password."""
    FREE = [
        ("/api/agents", {"action": "pause", "name": "nobody", "paused": True}),
        ("/api/agents", {"action": "pause", "name": "*", "paused": True}),            # Pause every agent
        ("/api/agents", {"action": "kill", "name": "nobody", "on": True}),
        ("/api/agents", {"action": "task_cancel", "id": 999}),
        ("/api/gmail", {"action": "mail_rules_switch", "enabled": False, "per_run": 5}),
        ("/api/calendar", {"action": "undo"}),
        ("/api/agents", {"action": "revoke", "name": "nobody", "tool": "gmail"}),     # design review r3 M-r3-1
        ("/api/control", {"action": "team", "on": False}),                           # design review r3 M-r3-1
    ]
    STILL_ASK = [
        ("/api/control", {"action": "team", "on": True}),
        ("/api/control", {"action": "team", "on": False, "extra": 1}),
        ("/api/send", {"action": "auto_send_settings", "enabled": False, "per_run": 1}),  # per_run could be raised: asks
        ("/api/agents", {"action": "pause", "name": "nobody", "paused": False}),
        ("/api/agents", {"action": "pause", "name": "*", "paused": False}),
        ("/api/agents", {"action": "kill", "name": "nobody", "on": False}),
        ("/api/gmail", {"action": "mail_rules_switch", "enabled": True, "per_run": 5}),
        ("/api/agents", {"action": "pause", "name": "nobody", "paused": True, "extra": 1}),  # exact shapes only
        ("/api/calendar", {"action": "confirm", "preview_id": "x", "digest": "y"}),
    ]

    def test_free_from_the_phone_without_a_password_or_window(self):
        self.login()
        for path, body in self.FREE:
            with self.subTest(path=path, body=body):
                self.assertEqual(pp.classify(path, body, server.POST_ROUTES), pp.FREE)
                before = len(self.rows())
                status, data = self.post(path, body)
                self.assertFalse(status == 403 and data.get("step_up_required"), (status, data))
                rows = self.rows()
                self.assertEqual(len(rows), before + 1)
                self.assertTrue(rows[-1].endswith("step_up=no"), rows[-1])

    def test_the_opposites_still_ask(self):
        self.login()
        for path, body in self.STILL_ASK:
            with self.subTest(path=path, body=body):
                self.assertEqual(pp.classify(path, body, server.POST_ROUTES), pp.STEP_UP)
                status, data = self.post(path, body)
                self.assertEqual((status, data.get("step_up_required")), (403, True))

    def test_file_inbox_undo_stays_at_the_pc(self):
        self.assertEqual(pp.classify("/api/file-inbox", {"action": "undo", "operation_id": 1}, server.POST_ROUTES), pp.PC_ONLY)


class EngineFreshOnly(unittest.TestCase):
    def conn(self):
        c = sqlite3.connect(":memory:")
        c.execute("CREATE TABLE engine_state (key TEXT PRIMARY KEY, value TEXT, ts TEXT)")
        return c

    def test_freedoms_take_a_phone_raise_only_fresh(self):
        c = self.conn()
        for step_up in (None, "window", True, "yes"):
            with self.subTest(step_up=step_up):
                with self.assertRaises(PermissionError):
                    freedoms.set_switch(c, None, "trusted_send", True, "cj_phone", step_up=step_up)
                with self.assertRaises(PermissionError):
                    freedoms.set_trusted(c, None, "a@example.com", True, "cj_phone", step_up=step_up)
        self.assertFalse(freedoms.enabled(c, "trusted_send"))
        freedoms.set_switch(c, None, "trusted_send", True, "cj_phone", step_up="fresh")
        freedoms.set_trusted(c, None, "a@example.com", True, "cj_phone", step_up="fresh")
        self.assertEqual(freedoms.trusted(c), ["a@example.com"])
        freedoms.set_trusted(c, None, "a@example.com", False, "cj_phone", step_up="window")  # taking away: free
        freedoms.set_switch(c, None, "trusted_send", False, "cj_phone", step_up="window")
        self.assertFalse(freedoms.enabled(c, "trusted_send"))

    def test_autonomy_takes_a_phone_raise_only_fresh(self):
        c = self.conn()
        autonomy.set_level(c, None, "sending", "off", "cj_phone", step_up="window")
        with self.assertRaises(PermissionError):
            autonomy.set_level(c, None, "sending", "on", "cj_phone", step_up="window")
        self.assertEqual(autonomy.levels(c)["sending"], "off")
        autonomy.set_level(c, None, "sending", "on", "cj_phone", step_up="fresh")
        self.assertEqual(autonomy.levels(c)["sending"], "on")

    def test_cj_pc_actors_unchanged(self):
        c = self.conn()
        autonomy.set_level(c, None, "mail", "off", "cj_gui")
        autonomy.set_level(c, None, "mail", "on", "cj_gui")
        freedoms.set_switch(c, None, "trash_alone", True, "cj_gui")
        self.assertTrue(freedoms.enabled(c, "trash_alone"))


class WindowRequestCannotRaise(WindowCase):
    def test_a_window_admitted_request_cannot_turn_an_area_on(self):
        self.login()
        self.post("/api/autonomy", {"area": "agents", "level": "off"})
        self.fresh()
        status, data = self.post("/api/autonomy", {"area": "agents", "level": "on"})
        self.assertEqual((status, data.get("step_up_required"), data.get("fresh")), (403, True, True))
        self.assertEqual(autonomy.levels(self.conn)["agents"], "off")

    def test_even_if_the_server_list_were_wrong_the_engine_refuses(self):
        """Simulate a server-list mistake: the window is made to admit /api/autonomy; the engine still refuses."""
        from unittest import mock
        self.login()
        self.post("/api/autonomy", {"area": "agents", "level": "off"})
        self.fresh()
        wide = dict(pp.WINDOW_ACTIONS, **{"/api/autonomy": lambda b, k: True})
        with mock.patch.object(pp, "WINDOW_ACTIONS", wide):
            status, _ = self.post("/api/autonomy", {"area": "agents", "level": "on"})
        self.assertEqual(status, 403)
        self.assertEqual(autonomy.levels(self.conn)["agents"], "off")
        self.assertTrue(self.rows()[-1].endswith("step_up=window"))


class Page(unittest.TestCase):
    def test_the_phone_page_shows_the_window_and_forget_now(self):
        s = access.SESSION_SCRIPT
        for text in ("Password remembered for ", " more minutes", "Forget now", "/forget", "/private-window",
                     "Send my next chat message with my password", "Help"):
            self.assertIn(text, s)
        self.assertNotIn("localStorage", s)
        self.assertNotIn("sessionStorage", s)
        self.assertNotIn("innerHTML", s)


if __name__ == "__main__":
    unittest.main()
