"""v1.1.29 (D140) Research Desk in real Edge: start Quick / Deep, see progress, cancel, read a cited report.

The page's /api/research is answered by a fixture view (no engine run, no network). Checked: the two start buttons post
exactly {question, mode}; a running run shows its phase and counts against its caps with a Cancel button that posts the
run's task id; a cited report shows the answer with inline [n] links to numbered citations (quote + page link), every
page read with its fetch time, the AI that answered, the citation check, and the unsupported claims apart; all web text
renders as text (an injected tag never runs); an older search-notes report still renders.
"""
import html
import json
import re
import threading
import unittest
from pathlib import Path

import browser_support
from engine_support import temp_home
from test_a109_sphere_browser import EDGE
from jarvis_gui import runtime, server

BAD = '<img src=x onerror="window.__injected=true">'
CITED = {
    "id": "r1", "kind": "cited", "mode": "deep", "state": "done", "task_id": 7, "question": "How does Gmail spam retention work?",
    "generated_at": "2026-11-26T15:00:00+00:00", "search_provider": "SearXNG",
    "sections": [{"heading": "Overview", "claims": [{"text": "Spam is deleted after 30 days.", "citation": 1}],
                  "text": "Spam is deleted after 30 days. [1]"},
                 {"heading": "Getting mail back", "claims": [{"text": "You can restore it first.", "citation": 2}],
                  "text": "You can restore it first. [2]"}],
    "answer": "Overview: Spam is deleted after 30 days. [1]\n\nGetting mail back: You can restore it first. [2]",
    "citations": [{"n": 1, "source": 1, "url": "https://support.example.org/spam", "title": "Spam help " + BAD,
                   "quote": "deleted automatically after 30 days " + BAD, "verified": True},
                  {"n": 2, "source": 1, "url": "https://support.example.org/spam", "title": "Spam help",
                   "quote": "restore a message from Spam before it is deleted", "verified": True}],
    "sources": [{"n": 1, "title": "Spam help", "url": "https://support.example.org/spam", "snippet": "",
                 "fetched_at": "2026-11-26T15:00:02+00:00", "fetch_ms": 412, "state": "ok"},
                {"n": 2, "title": "Old page", "url": "https://old.example.org/x", "snippet": "",
                 "fetched_at": "2026-11-26T15:00:03+00:00", "fetch_ms": 98, "state": "failed: fetch_failed"}],
    "unsupported": [{"text": "Gmail keeps spam forever.", "why": "quote_not_on_page", "section": "Overview"}],
    "check": {"claims": 3, "verified": 2, "unsupported": 1, "pass_rate": 0.667},
    "answered_by": [{"provider": "ollama", "model": "gpt-oss:20b", "calls": 3}],
    "caps": {"searches": 5, "fetches": 10, "ai_calls": 8}, "used": {"searches": 4, "fetches": 2, "ai_calls": 3},
    "stopped_at": [], "refused": [],
    "sourced_facts": [{"claim": "Spam is deleted after 30 days.", "source": "https://support.example.org/spam"}],
    "model_inference": "Written by ollama (gpt-oss:20b).", "conflicting_evidence": "Not assessed separately.",
    "confidence": "Citation check: 2 of 3 claim(s) verified (67%); 1 unsupported removed.",
    "conclusion": "Spam is deleted after 30 days.", "suggested_next_actions": ["Open the cited pages."]}
OLD = {"question": "public grants", "generated_at": "2026-11-12T12:00:00Z", "search_provider": "SearXNG",
       "sourced_facts": [{"claim": "Search excerpt (unverified): Grants", "source": "https://public.example.org/grants"}],
       "model_inference": "No model inference", "conflicting_evidence": "Not assessed", "confidence": "Limited",
       "conclusion": "Review cited pages.", "suggested_next_actions": ["Open source"]}
RUN = {"id": 9, "mode": "deep", "question": "Compare SearXNG and Brave", "state": "running", "why": "",
       "progress": {"phase": "reading", "searches": 3, "fetches": 2, "ai_calls": 1,
                    "caps": {"searches": 5, "fetches": 10, "ai_calls": 8}}, "report_id": None}

PROBE = r'''(async function(){var out={phase:"start"},pre=document.createElement("pre");pre.id="v1129-research";document.body.appendChild(pre);
function done(){pre.textContent=JSON.stringify(out);}
async function wait(f,l){for(var i=0;i<400;i++){try{if(f())return;}catch(e){}await new Promise(function(r){setTimeout(r,25);});}throw Error("timeout "+l);}
function q(id){return document.getElementById(id);}
try{q("rail-research").click();await wait(function(){return q("research-runs")&&q("research-runs").textContent.indexOf("Compare SearXNG")>=0;},"runs");
out.runText=q("research-runs").textContent;
var cancel=Array.from(q("research-runs").querySelectorAll("button")).filter(function(b){return /cancel/i.test(b.textContent);})[0];
out.hasCancel=!!cancel;cancel.click();await wait(function(){return window.__posts&&window.__posts.some(function(p){return p.action==="cancel";});},"cancel post");
q("research-question").value="What changed in Ollama?";q("research-quick").click();
await wait(function(){return window.__posts.some(function(p){return p.action==="start";});},"quick post");
q("research-question").value="Gmail spam retention";q("research-deep").click();
await wait(function(){return window.__posts.filter(function(p){return p.action==="start";}).length===2;},"deep post");
out.posts=window.__posts;
var reports=q("research-reports");reports.closest("details").open=true;
await wait(function(){return reports.textContent.indexOf("Citation check")>=0;},"cited report");
out.reportText=reports.textContent;
var cited=reports.querySelector(".research-cited");
out.citeLinks=Array.from(cited.querySelectorAll("a.research-cite")).map(function(a){return a.textContent+"->"+a.getAttribute("href");});
out.citeTargets=Array.from(cited.querySelectorAll("[id^=cite-]")).map(function(e){return e.id;});
out.pageLinks=Array.from(cited.querySelectorAll("a[target=_blank]")).map(function(a){return a.href;});
out.injected=!!window.__injected;out.imgs=cited.querySelectorAll("img").length;
out.phase="complete";done();}catch(e){out.error=String(e);done();}})();'''


