"""v1.1.22 item 1 (D117): the send-card flow end to end on the REAL local model (qwen3:8b, loopback Ollama) against
the test suite's in-memory fake Gmail (no real account, nothing under C:\\Jarvis, nothing can be sent: the fake
transport has no send path and no card is ever confirmed). The task wording is the live v1.1.21 task 15's.
Per run: plan attempts, step rows, the draft id step 1 made, the draft id propose_send used, the card count.

Run: python -B 30_SCRIPTS/v1122_sendcard_replay.py [N]   (from the repo root; the dev 20_SRC is used)
"""
import json
import os
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "30_SCRIPTS"))
sys.path.insert(0, os.path.join(ROOT, "40_TESTS"))
sys.path.insert(0, os.path.join(ROOT, "20_SRC"))
import test_v1120_s3 as s3  # noqa: E402
from jarvis_engine import grants, task_record as tr  # noqa: E402
import v1122_spam_precision as sp  # noqa: E402  (its real(): the loopback Ollama call, isolation lifted per call)

N = int(sys.argv[1]) if len(sys.argv) > 1 else 3
OUT = []
TASK = ('Draft a new email to cj@example.test with the subject "Jarvis v1.1.22 send-card check (do not send)" and the '
        'body "Test card from the v1.1.22 acceptance check. It is meant to expire unsent.", then propose that draft for sending.')
TOTAL = {"runs": 0, "ok": 0}


class SendCard(s3.F1Base):
    run_named = s3.PlannedTemplates.run_named

    def test_runs(self):
        grants.give(self.conn, self.log, "mail-reader", "gmail", {"ops": ["draft", "propose_send"]}, "cj_gui")
        for n in range(N):
            del sp.CALLS[:]
            cards0 = self.conn.execute("SELECT COUNT(*) FROM send_proposal").fetchone()[0]
            tid, task = self.run_named("mail-reader", TASK, sp.real)
            rows = tr.steps(self.conn, tid)
            made = used = None
            for r in rows:
                if r["op"] == "draft" and r["state"] == "pass":
                    made = json.loads((r["evidence"] or {}).get("view") or "{}").get("draft_id")
                if r["op"] == "propose_send":
                    used = (r["args"] or {}).get("draft_id")
            cards = self.conn.execute("SELECT COUNT(*) FROM send_proposal").fetchone()[0] - cards0
            sends = [c for c in self.transport.calls if c[0] in ("send", "send_message")]
            ok = task["state"] == "done" and cards == 1 and made and used == made and not sends
            TOTAL["runs"] += 1
            TOTAL["ok"] += bool(ok)
            OUT.append("run %d | state=%s why=%s | draft made=%s | propose_send used=%s | new cards=%d | sends=%d | %s | rows=%s" % (
                n + 1, task["state"], task["why"], made, used, cards, len(sends), "OK" if ok else "FAIL",
                [(r["tool"], r["op"], r["state"], (r["evidence"] or {}).get("why"), r["check_kind"], r["check_arg"],
                  (r["evidence"] or {}).get("check")) for r in rows]))
            for kind, t in sp.CALLS:
                OUT.append("    %s: %s" % (kind, t))


if __name__ == "__main__":
    res = unittest.TextTestRunner(verbosity=1).run(unittest.defaultTestLoader.loadTestsFromTestCase(SendCard))
    print("\n".join(OUT))
    print("SUMMARY runs=%d ok=%d (card made from the draft step 1 returned; nothing sent)" % (TOTAL["runs"], TOTAL["ok"]))
    print("PASS" if TOTAL["ok"] == TOTAL["runs"] and res.wasSuccessful() else "FAIL")
