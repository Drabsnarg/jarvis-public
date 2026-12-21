"""v1.1.23 (D121), test-first: every test here fails on the v1.1.22 tag commit e3ca75b and passes after the fix.

Item 1, the subscription AI lanes (claude -p, codex exec): adapter contract (tools off, empty temporary folder,
subscription auth only, no API key), the wrapper's lane rules (central permission check, CJ's runtime cap
default 0, never mail-tainted content, query privacy by origin, fall back but never to a paid API, cancel and
timeout) and the real process runner (the whole process tree ends on timeout and cancel).
Item 2, small fixes: (a) chat keep_alive follows the host; (b) audit LOW 4 older-draft delete refused; (c) audit
LOW 1 card text + already-labelled skip; (d) a schedule fits the run cap; (e) built-in search routing; (g) the
v1.1.22 r1 LOWs (regression pins).
Imports of new modules are inside the tests, so each test fails on its own on the old commit."""
import dataclasses
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import FakeKeyBackend, config_dict, forbid_network_and_spawn, temp_home  # noqa: E402
from jarvis_engine import config, db, pause, trace  # noqa: E402
from jarvis_engine.keystore import KeyStore  # noqa: E402
from jarvis_engine.openai_compat import AttemptRequest, ProviderError, Reply  # noqa: E402

CLAUDE_EXE = "C:\\fake\\claude.exe"
CODEX_EXE = "C:\\fake\\codex.exe"
SUB_AUTH = json.dumps({"loggedIn": True, "authMethod": "claude.ai", "apiProvider": "firstParty",
                       "subscriptionType": "pro"})
CLAUDE_OK = json.dumps({"type": "result", "subtype": "success", "is_error": False, "num_turns": 1,
                        "permission_denials": [], "result": " the answer "})
CODEX_OK = "\n".join(json.dumps(e) for e in (
    {"type": "thread.started"}, {"type": "turn.started"},
    {"type": "item.completed", "item": {"type": "agent_message", "text": "codex answer"}},
    {"type": "turn.completed", "usage": {"input_tokens": 3, "output_tokens": 2}}))


class Log:
    def __init__(self):
        self.rows = []

    def write(self, *a, **kw):
        self.rows.append((a, kw))


class Runner:
    """A fake CLI runner: answers the auth probe, then the model call; records argv, stdin, cwd state."""

    def __init__(self, auth=SUB_AUTH, out=CLAUDE_OK, code=0, raise_=None):
        self.auth, self.out, self.code, self.raise_, self.calls = auth, out, code, raise_, []

    def __call__(self, argv, stdin_text, env, timeout, cwd=None, cancelled=None, merge_stderr=False):
        self.calls.append({"argv": list(argv), "stdin": stdin_text, "env": dict(env), "cwd": cwd,
                           "cwd_empty": cwd is not None and os.path.isdir(cwd) and os.listdir(cwd) == [],
                           "merge": merge_stderr, "cancelled": cancelled})
        if argv[1:] in (["auth", "status", "--json"], ["login", "status"]):
            return 0, self.auth
        if self.raise_:
            raise self.raise_
        return self.code, self.out


def lane_cfg(kind, exe):
    d = config_dict()
    d["providers"][kind] = {"kind": kind, "model": "cli-subscription", "enabled": True, "needs_key": False,
                            "price_in_per_mtok": 0, "price_out_per_mtok": 0, "cap_per_day": 0, "executable": exe}
    return config.load(d).providers[kind]


