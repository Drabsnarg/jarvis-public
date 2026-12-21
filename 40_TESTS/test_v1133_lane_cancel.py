"""v1.1.33 (D147): the subscription lanes (claude -p, codex exec) answer when the caller's cancel check reads a
SQLite connection bound to the caller's thread, as chat.py `stopped()` and agents.py `cancelled()` do.

Live on v1.1.31 / v1.1.32 every real Claude call ended `bad_response` (70_LOGS/v1132_scorecard_before.md item 1):
`subscription_lanes.run_cli` called the caller's `cancelled()` every POLL_S on the `jarvis-outbound` worker thread, the
connection it read was made with check_same_thread=True (db.py) on the caller's thread, so the first check raised
sqlite3.ProgrammingError, which wrapper.call recorded as bad_response. After v1.1.33:
  - the caller's cancel check runs on the CALLER's thread (outbound.bounded polls it while it waits) and the worker only
    reads a thread-safe flag;
  - a cancel accepted while the CLI runs still ends the whole child job at once (ProviderError "cancelled");
  - a cancel check that raises is treated as "not cancelled" (logged nowhere, never fatal to the answer).
The CLI here is a local stand-in (no network, no model) started through the REAL run_cli (suspended start, kill-on-close
job): the runner only swaps the executable for `python fake_cli.py`; the lane code and run_cli are the shipped ones.
"""
import os
import sqlite3
import sys
import tempfile
import textwrap
import threading
import time
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
from jarvis_engine import claude_cli, codex_cli, subscription_lanes  # noqa: E402
from jarvis_engine.openai_compat import ProviderError  # noqa: E402

FAKE = textwrap.dedent('''
    import json, sys, time
    kind, args = sys.argv[1], sys.argv[2:]
    if kind == "claude":
        time.sleep(0.5)  # longer than run_cli's poll, like the real CLI's start-up
        if args[:3] == ["auth", "status", "--json"]:
            print(json.dumps({"loggedIn": True, "authMethod": "claude.ai", "apiProvider": "firstParty"}))
        else:
            sys.stdin.read()
            time.sleep(float(sys.argv[-1]) if False else 0.0)
            print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "num_turns": 1,
                              "result": "OK", "permission_denials": []}))
    else:
        time.sleep(0.5)
        if args[:2] == ["login", "status"]:
            print("Logged in using ChatGPT")
        else:
            sys.stdin.read()
            print(json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": "OK"}}))
            print(json.dumps({"type": "turn.completed"}))
''')
SLOW = textwrap.dedent('''
    import json, sys, time
    time.sleep(0.3)
    if sys.argv[2:5] == ["auth", "status", "--json"]:
        print(json.dumps({"loggedIn": True, "authMethod": "claude.ai", "apiProvider": "firstParty"}))
    else:
        sys.stdin.read()
        time.sleep(30)  # an answer that takes long: cancelled before it ends
        print("{}")
''')


class LaneCancel(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="jx-v1133-lane-")
        self.fake = os.path.join(self.dir, "fake_cli.py")
        Path(self.fake).write_text(FAKE, encoding="utf-8")
        self.slow = os.path.join(self.dir, "slow_cli.py")
        Path(self.slow).write_text(SLOW, encoding="utf-8")
        self.exe = {"claude": os.path.join(self.dir, "claude.exe"), "codex": os.path.join(self.dir, "codex.exe")}
        self.env = {k: v for k, v in os.environ.items() if k not in claude_cli.BLOCKED_ENV + codex_cli.BLOCKED_ENV}

    def runner(self, kind, script=None):
        def run(argv, stdin_text, env, timeout, cwd=None, cancelled=None, merge_stderr=False):
            real = [sys.executable, "-B", script or self.fake, kind] + list(argv[1:])
            return subscription_lanes.run_cli(real, stdin_text, env, timeout, cwd=cwd, cancelled=cancelled,
                                              merge_stderr=merge_stderr)
        return run

    def provider(self, kind, script=None):
        cfg = types.SimpleNamespace(id=kind, kind="cli", model=kind + "-cli-subscription", enabled=True,
                                    executable=self.exe[kind], timeout_s=30.0)
        cls = claude_cli.ClaudeCli if kind == "claude" else codex_cli.CodexCli
        return cls(cfg, runner=self.runner(kind, script), environ=self.env)

    def req(self, kind, cancelled):
        return types.SimpleNamespace(system="sys", prompt="Reply with the single word OK.", cancelled=cancelled,
                                     executable=self.exe[kind])

    def test_a_thread_bound_sqlite_cancel_check_does_not_break_either_lane(self):
        for kind in ("claude", "codex"):
            with self.subTest(lane=kind):
                conn = sqlite3.connect(":memory:", check_same_thread=True)  # like db.py's connections
                conn.execute("CREATE TABLE cancel (flag INTEGER)")
                conn.execute("INSERT INTO cancel VALUES (0)")
                prov = self.provider(kind)
                reply = prov.attempt(self.req(kind, lambda: conn.execute("SELECT flag FROM cancel").fetchone()[0] == 1))
                self.assertEqual(reply.text, "OK")
                self.assertTrue(prov.last_spawned)
                conn.close()

    def test_a_cancel_accepted_while_the_cli_runs_still_ends_it(self):
        conn = sqlite3.connect(":memory:", check_same_thread=True)
        conn.execute("CREATE TABLE cancel (flag INTEGER)")
        conn.execute("INSERT INTO cancel VALUES (0)")
        start = time.monotonic()

        def cancelled():  # the caller (CJ's Cancel) flips the flag 1.5 s in; read on the caller's connection
            if time.monotonic() - start > 1.5:
                conn.execute("UPDATE cancel SET flag = 1")
            return conn.execute("SELECT flag FROM cancel").fetchone()[0] == 1
        prov = self.provider("claude", self.slow)
        t = time.perf_counter()
        with self.assertRaises(ProviderError) as cm:
            prov.attempt(self.req("claude", cancelled))
        self.assertEqual(cm.exception.category, "cancelled")
        self.assertLess(time.perf_counter() - t, 10, "the 30 s answer was not ended by the cancel")
        conn.close()

    def test_a_cancel_check_that_raises_is_not_a_cancel(self):
        def broken():
            raise RuntimeError("the cancel check itself failed")
        reply = self.provider("claude").attempt(self.req("claude", broken))
        self.assertEqual(reply.text, "OK")


if __name__ == "__main__":
    unittest.main()
