"""The Claude lane module (D24 C1, D25 #2, Phase 0 h.1; v1.1.23 D121), adapter level. A fake runner is always
injected and every test runs with real process starts blocked, so `claude` is never started.
(The wrapper-level cases, cap 0 refused and recorded, are in test_engine_wrapper.py and test_v1123.py.)
v1.1.23 (D121) policy flip, recorded in the v1.1.23 handoff: the lane ships enabled with config cap 0 (CJ's
runtime cap, default 0, is its only switch, enforced by the wrapper); each attempt first runs the subscription
check (`claude auth status --json`), then the locked-down `claude -p` (claude_cli.ARGV) in an empty folder."""
import dataclasses
import json
import subprocess
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import config_dict, forbid_network_and_spawn  # noqa: E402
from jarvis_engine import claude_cli, config, outbound, providers  # noqa: E402
from jarvis_engine.openai_compat import AttemptRequest, InjectionRequired, ProviderError  # noqa: E402

SUB_AUTH = json.dumps({"loggedIn": True, "authMethod": "claude.ai", "apiProvider": "firstParty"})


def result(text=" answer \n"):
    return json.dumps({"type": "result", "subtype": "success", "is_error": False, "num_turns": 1, "result": text})


def is_auth(argv):
    return list(argv[1:]) == ["auth", "status", "--json"]


class FakeRunner:
    def __init__(self, code=0, out=None, raise_=None):
        self.code, self.out, self.raise_, self.calls = code, result() if out is None else out, raise_, []

    def __call__(self, argv, stdin_text, env, timeout, cwd=None, cancelled=None, merge_stderr=False):
        self.calls.append({"argv": list(argv), "stdin": stdin_text, "env": dict(env), "timeout": timeout})
        if is_auth(argv):
            return 0, SUB_AUTH
        if self.raise_:
            raise self.raise_
        return self.code, self.out


class ClaudeModule(unittest.TestCase):
    def setUp(self):
        self._iso = forbid_network_and_spawn()
        self._iso.__enter__()
        self.shipped = config.load().providers["claude"]
        self.enabled = dataclasses.replace(config.load(config_dict(claude_enabled=True)).providers["claude"])

    def tearDown(self):
        self._iso.__exit__(None, None, None)

    def refused(self, pcfg, category, env=None):
        r = FakeRunner()
        with self.assertRaises(ProviderError) as cm:
            claude_cli.ClaudeCli(pcfg, runner=r, environ=env or {}).attempt(AttemptRequest("hi"))
        self.assertEqual(cm.exception.category, category)
        self.assertEqual(r.calls, [], "nothing may start")

    def test_shipped_config_has_cap_zero_and_cj_runtime_cap_is_the_switch(self):
        # D121: enabled with config cap 0; the wrapper's runtime cap (default 0) refuses before any attempt
        self.assertTrue(self.shipped.enabled)
        self.assertEqual(self.shipped.cap_per_day, 0)
        self.assertIsNone(self.shipped.executable, "the program path is CJ's runtime setting")
        self.refused(self.shipped, "spawn_error")  # and with no program path nothing can start

    def test_disabled_still_refuses(self):
        self.refused(dataclasses.replace(self.enabled, enabled=False), "refused_disabled")

    def test_api_key_in_the_environment_blocks(self):
        self.refused(self.enabled, "key_present_blocked", env={"ANTHROPIC_API_KEY": "x", "PATH": "p"})

    def test_executable_must_be_absolute(self):
        for exe in (None, "claude", "claude.exe"):
            with self.subTest(exe=exe):
                self.refused(dataclasses.replace(self.enabled, executable=exe), "spawn_error")

    def test_fake_run_contract(self):
        r = FakeRunner()
        cli = claude_cli.ClaudeCli(self.enabled, runner=r, environ={"PATH": "p", "OTHER": "1"})
        reply = cli.attempt(AttemptRequest("the prompt", system="sys"))
        self.assertEqual(reply.text, "answer")
        auth, c = r.calls
        self.assertTrue(is_auth(auth["argv"]))
        self.assertEqual(c["argv"], [self.enabled.executable, *claude_cli.ARGV])  # the prompt is never on the command line
        self.assertEqual(c["stdin"], "sys\n\nthe prompt")
        self.assertNotIn("ANTHROPIC_API_KEY", c["env"])
        self.assertTrue(cli.last_spawned)

    def test_failures(self):
        for runner, cat in ((FakeRunner(code=1, out=""), "nonzero_exit"), (FakeRunner(raise_=OSError("nope")), "spawn_error"),
                            (FakeRunner(raise_=subprocess.TimeoutExpired("claude", 1)), "timeout")):
            with self.subTest(cat=cat):
                with self.assertRaises(ProviderError) as cm:
                    claude_cli.ClaudeCli(self.enabled, runner=runner, environ={}).attempt(AttemptRequest("x"))
                self.assertEqual(cm.exception.category, cat)
                self.assertEqual(len(runner.calls), 2)  # the auth check and one attempt, no retry

    def test_built_from_config_uses_the_injected_runner(self):
        r = FakeRunner()
        cli = providers.build(self.enabled, runner=r, environ={})
        self.assertIsInstance(cli, claude_cli.ClaudeCli)
        self.assertIs(cli.runner, r)
        with self.assertRaises(InjectionRequired):  # audit S2-5: no default real runner
            providers.build(self.shipped)