# ---------------------------------------------------------------- item 1a: the claude -p adapter
class ClaudeAdapter(unittest.TestCase):
    def setUp(self):
        self._iso = forbid_network_and_spawn()
        self._iso.__enter__()
        self.addCleanup(self._iso.__exit__, None, None, None)
        self.cfg = lane_cfg("claude", CLAUDE_EXE)

    def cli(self, runner, env=None):
        from jarvis_engine import claude_cli
        return claude_cli.ClaudeCli(self.cfg, runner=runner, environ={"PATH": "p"} if env is None else env)

    def test_every_cli_tool_is_off_and_the_prompt_is_on_stdin(self):
        r = Runner()
        reply = self.cli(r).attempt(AttemptRequest("the prompt", system="sys"))
        self.assertEqual(reply.text, "the answer")
        auth, model = r.calls
        self.assertEqual(auth["argv"], [CLAUDE_EXE, "auth", "status", "--json"], "the subscription check runs first")
        argv = model["argv"]
        self.assertEqual(argv[:4], [CLAUDE_EXE, "-p", "--output-format", "json"])
        self.assertEqual(argv[argv.index("--tools") + 1], "", "no built-in tools")
        self.assertIn("--strict-mcp-config", argv)
        self.assertEqual(json.loads(argv[argv.index("--mcp-config") + 1]), {"mcpServers": {}})
        for flag in ("--safe-mode", "--disable-slash-commands", "--no-session-persistence", "--no-chrome"):
            self.assertIn(flag, argv)
        self.assertEqual(argv[argv.index("--permission-prompts") + 1], "none")
        for bad in ("--dangerously-skip-permissions", "--add-dir", "--allowedTools", "--bare"):
            self.assertNotIn(bad, argv)
        self.assertNotIn("the prompt", " ".join(argv), "the prompt is never on the command line")
        self.assertEqual(model["stdin"], "sys\n\nthe prompt")

    def test_it_runs_in_a_fresh_empty_folder_removed_afterwards(self):
        r = Runner()
        self.cli(r).attempt(AttemptRequest("x"))
        cwd = r.calls[1]["cwd"]
        self.assertTrue(r.calls[1]["cwd_empty"], "an empty temporary working folder")
        self.assertNotEqual(os.path.normcase(cwd), os.path.normcase(os.getcwd()))
        self.assertFalse(os.path.exists(cwd), "removed after the call")

    def test_an_api_key_or_provider_switch_in_the_environment_refuses_and_starts_nothing(self):
        for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL", "CLAUDE_CODE_USE_BEDROCK"):
            with self.subTest(name=name):
                r = Runner()
                with self.assertRaises(ProviderError) as cm:
                    self.cli(r, env={"PATH": "p", name: "x"}).attempt(AttemptRequest("x"))
                self.assertEqual(cm.exception.category, "key_present_blocked")
                self.assertEqual(r.calls, [])

    def test_a_non_subscription_sign_in_is_refused_before_the_model_runs(self):
        for auth in (json.dumps({"loggedIn": True, "authMethod": "api_key", "apiProvider": "firstParty"}),
                     json.dumps({"loggedIn": False}), json.dumps({"loggedIn": True, "authMethod": "claude.ai",
                                                                  "apiProvider": "bedrock"}), "not json"):
            with self.subTest(auth=auth[:30]):
                r = Runner(auth=auth)
                cli = self.cli(r)
                with self.assertRaises(ProviderError) as cm:
                    cli.attempt(AttemptRequest("x"))
                self.assertEqual(cm.exception.category, "not_subscription")
                self.assertEqual(len(r.calls), 1, "only the auth check ran")
                self.assertFalse(cli.last_spawned)

    def test_limits_errors_and_the_tool_tripwire(self):
        cases = ((json.dumps({"type": "result", "subtype": "error", "is_error": True, "api_error_status": 429,
                              "result": "usage limit reached"}), 1, "rate_limited"),
                 (json.dumps({"type": "result", "subtype": "success", "is_error": False, "num_turns": 3,
                              "result": "I ran a tool"}), 0, "bad_response"),
                 (json.dumps({"type": "result", "subtype": "success", "is_error": False, "num_turns": 1,
                              "permission_denials": [{"tool_name": "Bash"}], "result": "x"}), 0, "bad_response"),
                 ("garbage", 0, "bad_response"))
        for out, code, cat in cases:
            with self.subTest(cat=cat, out=out[:40]):
                with self.assertRaises(ProviderError) as cm:
                    self.cli(Runner(out=out, code=code)).attempt(AttemptRequest("x"))
                self.assertEqual(cm.exception.category, cat)

    def test_timeout_and_cancel(self):
        for exc, cat in ((subprocess.TimeoutExpired("claude", 1), "timeout"), (InterruptedError("c"), "cancelled")):
            with self.subTest(cat=cat):
                with self.assertRaises(ProviderError) as cm:
                    self.cli(Runner(raise_=exc)).attempt(AttemptRequest("x"))
                self.assertEqual(cm.exception.category, cat)
        stop = lambda: False  # noqa: E731
        r = Runner()
        self.cli(r).attempt(AttemptRequest("x", cancelled=stop))
        # v1.1.33 (D147, intentionally changed): CJ's own check is asked on the caller's thread (outbound.bounded); the
        # runner, on the worker thread, gets a thread-safe flag that CJ's cancel sets (test_v1133_lane_cancel proves a
        # real cancel still ends the CLI). Handing CJ's check itself to the worker was the live bad_response bug.
        self.assertTrue(callable(r.calls[1]["cancelled"]), "a cancel flag reaches the runner")
        self.assertIsNot(r.calls[1]["cancelled"], stop, "CJ's own check never runs on the worker thread")
        self.assertFalse(r.calls[1]["cancelled"]())

    def test_cjs_runtime_program_path_is_used(self):
        r = Runner()
        self.cli(r).attempt(AttemptRequest("x", executable="C:\\cj\\claude.exe"))
        self.assertEqual(r.calls[1]["argv"][0], "C:\\cj\\claude.exe")


# ---------------------------------------------------------------- item 1b: the codex exec adapter
class CodexAdapter(unittest.TestCase):
    def setUp(self):
        self._iso = forbid_network_and_spawn()
        self._iso.__enter__()
        self.addCleanup(self._iso.__exit__, None, None, None)
        self.cfg = lane_cfg("codex", CODEX_EXE)

    def cli(self, runner, env=None):
        from jarvis_engine import codex_cli
        return codex_cli.CodexCli(self.cfg, runner=runner, environ={"PATH": "p"} if env is None else env)

    def test_read_only_no_tools_empty_folder_prompt_on_stdin(self):
        r = Runner(auth="Logged in using ChatGPT\n", out=CODEX_OK)
        reply = self.cli(r).attempt(AttemptRequest("the prompt", system="sys"))
        self.assertEqual(reply.text, "codex answer")
        auth, model = r.calls
        self.assertEqual(auth["argv"], [CODEX_EXE, "login", "status"])
        self.assertTrue(auth["merge"], "codex prints its login status on stderr")
        argv = model["argv"]
        self.assertEqual(argv[:2], [CODEX_EXE, "exec"])
        self.assertEqual(argv[argv.index("--sandbox") + 1], "read-only")
        for flag in ("--skip-git-repo-check", "--ephemeral", "--ignore-user-config", "--ignore-rules", "--json"):
            self.assertIn(flag, argv)
        disabled = {argv[i + 1] for i, a in enumerate(argv) if a == "--disable"}
        for feature in ("shell_tool", "unified_exec", "code_mode_host", "apps", "plugins", "hooks", "browser_use",
                        "computer_use", "multi_agent"):
            self.assertIn(feature, disabled)
        self.assertIn('web_search="disabled"', argv)
        for bad in ("--dangerously-bypass-approvals-and-sandbox", "--search", "--add-dir", "danger-full-access",
                    "workspace-write"):
            self.assertNotIn(bad, argv)
        self.assertEqual(argv[argv.index("-C") + 1], model["cwd"])
        self.assertTrue(model["cwd_empty"])
        self.assertFalse(os.path.exists(model["cwd"]))
        self.assertEqual(argv[-1], "-", "the prompt comes from stdin")
        self.assertEqual(model["stdin"], "sys\n\nthe prompt")

    def test_an_api_key_is_refused(self):
        for name in ("OPENAI_API_KEY", "CODEX_API_KEY"):
            r = Runner(auth="Logged in using ChatGPT")
            with self.assertRaises(ProviderError) as cm:
                self.cli(r, env={"PATH": "p", name: "sk-x"}).attempt(AttemptRequest("x"))
            self.assertEqual(cm.exception.category, "key_present_blocked")
            self.assertEqual(r.calls, [])
        r = Runner(auth="Logged in using an API key - sk-proj-***")
        with self.assertRaises(ProviderError) as cm:
            self.cli(r).attempt(AttemptRequest("x"))
        self.assertEqual(cm.exception.category, "not_subscription")
        self.assertEqual(len(r.calls), 1)

    def test_a_tool_event_rejects_the_answer(self):
        for item in ({"type": "command_execution", "command": "whoami"}, {"type": "file_change"},
                     {"type": "mcp_tool_call"}, {"type": "web_search"}):
            out = "\n".join(json.dumps(e) for e in ({"type": "item.started", "item": item},
                                                    {"type": "item.completed", "item": {"type": "agent_message",
                                                                                        "text": "done"}},
                                                    {"type": "turn.completed"}))
            with self.assertRaises(ProviderError) as cm:
                self.cli(Runner(auth="Logged in using ChatGPT", out=out)).attempt(AttemptRequest("x"))
            self.assertEqual(cm.exception.category, "bad_response", item["type"])

    def test_usage_limit_and_unfinished_turns(self):
        limit = "\n".join(json.dumps(e) for e in ({"type": "turn.failed",
                                                   "error": {"message": "You've hit your usage limit"}},))
        with self.assertRaises(ProviderError) as cm:
            self.cli(Runner(auth="Logged in using ChatGPT", out=limit, code=1)).attempt(AttemptRequest("x"))
        self.assertEqual(cm.exception.category, "rate_limited")
        half = json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": "partial"}})
        with self.assertRaises(ProviderError) as cm:
            self.cli(Runner(auth="Logged in using ChatGPT", out=half)).attempt(AttemptRequest("x"))
        self.assertEqual(cm.exception.category, "bad_response")

    def test_the_npm_shim_or_a_relative_path_is_refused(self):
        for exe in ("codex", "C:\\npm\\codex.cmd", "C:\\npm\\codex.ps1"):
            r = Runner(auth="Logged in using ChatGPT")
            with self.assertRaises(ProviderError) as cm:
                self.cli(r).attempt(AttemptRequest("x", executable=exe))
            self.assertEqual(cm.exception.category, "spawn_error")
            self.assertEqual(r.calls, [])

    def test_shipped_config_has_both_lanes_with_no_cap(self):
        cfg = config.load()
        for pid in ("claude", "codex"):
            self.assertEqual((cfg.providers[pid].kind, cfg.providers[pid].cap_per_day), (pid, 0))
        for lane in ("chat", "agents", "agents_public", "general"):
            self.assertEqual(cfg.lanes[lane].chain[-2:], ("claude", "codex"), lane)


