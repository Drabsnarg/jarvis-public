"""Real worker console saves through the real guarded HTTP API in disposable headless Edge."""
import html
import json
import os
import re
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import browser_support  # noqa: E402
from engine_support import temp_home
from test_a109_sphere_browser import EDGE
from jarvis_engine import agents, db, grants, local, team, worker_config
from jarvis_gui import runtime, server

BRIDGE = """
window.JarvisApi = {
 get: function(path) { return fetch(path).then(function(r) { return r.json(); }); },
 post: function(path, body) {
   window.lastWrite = fetch(path, {method:'POST', headers:{'Content-Type':'application/json','X-Jarvis-Token':TOKEN},
     body:JSON.stringify(body)}).then(function(r) { return r.json().then(function(data) { return {ok:r.ok,data:data}; }); });
   return window.lastWrite;
 }
};
"""
PROBE = """
(async function() {
 var errors = [], result = {};
 window.addEventListener('error', function(e) { errors.push(e.message); });
 function btn(text) { return Array.from(UI.top().body.querySelectorAll('button')).find(function(b) { return b.textContent === text; }); }
 async function wait(fn) { for(var i=0;i<200;i++) { if(fn()) return; await new Promise(function(r) { setTimeout(r,20); }); } throw Error('UI timeout'); }
 try {
   JarvisWorkerConsole.open('sample-maker');
   await wait(function() { return btn('Instructions & settings'); });
   btn('Instructions & settings').click();
   var text = '<img src=x onerror="window.injected=true"> Keep it friendly.';
   UI.top().body.querySelector('textarea').value = text;
   btn('Save new version').click();
   var saved = await window.lastWrite;
   result.saved = saved.ok;
   await wait(function() { return btn('Save new version') && !btn('Save new version').disabled; });
   var data = await JarvisApi.get('/api/workers/detail?node=sample-maker');
   result.version = data.version;
   result.persisted = data.values.instructions === text;
   btn('Versions').click();
   result.historyText = Array.from(UI.top().body.querySelectorAll('pre')).some(function(p) {
     return JSON.parse(p.textContent).instructions === text;
   });
   result.injectedElements = UI.top().body.querySelectorAll('img,script').length;
   result.executed = !!window.injected;
   UI.top().close();
   JarvisWorkerConsole.open('site-finder');
   await wait(function() { return btn('Tools & schedule'); });
   result.finderExplained = UI.top().body.textContent.indexOf('Fixed workflow') >= 0;
   btn('Tools & schedule').click();
   result.fixedHasModelSelector = !!UI.top().body.querySelector('select');
   result.errors = errors;
 } catch(e) { result.error = String(e); result.errors = errors; }
 var out=document.createElement('pre'); out.id='worker-test'; out.textContent=JSON.stringify(result); document.body.appendChild(out);
})();
"""


