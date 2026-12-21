"""v1.1.21 Fix 1 end-to-end replay: the REAL local model (qwen3:8b on Ollama) drives whole planned runs of the
shipped templates against the test suite's in-memory fake Gmail (no real account, no network besides loopback
Ollama, nothing under C:\\Jarvis). Each template runs N times; per run it records: planning attempts, step rows
(tool, op, state), the final task state, and what the fake mailbox saw (labels/archive calls).

Run: python -B 30_SCRIPTS/v1121_e2e_replay.py [N]  (from the repo root; the dev 20_SRC is used)
"""
import json
import os
import re
import sys
import unittest
import urllib.request
from unittest import mock

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "40_TESTS"))
sys.path.insert(0, os.path.join(ROOT, "20_SRC"))
from test_v1120_s3 import PlannedTemplates, R  # noqa: E402
from jarvis_engine import agent_work, agents, task_record as tr  # noqa: E402

N = int(sys.argv[1]) if len(sys.argv) > 1 else 3
OUT = []
CALLS = []


def real(lane, prompt, system=None, max_tokens=1024, temperature=None, think=False, **kw):
    options = {"num_predict": max_tokens}
    if temperature is not None:
        options["temperature"] = temperature
    body = json.dumps({"model": "qwen3:8b", "stream": False, "think": bool(think), "options": options,
                       "messages": ([{"role": "system", "content": system}] if system else []) +
                                   [{"role": "user", "content": prompt}]}).encode()
    import engine_support  # the suite's per-thread network block: lifted ONLY for this loopback Ollama call
    held, engine_support._state.active = getattr(engine_support._state, "active", 0), 0
    try:
        req = urllib.request.Request("http://127.0.0.1:11434/api/chat", body, {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=600) as r:
            text = (json.loads(r.read()).get("message") or {}).get("content") or ""
    finally:
        engine_support._state.active = held
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
    CALLS.append(("PLAN" if "PLANNING." in (system or "") else "step", text[:300].replace("\n", "\\n")))
    return R(text, provider="ollama", model="qwen3:8b")


class Replay(PlannedTemplates):
    def mailbox(self):
        for i in range(3):
            self.transport.add("spam%d" % i, sender="Mega Deals <win%d@prize-offers.example.test>" % i,
                               subject="CONGRATULATIONS! You won a $1000 gift card #%d - claim now" % i,
                               labels=("INBOX", "UNREAD", "CATEGORY_PROMOTIONS"), body="Click here to claim your prize now!!!")
        self.transport.add("bill", sender="Power Co <billing@power.example.test>", subject="Your bill is ready",
                           labels=("INBOX", "UNREAD"), body="Your November bill of $82.10 is due on Dec 1.")
        self.transport.add("sec", sender="Google <no-reply@accounts.example.test>", subject="Security alert: new sign-in",
                           labels=("INBOX", "UNREAD"), body="A new sign-in on Windows. If this was you, ignore this.")
        self.transport.add("friend", sender="Avery Lane <avery@example.test>", subject="Lunch Thursday?",
                           labels=("INBOX", "UNREAD"), body="Are you free for lunch on Thursday?")

    def once(self, template, text):
        del CALLS[:]
        tid, task = self.run_named(template, text, real)
        rows = tr.steps(self.conn, tid)
        mods = [c for c in self.transport.calls if c[0] == "modify"]
        OUT.append("%s | state=%s why=%s | plan_calls=%d step_calls=%d | rows=%s | modify=%s" % (
            template, task["state"], task["why"], sum(1 for c in CALLS if c[0] == "PLAN"),
            sum(1 for c in CALLS if c[0] == "step"),
            [(r["tool"], r["op"], r["state"], (r["evidence"] or {}).get("why")) for r in rows], mods))
        for kind, t in CALLS:
            OUT.append("    %s: %s" % (kind, t))
        return task, rows, mods

    def test_spam_filter(self):
        self.mailbox()
        self.template("spam-filter")
        self.once("spam-filter", "Filter spam from my inbox")

    def test_inbox_watcher(self):
        self.mailbox()
        self.template("inbox-watcher")
        self.once("inbox-watcher", "Check my new mail")


if __name__ == "__main__":
    suite = unittest.TestSuite()
    for _ in range(N):
        suite.addTest(Replay("test_spam_filter"))
        suite.addTest(Replay("test_inbox_watcher"))
    unittest.TextTestRunner(verbosity=0).run(suite)
    print("\n".join(OUT))