# ---------------------------------------------------------------- item 1c: the lane rules in the wrapper
class FakeProvider:
    def __init__(self, cfg, script=None):
        self.cfg, self.script, self.attempts, self.last_spawned = cfg, list(script or []), [], False

    id = property(lambda self: self.cfg.id)
    kind = property(lambda self: self.cfg.kind)
    model = property(lambda self: self.cfg.model)

    def attempt(self, req, key):
        self.attempts.append(req)
        self.last_spawned = True
        item = self.script.pop(0) if self.script else Reply("from " + self.cfg.id, 1, 1, 0.0)
        if isinstance(item, Exception):
            raise item
        return item


class LaneRules(unittest.TestCase):
    def setUp(self):
        self._iso = forbid_network_and_spawn()
        self._iso.__enter__()
        self.addCleanup(self._iso.__exit__, None, None, None)
        self._home = temp_home()
        self.base, self.home, self.vols = self._home.__enter__()
        self.addCleanup(self._home.__exit__, None, None, None)
        self.store = db.Store(self.home, self.base, self.vols)
        self.switch = pause.PauseSwitch(self.store)

    def cfg(self, chain=("claude", "codex", "groq"), lane_class="sensitive"):
        d = config_dict(lane_class=lane_class, root_class=lane_class, claude_enabled=True)
        d["providers"]["codex"] = {"kind": "codex", "model": "codex-cli", "enabled": True, "needs_key": False,
                                   "price_in_per_mtok": 0, "price_out_per_mtok": 0, "cap_per_day": 0,
                                   "executable": CODEX_EXE}
        d["lanes"]["web"]["chain"] = list(chain)
        return config.load(d)

    def engine(self, cfg, scripts=None, runtime=None):
        from jarvis_engine.wrapper import Engine
        adapters = {pid: FakeProvider(p, (scripts or {}).get(pid)) for pid, p in cfg.providers.items()}
        keys = {"groq": "k1", "cerebras": "k2", "openrouter": "k3"}
        return Engine(cfg, self.store, self.switch, KeyStore(FakeKeyBackend(keys)), adapters=adapters, runtime=runtime)

    def set_caps(self, claude=5, codex=5):
        from jarvis_engine import subscription_lanes
        with self.store.connect() as c:
            subscription_lanes.set_cap(c, Log(), "claude", claude, "cj_cli")
            subscription_lanes.set_cap(c, Log(), "codex", codex, "cj_cli")

    def ask(self, eng, prompt="Summarise the plan", **kw):
        from jarvis_engine.wrapper import call
        kw.setdefault("origin", "cj_typed")
        kw.setdefault("mail_tainted", False)
        return call("web", prompt, agent="worker", purpose="summary", engine=eng, **kw)

    def rows(self):
        with self.store.connect() as c:
            return [tuple(r) for r in c.execute("SELECT provider, outcome FROM call_log ORDER BY id")]

    def test_runtime_caps_default_to_zero_and_fall_back(self):
        eng = self.engine(self.cfg())
        r = self.ask(eng)
        self.assertEqual((r.ok, r.provider), (True, "groq"), "both lanes off: the chain falls back")
        self.assertEqual(eng.providers["claude"].attempts + eng.providers["codex"].attempts, [])
        self.assertEqual(self.rows()[:2], [("claude", "refused_disabled"), ("codex", "refused_disabled")])  # cap 0 = off

    def test_only_cj_sets_a_lane_cap(self):
        from jarvis_engine import subscription_lanes
        with self.store.connect() as c:
            for actor in ("core", "agent:spam-filter", "jarvis"):
                with self.assertRaises(ValueError):
                    subscription_lanes.set_cap(c, Log(), "claude", 5, actor)
            self.assertEqual(subscription_lanes.cap(c, "claude"), 0)
            with self.assertRaises(ValueError):
                subscription_lanes.set_cap(c, Log(), "claude", 501, "cj_cli")
            subscription_lanes.set_cap(c, Log(), "claude", 3, "cj_gui")
            self.assertEqual(subscription_lanes.cap(c, "claude"), 3)

    def test_a_cap_cj_set_lets_the_lane_serve_and_is_counted(self):
        self.set_caps(claude=1, codex=1)
        eng = self.engine(self.cfg())
        self.assertEqual(self.ask(eng).provider, "claude")
        self.assertEqual(self.ask(eng).provider, "codex", "claude's cap of 1 is used: next lane")
        self.assertEqual(self.ask(eng).provider, "groq")

    def test_mail_tainted_or_unknown_content_never_reaches_a_lane(self):
        self.set_caps()
        # v1.1.31 (D142 built): mail text may reach the Claude subscription lane, never Codex (or Groq: wrapper mail
        # rule); unknown taint still reaches neither subscription lane (fail closed, D121)
        eng = self.engine(self.cfg())
        r = self.ask(eng, mail_tainted=True)
        self.assertEqual(r.provider, "claude")
        self.assertEqual(eng.providers["codex"].attempts, [])
        eng = self.engine(self.cfg())
        r = self.ask(eng, mail_tainted=None)
        self.assertEqual(r.provider, "groq")
        self.assertEqual(eng.providers["claude"].attempts + eng.providers["codex"].attempts, [])
        from jarvis_engine.wrapper import call
        eng = self.engine(self.cfg(chain=("claude",)))
        r = call("web", "x", agent="worker", purpose="summary", engine=eng)  # a caller that says nothing
        self.assertEqual((r.ok, r.reason), (False, "refused_mail_taint"))
        self.assertEqual(eng.providers["claude"].attempts, [])

    def test_query_privacy_by_origin(self):
        self.set_caps()
        eng = self.engine(self.cfg(chain=("claude",)))
        # CJ-typed text is sent as typed, an email address included
        self.assertTrue(self.ask(eng, "Email dana@example.test about Friday", origin="cj_typed").ok)
        # ...except an accidental secret
        r = self.ask(eng, "my key is sk-ant-api03-" + "A" * 40, origin="cj_typed")
        self.assertEqual(r.reason, "refused_privacy")
        # AI-authored text gets the full tiers: a clear identifier, or personal detail nobody can approve
        for prompt in ("Write to dana@example.test now", "Call 212-555-0187 about it",
                       "Summarise John Smith's medical diagnosis"):
            with self.subTest(prompt=prompt):
                self.assertEqual(self.ask(eng, prompt, origin="agent").reason, "refused_privacy")
        self.assertTrue(self.ask(eng, "Summarise the public Python 3.14 release notes", origin="agent").ok)
        self.assertEqual(self.ask(eng, origin="model_says_cj").reason, "refused_origin")
        self.assertEqual(len(eng.providers["claude"].attempts), 2)

    def test_the_central_permission_check_decides(self):
        from jarvis_engine import permissions
        with self.store.connect() as c:
            for pid in ("claude", "codex"):
                self.assertTrue(permissions.check(c, "model_lane", "subscription:" + pid, actor="core"))
            self.assertFalse(permissions.check(c, "model_lane", "subscription:anthropic_api", actor="core"))
        self.set_caps()
        eng = self.engine(self.cfg(chain=("claude", "groq")))
        with mock.patch.object(permissions, "check", return_value=permissions.Decision(False, "test")):
            r = self.ask(eng)
        self.assertEqual(r.provider, "groq")
        self.assertEqual(eng.providers["claude"].attempts, [])

    def test_no_fallback_to_a_paid_api_after_a_lane(self):
        from jarvis_engine import brain_providers
        self.set_caps()
        cfg = self.cfg(chain=("claude", "groq"))
        api = brain_providers.RuntimeProviderConfig(id="apianthropic", kind="claude", model="claude-x", needs_key=False)
        api_prov = FakeProvider(api)
        eng = self.engine(cfg, scripts={"claude": [ProviderError("timeout")]},
                          runtime=lambda conn, role, cls: [("builtin", "claude", None), ("runtime", api, api_prov)])
        r = self.ask(eng, role="general_chat")
        self.assertEqual(r.provider, "groq", "the static free chain still serves")
        self.assertEqual(api_prov.attempts, [], "a paid API key is never the fallback for a subscription lane")
        self.assertIn(("apianthropic", "refused_spend"), self.rows())
        for cause in ({"claude": [ProviderError("rate_limited")]}, {}):  # a limit, and a lane that is off
            with self.subTest(cause=cause):
                if not cause:
                    with self.store.connect() as c:
                        from jarvis_engine import subscription_lanes
                        subscription_lanes.set_cap(c, Log(), "claude", 0, "cj_cli")
                api_prov.attempts.clear()
                eng = self.engine(cfg, scripts=cause, runtime=lambda conn, role, cls: [
                    ("builtin", "claude", None), ("runtime", api, api_prov)])
                self.assertEqual(self.ask(eng, role="general_chat").provider, "groq")
                self.assertEqual(api_prov.attempts, [])

    def test_cancel_and_program_path_reach_the_attempt(self):
        from jarvis_engine import subscription_lanes
        self.set_caps()
        exe = os.path.join(self.base, "claude.exe")
        Path(exe).write_bytes(b"MZ")
        with self.store.connect() as c:
            subscription_lanes.set_exe(c, Log(), "claude", exe, "cj_cli")
            with self.assertRaises(ValueError):
                subscription_lanes.set_exe(c, Log(), "claude", exe, "core")
            with self.assertRaises(ValueError):
                subscription_lanes.set_exe(c, Log(), "claude", "claude.exe", "cj_cli")
        eng = self.engine(self.cfg(chain=("claude",)))
        stop = lambda: False  # noqa: E731
        self.assertTrue(self.ask(eng, cancelled=stop).ok)
        req = eng.providers["claude"].attempts[0]
        self.assertIs(req.cancelled, stop)
        self.assertEqual(req.executable, exe)
        eng = self.engine(self.cfg(chain=("claude", "groq")), scripts={"claude": [ProviderError("cancelled")]})
        r = self.ask(eng, cancelled=stop)
        self.assertEqual(r.reason, "cancelled", "CJ's cancel stops the call; nothing else is tried")
        self.assertEqual(eng.providers["groq"].attempts, [])

    def test_callers_state_their_taint(self):
        src = {n: (Path(__file__).resolve().parents[1] / "20_SRC" / "jarvis_engine" / n).read_text(encoding="utf-8")
               for n in ("agents.py", "planner.py", "chat.py", "agent_tools.py")}
        self.assertIn('origin="agent", mail_tainted=bool(tools.untrusted_mail)', src["agents.py"])
        self.assertIn('origin="agent", mail_tainted=bool(tools.untrusted_mail)', src["planner.py"])
        self.assertIn('mail_tainted=chat_web.taint(conn)["mail"]', src["chat.py"])
        self.assertIn("mail_tainted=True", src["agent_tools.py"], "the spam judge reads mail")


