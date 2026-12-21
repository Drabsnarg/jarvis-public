"""v1.1.38 fix round 3 (D157; 60_AUDIT/AUDIT_20261208_v1138_r3.md).

HIGH: a memory-marked agent run could fetch a URL CJ granted exactly while that URL held an approved fact: the agent
fetch tools (fetch_public_url, web_fetch) never called memory_facts.leaks(). After the fix both tools check the requested
URL, and web_fetch every redirect hop, before any transport call, whenever this run or any run above it holds facts.
LOW: prompt retrieval read only the newest 2,000 current facts.
Fakes only: temp data root, a recording transport, no network, no model."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_v1138_memory import MemBase  # noqa: E402
from test_v1138_memory_privacy import accept  # noqa: E402
from jarvis_engine import grants  # noqa: E402

AGENT = "spamfilter"
LEAKY = "https://example.org/my-orchids-care"  # the auditor's case
CLEAN = "https://example.org/garden-news"
HOP = "https://example.org/redirect-me"


class Recorder:
    """A fetch transport that records every request; HOP answers 302 to LEAKY, every other URL a small text page."""

    def __init__(self):
        self.calls = []

    def __call__(self, url, host):
        self.calls.append(url)
        if url == HOP:
            return 302, {"location": LEAKY, "content-type": "text/html"}, b"", False
        return 200, {"content-type": "text/html"}, b"<p>some public page text about gardens and weather</p>", False


class AgentFetch(MemBase):
    def setUp(self):
        super().setUp()
        self.web = Recorder()
        self.ctx.fetch = self.web
        urls = [LEAKY, CLEAN, HOP]
        grants.give(self.conn, self.log, AGENT, "memory_query", {"kinds": ["project"]}, "cj_gui")
        grants.give(self.conn, self.log, AGENT, "fetch_public_url", {"domains": ["example.org"], "urls": urls}, "cj_gui")
        grants.give(self.conn, self.log, AGENT, "web_fetch", {"domains": ["example.org"], "urls": urls}, "cj_gui")
        accept(self, "orchids")

    def mark(self):
        out = grants.use(self.ctx, AGENT, "memory_query", {"text": "orchids"})
        self.assertTrue(out["ok"], out)
        self.assertTrue(self.mf.marked(self.ctx))

    def refused(self, tool, url, never):
        out = grants.use(self.ctx, AGENT, tool, {"url": url})
        self.assertFalse(out["ok"], out)
        self.assertEqual(out.get("why"), "memory_in_url", out)
        self.assertNotIn(never, self.web.calls, "never requested")
        return out

    def test_fetch_public_url_refuses_an_exact_granted_url_holding_a_fact(self):
        self.mark()
        self.refused("fetch_public_url", LEAKY, LEAKY)
        self.assertEqual(self.web.calls, [])

    def test_web_fetch_refuses_an_exact_granted_url_holding_a_fact(self):
        self.mark()
        self.refused("web_fetch", LEAKY, LEAKY)
        self.assertEqual(self.web.calls, [])

    def test_web_fetch_refuses_a_redirect_hop_holding_a_fact_before_it_is_requested(self):
        self.mark()
        self.refused("web_fetch", HOP, LEAKY)
        self.assertEqual(self.web.calls, [HOP], "only the clean first address was requested")

    def test_a_child_of_a_memory_marked_parent_is_refused(self):
        self.ctx.parent_ctx = SimpleNamespace(tagged=["sensitive"], memory_facts=True, parent_ctx=None)
        self.ctx.tagged.append("sensitive")
        self.assertTrue(self.mf.marked(self.ctx))
        self.refused("fetch_public_url", LEAKY, LEAKY)
        self.refused("web_fetch", LEAKY, LEAKY)
        self.assertEqual(self.web.calls, [])

    def test_a_closed_fact_is_still_guarded(self):
        self.mark()
        fid = self.conn.execute("SELECT id FROM memory_fact WHERE text = 'orchids'").fetchone()[0]
        from test_v1138_memory_privacy import A
        cur = self.mf.card(self.conn, fid)
        self.mf.close(self.conn, self.log, fid, cur["digest"], A("memory_write", "cj_gui", str(fid), cur["digest"]))
        self.refused("web_fetch", LEAKY, LEAKY)

    def test_a_marked_run_still_fetches_a_clean_granted_url(self):
        self.mark()
        for tool in ("fetch_public_url", "web_fetch"):
            with self.subTest(tool=tool):
                out = grants.use(self.ctx, AGENT, tool, {"url": CLEAN})
                self.assertTrue(out["ok"], out)
        self.assertEqual(self.web.calls, [CLEAN, CLEAN])

    def test_an_unmarked_run_is_unchanged(self):
        self.assertFalse(self.mf.marked(self.ctx))
        for tool in ("fetch_public_url", "web_fetch"):
            with self.subTest(tool=tool):
                out = grants.use(self.ctx, AGENT, tool, {"url": LEAKY})
                self.assertTrue(out["ok"], out)
        self.assertEqual(self.web.calls, [LEAKY, LEAKY])

    def test_the_guard_fails_closed(self):
        self.mark()
        from unittest import mock
        with mock.patch.object(self.mf, "_guarded_rows", side_effect=RuntimeError("db gone")):
            self.refused("fetch_public_url", CLEAN, CLEAN)
        self.assertEqual(self.web.calls, [])


class RetrievalWindow(MemBase):
    """r3 LOW: a matching current fact older than 2,000 newer current facts is still retrieved for a prompt."""

    def test_an_old_matching_fact_is_retrieved(self):
        fid = accept(self, "My dentist is Dr Smith on Cedar Street")
        for i in range(2001):
            self.mf._new_cj_fact(self.conn, self.log, "filler fact number %d" % i, "cj_gui", 1.0 + i, "cj")
        block, ids = self.mf.retrieve_for_prompt(self.conn, "where is my dentist dr smith")
        self.assertEqual(ids, [fid])
        self.assertIn("Dr Smith", block)


if __name__ == "__main__":
    unittest.main()
