"""v1.1.41 (D166/D168): full control from CJ's phone, with the password asked again for anything that gives more.

Real loopback private server behind a fake HTTPS proxy (same fixture as test_private_access); no Tailscale.
"""
import json
import unittest
from engine_support import temp_home  # noqa: F401  (fixture module path)
from jarvis_engine import autonomy
from jarvis_gui import phone_policy as pp, private_access as access, server
import test_private_access as tpa

PASSWORD = tpa.PASSWORD


class Phone(unittest.TestCase):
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

    def level(self, area):
        return autonomy.levels(self.conn)[area]

    def log_rows(self, code):
        return self.conn.execute("SELECT actor, detail FROM action_log WHERE code=? ORDER BY id", (code,)).fetchall()

    # ------------------------------------------------------------ the table
    def test_every_post_route_has_a_class(self):
        for path in server.POST_ROUTES:
            with self.subTest(path=path):
                self.assertIn(pp.classify(path, {"action": "x"}, server.POST_ROUTES), (pp.STEP_UP, pp.PC_ONLY, pp.FREE))
        self.assertLessEqual(pp.PC_ONLY_ROUTES | pp.FREE_ROUTES, set(server.POST_ROUTES))
        self.assertEqual(pp.classify("/api/nope", {}, server.POST_ROUTES), pp.REFUSE)
        self.assertEqual(pp.classify("/api/chat", ["send"], server.POST_ROUTES), pp.REFUSE)
        self.assertEqual(access.REMOTE_POSTS, pp.FREE_ROUTES)

    def test_direction_comes_from_the_body_not_a_client_field(self):
        r = server.POST_ROUTES
        self.assertEqual(pp.classify("/api/autonomy", {"area": "mail", "level": "off"}, r), pp.FREE)
        self.assertEqual(pp.classify("/api/autonomy", {"area": "mail", "level": "on"}, r), pp.STEP_UP)
        self.assertEqual(pp.classify("/api/autonomy", {"area": "mail", "level": "on", "direction": "lower"}, r), pp.STEP_UP)
        self.assertEqual(pp.classify("/api/chat", {"action": "send", "text": "x"}, r), pp.FREE)
        self.assertEqual(pp.classify("/api/chat", {"action": "confirm", "id": 1}, r), pp.STEP_UP)
        self.assertEqual(pp.classify("/api/runtime/pause", {"target": "all"}, r), pp.FREE)
        self.assertEqual(pp.classify("/api/runtime/resume", {"target": "all"}, r), pp.STEP_UP)
        self.assertEqual(pp.classify("/api/send", {"action": "send"}, r), pp.STEP_UP)

    # ------------------------------------------------------------ free, step-up, PC-only over HTTP
    def test_turning_down_needs_no_password(self):
        self.login()
        self.assertEqual(self.post("/api/autonomy", {"area": "mail", "level": "off"})[0], 200)
        self.assertEqual(self.level("mail"), "off")
        self.assertEqual(self.post("/api/chat", {"action": "send", "text": "Fixture chat message"})[0], 200)
        rows = self.log_rows("phone_action")
        self.assertTrue(rows and all(a == "cj_phone" for a, _ in rows))
        self.assertIn("step_up=no", rows[0][1])

    def test_stolen_cookie_without_password_raises_nothing(self):
        self.login()
        self.post("/api/autonomy", {"area": "agents", "level": "off"})
        status, data = self.post("/api/autonomy", {"area": "agents", "level": "on"})
        self.assertEqual(status, 403)
        self.assertTrue(data.get("step_up_required"))
        self.assertEqual(self.level("agents"), "off")
        status, data = self.post("/api/runtime/resume", {"target": "all"})
        self.assertEqual((status, data.get("step_up_required")), (403, True))
        status, data = self.post("/api/chat", {"action": "confirm", "id": 1})
        self.assertEqual((status, data.get("step_up_required")), (403, True))
        for path in sorted(set(server.POST_ROUTES) - pp.FREE_ROUTES - pp.PC_ONLY_ROUTES):
            with self.subTest(path=path):
                self.assertEqual(self.post(path, {"action": "x"})[0], 403)

    def test_password_on_the_request_raises_and_never_reaches_the_engine(self):
        self.login()
        self.post("/api/autonomy", {"area": "agents", "level": "off"})
        # runtime.autonomy demands exactly {"area", "level"}: a 200 proves the password was taken out first
        status, data = self.post("/api/autonomy", {"area": "agents", "level": "on"}, PASSWORD)
        self.assertEqual(status, 200, data)
        self.assertEqual(self.level("agents"), "on")
        self.assertEqual(autonomy.history(self.conn)[0]["device"], "phone")
        rows = self.log_rows("phone_action")
        self.assertIn("step_up=yes", rows[-1][1])
        dump = json.dumps(self.conn.execute("SELECT * FROM action_log").fetchall())
        self.assertNotIn(PASSWORD, dump)
        self.assertNotIn("step_up_password", dump)

    def test_wrong_passwords_refuse_and_three_end_the_session(self):
        self.login()
        for _ in range(2):
            status, data = self.post("/api/runtime/resume", {"target": "all"}, "wrong disposable passphrase")
            self.assertEqual(status, 403)
            self.assertFalse(data.get("step_up_required"))
        self.assertEqual(self.request("/api/runtime")[0], 200)
        self.post("/api/runtime/resume", {"target": "all"}, "wrong disposable passphrase")
        self.assertEqual(self.request("/api/runtime")[0], 401)
        self.assertEqual([c for (c,) in self.conn.execute("SELECT code FROM action_log WHERE code LIKE 'phone_step_up_%' ORDER BY id")],
                         ["phone_step_up_refused", "phone_step_up_refused", "phone_step_up_ended"])
        self.assertEqual(self.log_rows("phone_action"), [])

    def test_step_up_shares_the_login_rate_limit(self):
        self.login()  # a right password uses nothing (v1.1.42)
        for _ in range(5):
            self.srv.sessions.attempts.append(self.now)
        status, _ = self.post("/api/runtime/resume", {"target": "all"}, PASSWORD)
        self.assertEqual(status, 429)

    def test_folder_routes_stay_at_the_pc(self):  # v1.1.42 (audit v1.1.41 L1)
        for path in ("/api/library", "/api/local-context"):
            self.assertEqual(pp.classify(path, {"action": "ask"}, server.POST_ROUTES), pp.PC_ONLY)

    def test_right_passwords_never_lock_cj_out(self):
        self.login()
        for _ in range(8):
            self.assertEqual(self.post("/api/runtime/resume", {"target": "all"}, PASSWORD)[0], 200)
        self.assertEqual(self.srv.sessions.attempts, [])

    def test_pc_only_routes_refused_even_with_password(self):
        self.login()
        for path in sorted(pp.PC_ONLY_ROUTES):
            with self.subTest(path=path):
                status, data = self.post(path, {"action": "x"}, PASSWORD)
                self.assertEqual(status, 403)
                self.assertFalse(data.get("step_up_required"))

    def test_large_bodies_stay_at_the_pc(self):
        self.login()
        status, _ = self.post("/api/memory/write", {"action": "import", "base64": "A" * (70 * 1024)}, PASSWORD)
        self.assertEqual(status, 403)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM memory_original").fetchone()[0], 0)

    # ------------------------------------------------------------ sessions
    def test_sessions_last_twelve_hours(self):
        _s, headers, _b = self.login()
        self.assertIn("Max-Age=43200", headers["Set-Cookie"])
        self.now += 11 * 3600
        self.assertEqual(self.request("/api/runtime")[0], 200)
        self.now += 3600
        self.assertEqual(self.request("/api/runtime")[0], 401)

    def test_sign_out_everywhere(self):
        self.login()
        other, _ = self.srv.sessions.login(PASSWORD, access.settings(self.conn))
        cfg = access.settings(self.conn)
        self.assertTrue(self.srv.sessions.authorized(other, cfg))
        status = self.request("/logout-all", "POST", {})[0]
        self.assertEqual(status, 303)
        self.assertFalse(self.srv.sessions.authorized(other, cfg))
        self.assertEqual(self.request("/api/runtime")[0], 401)
        self.assertEqual(len(self.log_rows("phone_sign_out_all")), 1)
        self.cookie = None
        self.assertEqual(self.request("/logout-all", "POST", {})[0], 401)

    def test_sign_out_everywhere_needs_the_app_token(self):
        self.login()
        self.assertEqual(self.request("/logout-all", "POST", {}, token=False)[0], 403)
        self.assertEqual(self.request("/api/runtime")[0], 200)

    def test_page_script_offers_the_password_dialog(self):
        self.assertIn("step_up_required", access.SESSION_SCRIPT)
        self.assertIn("type='password'", access.SESSION_SCRIPT.replace('"', "'"))
        self.assertIn("/logout-all", access.SESSION_SCRIPT)
        self.assertNotIn("localStorage", access.SESSION_SCRIPT)
        self.assertNotIn("sessionStorage", access.SESSION_SCRIPT)