# ---------------------------------------------------------------- item 1c: the real process runner
class RealRunner(unittest.TestCase):
    """Real child processes (python only): a timeout and a cancel end the whole process tree."""

    def tree(self, folder):
        pidfile = os.path.join(folder, "grandchild.pid")
        code = ("import subprocess,sys,time;"
                "p=subprocess.Popen([sys.executable,'-I','-B','-c','import time;time.sleep(120)']);"
                "open(%r,'w').write(str(p.pid));time.sleep(120)" % pidfile)
        return [sys.executable, "-I", "-B", "-c", code], pidfile

    def gone(self, pidfile):
        import psutil
        end = time.monotonic() + 10
        while not os.path.exists(pidfile) and time.monotonic() < end:
            time.sleep(0.05)
        pid = int(Path(pidfile).read_text())
        end = time.monotonic() + 10
        while psutil.pid_exists(pid) and time.monotonic() < end:
            time.sleep(0.1)
        return not psutil.pid_exists(pid)

    def test_timeout_ends_the_whole_tree(self):
        from jarvis_engine import subscription_lanes
        with tempfile.TemporaryDirectory(prefix="jx-v1123-") as d:
            argv, pidfile = self.tree(d)
            t0 = time.monotonic()
            with self.assertRaises(subprocess.TimeoutExpired):
                subscription_lanes.run_cli(argv, "", dict(os.environ), 3.0, cwd=d)
            self.assertLess(time.monotonic() - t0, 20)
            self.assertTrue(self.gone(pidfile), "the grandchild was ended with the job")

    def test_cancel_ends_the_whole_tree(self):
        from jarvis_engine import subscription_lanes
        with tempfile.TemporaryDirectory(prefix="jx-v1123-") as d:
            argv, pidfile = self.tree(d)
            t0 = time.monotonic()
            with self.assertRaises(InterruptedError):
                subscription_lanes.run_cli(argv, "", dict(os.environ), 60.0, cwd=d,
                                           cancelled=lambda: time.monotonic() - t0 > 2 and os.path.exists(pidfile))
            self.assertTrue(self.gone(pidfile))

    def test_stdin_and_stdout(self):
        from jarvis_engine import subscription_lanes
        with tempfile.TemporaryDirectory(prefix="jx-v1123-") as d:
            code, out = subscription_lanes.run_cli(
                [sys.executable, "-I", "-B", "-c", "import sys,os;print(sys.stdin.read().upper(), os.getcwd())"],
                "hello", dict(os.environ), 30.0, cwd=d)
        self.assertEqual(code, 0)
        self.assertIn("HELLO", out)
        self.assertIn(os.path.basename(d), out)


