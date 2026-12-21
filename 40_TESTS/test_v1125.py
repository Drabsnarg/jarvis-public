"""v1.1.25 (D126), test-first: every test here fails on the v1.1.24 code commit de321a7 and passes after the fix,
except two by design: test_parse_plan_itself_is_unchanged (a guard: parse_plan's source must stay as it is at
de321a7) and the captured gpt-oss replies test (skipped there and wherever the fixture file is absent).

Item 1, Gmail authorization failure alert: one notice per failure streak naming the fix, a cleared notice when it
works again, Gmail auth status in doctor/health, no extra Google calls.
Item 2, gpt-oss planner adapter: native tool-call replies become the normal PLAN line, then every parse_plan check
runs unchanged (grants, tool allowlist, step limits, refusals).
Item 3, model manager LOW: Test load and switch load the model with the host keep-alive (the brain setting), not 30 min.
Imports of new names are inside the tests, so each test fails on its own on the old commit."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_brain as tb  # noqa: E402
import test_v1123 as t23  # noqa: E402  (FakeApi and digests only; its test classes are not re-collected)
from jarvis_engine import brain, ollama  # noqa: E402


# ---------------------------------------------------------------- item 3: Test load keep-alive follows the host
class ManagerKeepAlive(tb.BrainCase):
    def seeded(self):
        from jarvis_engine import local_models as lm
        installed = {"qwen3:8b": t23.D8, "qwen3:14b": t23.D14, "gpt-oss:20b": t23.D20}
        lm.seed(self.conn, installed)
        brain.record_models(self.conn, True, list(installed), digests=installed)
        return lm, t23.FakeApi(installed)

    @staticmethod
    def loads(api, name):
        """keep_alive of every generate that loads `name` (keep_alive 0 is an unload)."""
        return [c[2] for c in api.calls if c[0] == "generate" and c[1] == name and c[2] != 0]

    def test_test_load_sends_no_keep_alive_with_the_host_default(self):
        lm, api = self.seeded()
        self.assertEqual(brain.keep_alive(self.conn), "host")
        r = lm.test(self.conn, self.log, "qwen3:14b", "cj_gui", api)
        self.assertTrue(r["answers"] and r["plan_ok"])
        ka = self.loads(api, "qwen3:14b")
        self.assertEqual(len(ka), 2, "answer check + PLAN check")
        self.assertEqual(ka, [None, None], "host setting: no keep_alive sent, Ollama's OLLAMA_KEEP_ALIVE (24h) applies")

    def test_switch_load_follows_the_host_setting_too(self):
        lm, api = self.seeded()
        lm.switch(self.conn, self.log, "qwen3:14b", "cj_gui", api, api.installed)
        self.assertEqual(self.loads(api, "qwen3:14b"), [None])

    def test_cj_keep_alive_choice_is_what_the_manager_sends(self):
        lm, api = self.seeded()
        for choice in ("4h", "always", "30m"):
            with self.subTest(choice=choice):
                brain.set_local_option(self.conn, self.log, "keep_alive", choice, "cj_cli")
                api.calls.clear()
                lm.test(self.conn, self.log, "qwen3:14b", "cj_gui", api)
                self.assertEqual(set(self.loads(api, "qwen3:14b")), {ollama.KEEP_ALIVE[choice]})

    def test_keep_alive_off_still_loads_for_the_test(self):
        """'off' (unload right after each answer) must not turn the Test load into an unload (keep_alive 0): the model
        stays loaded briefly (as re-check fit does, 5m) so the GPU fit can be read."""
        lm, api = self.seeded()
        brain.set_local_option(self.conn, self.log, "keep_alive", "off", "cj_cli")
        r = lm.test(self.conn, self.log, "qwen3:14b", "cj_gui", api)
        self.assertTrue(r["answers"] and r["plan_ok"], "the test still loads and answers")
        self.assertEqual(r["gpu_pct"], 100, "fit read while loaded")
        self.assertEqual(set(self.loads(api, "qwen3:14b")), {"5m"})

    def test_no_hardcoded_30m_left_in_the_manager_loads(self):
        src = (Path(__file__).resolve().parents[1] / "20_SRC" / "jarvis_engine" / "local_models.py").read_text(encoding="utf-8")
        self.assertNotIn('keep_alive="30m"', src)


# ---------------------------------------------------------------- item 1: Gmail authorization failure alert
import io  # noqa: E402
import urllib.error  # noqa: E402
import urllib.parse  # noqa: E402

import test_gmail_production as tgp  # noqa: E402  (MemoryCredentials, Response)
import test_gmail_workflows as tgw  # noqa: E402  (WorkflowCase)
from engine_support import temp_home  # noqa: E402
from jarvis_engine import accounts, actionlog, availability, db, gmail_oauth, gmail_workflows, notifications  # noqa: E402
from jarvis_engine.gmail_api_transport import SCOPE  # noqa: E402

ACCOUNT = "a" * 32
REFRESH = "refresh-SENTINEL-fixture"


def http_error(code):
    return urllib.error.HTTPError(gmail_oauth.TOKEN_URL, code, "x", {}, io.BytesIO(b'{"error":"invalid_grant"}'))


class Google:
    """A fake Google: the token refresh answers `refresh` (an HTTP code to raise, or "ok"); the API answers `api`."""

    def __init__(self, refresh="ok", api="ok"):
        self.refresh, self.api, self.calls = refresh, api, []

    def __call__(self, req, timeout=0):
        self.calls.append(req.full_url)
        if req.full_url == gmail_oauth.TOKEN_URL:
            if self.refresh != "ok":
                raise http_error(self.refresh) if isinstance(self.refresh, int) else self.refresh
            return tgp.Response({"access_token": "access-new-fixture", "expires_in": 3600})
        if self.api != "ok":
            raise http_error(self.api) if isinstance(self.api, int) else self.api
        return tgp.Response({"emailAddress": "cj@example.test"})

    def token_calls(self):
        return sum(1 for u in self.calls if u == gmail_oauth.TOKEN_URL)


class Watch:
    def __init__(self, blocked=()):
        self.events, self._blocked = [], set(blocked)

    def blocked(self, fp):
        return fp in self._blocked

    def failed(self, fp, why):
        self.events.append(("failed", fp, why))

    def worked(self):
        self.events.append(("worked",))


class AuthDetection(unittest.TestCase):
    def setUp(self):
        self.vault = gmail_oauth.GmailVault(tgp.MemoryCredentials())
        self.vault.set_client_secret(ACCOUNT, "client-secret-fixture")
        self.expired()

    def expired(self, refresh=REFRESH):
        self.vault.put(ACCOUNT, {"access_token": "old", "refresh_token": refresh, "scope": SCOPE, "expires_at": 1})

    def transport(self, google, watch=None):
        t = gmail_oauth.GmailRestTransport(ACCOUNT, "fixture.apps.googleusercontent.com", self.vault, google)
        t.auth_watch = watch
        return t

    def test_a_refused_refresh_is_an_auth_failure_that_names_the_fix(self):
        for code in (400, 401):
            with self.subTest(code=code), self.assertRaises(gmail_oauth.OAuthAuthFailed) as cm:
                self.transport(Google(refresh=code)).identity()
            self.assertIsInstance(cm.exception, gmail_oauth.OAuthRefused, "callers that catch OAuthRefused still do")
            self.assertIn("Reconnect Gmail in Settings", str(cm.exception))
            self.assertNotIn(REFRESH, str(cm.exception))

    def test_an_error_body_and_a_missing_refresh_token_are_auth_failures_too(self):
        def denied(_req, timeout=0):
            return tgp.Response({"error": "invalid_grant"})
        with self.assertRaises(gmail_oauth.OAuthAuthFailed):
            self.transport(denied).identity()
        self.vault.put(ACCOUNT, {"access_token": "old", "scope": SCOPE, "expires_at": 1})
        with self.assertRaises(gmail_oauth.OAuthAuthFailed):
            self.transport(Google()).identity()

    def test_network_trouble_and_server_errors_are_not_auth_failures(self):
        for bad in (TimeoutError("t"), urllib.error.URLError("down"), 500, 503):
            with self.subTest(bad=bad), self.assertRaises(gmail_oauth.OAuthRefused) as cm:
                self.transport(Google(refresh=bad)).identity()
            self.assertNotIsInstance(cm.exception, gmail_oauth.OAuthAuthFailed)

    def test_a_401_from_the_gmail_api_is_an_auth_failure_but_403_and_500_are_not(self):
        self.vault.put(ACCOUNT, {"access_token": "live", "refresh_token": REFRESH, "scope": SCOPE,
                                 "expires_at": 9999999999})
        with self.assertRaises(gmail_oauth.OAuthAuthFailed):
            self.transport(Google(api=401)).identity()
        for code in (403, 500):
            with self.subTest(code=code), self.assertRaises(gmail_oauth.OAuthRefused) as cm:
                self.transport(Google(api=code)).identity()
            self.assertNotIsInstance(cm.exception, gmail_oauth.OAuthAuthFailed)

    def test_the_watch_hears_one_failure_with_a_token_fingerprint_never_the_token(self):
        w = Watch()
        with self.assertRaises(gmail_oauth.OAuthAuthFailed):
            self.transport(Google(refresh=400), w).identity()
        self.assertEqual(len(w.events), 1)
        kind, fp, why = w.events[0]
        self.assertEqual(kind, "failed")
        self.assertNotIn(REFRESH, fp + why)
        self.assertRegex(fp, r"^[0-9a-f]{16}$")
        self.assertEqual(fp, gmail_oauth.token_fingerprint(REFRESH))

    def test_the_watch_hears_worked_once_per_transport(self):
        w, g = Watch(), Google()
        t = self.transport(g, w)
        t.identity(); t.identity(); t.identity()
        self.assertEqual(w.events, [("worked",)])

    def test_a_blocked_token_is_never_sent_to_google_again(self):
        """No retries that hammer Google: a refresh token Google already refused fails at once, without a call."""
        w, g = Watch(blocked={gmail_oauth.token_fingerprint(REFRESH)}), Google()
        with self.assertRaises(gmail_oauth.OAuthAuthFailed) as cm:
            self.transport(g, w).identity()
        self.assertEqual(g.calls, [], "no request reached Google")
        self.assertIn("Reconnect Gmail in Settings", str(cm.exception))
        self.expired("refresh-after-reconnect")  # CJ reconnects: a new refresh token is tried normally
        self.transport(g, w).identity()
        self.assertEqual(g.token_calls(), 1)

    def test_a_refused_refresh_is_tried_once_per_call_not_retried(self):
        g = Google(refresh=400)
        with self.assertRaises(gmail_oauth.OAuthAuthFailed):
            self.transport(g).identity()
        self.assertEqual(g.token_calls(), 1)


class AuthStreak(unittest.TestCase):
    def setUp(self):
        fixture = temp_home()
        base, home, vols = fixture.__enter__()
        self.addCleanup(fixture.__exit__, None, None, None)
        self.store = db.Store(home, base, vols)
        from jarvis_engine import gmail_auth
        self.ga = gmail_auth

    def watch(self):
        return self.ga.Watch(self.store.connect, ACCOUNT)

    def notes(self, source=None):
        with self.store.connect() as c:
            rows = c.execute("SELECT source, source_key, title, explanation, source_state, priority FROM notification "
                             "ORDER BY created_at, rowid").fetchall()
        return [r for r in rows if source is None or r[0] == source]

    def toasts(self):
        with self.store.connect() as c:
            return json.loads(availability._get(c, "mailwatch:toasts") or "[]")

    def test_one_notice_per_failure_streak_naming_the_fix(self):
        w = self.watch()
        for _ in range(5):
            w.failed("f" * 16, "HTTPError")
        alerts = [n for n in self.notes(self.ga.SOURCE) if n[4] != "resolved"]
        self.assertEqual(len(alerts), 1, "five failed calls, one notice")
        self.assertIn("Reconnect Gmail in Settings", alerts[0][3])
        self.assertEqual(alerts[0][5], "high")
        with self.store.connect() as c:
            st = self.ga.status(c)[ACCOUNT]
        self.assertEqual((st["state"], st["failures"]), ("failed", 5))

    def test_the_tray_channel_inbox_watcher_uses_gets_one_toast_per_streak(self):
        w = self.watch()
        for _ in range(3):
            w.failed("f" * 16, "HTTPError")
        self.assertEqual(len([t for t in self.toasts() if "Gmail" in t["heading"]]), 1)

    def test_working_again_clears_the_notice_and_says_so_once(self):
        w = self.watch()
        w.failed("f" * 16, "HTTPError")
        w2 = self.watch()
        w2.worked(); w2.worked()
        states = [n[4] for n in self.notes(self.ga.SOURCE)]
        self.assertEqual(states, ["resolved"], "the alert is cleared")
        ok = self.notes(self.ga.SOURCE_OK)
        self.assertEqual(len(ok), 1, "one 'works again' notice")
        self.assertIn("works again", ok[0][2])
        with self.store.connect() as c:
            self.assertEqual(self.ga.status(c)[ACCOUNT]["state"], "ok")
        w3 = self.watch()
        w3.failed("e" * 16, "HTTPError")  # a new streak: a new notice
        self.assertEqual([n[4] for n in self.notes(self.ga.SOURCE)], ["resolved", "current"])

    def test_worked_without_an_earlier_failure_posts_nothing(self):
        self.watch().worked()
        self.assertEqual(self.notes(), [])

    def test_blocked_only_for_the_refused_token(self):
        w = self.watch()
        self.assertFalse(w.blocked("f" * 16))
        w.failed("f" * 16, "HTTPError")
        self.assertTrue(self.watch().blocked("f" * 16), "another process sees the same streak")
        self.assertFalse(self.watch().blocked("e" * 16))
        self.watch().worked()
        self.assertFalse(self.watch().blocked("f" * 16))

    def test_no_token_or_address_is_stored(self):
        self.watch().failed("f" * 16, "HTTPError")
        with self.store.connect() as c:
            raw = availability._get(c, self.ga.STATE_PREFIX + ACCOUNT)
        self.assertNotIn(REFRESH, raw)
        self.assertNotIn("@", raw)


class AuthEndToEnd(tgw.WorkflowCase):
    """The real GmailRestTransport behind GmailAccess (no transport factory), a fake Google opener."""

    def access_with(self, google):
        return gmail_workflows.GmailAccess(self.home, self.base, self.vols, vault=self.vault, opener=google,
                                           clock=lambda: self.now[0])

    def expire(self, ident):
        self.vault.put(ident, {"access_token": "old", "refresh_token": REFRESH, "scope": SCOPE, "expires_at": 1})

    def alerts(self):
        from jarvis_engine import gmail_auth
        with self.store.connect() as c:
            return [r[0] for r in c.execute("SELECT source_state FROM notification WHERE source=?", (gmail_auth.SOURCE,))]

    def test_agent_and_dashboard_services_report_failures_and_recovery(self):
        ident = self._account()
        self.expire(ident)
        g = Google(refresh=400)
        flows = self.access_with(g).service(read_only=True)
        try:
            with self.assertRaises(gmail_oauth.OAuthAuthFailed):
                flows.transport.identity()
        finally:
            flows.close()
        for read_only in (False, True):  # later runs (agent or dashboard): refused at once with the fix named
            with self.subTest(read_only=read_only), self.assertRaises(gmail_workflows.GmailUnavailable) as cm:
                self.access_with(g).service(read_only=read_only)
            self.assertEqual(cm.exception.state, "auth_failed")
            self.assertIn("Reconnect Gmail in Settings", cm.exception.reason)
        self.assertEqual(self.alerts(), ["current"], "one notice for the streak")
        self.assertEqual(g.token_calls(), 1, "after Google refused the token it is not sent again")
        with self.store.connect() as c:
            self.assertEqual(self.access_with(g).overview(c)["accounts"][0]["state"], "auth_failed")
            self.assertIn("Reconnect Gmail in Settings", self.access_with(g).overview(c)["reason"])
        self.vault.put(ident, {"access_token": "old", "refresh_token": "refresh-after-reconnect", "scope": SCOPE,
                               "expires_at": 1})
        g.refresh = "ok"
        flows = self.access_with(g).service(read_only=True)
        try:
            flows.transport.identity()
        finally:
            flows.close()
        self.assertEqual(self.alerts(), ["resolved"])
        with self.store.connect() as c:
            self.assertEqual(self.access_with(g).overview(c)["state"], "connected")

    def test_the_dashboard_connector_triage_reports_too(self):
        from jarvis_gui import runtime as gui_runtime
        ident = self._account()
        self.expire(ident)
        view = gui_runtime.RuntimeView(self.home, self.base, self.vols)
        self.addCleanup(view.close)
        connector = gmail_oauth.GmailConnector(view, vault=self.vault, opener=Google(refresh=400))
        self.addCleanup(connector.close)
        view._gmail_connector = connector
        with self.assertRaises(gui_runtime.RuntimeRefused) as cm:
            view.gmail_action({"action": "test", "account_id": ident})
        self.assertIn("Reconnect Gmail in Settings", str(cm.exception.args))
        self.assertEqual(self.alerts(), ["current"])
        row = [a for a in view.gmail_connections()["accounts"] if a["id"] == ident][0]
        self.assertEqual(row["status"], "expired", "the card shows 'Reconnect your account', not 'connected'")
        self.assertEqual(row["auth"]["state"], "failed")


class AuthDoctor(unittest.TestCase):
    def test_doctor_shows_gmail_authorization_status(self):
        import test_backup as tbk
        case = tbk.Commands("test_backup_now_and_the_doctor")  # its CLI fixture only; its own test is not run here
        case.setUp()
        self.addCleanup(case.doCleanups)
        from jarvis_engine import gmail_auth
        code, text = case.cli("doctor")
        self.assertIn("[info] Gmail authorization: no Gmail call recorded yet", text)
        store = db.Store(case.home, case.base, case.vols)
        gmail_auth.Watch(store.connect, ACCOUNT).failed("f" * 16, "HTTPError")
        code, text = case.cli("doctor")
        self.assertIn("[PROBLEM] Gmail authorization failed", text)
        self.assertIn("Reconnect Gmail in Settings", text)
        gmail_auth.Watch(store.connect, ACCOUNT).worked()
        code, text = case.cli("doctor")
        self.assertIn("[ok] Gmail authorization works", text)


# ---------------------------------------------------------------- item 2: gpt-oss native tool-call planner replies
from jarvis_engine import config, task_record as tr  # noqa: E402
from jarvis_engine.openai_compat import AttemptRequest, ProviderError  # noqa: E402

CAPTURED = Path(__file__).resolve().parent / "v1125_gptoss_replies.json"


def call(name, args):
    return {"function": {"name": name, "arguments": args}}


def ollama_reply(content="", tool_calls=None):
    msg = {"role": "assistant", "content": content}
    if tool_calls is not None:
        msg["tool_calls"] = tool_calls
    return json.dumps({"message": msg, "done": True, "done_reason": "stop", "eval_count": 70,
                       "eval_duration": 1000000000}).encode()


class NativePlan(unittest.TestCase):
    WEB = {"web_search", "web_fetch"}

    def provider(self, body):
        sent = []

        def transport(url, headers, data, timeout, stream=False):
            sent.append(json.loads(data))
            return 200, body
        return ollama.OllamaProvider(config.load().providers["ollama"], transport=transport), sent

    def test_tool_calls_become_one_plan_step_each_in_order(self):
        text = tr.plan_from_tool_calls([call("web_search", {"query": "rust stable release", "count": 5}),
                                        call("web_fetch", {"url": "https://blog.rust-lang.org/"})])
        self.assertTrue(text.startswith("PLAN "))
        steps = tr.parse_plan(text, self.WEB, 10)
        self.assertEqual([s["tool"] for s in steps], ["web_search", "web_fetch"])
        self.assertEqual(steps[0]["args"], {"query": "rust stable release", "count": 5})
        self.assertIsNone(steps[1]["args"], "a URL planned before the search ran is still picked at the step")
        self.assertEqual(steps[0]["check_kind"], "tool_ok")

    def test_a_plan_tool_call_holding_steps_is_used_as_the_plan(self):
        steps = [{"tool": "web_search", "args": {"query": "q", "count": 5}, "expect": "results",
                  "check": {"kind": "min_items", "field": "results", "n": 1}}]
        for name in ("PLAN", "plan", "functions.PLAN"):
            with self.subTest(name=name):
                got = tr.parse_plan(tr.plan_from_tool_calls([call(name, {"steps": steps})]), self.WEB, 10)
                self.assertEqual((got[0]["tool"], got[0]["check_kind"]), ("web_search", "min_items"))

    def test_arguments_as_a_json_string_and_the_functions_prefix(self):
        text = tr.plan_from_tool_calls([{"function": {"name": "functions.web_search", "arguments": '{"query": "x"}'}}])
        self.assertEqual(tr.parse_plan(text, self.WEB, 10)[0]["args"], {"query": "x"})

    def test_every_parse_plan_check_still_applies_to_a_converted_plan(self):
        cases = [
            ([call("shell", {"cmd": "dir"})], "bad_plan"),                                  # not granted
            ([call("use_ai", {})], "bad_plan"),                                             # never a step
            ([call("web_search", {"query": str(i)}) for i in range(11)], "bad_plan"),      # step limit
            ([call("gmail", {"op": "label", "ids": ["1"], "label": "JARVIS/Spam"})], "fixed_gmail_workflow"),
            ([call("gmail", {"op": "trash", "ids": ["1"]})], "fixed_gmail_workflow"),       # planned mail change
            ([call("gmail", {"op": "send"})], "bad_plan"),                                  # op not granted
            ([call("PLAN", {"steps": [{"tool": "web_search", "args": {}, "expect": "", "check": {"kind": "answer_written"}}]})],
             "bad_plan"),                                                                    # check kinds
            ([call("PLAN", {"steps": []})], "bad_plan"),
            ([], "no_plan"),
        ]
        granted = {"web_search", "web_fetch", "gmail"}
        for calls, code in cases:
            with self.subTest(calls=str(calls)[:80]), self.assertRaises(tr.PlanRefused) as cm:
                tr.parse_plan(tr.plan_from_tool_calls(calls), granted, 10, gmail_ops={"search", "read"})
            self.assertEqual(cm.exception.code, code)

    def test_malformed_calls_give_no_plan_not_a_crash(self):
        for bad in (None, "x", [None], [{"function": "x"}], [{"function": {"name": 5}}],
                    [{"function": {"name": "web_search", "arguments": "{not json"}}], [call("web_search", [1, 2])]):
            with self.subTest(bad=bad), self.assertRaises(tr.PlanRefused) as cm:
                tr.parse_plan(tr.plan_from_tool_calls(bad), self.WEB, 10)
            self.assertEqual(cm.exception.code, "no_plan")

    def test_parse_plan_itself_is_unchanged(self):
        import hashlib, inspect
        src = inspect.getsource(tr.parse_plan)
        self.assertEqual(hashlib.sha256(src.encode()).hexdigest()[:16], PARSE_PLAN_SHA16,
                         "v1.1.25 item 2 must not change parse_plan (grants, allowlist, limits, refusals)")

    def test_the_adapter_converts_only_when_the_planner_asks(self):
        body = ollama_reply("", [call("web_search", {"query": "python latest release", "count": 5})])
        p, sent = self.provider(body)
        reply = p.attempt(AttemptRequest("Task from CJ: q", system="PLANNING.", timeout_s=5, native_plan=True), None)
        self.assertEqual(tr.parse_plan(reply.text, self.WEB, 10)[0]["tool"], "web_search")
        self.assertNotIn("tools", sent[0], "no tools are offered: the planner still asks for a PLAN line")
        self.assertIsNone(reply.tool_call, "nothing runs from the reply: the plan goes through parse_plan")
        p, _ = self.provider(body)
        with self.assertRaises(ProviderError) as cm:  # chat and every other caller: unchanged
            p.attempt(AttemptRequest("q", timeout_s=5), None)
        self.assertEqual(cm.exception.category, "empty_reply")

    def test_a_bare_steps_object_is_read_as_the_plan_line_on_the_plan_call_only(self):
        """gpt-oss's own form (captured, prompt 7): the PLAN object without the word PLAN."""
        bare = '{"steps":[{"tool":"web_search","args":{"query":"q"},"expect":"r","check":{"kind":"tool_ok"}}]}'
        p, _ = self.provider(ollama_reply(bare))
        reply = p.attempt(AttemptRequest("q", timeout_s=5, native_plan=True), None)
        self.assertEqual(tr.parse_plan(reply.text, self.WEB, 10)[0]["tool"], "web_search")
        p, _ = self.provider(ollama_reply(bare))
        self.assertEqual(p.attempt(AttemptRequest("q", timeout_s=5), None).text, bare, "other callers: unchanged")
        for other in ('{"answer": 1}', "Here is my plan: {\"steps\": []}", "{not json"):
            with self.subTest(other=other):
                p, _ = self.provider(ollama_reply(other))
                self.assertEqual(p.attempt(AttemptRequest("q", timeout_s=5, native_plan=True), None).text, other)

    def test_a_plan_line_in_the_text_wins_over_tool_calls(self):
        line = 'PLAN {"steps": [{"tool": "web_fetch", "args": null, "expect": "", "check": {"kind": "tool_ok"}}]}'
        p, _ = self.provider(ollama_reply(line, [call("web_search", {"query": "q"})]))
        reply = p.attempt(AttemptRequest("q", timeout_s=5, native_plan=True), None)
        self.assertEqual(reply.text, line)

    def test_the_wrapper_and_planner_pass_native_plan_for_the_planning_call_only(self):
        from jarvis_engine import planner, wrapper
        import inspect
        self.assertIn("native_plan", inspect.signature(wrapper.call).parameters)
        src = inspect.getsource(planner.run)
        self.assertEqual(src.count("native_plan=True"), 1, "the plan call only")
        self.assertIn("native_plan", inspect.getsource(wrapper._local_request))

    @unittest.skipUnless(CAPTURED.exists(), "captured gpt-oss replies (30_SCRIPTS/v1125_planner_bench.py --mode capture)")
    def test_captured_gpt_oss_replies_become_valid_plans_through_the_adapter(self):
        data = json.loads(CAPTURED.read_text(encoding="utf-8"))
        rows = data["rows"]
        self.assertEqual(len(rows), 10)
        for r in rows:
            with self.subTest(n=r["n"]):
                p, _ = self.provider(ollama_reply(r["content"], r["tool_calls"]))
                if r["expect"] == "empty_reply":  # it reasoned until its budget ended: a plain reason, never a plan
                    with self.assertRaises(ProviderError):
                        p.attempt(AttemptRequest("q", timeout_s=5, native_plan=True), None)
                    continue
                reply = p.attempt(AttemptRequest("q", timeout_s=5, native_plan=True), None)
                granted = set(r["tools"])
                if r["expect"] == "valid":
                    steps = tr.parse_plan(reply.text, granted, 10, gmail_ops=set(r.get("gmail_ops") or []) or None)
                    self.assertTrue(all(s["tool"] in granted for s in steps))
                else:
                    with self.assertRaises(tr.PlanRefused) as cm:
                        tr.parse_plan(reply.text, granted, 10, gmail_ops=set(r.get("gmail_ops") or []) or None)
                    self.assertEqual(cm.exception.code, r["expect"])


# inspect.getsource(task_record.parse_plan): "4fdc0588a3be1853" at de321a7; changed on purpose by v1.1.30 (D145, the
# gmail op-check and the kept planned op; test_v1130_plan_op), re-pinned to the new source; still a tripwire after it
PARSE_PLAN_SHA16 = "8baded2a7b3e72b6"


if __name__ == "__main__":
    unittest.main()