class EngineSide(unittest.TestCase):
    def conn(self):
        import sqlite3
        c = sqlite3.connect(":memory:")
        c.execute("CREATE TABLE engine_state (key TEXT PRIMARY KEY, value TEXT, ts TEXT)")
        return c

    def test_phone_needs_a_fresh_password_to_turn_an_area_on(self):
        c = self.conn()
        autonomy.set_level(c, None, "mail", "off", "cj_phone")
        for step_up in (None, "window", True, "yes"):
            with self.assertRaises(PermissionError, msg=step_up):
                autonomy.set_level(c, None, "mail", "on", "cj_phone", step_up=step_up)
        autonomy.set_level(c, None, "mail", "on", "cj_phone", step_up="fresh")
        self.assertEqual(autonomy.levels(c)["mail"], "on")

    def test_step_up_means_nothing_for_other_actors(self):
        c = self.conn()
        for actor in ("agent", "core", "chat", "cj"):
            with self.assertRaises(PermissionError, msg=actor):
                autonomy.set_level(c, None, "mail", "off", actor, step_up="fresh")

    def test_phone_is_not_a_cj_actor(self):
        from jarvis_engine import control
        self.assertNotIn("cj_phone", control.CJ_ACTORS)

    def test_pc_handler_never_asks_for_a_password(self):
        self.assertEqual(server.Handler._admit_body.__qualname__, "Handler._admit_body")
        h = server.Handler.__new__(server.Handler)
        self.assertEqual(h._admit_body("/api/autonomy", {"area": "mail", "level": "on"}), (True, {"area": "mail", "level": "on"}))


if __name__ == "__main__":
    unittest.main()