# ---------------------------------------------------------------- item 2a: keep_alive follows the host
class KeepAlive(unittest.TestCase):
    def test_default_sends_no_keep_alive(self):
        from jarvis_engine import brain, ollama, wrapper
        with temp_home() as (base, home, vols):
            with db.Store(home, base, vols).connect() as c:
                self.assertEqual(brain.keep_alive(c), "host")
                self.assertIsNone(wrapper._local_request(c, {}, "qwen3:8b")["keep_alive"])
                brain.set_local_option(c, Log(), "keep_alive", "30m", "cj_cli")
                self.assertEqual(wrapper._local_request(c, {}, "qwen3:8b")["keep_alive"], "30m", "CJ's choice stays")
        self.assertIsNone(ollama.KEEP_ALIVE["host"])


# ---------------------------------------------------------------- item 2b: audit LOW 4
class OlderDraft(unittest.TestCase):
    ROWS = [{"agent": "a", "tool": "gmail", "op": "draft", "state": "pass", "args": {"action": "create"},
             "evidence": {"draft_id": "B"}}]

    def test_a_delete_or_update_naming_another_draft_is_refused(self):
        from jarvis_engine import planner
        for action in ("delete", "update"):
            args = {"op": "draft", "action": action, "draft_id": "A"}
            self.assertEqual(planner._draft_from_record(args, self.ROWS, "a"), (args, "draft_not_from_this_run"))

    def test_an_unknown_id_is_still_bound_by_code(self):
        from jarvis_engine import planner
        for named in (None, "", "...", "<draft id>"):
            args = {"op": "draft", "action": "delete", "draft_id": named}
            self.assertEqual(planner._draft_from_record(args, self.ROWS, "a")[0]["draft_id"], "B")
            self.assertIsNone(planner._draft_from_record(args, self.ROWS, "a")[1])
        same = {"op": "draft", "action": "delete", "draft_id": "B"}
        self.assertEqual(planner._draft_from_record(same, self.ROWS, "a"), (same, None))


# ---------------------------------------------------------------- items 2c, 2g on the spam fixtures
import test_v1122_fixround as base  # noqa: E402


