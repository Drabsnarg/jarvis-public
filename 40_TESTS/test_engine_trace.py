"""Call log (D10, audit O5): fixed validated labels, no prompt text ever, no length or hash for
sensitive calls, refusal rows, the GUI summary. (One row per attempt through the real wrapper, and
the key-marker scans of every sink, are in test_engine_wrapper.py and test_engine_keys.py.)"""
import json
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import config_dict, temp_home  # noqa: E402
from jarvis_engine import caps, config, db, trace  # noqa: E402

PROMPT_MARKER = "PROMPT-MARKER-7f3a9c"


def caller_here():
    return trace.derive_caller(depth=1)


class Labels(unittest.TestCase):
    def setUp(self):
        self.cfg = config.load(config_dict())

    def test_purpose_must_be_in_config(self):
        self.assertEqual(trace.purpose_label(self.cfg, "summary"), "summary")
        for bad in ("gsk_live_0123456789abcdef", "summary; DROP", "Summary", "", None, "not_listed", "a" * 50):
            with self.subTest(bad=bad):
                self.assertEqual(trace.purpose_label(self.cfg, bad), trace.INVALID)

    def test_ids_only_when_known(self):
        self.assertEqual(trace.id_label("worker", self.cfg.agents), "worker")
        self.assertEqual(trace.id_label("sk-or-v1-secret", self.cfg.agents), trace.UNKNOWN)
        self.assertEqual(trace.id_label(None, self.cfg.lanes), trace.UNKNOWN)

    def test_caller_is_derived_not_passed(self):
        self.assertEqual(caller_here(), __name__ + ".caller_here")
        self.assertEqual(trace.derive_caller(depth=10**6), trace.INVALID)

    def test_prompt_fields_only_for_public(self):
        n, h = trace.prompt_fields(PROMPT_MARKER, "public")
        self.assertEqual(n, len(PROMPT_MARKER))
        self.assertEqual(len(h), 64)
        self.assertEqual(trace.prompt_fields(PROMPT_MARKER, "sensitive"), (None, None))
        self.assertEqual(trace.prompt_fields(PROMPT_MARKER, "weird"), (None, None))


class Rows(unittest.TestCase):
    def test_refusal_rows_and_summary(self):
        with temp_home() as (base, home, vols):
            store = db.Store(home, base, vols)
            with store.connect() as c:
                b = trace.base_row("call-1", "worker", ["manager", "jarvis"], "web", "sensitive", "summary",
                                   "m.f", PROMPT_MARKER)
                self.assertEqual((b["prompt_chars"], b["prompt_sha256"]), (None, None))
                trace.write_refusal(c, b, "refused_class")
                rid, _ = caps.reserve(c, dict(b, attempt_no=1, provider="claude", provider_kind="claude", model="m"),
                                      [("agent", "worker", 5)])
                caps.finish(c, rid, "ok", latency_ms=12, tokens_in=3, tokens_out=4)
                rows = trace.rows_for_call(c, "call-1")
                self.assertEqual([(r["attempt_no"], r["outcome"]) for r in rows], [(0, "refused_class"), (1, "ok")])
                self.assertEqual(rows[0]["ancestors"], "manager/jarvis")
                s = trace.summary(c, b["day"])
                self.assertEqual(tuple(s), trace.SUMMARY_KEYS)
                self.assertEqual((s["calls"], s["attempts"], s["refusals"]), (1, 1, 1))
                self.assertEqual(s["by_provider"], {"claude": {"attempts": 1, "avg_latency_ms": 12}})
                self.assertNotIn(PROMPT_MARKER, json.dumps(s))
                c.execute("PRAGMA wal_checkpoint(PASSIVE)")
            raw = b"".join(Path(p).read_bytes() for p in (store.path, store.path + "-wal") if os.path.exists(p))
            self.assertNotIn(PROMPT_MARKER.encode(), raw)
            self.assertGreater(len(raw), 0)

    def test_bad_class_is_stored_as_sensitive(self):
        b = trace.base_row("c", "a", [], "l", "free-for-all", "p", "m.f", "x")
        self.assertEqual(b["data_class"], "sensitive")
        self.assertIsNone(b["prompt_chars"])


if __name__ == "__main__":
    unittest.main()
