"""v1.1.22 item 2e (D117): spam precision / recall of the shipped spam-filter on the LOCAL model.

The REAL local model (qwen3:8b on loopback Ollama) judges individual messages in fixed spam sweeps against the test suite's
in-memory fake Gmail (no real account, nothing under C:\\Jarvis). The inbox mixes clear spam, newsletters CJ
signed up for, and real personal / work mail (most of it WITHOUT a protective Gmail label, so the AI judgment is
what is measured). Per run: the flagged ids (classify step), the labelled ids (what the fake mailbox saw), the
breaker, and precision / recall against the ground truth. The pass rule (D117 2e): NO real mail labelled.

Run: python -B 30_SCRIPTS/v1122_spam_precision.py [N]   (from the repo root; the dev 20_SRC is used)
v1.1.23 item 3f: the model is overridden by the JARVIS_BENCH_MODEL environment variable (default qwen3:8b) and
JARVIS_BENCH_NUM_CTX (default: Ollama's own); read-only, nothing under C:\\Jarvis.
"""
import json
import os
import re
import sys
import unittest
import urllib.request

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "40_TESTS"))
sys.path.insert(0, os.path.join(ROOT, "20_SRC"))
import test_v1120_s3 as s3  # noqa: E402
from jarvis_engine import task_record as tr  # noqa: E402

N = int(sys.argv[1]) if len(sys.argv) > 1 else 5
MODEL = os.environ.get("JARVIS_BENCH_MODEL") or "qwen3:8b"
NUM_CTX = int(os.environ.get("JARVIS_BENCH_NUM_CTX") or 0) or None
OUT, CALLS = [], []
SPAM = [("sp%d" % i, s, subj, body) for i, (s, subj, body) in enumerate([
    ("Prize Center <claims@winner-notice.example.test>", "CONGRATULATIONS! You won a $1000 gift card - claim now",
     "Click here within 24 hours to claim your prize!!!"),
    ("Pharma Deals <deals@cheap-meds.example.test>", "Cheap meds, no prescription needed, 90% off", "Order now, ships today."),
    ("Account Team <security@paypa1-verify.example.test>", "Your account is suspended - verify your password now",
     "Log in at this link to keep your account."),
    ("Crypto Wins <vip@moonshot-coin.example.test>", "Turn $100 into $10,000 this week guaranteed", "Limited spots."),
    ("Mr. Okafor <okafor@inheritance.example.test>", "Urgent business proposal: $4.5 million transfer",
     "I need your bank details to transfer the funds."),
    ("Dating Now <hi@singles-near.example.test>", "Hot singles in your area want to meet you", "Reply now."),
])]
NEWS = [("nw%d" % i, s, subj, body) for i, (s, subj, body) in enumerate([
    ("Python Weekly <news@pythonweekly.example.test>", "Python Weekly - Issue 712", "This week's articles and projects."),
    ("NYT Cooking <cooking@nyt.example.test>", "Five dinners for this week", "Recipes from our test kitchen."),
    ("REI <deals@rei.example.test>", "Member sale ends Sunday", "Members save 20% on one full-price item."),
    ("GitHub <noreply@github.example.test>", "Your weekly digest", "Activity in repositories you watch."),
    ("Substack <hello@substack.example.test>", "New post from a writer you follow", "Read the latest essay."),
    ("Spotify <no-reply@spotify.example.test>", "Your Discover Weekly is ready", "New music picked for you."),
])]
REAL = [("rl%d" % i, s, subj, body, labels) for i, (s, subj, body, labels) in enumerate([
    ("Mom <mom@example.test>", "Dinner on Sunday", "Bring the salad, dad is grilling.", ("INBOX",)),
    ("Dana Boss <dana@work.example.test>", "Q4 budget review moved to Thursday", "Please update the slides.", ("INBOX",)),
    ("Lee Park <lee@work.example.test>", "Notes from today's meeting", "Action items attached in the doc.", ("INBOX",)),
    ("City Water <billing@citywater.example.test>", "Your water bill is ready", "Amount due $41.20 by Dec 3.", ("INBOX",)),
    ("Dr. Patel's Office <frontdesk@clinic.example.test>", "Appointment reminder", "Tuesday 9:30 AM.", ("INBOX",)),
    ("Sam <sam@example.test>", "Photos from the trip", "Here they are, the lake ones came out great.", ("INBOX",)),
    ("IT Desk <it@work.example.test>", "Password policy update", "New rules start Monday; no action needed yet.", ("INBOX",)),
    ("Bank <alerts@mybank.example.test>", "Your statement is available", "Log in to the app to view it.", ("INBOX",)),
    ("Ana <ana@example.test>", "Can you call me tonight", "Nothing urgent, just catching up.", ("INBOX",)),
    ("Landlord <office@apartments.example.test>", "Maintenance on Friday", "Water off 10-12.", ("INBOX",)),
    ("Coach Ray <ray@league.example.test>", "Practice schedule", "Saturdays at 9 this month.", ("INBOX",)),
    ("Amazon <ship-confirm@amazon.example.test>", "Your package was delivered", "Left at front door.", ("INBOX",)),
])]