class SpamFixes(base.SpamBase):
    def sweep_calls(self):
        calls = []

        def judge(lane, prompt, **kw):
            row = json.loads(prompt.splitlines()[-1])
            calls.append(row)
            return base.s3.judge_reply(prompt, kw, [row["id"]] if row["id"].startswith("s") else [])
        return calls, judge

    def test_2c_already_labelled_mail_is_skipped_not_rejudged(self):
        self.inbox(spam=3)
        label = self.transport.create_label("JARVIS/Spam")
        self.transport.messages["s0"]["labels"].append(label["id"])
        self.spam_filter()
        calls, judge = self.sweep_calls()
        _, result = self.run_named("spam-filter", "Filter spam from my inbox", judge)
        self.assertEqual(result["state"], "done", result)
        judged = [c["id"] for c in calls]
        self.assertNotIn("s0", judged, "a message already labelled JARVIS/Spam is not judged again")
        self.assertIn("s1", judged)
        self.assertEqual(self.labelled(), ["s1", "s2"], "only the new spam is labelled")

    def test_2c_the_card_states_the_real_limits(self):
        from jarvis_engine import agent_templates
        summary = agent_templates.TEMPLATES["spam-filter"]["summary"]
        self.assertNotIn("up to 96 runs and 600 AI calls a day", summary)
        self.assertIn("about 2 full runs an hour", summary)
        self.assertIn("already labelled JARVIS/Spam is skipped", summary)

    def test_2g_low1_the_judge_gets_the_snippet(self):
        self.transport.add("s9", sender="Prize <p@lotto.example.test>", subject="Claim",
                           labels=("INBOX", "CATEGORY_PROMOTIONS"), snippet="DISTINCTIVE-SNIPPET-TEXT claim your prize")
        self.spam_filter()
        calls, judge = self.sweep_calls()
        self.run_named("spam-filter", "Filter spam from my inbox", judge)
        row = next(c for c in calls if c["id"] == "s9")
        self.assertIn("DISTINCTIVE-SNIPPET-TEXT", row["snippet"])

    def test_2g_low2_an_unreadable_spec_gives_no_verdict(self):
        from jarvis_engine import agent_tools, agents
        asked = []
        ctx = SimpleNamespace(call=lambda *a, **k: asked.append(1), engine=object(), conn=self.conn, home="h",
                              allowed_base="b", resolver=None)
        with mock.patch.object(agents, "get", side_effect=OSError("unreadable")):
            self.assertIsNone(agent_tools._spam_judge(ctx, "spam-filter", [{"id": "s0"}]))
        self.assertEqual(asked, [], "no model call without the agent's own daily limit")

    def test_2g_low3_a_spam_proposal_checks_read_ids_first(self):
        from jarvis_engine import agent_tools, grants
        ctx = grants.Context(conn=self.conn, log=self.log, actor="core", gmail=self.access)
        with self.assertRaises(agent_tools.ToolRefused) as cm:
            agent_tools.gmail(ctx, "spam-filter", {"ops": ["propose"]},
                              {"op": "propose", "entries": [{"id": "never-read", "action": "mark_spam"}]})
        self.assertEqual(str(cm.exception.args[0] if cm.exception.args else cm.exception), "not_read_in_this_run")


# ---------------------------------------------------------------- item 2d: a schedule fits the run cap
class ScheduleFits(unittest.TestCase):
    def test_hourly_schedule_with_24_runs_a_day(self):
        from jarvis_engine import agents
        spec = {"caps": {"runs_per_day": 24}, "schedule": {"kind": "interval", "minutes": 60, "task": "x"}}
        self.assertEqual(agents.runs_cap(spec), 24 + agents.SCHEDULE_HEADROOM)
        spec15 = {"caps": {"runs_per_day": 24}, "schedule": {"kind": "interval", "minutes": 15, "task": "x"}}
        self.assertEqual(agents.runs_cap(spec15), 96 + agents.SCHEDULE_HEADROOM)
        self.assertEqual(agents.runs_cap({"caps": {"runs_per_day": 5}, "schedule": {"kind": "on_demand"}}), 5)
        self.assertEqual(agents.runs_cap({"caps": {"runs_per_day": 300}, "schedule": spec["schedule"]}), 300,
                         "a higher cap CJ set is kept")

    def test_the_run_check_uses_it(self):
        src = (Path(__file__).resolve().parents[1] / "20_SRC" / "jarvis_engine" / "agents.py").read_text(encoding="utf-8")
        self.assertIn("runs_today(conn, name) >= runs_cap(spec)", src)


# ---------------------------------------------------------------- item 2e: built-in search routing
class SearchRouting(unittest.TestCase):
    def search(self, endpoint):
        from jarvis_engine import research_desk
        seen = []

        def local(url, *a, **k):
            seen.append(url)
            return 200, {"content-type": "application/json"}, json.dumps({"results": []}).encode(), False
        with temp_home() as (b, home, vols):
            with db.Store(home, b, vols).connect() as c:
                research_desk.configure(c, endpoint)
                try:
                    research_desk.web_search(c, "latest Python release python.org downloads", origin="cj_typed",
                                             local_transport=local)
                except research_desk.ResearchUnavailable:
                    pass
        return seen

    def test_the_builtin_searxng_is_asked_without_bing(self):
        from urllib.parse import parse_qs, urlsplit
        from jarvis_engine import searxng_builtin, searxng_local
        (url,) = self.search(searxng_builtin.endpoint())
        q = parse_qs(urlsplit(url).query)
        engines = q["engines"][0].split(",")
        self.assertNotIn("bing", engines)
        self.assertIn("google cse", engines)
        searxng_local.check(url, with_query=True)  # the loopback transport accepts the routed request
        (other,) = self.search("http://127.0.0.1:8888/search")  # CJ's own instance: untouched
        self.assertNotIn("engines", parse_qs(urlsplit(other).query))


# ---------------------------------------------------------------- item 3: the local model manager (D122)
import test_brain as tb  # noqa: E402
from jarvis_engine import brain, local  # noqa: E402

D8, D14, D20 = "sha256:aaa8", "sha256:bbb14", "sha256:ccc20"