@unittest.skipUnless(EDGE and os.name == "nt", "Edge is not installed")
class Browser(unittest.TestCase):
    @browser_support.m1_retry
    def test_sphere_overlay_creation_requires_review_and_worker_route_is_shared(self):
        with temp_home() as (base, home, vols):
            (Path(base) / "workspace-project" / ".git").mkdir(parents=True)
            class TracingView(runtime.RuntimeView):
                creation_error = None

                def agent_action(self, body):
                    try:
                        return super().agent_action(body)
                    except Exception as ex:
                        self.creation_error = repr(ex) + " caused by " + repr(ex.__context__)
                        raise

            view = TracingView(home, base, vols)
            srv = server.GuiServer(0, base, label_reader=lambda p: "AITOOLS", runtime_view=view, key_present=lambda p: False)
            probe = """
            (async function() {
              var out={phase:'probe loaded',errors:[]};
              var pre=document.createElement('pre');pre.id='worker-test';document.body.appendChild(pre);
              function phase(name){out.phase=name;pre.textContent=JSON.stringify(out);}
              window.addEventListener('error',function(e){out.errors.push(e.message);phase(out.phase);});
              window.addEventListener('unhandledrejection',function(e){out.errors.push(String(e.reason));phase(out.phase);});
              phase('requesting graph');
              function btn(text) { return Array.from(UI.top().body.querySelectorAll('button')).find(function(b) { return b.textContent===text; }); }
              async function wait(fn) { for(var i=0;i<500;i++) { if(fn()) return; await new Promise(function(r){setTimeout(r,20);}); } var top=UI.top(); throw Error('UI timeout: '+JSON.stringify({phase:out.phase,title:top&&top.title.textContent,buttons:top?Array.from(top.body.querySelectorAll('button')).map(function(b){return b.textContent;}):[],body:top?top.body.textContent.slice(0,1200):'',toast:((document.getElementById('g-toast')||{}).textContent||'')})); }
              try {
                var graph=await JarvisApi.get('/api/runtime');phase('opening settings');
                document.dispatchEvent(new CustomEvent('jarvis:graph',{detail:graph}));
                document.dispatchEvent(new CustomEvent('jarvis:drawer',{detail:'settings'}));
                await wait(function(){return document.querySelector('#alert-settings input[aria-label="Home timezone"]');});
                phase('editing settings');var settings=document.getElementById('alert-settings');
                settings.querySelector('input[aria-label="Home timezone"]').value='UTC';
                settings.querySelector('input[aria-label="Quiet hours start"]').value='23:00';
                settings.querySelector('input[aria-label="Quiet hours end"]').value='05:30';
                Array.from(settings.querySelectorAll('button')).find(function(b){return b.textContent==='Save home quiet hours';}).click();
                for(var poll=0;poll<100;poll++){var available=await JarvisApi.get('/api/availability');if(available.home_timezone==='UTC')break;await new Promise(function(r){setTimeout(r,20);});}
                out.activeSettingsPersisted=available.home_timezone==='UTC' && available.quiet_to==='05:30';
                await wait(function(){return document.getElementById('voice-settings').querySelectorAll('input').length>=2;});
                var voiceInputs=document.getElementById('voice-settings').querySelectorAll('input[type="checkbox"]');
                out.voiceUnconfigured=voiceInputs.length===2 && !voiceInputs[0].checked && !voiceInputs[1].checked;
                phase('opening project workspace');JarvisOverlay.open('project:workspace-project');
                await wait(function(){return UI.top().title.textContent==='workspace-project' && btn('Settings & access') && btn('Open in PowerShell');});
                out.projectBoard=UI.top().body.textContent.indexOf('Open in PowerShell')>=0;
                btn('Settings & access').click();
                out.projectAccess=UI.top().body.textContent.indexOf('no project-local settings or grant editor API')>=0;
                btn('Chat').click();
                out.sharedChat=UI.top().body.textContent.indexOf('shared across projects')>=0 && !!window.JarvisChat;
                UI.top().close();
                phase('opening central Jarvis workspace');JarvisOverlay.open('jarvis');
                await wait(function(){return UI.top().title.textContent==='Jarvis' && btn('Health & controls') && UI.top().body.textContent.indexOf('System health and controls')>=0;});
                out.managerControls=UI.top().body.textContent.indexOf('Backups and recovery')>=0 && UI.top().body.textContent.indexOf('Alerts and quiet hours')>=0;
                btn('AI & model').click();
                phase('checking current AI and integration status');
                await wait(function(){var t=UI.top().body.textContent;return t.indexOf('How Jarvis chooses AI:')>=0 && t.indexOf('Private access requires local setup, a Jarvis password and Tailscale Serve.')>=0 && t.indexOf('Google, voice, sending and external automation remain disabled.')>=0;});
                var modelText=UI.top().body.textContent;
                out.managerModel=!!window.JarvisBrainPanel && modelText.indexOf('How Jarvis chooses AI:')>=0 && modelText.indexOf('Local model installed on this PC')>=0;
                btn('Workers & services').click();await wait(function(){return UI.top().body.textContent.indexOf('Fixed workers and services')>=0;});
                out.managerWorkers=UI.top().body.textContent.indexOf('site-finder')>=0;
                btn('Approvals').click();await wait(function(){return UI.top().body.textContent.indexOf('Approvals')>=0;});
                out.managerApprovals=true;
                btn('Memory & skills').click();await wait(function(){return UI.top().body.textContent.indexOf('Import local text')>=0 && UI.top().body.textContent.indexOf('Create an original text skill')>=0;});
                out.managerKnowledge=UI.top().body.textContent.indexOf('Import local text')>=0 && UI.top().body.textContent.indexOf('Create an original text skill')>=0;
                btn('Queues & diagnostics').click();await wait(function(){return UI.top().body.textContent.indexOf('Recent event history')>=0 && UI.top().body.textContent.indexOf('Doctor diagnostics')>=0;});
                out.managerDiagnostics=UI.top().body.textContent.indexOf('Doctor diagnostics')>=0;
                UI.top().close();
                phase('reviewing creation');JarvisOverlay.open('grp:agents');
                btn('New agent').click();
                var fields=UI.top().body.querySelectorAll('input');
                fields[0].value='sphere-helper'; fields[1].value='Explain project summaries';
                UI.top().body.querySelector('textarea').value='Read only. Explain clearly.';
                btn('Make it').click();
                var before=await JarvisApi.get('/api/agents/list');
                out.beforeConfirm=before.agents.some(function(a){return a.name==='sphere-helper';});
                out.preview=UI.top().body.textContent.indexOf('Explain project summaries')>=0 && UI.top().body.textContent.indexOf('1024')>=0;
                phase('creating reviewed agent');btn('Create agent').click();
                await wait(function(){ return UI.top().title.textContent==='sphere-helper' && btn('Instructions'); });
                btn('Instructions').click();
                out.effectiveVisible=Array.from(UI.top().body.querySelectorAll('textarea')).some(function(t){return t.readOnly && t.value.indexOf('Read only. Explain clearly.')>=0;});
                UI.top().close();
                phase('opening fixed worker');JarvisOverlay.open('site-finder');
                await wait(function(){return btn('Instructions & settings');});
                out.workerTitle=UI.top().body.textContent.indexOf('Site finder')>=0;
                phase('archiving fixed worker');btn('Lifecycle & copies').click();btn('Archive').click();
                await wait(function(){return btn('Confirm archive');});btn('Confirm archive').click();
                await wait(function(){return btn('Recover paused');});
                out.workerArchived=(await JarvisApi.get('/api/workers/detail?node=site-finder')).lifecycle==='archived';
                phase('recovering fixed worker');btn('Recover paused').click();
                await wait(function(){return btn('Confirm recover');});btn('Confirm recover').click();
                await wait(function(){return btn('Archive') && !btn('Recover paused');});
                var recovered=await JarvisApi.get('/api/workers/detail?node=site-finder');
                out.workerRecoveredPaused=recovered.lifecycle==='active' && recovered.paused;
              } catch(e) {out.error=String(e);out.errorPhase=out.phase;}
              phase(out.error?'failed':'complete');
            })();
            """

            class TestHandler(server.Handler):
                def do_GET(self):
                    if self.path == "/sphere-create-test":
                        page = (server.STATIC_DIR / "index.html").read_bytes().replace(
                            server.TOKEN_PLACEHOLDER, srv.token.encode()).replace(
                                b"</body>", b'<script src="/creation-probe.js"></script></body>')
                        page = browser_support.preload_scripts(page, ("/ui.js", "/shell.js", "/filters.js", "/app.js",
                                                                      "/settings.js", "/agents.js", "/sphere-core.js",
                                                                      "/controls.js", "/agent-console.js", "/worker-console.js",
                                                                      "/project-dispatch.js", "/chat.js", "/system-monitor.js",
                                                                      "/holosphere-workspaces.js", "/voice.js", "/creation-probe.js"))
                        return self._send(200, page, "text/html; charset=utf-8")
                    if self.path == "/creation-probe.js":
                        return self._send(200, probe.encode(), "text/javascript; charset=utf-8")
                    super().do_GET()

            requests = browser_support.Requests()
            srv.RequestHandlerClass = browser_support.recording(TestHandler, requests)
            threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
            try:
                cp = browser_support.run_edge("create", [EDGE, "--headless=new",  # renderer: browser_support (D124)
                                     "--user-data-dir=" + os.path.join(base, "profile"), "--no-first-run", "--disable-extensions",
                                     "--disable-background-networking", "--disable-sync", "--disable-component-update", "--no-pings",
                                     "--virtual-time-budget=30000", "--dump-dom",
                                     "http://127.0.0.1:%d/sphere-create-test" % srv.server_port], requests=requests)
                match = re.search(r'<pre id="worker-test">(.*?)</pre>', cp.stdout, re.S)
                self.assertIsNotNone(match, browser_support.settle(cp, match is not None, "worker-test"))
                got = json.loads(html.unescape(match.group(1)))
                if view.creation_error:
                    got["server_error"] = view.creation_error
                self.assertNotIn("error", got, got)
                self.assertEqual(got.get('phase'),'complete',got)
                self.assertEqual(got.get('errors'),[],got)
                self.assertFalse(got["beforeConfirm"], got)
                for key in ("preview", "effectiveVisible", "workerTitle",'activeSettingsPersisted','voiceUnconfigured','projectBoard','projectAccess','sharedChat','managerControls','managerModel','managerWorkers','managerApprovals','managerKnowledge','managerDiagnostics','workerArchived','workerRecoveredPaused'):
                    self.assertTrue(got[key], got)
                with view._store().connect() as conn:
                    self.assertEqual(agents.names(conn), ["sphere-helper"])
                    self.assertEqual([g["tool"] for g in grants.live(conn, "sphere-helper")], ["use_ai"])
                    self.assertFalse(local.on(conn))
            finally:
                srv.shutdown()
                srv.server_close()

    def test_edit_persists_and_markup_is_text_in_editor_and_history(self):
        with temp_home() as (base, home, vols):
            view = runtime.RuntimeView(home, base, vols)
            srv = server.GuiServer(0, base, label_reader=lambda p: "AITOOLS", runtime_view=view, key_present=lambda p: False)

            class TestHandler(server.Handler):
                def do_GET(self):
                    if self.path == "/worker-test":
                        page = ('<!doctype html><html><body><script src="/ui.js"></script>'
                                '<script src="/test-bridge.js"></script><script src="/worker-console.js"></script>'
                                '<script src="/test-probe.js"></script></body></html>')
                        return self._send(200, page.encode(), "text/html; charset=utf-8")
                    if self.path == "/test-bridge.js":
                        return self._send(200, ("var TOKEN=" + json.dumps(srv.token) + ";" + BRIDGE).encode(),
                                          "text/javascript; charset=utf-8")
                    if self.path == "/test-probe.js":
                        return self._send(200, PROBE.encode(), "text/javascript; charset=utf-8")
                    super().do_GET()

            srv.RequestHandlerClass = TestHandler
            threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
            try:
                cp = browser_support.run_edge("worker", [EDGE, "--headless=new", "--user-data-dir=" + os.path.join(base, "profile"),
                                     "--no-first-run", "--disable-extensions", "--disable-background-networking",
                                     "--disable-sync", "--disable-component-update", "--no-pings", "--virtual-time-budget=8000",
                                     "--dump-dom", "http://127.0.0.1:%d/worker-test" % srv.server_port])
                match = re.search(r'<pre id="worker-test">(.*?)</pre>', cp.stdout, re.S)
                self.assertIsNotNone(match, browser_support.settle(cp, match is not None, "worker-test"))
                got = json.loads(html.unescape(match.group(1)))
                self.assertNotIn("error", got, got)
                self.assertTrue(got["saved"], got)
                self.assertEqual(got["version"], 1, got)
                self.assertTrue(got["persisted"], got)
                self.assertTrue(got["historyText"], got)
                self.assertEqual(got["injectedElements"], 0, got)
                self.assertFalse(got["executed"], got)
                self.assertTrue(got["finderExplained"], got)
                self.assertFalse(got["fixedHasModelSelector"], got)
                self.assertEqual(got["errors"], [], got)
                with db.Store(home, base, vols).connect() as conn:
                    saved = worker_config.current(conn, team.MAKER, view.cfg.prospecting)
                    self.assertIn('<img src=x', saved["values"]["instructions"])
            finally:
                srv.shutdown()
                srv.server_close()


if __name__ == "__main__":
    unittest.main()

