"""Rendered Settings scaling and Research Desk degraded-state navigation in Edge."""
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


PROBE = r'''(async function(){var out={phase:"start"},pre=document.createElement("pre");pre.id="daytime-research-result";document.body.appendChild(pre);function done(){pre.textContent=JSON.stringify(out);}async function wait(f){for(var i=0;i<240;i++){if(f())return;await new Promise(function(r){setTimeout(r,25);});}throw Error("timeout "+out.phase);}try{document.getElementById("rail-settings").click();await wait(function(){return document.getElementById("brain-settings").textContent.indexOf("How Jarvis chooses AI")>=0;});out.phase="settings";var appearance=document.querySelector('[data-fold="set-appearance"]');appearance.open=true;var size=document.getElementById("appearance-size");size.focus();out.keyboardFocus=document.activeElement===size;out.defaultSize=size.value;size.value="large";size.dispatchEvent(new Event("change",{bubbles:true}));out.largeSize=getComputedStyle(document.body).fontSize;out.saved=localStorage.getItem("jarvis-interface-size");out.labels=Array.from(document.querySelectorAll('#brain-settings .choice')).map(function(x){return x.textContent;});out.settingsWidth=document.getElementById("drawer").getBoundingClientRect().width;document.getElementById("rail-research").click();await wait(function(){return document.getElementById("research-status").textContent.indexOf("Search is not configured")>=0;});out.phase="research";out.researchStatus=document.getElementById("research-status").textContent;document.getElementById("research-watch-topic").value="Grant watch";document.getElementById("research-watch-query").value="public grants";document.getElementById("research-watch-form").dispatchEvent(new Event("submit",{bubbles:true,cancelable:true}));await wait(function(){return document.getElementById("research-watchlists").textContent.indexOf("Grant watch")>=0;});out.watchlist=document.getElementById("research-watchlists").textContent;out.phase="complete";done();}catch(e){out.error=String(e);done();}})();'''
SUCCESS_PROBE = r'''(async function(){var out={phase:"start"},pre=document.createElement("pre");pre.id="daytime-success-result";document.body.appendChild(pre);function done(){pre.textContent=JSON.stringify(out);}async function wait(f){for(var i=0;i<240;i++){if(f())return;await new Promise(function(r){setTimeout(r,25);});}throw Error("timeout "+out.phase);}try{document.getElementById("rail-research").click();await wait(function(){return document.getElementById("research-status").textContent.indexOf("Search is not configured")>=0;});document.getElementById("research-question").value="public grants";document.getElementById("research-form").dispatchEvent(new Event("submit",{bubbles:true,cancelable:true}));await wait(function(){return document.getElementById("research-results").textContent.indexOf("Public grant")>=0;});out.phase="search";out.searchLink=document.querySelector('#research-results a').href;out.markupExecuted=!!window.__injected;document.getElementById("research-report").click();await wait(function(){return document.getElementById("research-results").textContent.indexOf("Confidence:")>=0;});out.phase="complete";out.reportLink=document.querySelector('#research-results a').href;out.reportText=document.getElementById("research-results").textContent;done();}catch(e){out.error=String(e);done();}})();'''
FETCH_EXTENSION = r'''document.getElementById("research-fetch-url").value="https://public.example.org/grants";document.getElementById("research-fetch-form").dispatchEvent(new Event("submit",{bubbles:true,cancelable:true}));await wait(function(){return document.getElementById("research-fetch-result").textContent.indexOf("Grant details")>=0;});out.fetchText=document.getElementById("research-fetch-result").textContent;out.phase="complete";'''