class ResearchDeskCited(unittest.TestCase):
    def setUp(self):
        self.fx = temp_home(); self.base, self.home, self.volumes = self.fx.__enter__()
        self.view = runtime.RuntimeView(self.home, self.base, self.volumes)
        self.srv = server.GuiServer(0, self.base, runtime_view=self.view)
        self.thread = threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": .01}, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.srv.shutdown(); self.srv.server_close(); self.thread.join(2)
        self.view.close(); self.fx.__exit__(None, None, None)

    def test_start_progress_cancel_and_a_cited_report(self):
        posts = []

        def fake(body=None):
            if body is None:
                return {"connected": True, "settings": {"endpoint": "http://127.0.0.1:8891/search", "provider": "SearXNG",
                                                        "state": "ready"},
                        "reports": [CITED, OLD], "watchlists": [], "runs": [], "builtin": None, "cited": [RUN],
                        "modes": {"quick": {"searches": 3, "fetches": 4, "ai_calls": 3},
                                  "deep": {"searches": 5, "fetches": 10, "ai_calls": 8}}}
            posts.append(body)
            if body["action"] == "start":
                return {"task_id": 10, "cited": [RUN]}
            if body["action"] == "cancel":
                return {"cited": [dict(RUN, state="running")]}
            raise runtime.RuntimeRefused(400, "Research request is invalid.")
        self.view.research_desk = fake
        hook = ('(function(){var p=JarvisApi.post;window.__posts=[];JarvisApi.post=function(path,b){if(path==="/api/research")'
                'window.__posts.push({action:b.action,values:b.values});return p.apply(this,arguments);};})();')

        class Handler(server.Handler):
            def do_GET(h):
                if h.path == "/v1129-research-test":
                    page = (server.STATIC_DIR / "index.html").read_bytes().replace(server.TOKEN_PLACEHOLDER, h.server.token.encode())
                    scripts = ("/ui.js", "/shell.js", "/filters.js", "/app.js", "/research-desk.js")
                    page = browser_support.retain_scripts(page, scripts)
                    page = browser_support.preload_scripts(page, scripts + ("/v1129-research-probe.js",))
                    return h._send(200, page.replace(b"</body>", b'<script src="/v1129-research-probe.js"></script></body>'),
                                   "text/html; charset=utf-8")
                if h.path == "/v1129-research-probe.js":
                    return h._send(200, hook + PROBE, "text/javascript; charset=utf-8")
                return super().do_GET()
        requests = browser_support.Requests()
        self.srv.RequestHandlerClass = browser_support.recording(Handler, requests)
        cp = browser_support.run_edge("v1129-research", [EDGE, "--headless=new", "--user-data-dir=" + str(Path(self.base) / "edge-profile"),
            "--no-first-run", "--disable-extensions", "--disable-background-networking", "--disable-sync", "--disable-component-update",
            "--no-pings", "--window-size=1280,900", "--virtual-time-budget=60000", "--dump-dom",
            "http://127.0.0.1:%d/v1129-research-test" % self.srv.server_port], requests=requests)
        found = re.search(r'<pre id="v1129-research">(.*?)</pre>', cp.stdout, re.S)
        self.assertIsNotNone(found, browser_support.settle(cp, found is not None, "v1129 research browser"))
        r = json.loads(html.unescape(found.group(1)))
        self.assertEqual(r.get("phase"), "complete", r)
        for words in ("Deep research", "Compare SearXNG and Brave", "reading pages", "searches 3 of 5", "pages 2 of 10",
                      "AI calls 1 of 8"):
            self.assertIn(words, r["runText"])
        self.assertTrue(r["hasCancel"])
        starts = [p for p in r["posts"] if p["action"] == "start"]
        self.assertEqual([p["values"] for p in starts], [{"question": "What changed in Ollama?", "mode": "quick"},
                                                          {"question": "Gmail spam retention", "mode": "deep"}])
        self.assertIn({"action": "cancel", "values": {"task_id": 9}}, r["posts"])
        self.assertEqual([p for p in posts if p["action"] == "cancel"], [{"action": "cancel", "values": {"task_id": 9}}])
        text = r["reportText"]
        for words in ("Overview", "Getting mail back", "Spam is deleted after 30 days.", "Answered by: ollama (gpt-oss:20b)",
                      "Citation check: 2 of 3", "deleted automatically after 30 days", "fetched 2026-11-26T15:00:02+00:00",
                      "412 ms", "failed: fetch_failed", "Gmail keeps spam forever.", "quote not found on the page",
                      "Confidence: Limited"):
            self.assertIn(words, text)
        self.assertEqual(r["citeLinks"], ["[1]->#cite-r1-1", "[2]->#cite-r1-2"])
        self.assertEqual(sorted(r["citeTargets"]), ["cite-r1-1", "cite-r1-2"])
        self.assertIn("https://support.example.org/spam", r["pageLinks"])
        self.assertFalse(r["injected"])
        self.assertEqual(r["imgs"], 0, "web text is text, never markup")
        self.assertNotIn(("POST /api/gmail", "200"), requests.all())


if __name__ == "__main__":
    unittest.main()