class FakeApi:
    """A fake loopback Ollama: installed {name: digest}; generate answers OK or a PLAN line; ps reports the fit."""

    def __init__(self, installed=None, vram_ok=True, answers=True, max_ctx=8192):
        self.installed = dict(installed or {"qwen3:8b": D8})
        self.calls, self.vram_ok, self.answers, self.max_ctx, self.loaded = [], vram_ok, answers, max_ctx, {}

    def tags(self):
        return dict(self.installed)

    def pull(self, name):
        self.calls.append(("pull", name))
        self.installed[name] = "sha256:new-" + name
        return True

    def delete(self, name):
        self.calls.append(("delete", name))
        self.installed.pop(name, None)
        return True

    def ps(self):
        out = {}
        for n, ctx in self.loaded.items():
            fits = self.vram_ok and (ctx or 0) <= self.max_ctx
            out[n] = {"size": 1000, "size_vram": 1000 if fits else 700, "context": ctx}
        return out

    def generate(self, name, prompt="", system=None, num_ctx=None, keep_alive=None, num_predict=64, timeout=600.0):
        self.calls.append(("generate", name, keep_alive, num_ctx))
        if keep_alive == 0:
            self.loaded.pop(name, None)
            return ""
        self.loaded[name] = num_ctx or 4096
        if not self.answers:
            raise ProviderError("timeout")
        if system and "PLANNING." in system:
            return ('PLAN {"steps": [{"tool": "web_search", "args": {"query": "python latest release", "count": 5}, '
                    '"expect": "results", "check": {"kind": "tool_ok"}}]}')
        return "OK"