class ResearchDeskBrowser(unittest.TestCase):
    def setUp(self):
        self.fx = temp_home(); self.base, self.home, self.volumes = self.fx.__enter__()
        self.view = runtime.RuntimeView(self.home, self.base, self.volumes)
        self.srv = server.GuiServer(0, self.base, runtime_view=self.view)
        self.thread = threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": .01}, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.srv.shutdown(); self.srv.server_close(); self.thread.join(2)
        self.view.close(); self.fx.__exit__(None, None, None)

    def test_degraded_research_and_persisted_appearance(self):
        class Handler(server.Handler):
            def do_GET(h):
                if h.path == "/daytime-research-test":
                    page = (server.STATIC_DIR / "index.html").read_bytes().replace(server.TOKEN_PLACEHOLDER, h.server.token.encode())
                    page = browser_support.retain_scripts(page, ("/ui.js", "/shell.js", "/filters.js", "/app.js", "/settings.js", "/research-desk.js"))
                    page = browser_support.preload_scripts(page, ("/ui.js", "/shell.js", "/filters.js", "/app.js", "/settings.js", "/research-desk.js", "/daytime-research-probe.js"))
                    return h._send(200, page.replace(b"</body>", b'<script src="/daytime-research-probe.js"></script></body>'), "text/html; charset=utf-8")
                if h.path == "/daytime-research-probe.js":
                    probe = PROBE.replace('try{', 'try{if(sessionStorage.getItem("daytime-appearance")){out=JSON.parse(sessionStorage.getItem("daytime-appearance"));sessionStorage.removeItem("daytime-appearance");out.restored=document.documentElement.getAttribute("data-density");done();return;}')
                    probe = probe.replace('out.phase="complete";done();', 'out.phase="complete";sessionStorage.setItem("daytime-appearance",JSON.stringify(out));location.reload();')
                    return h._send(200, probe, "text/javascript; charset=utf-8")
                return super().do_GET()
        requests = browser_support.Requests()
        self.srv.RequestHandlerClass = browser_support.recording(Handler, requests)
        cp = browser_support.run_edge("daytime-research", [EDGE, "--headless=new", "--user-data-dir=" + str(Path(self.base) / "edge-profile"),
            "--no-first-run", "--disable-extensions", "--disable-background-networking", "--disable-sync", "--disable-component-update",
            "--no-pings", "--window-size=1280,900", "--virtual-time-budget=60000", "--dump-dom",
            "http://127.0.0.1:%d/daytime-research-test" % self.srv.server_port], requests=requests)
        found = re.search(r'<pre id="daytime-research-result">(.*?)</pre>', cp.stdout, re.S)
        self.assertIsNotNone(found, browser_support.settle(cp, found is not None, "research browser"))
        result = json.loads(html.unescape(found.group(1)))
        self.assertEqual(result.get("phase"), "complete", result)
        self.assertTrue(result["keyboardFocus"])
        self.assertEqual(result["defaultSize"], "comfortable")
        self.assertEqual(result["saved"], "large")
        self.assertEqual(result["restored"], "large")
        self.assertGreaterEqual(float(result["largeSize"].rstrip("px")), 18)
        self.assertGreater(result["settingsWidth"], 480)
        self.assertIn("Recommended", result["labels"][0])
        self.assertIn("Off", result["watchlist"])
        self.assertNotIn(("POST /api/gmail", "200"), requests.all())

    def test_search_and_report_render_citations_as_text_and_links(self):
        original = self.view.research_desk
        source = {"title": 'Public grant <img src=x onerror="window.__injected=true">',
                  "url": "https://public.example.org/grants", "snippet": "Grant applications open"}
        report = {"question": "public grants", "generated_at": "2026-11-12T12:00:00Z", "search_provider": "SearXNG",
                  "sourced_facts": [{"claim": "Search excerpt (unverified): Grant applications open", "source": source["url"]}],
                  "model_inference": "No model inference", "conflicting_evidence": "Not assessed", "confidence": "Limited",
                  "conclusion": "Review cited pages.", "suggested_next_actions": ["Open source"]}
        def fake(body=None):
            if body is None: return original()
            if body["action"] == "search": return {"results": [source]}
            if body["action"] == "report": return {"report": report}
            if body["action"] == "fetch": return {"url": source["url"], "text": "Grant details", "external_data": True}
            return original(body)
        self.view.research_desk = fake
        class Handler(server.Handler):
            def do_GET(h):
                if h.path == "/daytime-success-test":
                    page = (server.STATIC_DIR / "index.html").read_bytes().replace(server.TOKEN_PLACEHOLDER, h.server.token.encode())
                    scripts = ("/ui.js", "/shell.js", "/filters.js", "/app.js", "/research-desk.js")
                    page = browser_support.retain_scripts(page, scripts)
                    page = browser_support.preload_scripts(page, scripts + ("/daytime-success-probe.js",))
                    return h._send(200, page.replace(b"</body>", b'<script src="/daytime-success-probe.js"></script></body>'), "text/html; charset=utf-8")
                if h.path == "/daytime-success-probe.js":
                    return h._send(200, SUCCESS_PROBE.replace('out.phase="complete";', FETCH_EXTENSION), "text/javascript; charset=utf-8")
                return super().do_GET()
        requests = browser_support.Requests()
        self.srv.RequestHandlerClass = browser_support.recording(Handler, requests)
        cp = browser_support.run_edge("daytime-success", [EDGE, "--headless=new", "--user-data-dir=" + str(Path(self.base) / "edge-profile"),
            "--no-first-run", "--disable-extensions", "--disable-background-networking", "--disable-sync", "--disable-component-update",
            "--no-pings", "--window-size=1280,900", "--virtual-time-budget=60000", "--dump-dom",
            "http://127.0.0.1:%d/daytime-success-test" % self.srv.server_port], requests=requests)
        found = re.search(r'<pre id="daytime-success-result">(.*?)</pre>', cp.stdout, re.S)
        self.assertIsNotNone(found, browser_support.settle(cp, found is not None, "research success browser"))
        result = json.loads(html.unescape(found.group(1)))
        self.assertEqual(result.get("phase"), "complete", result)
        self.assertEqual(result["searchLink"], source["url"])
        self.assertEqual(result["reportLink"], source["url"])
        self.assertFalse(result["markupExecuted"])
        self.assertIn("Limited", result["reportText"])
        self.assertIn("Grant details", result["fetchText"])
        self.assertNotIn(("POST /api/gmail", "200"), requests.all())


if __name__ == "__main__": unittest.main()
