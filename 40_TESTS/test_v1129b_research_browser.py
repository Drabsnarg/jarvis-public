"""v1.1.29 fix round (D141 items 1-2) on the Research Desk in real Edge: a cited report with the support check.

The page's /api/research is answered by a fixture view (no engine run, no network), as in test_v1129_research_browser.
Checked: a running run in the new "checking" phase says so; a cited report names who ran the support checks, says
"quote does not support claim" and "support could not be checked" for the claims those checks removed, shows the
sources' conflict note, and its citation heading says each quote was also checked to support its claim. All web text
still renders as text. RED on 261aef5 (research-desk.js before the fix round).
"""
import copy
import html
import json
import re
import threading
import unittest
from pathlib import Path

import browser_support
import test_v1129_research_browser as rb  # module import: its TestCase is not collected twice
from test_a109_sphere_browser import EDGE
from jarvis_gui import runtime, server

CITED = copy.deepcopy(rb.CITED)
CITED.update({
    "id": "r2", "checked_by": [{"provider": "ollama", "model": "gpt-oss:20b", "calls": 3}],
    "conflicts": [{"text": "Sources disagree: an older page says 0.40.5.", "citation": 2}],
    "conflicting_evidence": "Sources disagree on a current or latest fact: Sources disagree: an older page says 0.40.5. [2].",
    "unsupported": [{"text": "SearXNG offers sub-50 ms responses.", "why": "quote_does_not_support_claim",
                     "quote": "It offers sub-50 ms response times " + rb.BAD, "section": "Overview"},
                    {"text": "Spam is kept a year.", "why": "support_not_checked", "detail": "ai_calls_cap",
                     "quote": "kept for a year", "section": "Overview"}],
    "check": {"claims": 4, "verified": 2, "unsupported": 2, "pass_rate": 0.5, "removed_quote": 0, "removed_support": 2,
              "support_checked": 4},
    "confidence": "Citation check: 2 of 4 claim(s) verified (50%); 2 removed: 0 quote not on its page, 2 quote does not "
                  "support the claim (or could not be checked)."})
CITED["sections"][1]["claims"][0]["conflict"] = True
RUN = dict(rb.RUN, progress=dict(rb.RUN["progress"], phase="checking"))

PROBE = r'''(async function(){var out={phase:"start"},pre=document.createElement("pre");pre.id="v1129b-research";document.body.appendChild(pre);
function done(){pre.textContent=JSON.stringify(out);}
async function wait(f,l){for(var i=0;i<400;i++){try{if(f())return;}catch(e){}await new Promise(function(r){setTimeout(r,25);});}throw Error("timeout "+l);}
function q(id){return document.getElementById(id);}
try{q("rail-research").click();await wait(function(){return q("research-runs")&&q("research-runs").textContent.indexOf("Compare SearXNG")>=0;},"runs");
out.runText=q("research-runs").textContent;
var reports=q("research-reports");reports.closest("details").open=true;
await wait(function(){return reports.textContent.indexOf("Citation check")>=0;},"cited report");
var cited=reports.querySelector(".research-cited");
var det=cited.querySelector("details.research-unsupported");if(det)det.open=true;
out.reportText=cited.textContent;out.injected=!!window.__injected;out.imgs=cited.querySelectorAll("img").length;
out.phase="complete";done();}catch(e){out.error=String(e);done();}})();'''


class ResearchDeskSupportCheck(unittest.TestCase):
    setUp = rb.ResearchDeskCited.setUp
    tearDown = rb.ResearchDeskCited.tearDown

    def test_the_report_shows_the_support_check_and_conflicts(self):  # RED: no such lines before the fix round
        def fake(body=None):
            if body is None:
                return {"connected": True, "settings": {"endpoint": "http://127.0.0.1:8891/search", "provider": "SearXNG",
                                                        "state": "ready"},
                        "reports": [CITED], "watchlists": [], "runs": [], "builtin": None, "cited": [RUN],
                        "modes": {"quick": {"searches": 3, "fetches": 4, "ai_calls": 12},
                                  "deep": {"searches": 5, "fetches": 10, "ai_calls": 40}}}
            raise runtime.RuntimeRefused(400, "Research request is invalid.")
        self.view.research_desk = fake

        class Handler(server.Handler):
            def do_GET(h):
                if h.path == "/v1129b-research-test":
                    page = (server.STATIC_DIR / "index.html").read_bytes().replace(server.TOKEN_PLACEHOLDER, h.server.token.encode())
                    scripts = ("/ui.js", "/shell.js", "/filters.js", "/app.js", "/research-desk.js")
                    page = browser_support.retain_scripts(page, scripts)
                    page = browser_support.preload_scripts(page, scripts + ("/v1129b-research-probe.js",))
                    return h._send(200, page.replace(b"</body>", b'<script src="/v1129b-research-probe.js"></script></body>'),
                                   "text/html; charset=utf-8")
                if h.path == "/v1129b-research-probe.js":
                    return h._send(200, PROBE.encode("utf-8"), "text/javascript; charset=utf-8")
                return super().do_GET()
        self.srv.RequestHandlerClass = Handler
        cp = browser_support.run_edge("v1129b-research", [EDGE, "--headless=new", "--user-data-dir=" + str(Path(self.base) / "edge-profile"),
            "--no-first-run", "--disable-extensions", "--disable-background-networking", "--disable-sync", "--disable-component-update",
            "--no-pings", "--window-size=1280,900", "--virtual-time-budget=60000", "--dump-dom",
            "http://127.0.0.1:%d/v1129b-research-test" % self.srv.server_port])
        found = re.search(r'<pre id="v1129b-research">(.*?)</pre>', cp.stdout, re.S)
        self.assertIsNotNone(found, browser_support.settle(cp, found is not None, "v1129b research browser"))
        r = json.loads(html.unescape(found.group(1)))
        self.assertEqual(r.get("phase"), "complete", r)
        self.assertIn("checking each claim against its quote", r["runText"])
        text = r["reportText"]
        for words in ("Support checked by: ollama (gpt-oss:20b)", "quote does not support claim",
                      "support could not be checked", "Sources disagree on a current or latest fact",
                      "each quote was found on its page and checked to support its claim",
                      "SearXNG offers sub-50 ms responses."):
            self.assertIn(words, text)
        self.assertFalse(r["injected"])
        self.assertEqual(r["imgs"], 0, "web text is text, never markup")


if __name__ == "__main__":
    unittest.main()