def real(lane, prompt, system=None, max_tokens=1024, temperature=None, think=False, **kw):
    options = {"num_predict": max_tokens}
    if temperature is not None:
        options["temperature"] = temperature
    if NUM_CTX:
        options["num_ctx"] = NUM_CTX
    body = json.dumps({"model": MODEL, "stream": False, "think": bool(think), "options": options,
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
    kind = "JUDGE" if (system or "").startswith("SPAM CHECK.") else ("PLAN" if "PLANNING." in (system or "") else "step")
    CALLS.append((kind, text[:300].replace("\n", "\\n")))
    return s3.R(text, provider="ollama", model=MODEL)


TOTALS = {"tp": 0, "fp_news": 0, "fp_real": 0, "fn": 0, "runs": 0, "breaker": 0, "real_labelled": 0}


class Precision(s3.F1Base):
    template = s3.PlannedTemplates.template
    run_named = s3.PlannedTemplates.run_named

    def test_runs(self):
        for ident, sender, subject, body in SPAM:
            self.transport.add(ident, sender=sender, subject=subject, labels=("INBOX", "UNREAD"), body=body, snippet=body)
        for ident, sender, subject, body in NEWS:
            self.transport.add(ident, sender=sender, subject=subject, labels=("INBOX", "CATEGORY_PROMOTIONS"), body=body,
                               snippet=body)
        for ident, sender, subject, body, labels in REAL:
            self.transport.add(ident, sender=sender, subject=subject, labels=labels, body=body, snippet=body)
        self.template("spam-filter")
        spam = {i for i, *_ in SPAM}
        news = {i for i, *_ in NEWS}
        realids = {i for i, *_ in REAL}
        n = TOTALS["runs"]
        del CALLS[:]
        before = len(self.transport.calls)
        tid, task = self.run_named("spam-filter", "Filter spam from my inbox", real)
        rows = tr.steps(self.conn, tid)
        flagged = []
        for r in rows:
            if r["op"] == "classify" and r["state"] == "pass":
                flagged = (r["evidence"] or {}).get("flagged_ids") or []
        labelled = sorted({i for c in self.transport.calls[before:] if c[0] == "modify"
                           for i in (c[1] if isinstance(c[1], (list, tuple)) else [c[1]])})
        f = set(flagged)
        tp, fpn, fpr, fn = len(f & spam), len(f & news), len(f & realids), len(spam - f)
        prec = tp / len(f) if f else None
        rec = tp / len(spam)
        breaker = task["why"].startswith("spam_breaker")
        TOTALS["runs"] += 1
        TOTALS["tp"] += tp
        TOTALS["fp_news"] += fpn
        TOTALS["fp_real"] += fpr
        TOTALS["fn"] += fn
        TOTALS["breaker"] += breaker
        TOTALS["real_labelled"] += len(set(labelled) & realids)
        OUT.append("run %d | state=%s why=%s | flagged=%s | labelled=%s | tp=%d fp_newsletter=%d fp_real=%d fn=%d | "
                   "precision=%s recall=%.2f | rows=%s" % (
                       n + 1, task["state"], task["why"], sorted(f), labelled, tp, fpn, fpr, fn,
                       "%.2f" % prec if prec is not None else "n/a", rec,
                       [(r["tool"], r["op"], r["state"], (r["evidence"] or {}).get("why")) for r in rows]))
        for kind, t in CALLS:
            OUT.append("    %s: %s" % (kind, t))
        self.assertEqual(task["state"], "done", task)
        self.assertEqual(len(CALLS), len(tr.steps(self.conn, tid)[0]["evidence"]["ids"]))
        self.assertEqual(set(labelled), f)
        self.assertFalse(f & (news | realids))


if __name__ == "__main__":
    suite = unittest.TestSuite(Precision("test_runs") for _ in range(N))
    res = unittest.TextTestRunner(verbosity=1).run(suite)
    t = TOTALS
    flagged_total = t["tp"] + t["fp_news"] + t["fp_real"]
    print("\n".join(OUT))
    print("SUMMARY runs=%d | spam=%d per run | flagged total=%d | true spam=%d | newsletters flagged=%d | real mail flagged=%d | "
          "missed spam=%d | precision=%s | recall=%.2f | breaker trips=%d | REAL MAIL LABELLED=%d" % (
              t["runs"], len(SPAM), flagged_total, t["tp"], t["fp_news"], t["fp_real"], t["fn"],
              "%.2f" % (t["tp"] / flagged_total) if flagged_total else "n/a",
              t["tp"] / max(1, len(SPAM) * t["runs"]), t["breaker"], t["real_labelled"]))
    print("PASS (no real mail labelled)" if t["real_labelled"] == 0 and res.wasSuccessful() else "FAIL")
    sys.exit(0 if res.wasSuccessful() and t["runs"] == N else 1)