class FullPool:
    """Audit A1-01 (D31): CAP outbound workers blocked on an event and abandoned past their
    deadline, so the shared pool is full until release(). No socket and no process is used."""
    CAP = outbound.DEFAULT_MAX_WORKERS

    def __init__(self):
        self.gate = threading.Event()
        outbound.configure(self.CAP)
        for _ in range(self.CAP):
            try:
                outbound.bounded(self.gate.wait, deadline_s=0.05)
            except outbound.OperationTimeout:
                pass

    def release(self):
        self.gate.set()
        end = time.monotonic() + 10
        while outbound.live_count() and time.monotonic() < end:
            time.sleep(0.01)
        return outbound.live_count() == 0


class SharedOutboundCap(unittest.TestCase):
    """Audit A1-01: a Claude attempt takes a place in the one D31 outbound pool, like every other
    non-local provider operation, and keeps it until its child (here a fake runner) has ended."""

    def setUp(self):
        self._iso = forbid_network_and_spawn()
        self._iso.__enter__()
        self.addCleanup(self._iso.__exit__, None, None, None)
        self.enabled = config.load(config_dict(claude_enabled=True)).providers["claude"]

    def test_full_pool_refuses_and_starts_nothing(self):
        pool = FullPool()
        self.addCleanup(pool.release)
        self.assertEqual(outbound.pressure(), (pool.CAP, pool.CAP))
        r = FakeRunner()
        cli = claude_cli.ClaudeCli(self.enabled, runner=r, environ={})
        with self.assertRaises(ProviderError) as cm:
            cli.attempt(AttemptRequest("x"))
        self.assertEqual(cm.exception.category, "network_error")  # busy: nothing was started (as HTTP, D31)
        self.assertEqual(r.calls, [])
        self.assertFalse(cli.last_spawned)
        self.assertTrue(pool.release())
        self.assertEqual(cli.attempt(AttemptRequest("x")).text, "answer")  # a free place: it runs again

    def test_the_place_is_held_while_the_child_runs(self):
        seen = []

        def runner(argv, stdin_text, env, timeout, **kw):
            seen.append(outbound.live_count())
            return (0, SUB_AUTH) if is_auth(argv) else (0, result("ok"))
        self.assertEqual(outbound.live_count(), 0)
        claude_cli.ClaudeCli(self.enabled, runner=runner, environ={}).attempt(AttemptRequest("x"))
        self.assertEqual(seen, [1, 1], "the auth check and the model call both run inside the one place")
        self.assertEqual(outbound.live_count(), 0)

    def test_an_overdue_child_keeps_its_place_until_it_ends(self):
        gate, started = threading.Event(), threading.Event()

        def runner(argv, stdin_text, env, timeout, **kw):
            if is_auth(argv):
                return 0, SUB_AUTH
            started.set()
            gate.wait(10)
            return 0, result("late")
        self.addCleanup(gate.set)
        with mock.patch.object(claude_cli, "CHILD_GRACE_S", 0.0), mock.patch.object(claude_cli, "AUTH_TIMEOUT_S", 0.0):
            cli = claude_cli.ClaudeCli(dataclasses.replace(self.enabled, timeout_s=0.05), runner=runner, environ={})
            with self.assertRaises(ProviderError) as cm:
                cli.attempt(AttemptRequest("x"))
        self.assertEqual(cm.exception.category, "timeout")
        self.assertTrue(started.is_set())
        self.assertEqual(outbound.live_count(), 1, "the abandoned child still holds its place")
        gate.set()
        end = time.monotonic() + 10
        while outbound.live_count() and time.monotonic() < end:
            time.sleep(0.01)
        self.assertEqual(outbound.live_count(), 0)


if __name__ == "__main__":
    unittest.main()