class ModelManager(tb.BrainCase):
    def lm(self):
        from jarvis_engine import local_models
        return local_models

    def seeded(self, installed=None):
        lm = self.lm()
        installed = installed or {"qwen3:8b": D8, "qwen3:14b": D14, "gpt-oss:20b": D20}
        lm.seed(self.conn, installed)
        brain.record_models(self.conn, True, list(installed), digests=installed)
        return lm, FakeApi(installed)

    def test_seed_once_with_todays_digests_and_only_installed_models(self):
        lm = self.lm()
        self.assertTrue(lm.seed(self.conn, {"qwen3:8b": D8, "gpt-oss:20b": D20, "llama3.1:8b": "sha256:x"}))
        self.assertEqual([(r["name"], r["approved_digest"]) for r in lm.entries(self.conn)],
                         [("qwen3:8b", D8), ("gpt-oss:20b", D20)], "seed models only, at the digest they have now")
        self.assertFalse(lm.seed(self.conn, {"qwen3:14b": D14}), "never re-seeds")

    def test_only_cj_can_add_remove_reapprove_switch_test_or_fit(self):
        lm, api = self.seeded()
        for actor in ("core", "agent:spam-filter", "jarvis", "chat", None):
            for call in (lambda a: lm.add(self.conn, self.log, "llama3.2:3b", a, api, free_bytes=10 ** 12),
                         lambda a: lm.remove(self.conn, self.log, "qwen3:14b", a, api),
                         lambda a: lm.reapprove(self.conn, self.log, "qwen3:14b", a, api.installed),
                         lambda a: lm.switch(self.conn, self.log, "qwen3:14b", a, api, api.installed),
                         lambda a: lm.test(self.conn, self.log, "qwen3:14b", a, api),
                         lambda a: lm.recheck_fit(self.conn, self.log, "qwen3:14b", a, api)):
                with self.subTest(actor=actor), self.assertRaises(lm.ModelRefused) as cm:
                    call(actor)
                self.assertEqual(cm.exception.code, "not_cj")
        self.assertEqual([c for c in api.calls], [], "nothing reached Ollama")

    def test_add_checks_disk_pulls_and_pins_the_digest(self):
        lm, api = self.seeded()
        with self.assertRaises(lm.ModelRefused) as cm:
            lm.add(self.conn, self.log, "llama3.2:3b", "cj_gui", api, free_bytes=lm.MIN_FREE_BYTES - 1)
        self.assertEqual(cm.exception.code, "no_space")
        self.assertEqual(api.calls, [], "no pull without the space")
        digest = lm.add(self.conn, self.log, "llama3.2:3b", "cj_gui", api, free_bytes=lm.MIN_FREE_BYTES)
        self.assertEqual(api.calls, [("pull", "llama3.2:3b")])
        self.assertEqual(lm.entry(self.conn, "llama3.2:3b")["approved_digest"], digest)
        for bad in ("../x", "a b", "", 5):
            with self.subTest(bad=bad), self.assertRaises(lm.ModelRefused):
                lm.add(self.conn, self.log, bad, "cj_gui", api, free_bytes=10 ** 12)

    def test_remove_keeps_files_unless_asked_and_never_removes_the_fallback_or_the_selected_model(self):
        lm, api = self.seeded()
        with self.assertRaises(lm.ModelRefused):
            lm.remove(self.conn, self.log, "qwen3:8b", "cj_gui", api)
        lm.switch(self.conn, self.log, "gpt-oss:20b", "cj_gui", api, api.installed)
        with self.assertRaises(lm.ModelRefused):
            lm.remove(self.conn, self.log, "gpt-oss:20b", "cj_gui", api)
        lm.remove(self.conn, self.log, "qwen3:14b", "cj_gui", api)
        self.assertNotIn(("delete", "qwen3:14b"), api.calls, "files stay unless CJ also asks")
        self.assertIn("qwen3:14b", api.installed)
        lm.add(self.conn, self.log, "qwen3:14b", "cj_gui", api, free_bytes=10 ** 12)
        lm.remove(self.conn, self.log, "qwen3:14b", "cj_gui", api, delete_files=True)
        self.assertIn(("delete", "qwen3:14b"), api.calls)

    def test_a_changed_digest_cannot_be_selected_until_reapproved(self):
        lm, api = self.seeded()
        api.installed["qwen3:14b"] = "sha256:different"
        brain.record_models(self.conn, True, list(api.installed), digests=api.installed)
        self.assertEqual(lm.state(lm.entry(self.conn, "qwen3:14b"), api.installed), "changed")
        with self.assertRaises(lm.ModelRefused):
            lm.switch(self.conn, self.log, "qwen3:14b", "cj_gui", api, api.installed)
        for setter in (lambda: brain.set_local_model(self.conn, self.log, "qwen3:14b", "cj_gui"),
                       lambda: brain.set_local_option(self.conn, self.log, "routine_model", "qwen3:14b", "cj_gui")):
            with self.assertRaises(brain.BrainRefused) as cm:
                setter()
            self.assertEqual(cm.exception.code, "not_selectable")
        with self.assertRaises(brain.BrainRefused):  # an installed model that was never added is not selectable either
            brain.record_models(self.conn, True, list(api.installed) + ["llama3.1:8b"],
                                digests=dict(api.installed, **{"llama3.1:8b": "sha256:l"}))
            brain.set_local_model(self.conn, self.log, "llama3.1:8b", "cj_gui")
        lm.reapprove(self.conn, self.log, "qwen3:14b", "cj_gui", api.installed)
        self.assertEqual(lm.switch(self.conn, self.log, "qwen3:14b", "cj_gui", api, api.installed), "qwen3:14b")

    def test_switch_loads_confirms_unloads_and_logs_old_and_new_with_digests(self):
        lm, api = self.seeded()
        brain._put(self.conn, brain.MODEL_KEY, "qwen3:8b")
        brain._put(self.conn, brain.ROUTINE_KEY, "qwen3:8b")
        lm.switch(self.conn, self.log, "qwen3:14b", "cj_gui", api, api.installed)
        self.assertEqual((brain.local_model(self.conn), brain.routine_model(self.conn)), ("qwen3:14b", None),
                         "chat and the agents' local lane use the new model")
        gens = [c for c in api.calls if c[0] == "generate"]
        self.assertEqual(gens[0][1], "qwen3:14b", "load and answer first")
        self.assertEqual((gens[-1][1], gens[-1][2]), ("qwen3:8b", 0), "then the old one is unloaded")
        row = self.conn.execute("SELECT detail FROM action_log WHERE code = 'local_model_switch'").fetchone()[0]
        self.assertEqual(row, "old=qwen3:8b,od=%s,new=qwen3:14b,nd=%s" % (D8[:13], D14[:13]))
        bad = FakeApi(api.installed, answers=False)
        with self.assertRaises(lm.ModelRefused) as cm:
            lm.switch(self.conn, self.log, "gpt-oss:20b", "cj_gui", bad, api.installed)
        self.assertEqual(cm.exception.code, "no_answer")
        self.assertIn("stays on qwen3:14b", cm.exception.detail)
        self.assertEqual(brain.local_model(self.conn), "qwen3:14b", "a failed switch changes nothing")

    def test_wrapper_falls_back_to_qwen3_8b_and_sends_the_measured_context(self):
        lm, api = self.seeded()
        local.switch(self.conn, self.log, True, "cj_cli")
        lm.switch(self.conn, self.log, "qwen3:14b", "cj_gui", api, api.installed)
        lm._update(self.conn, "qwen3:14b", ctx={"num_ctx": 12288})
        self.setmode("local", lane="private")
        r = self.call(self.engine(), lane="private")
        self.assertEqual((r.ok, r.model), (True, "qwen3:14b"))
        self.assertEqual(self.local.calls[-1][1]["options"].get("num_ctx"), 12288)
        changed = dict(api.installed, **{"qwen3:14b": "sha256:tampered"})
        brain.record_models(self.conn, True, list(changed), digests=changed)
        r = self.call(self.engine(), lane="private")
        self.assertEqual(r.model, "qwen3:8b", "a changed digest falls back to qwen3:8b")
        gone = {"qwen3:8b": D8}
        brain.record_models(self.conn, True, list(gone), digests=gone)
        self.assertEqual(self.call(self.engine(), lane="private").model, "qwen3:8b", "a missing model falls back")

    def test_fit_indicator_test_button_and_recheck_fit(self):
        lm, api = self.seeded()
        self.assertEqual(lm.gpu_fit({"size": 1000, "size_vram": 1000}), (100, "100% GPU"))
        pct, text = lm.gpu_fit({"size": 1000, "size_vram": 700})
        self.assertEqual(pct, 70)
        self.assertIn("30% CPU overflow", text)
        r = lm.test(self.conn, self.log, "qwen3:14b", "cj_gui", api)
        self.assertEqual((r["answers"], r["plan_ok"], r["gpu_pct"]), (True, True, 100))
        over = FakeApi(api.installed, vram_ok=False)
        r = lm.test(self.conn, self.log, "gpt-oss:20b", "cj_gui", over)
        self.assertIn("CPU overflow", r["fit"])
        lm.switch(self.conn, self.log, "gpt-oss:20b", "cj_gui", over, api.installed)  # informational: still selectable
        api.max_ctx = 12288
        self.assertEqual(lm.recheck_fit(self.conn, self.log, "qwen3:14b", "cj_gui", api), 12288)
        self.assertEqual(lm.context(self.conn, "qwen3:14b"), 12288)

    def test_models_job_records_digests_and_seeds(self):
        def lister():
            return {"qwen3:8b": D8, "qwen3:14b": D14}
        local.switch(self.conn, self.log, True, "cj_cli")
        self.assertEqual(brain.models_job(self.store, lister, local.on), "ok")
        self.assertEqual(brain.installed(self.conn), {"qwen3:8b": D8, "qwen3:14b": D14})
        self.assertEqual([r["name"] for r in self.lm().entries(self.conn)], ["qwen3:8b", "qwen3:14b"])

    def test_no_agent_plan_tool_or_chat_path_reaches_the_manager(self):
        src = Path(__file__).resolve().parents[1] / "20_SRC"
        writers = ("local_models.add", "local_models.remove", "local_models.reapprove", "local_models.switch",
                   "local_models.test", "local_models.recheck_fit")
        users = {p.relative_to(src).as_posix() for p in src.rglob("*.py")
                 if any(w + "(" in p.read_text(encoding="utf-8") for w in writers)}
        self.assertEqual(users, {"jarvis_engine/brain.py", "jarvis_gui/runtime.py"}, "only CJ's CLI and dashboard")
        from jarvis_engine import db as dbmod, permissions
        for name in list(dbmod.GRANT_TOOLS) + list(permissions.CHAT_TOOLS):
            self.assertNotIn("model", name, "no agent or chat tool manages models")
        rt = (src / "jarvis_gui" / "runtime.py").read_text(encoding="utf-8")
        self.assertIn('local_models.add(conn, log, name, "cj_gui", api)', rt)


if __name__ == "__main__":
    unittest.main()
