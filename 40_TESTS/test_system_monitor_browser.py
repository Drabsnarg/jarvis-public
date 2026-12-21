"""Real headless Edge, actual canvas dblclick/raycast, fake host metrics and disposable DB."""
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
from test_system_monitor import Clock, Collector
from jarvis_engine import actionlog, agent_management, agents, config, db
from jarvis_gui import runtime, server, telemetry

PROBE = r"""
(async function() {
  var out={errors:[],nodes:[]}, pre=document.createElement('pre');pre.id='monitor-test';document.body.appendChild(pre);
  var originalFetch=window.fetch, monitorRequests=0;
  var overlayCalls=[],agentConsoleCalls=[],doubleClicks=[];
  var originalOverlayOpen=window.JarvisOverlay.open;
  window.JarvisOverlay.open=function(id){overlayCalls.push({id:id,topBefore:!!UI.top()});return originalOverlayOpen.apply(this,arguments);};
  if(window.JarvisAgentConsole){var originalAgentOpen=window.JarvisAgentConsole.open;window.JarvisAgentConsole.open=function(id){agentConsoleCalls.push({id:id,topBefore:!!UI.top()});return originalAgentOpen.apply(this,arguments);};}
  document.addEventListener('dblclick',function(e){doubleClicks.push({target:e.target&&e.target.tagName,insideCanvas:!!(e.target&&e.target.closest&&e.target.closest('#sphere-canvas canvas'))});},true);
  window.fetch=function(url,options){if(String(url).indexOf('/api/system-monitor')>=0)monitorRequests++;return originalFetch(url,options);};
  function phase(s){out.phase=s;pre.textContent=JSON.stringify(out);}
  window.addEventListener('error',function(e){out.errors.push(e.message);phase(out.phase);});
  window.addEventListener('unhandledrejection',function(e){out.errors.push(String(e.reason));phase(out.phase);});
  async function wait(fn){for(var i=0;i<300;i++){if(fn())return;await new Promise(function(r){setTimeout(r,20);});}throw Error('timeout: '+out.phase);}
  function btn(text){return Array.from(UI.top().body.querySelectorAll('button')).find(function(b){return b.textContent===text;});}
  function check(value, message){if(!value)throw Error(message);}
  try {
    phase('awaiting sphere');
    await wait(function(){return window.fixturePoint && window.JarvisSphere && JarvisSphere.graph() && JarvisSphere.graph().connected;});
    var graph=JarvisSphere.graph();
    document.dispatchEvent(new CustomEvent('jarvis:graph',{detail:graph}));
    var nodes=graph.sphere.nodes;
    for(var n of nodes){
      phase('double-click '+n.id);
      JarvisSphere.show(n.id);
      await new Promise(function(r){setTimeout(r,250);});
      var point=fixturePoint(n.id),cv=document.querySelector('#sphere-canvas canvas');
      check(point && point.hit===n.id,'raycast missed '+n.id+': '+JSON.stringify(point));
      cv.dispatchEvent(new MouseEvent('dblclick',{bubbles:true,clientX:point.x,clientY:point.y,detail:2}));
      try { await wait(function(){return UI.top();}); }
      catch(e) { out.failedNode={id:n.id,kind:n.kind,point:point,topTitle:UI.top()&&UI.top().title.textContent,
        dialogs:document.querySelectorAll('[role="dialog"]').length,overlayCalls:overlayCalls.slice(-3),
        agentConsoleCalls:agentConsoleCalls.slice(-3),doubleClicks:doubleClicks.slice(-3)}; throw e; }
      if(n.kind==='user_agent'){
        await wait(function(){return btn('Relationships');});
        btn('Relationships').click();
        check(UI.top().body.textContent.indexOf('Shared children')>=0,'relationship explanation missing');
      }else if(['prospecting-manager','site-finder','sample-maker'].indexOf(n.id)>=0){
        await wait(function(){return btn('Instructions & settings');});
        btn('Tools & schedule').click();
        if(n.id==='site-finder')check(!UI.top().body.querySelector('select'),'fixed finder has model control');
      }else if(n.kind==='root'){
        check(btn('System Monitor'),'manager monitor absent');
        btn('AI & model').click();
        await wait(function(){return UI.top().body.querySelector('#private-access-settings');});
        var panel=UI.top().body.querySelector('#private-access-settings');
        out.privateSetupVisible=panel.getBoundingClientRect().height>0 &&
          panel.textContent.indexOf('Turn on phone access')>=0 &&
          Array.from(panel.querySelectorAll('button')).some(function(b){return b.textContent==='Save private access settings';});
        check(out.privateSetupVisible,'private setup missing from actual manager workspace');
      }
      else if(n.kind==='project')check(btn('Settings & access'),'project workspace absent');
      else if(n.kind==='group')check(!btn('Train') && !btn('Model'),'synthetic controls');
      else if(n.kind==='service'||n.kind==='job')check(!btn('Train'),'fixed service training');
      out.nodes.push({id:n.id,kind:n.kind,title:UI.top().title.textContent});
      UI.top().close();
    }
    phase('three monitor surfaces');
    document.getElementById('rail-monitor').click();
    document.getElementById('dashboard-monitor-tab').click();
    JarvisOverlay.open('jarvis');btn('System Monitor').click();
    out.loading=UI.top().body.textContent.indexOf('Loading System Monitor')>=0;
    await wait(function(){return document.querySelectorAll('.system-monitor').length===3 && Array.from(document.querySelectorAll('.system-monitor')).every(function(b){return b.textContent.indexOf('SYNTHETIC FIXTURE')>=0;});});
    check(JarvisSystemMonitor.subscribers()===3,'shared controller subscribers');
    var monitor=UI.top().body.querySelector('.system-monitor');
    monitor.querySelector('details').open=true;
    monitor.querySelector('input[aria-label="Refresh interval (2–60 seconds)"]').value='3';
    btn('Save monitor preferences').click();
    await wait(function(){return monitor.textContent.indexOf('Monitor preferences saved.')>=0;});
    out.preferencesShared=Array.from(document.querySelectorAll('.system-monitor input[aria-label="Refresh interval (2–60 seconds)"]')).every(function(i){return i.value==='3';});
    var sort=monitor.querySelector('select');sort.value='memory_bytes';sort.dispatchEvent(new Event('change'));
    out.sorted=monitor.querySelector('table tr:nth-child(2) td').textContent==='Fixture B';
    var filter=monitor.querySelector('input[aria-label="Filter processes"]');filter.value='no match';filter.dispatchEvent(new Event('input'));
    out.filtered=monitor.textContent.indexOf('No matching applications.')>=0;
    check(JarvisSystemMonitor.format({value:1073741824,unit:'bytes'})==='1.0 GiB','byte formatting');
    check(JarvisSystemMonitor.format({value:null,unit:'%'})==='Unavailable','missing format');
    await fetch('/fixture-advance');JarvisSystemMonitor.refresh();
    await wait(function(){return monitor.querySelector('svg');});out.trend=true;
    out.queueVisible=monitor.textContent.indexOf('queued jobs')>=0;
    await fetch('/fixture-fail');JarvisSystemMonitor.refresh();
    await wait(function(){return monitor.textContent.indexOf('STALE DATA')>=0;});out.stale=true;
    out.providerError=monitor.textContent.indexOf('Telemetry provider failed')>=0;
    await fetch('/fixture-http-fail');JarvisSystemMonitor.refresh();
    await wait(function(){return monitor.textContent.indexOf('Monitor could not refresh')>=0;});out.transportError=true;
    await fetch('/fixture-disable');JarvisSystemMonitor.refresh();
    await wait(function(){return monitor.textContent.indexOf('backend is unavailable')>=0;});out.unavailable=true;
    out.empty=monitor.textContent.indexOf('no process readings were supplied')>=0 || monitor.textContent.indexOf('No matching applications.')>=0;
    // At narrow width the monitor grid and process table remain within the scroll container.
    var bounds=monitor.getBoundingClientRect();out.layout=bounds.width>100 && monitor.scrollWidth<=bounds.width+2;
    UI.top().close();document.getElementById('drawer-close').click();document.getElementById('dashboard-monitor-tab').click();
    out.teardown=JarvisSystemMonitor.subscribers()===0 && !document.querySelector('.system-monitor');
    var before=monitorRequests;await new Promise(function(r){setTimeout(r,4000);});out.pollingStopped=monitorRequests===before;
    phase('complete');
  }catch(e){out.error=String(e);phase('failed '+out.phase);}
})();
"""


@unittest.skipUnless(EDGE and os.name == "nt", "Edge is not installed")
class Browser(unittest.TestCase):
    @browser_support.m1_retry
    def test_every_node_double_click_and_shared_monitor(self):
        with temp_home() as (base, home, vols):
            (Path(base) / "fixture-project" / ".git").mkdir(parents=True)
            raw = json.loads((Path(__file__).resolve().parents[1] / "20_SRC/jarvis_engine/default_config.json").read_text())
            raw["agents"]["configured-helper"] = {"parent": "jarvis", "data_class": "sensitive", "cap_per_day": 0}
            cfg = config.load(raw)
            view = runtime.RuntimeView(home, base, vols, cfg=cfg)
            with db.Store(home, base, vols).connect() as conn:
                log = actionlog.ActionLog(conn, ["jarvis"])
                ah = agents.Home(home, base, vols)
                for name in ("parent-one", "parent-two", "child-helper", "shared-helper"):
                    agents.create(conn, log, ah, {"name": name, "purpose": "Synthetic helper", "instructions": "Explain fixture data only."}, "cj_gui")
                agent_management.link(conn, log, "parent-one", "child-helper", "cj_gui")
                agent_management.link(conn, log, "parent-one", "shared-helper", "cj_gui")
                agent_management.link(conn, log, "parent-two", "shared-helper", "cj_gui")
                agents.task_create(conn, log, "child-helper", "Explain the synthetic fixture", "cj_gui", "cj_gui")
            collector, clock = Collector(), Clock()
            provider = telemetry.TelemetryProvider(collector, clock)
            srv = server.GuiServer(0, base, runtime_view=view, label_reader=lambda p: "AITOOLS",
                                   key_present=lambda p: False, telemetry_provider=provider)
            class TestHandler(server.Handler):
                monitor_failure = False
                def do_GET(self):
                    if self.path == "/api/system-monitor" and TestHandler.monitor_failure:
                        return self._json(503, {"error": "Synthetic transport outage"})
                    if self.path == "/fixture-http-fail":
                        TestHandler.monitor_failure = True
                        return self._json(200, {"ok": True})
                    if self.path == "/fixture-disable":
                        TestHandler.monitor_failure = False
                        srv.telemetry = telemetry.TelemetryProvider()
                        return self._json(200, {"ok": True})
                    if self.path in ("/monitor-test", "/monitor-preview"):
                        page = (server.STATIC_DIR / "index.html").read_bytes().replace(server.TOKEN_PLACEHOLDER, srv.token.encode())
                        page = browser_support.preload_scripts(page, ("/ui.js", "/shell.js", "/filters.js", "/app.js",
                                                                      "/sphere-core.js", "/controls.js", "/system-monitor.js",
                                                                      "/holosphere-workspaces.js"))
                        script = b'/monitor-probe.js' if self.path == '/monitor-test' else b'/monitor-preview.js'
                        return self._send(200, page.replace(b"</body>", b'<script src="' + script + b'"></script></body>'), "text/html")
                    if self.path == "/monitor-preview.js":
                        return self._send(200, "document.getElementById('dashboard-monitor-tab').click();", "text/javascript")
                    if self.path == "/monitor-probe.js":
                        return self._send(200, PROBE, "text/javascript")
                    if self.path == "/sphere.js":
                        # Test-only coordinate access; the real dblclick handler and raycaster run unchanged.
                        source = (server.STATIC_DIR / "sphere.js").read_text(encoding="utf-8")
                        source += """
                        window.fixturePoint=function(id){
                          focusOn(id,true);kick(true);
                          var o=st.objects[id];if(!o)return null;
                          st.camera.position.copy(camPos(st.cam));st.camera.lookAt(st.cam.target);
                          st.scene.updateMatrixWorld(true);st.camera.updateMatrixWorld();
                          var p=project(v3(o)),r=renderer.domElement.getBoundingClientRect();
                          var point={clientX:r.left+p.x,clientY:r.top+p.y};
                          return {x:point.clientX,y:point.clientY,hit:pick(point)};
                        };
                        """
                        return self._send(200, source, "text/javascript")
                    if self.path == "/fixture-advance":
                        clock.value += 10
                        return self._json(200, {"ok": True})
                    if self.path == "/fixture-fail":
                        clock.value += 30
                        collector.fail = True
                        return self._json(200, {"ok": True})
                    super().do_GET()
            requests = browser_support.Requests()
            srv.RequestHandlerClass = browser_support.recording(TestHandler, requests)
            threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": .01}, daemon=True).start()
            try:
                cp = browser_support.run_edge("monitor", [EDGE, "--headless=new",  # renderer: browser_support (D124)
                    "--user-data-dir=" + str(Path(base) / "profile"), "--no-first-run", "--disable-extensions",
                    "--disable-background-networking", "--disable-sync", "--disable-component-update", "--no-pings",
                    "--force-prefers-reduced-motion", "--window-size=650,900", "--virtual-time-budget=60000", "--dump-dom",
                    "http://127.0.0.1:%d/monitor-test" % srv.server_port], requests=requests)
                match = re.search(r'<pre id="monitor-test">(.*?)</pre>', cp.stdout, re.S)
                self.assertIsNotNone(match, browser_support.settle(cp, match is not None, "monitor-test"))
                data = json.loads(html.unescape(match.group(1)))
                if data.get("errors"):
                    data["requestPaths"] = requests.paths()
                print("BROWSER EVIDENCE " + json.dumps(data), flush=True)
                self.assertNotIn("error", data, data)
                self.assertEqual(data["phase"], "complete", data)
                self.assertEqual(data["errors"], [], data)
                for key in ("privateSetupVisible", "loading", "preferencesShared", "sorted", "filtered", "trend", "queueVisible", "stale", "providerError", "transportError", "unavailable", "empty", "layout", "teardown", "pollingStopped"):
                    self.assertTrue(data.get(key), (key, data))
                self.assertEqual({n["kind"] for n in data["nodes"]},
                                 {"root", "group", "agent", "user_agent", "project", "service", "job", "brain", "provider", "aitools"})
                self.assertEqual(view.monitor_settings()["refresh_s"], 3)
                srv.telemetry = telemetry.TelemetryProvider(Collector())
                screenshot = Path(__file__).resolve().parents[1] / ("70_LOGS/system_monitor_fixture_%d.png" % os.getpid())
                preview = browser_support.run_edge("preview", [EDGE, "--headless=new",  # renderer: browser_support (D124)
                    "--user-data-dir=" + str(Path(base) / "preview-profile"), "--no-first-run", "--disable-extensions",
                    "--disable-background-networking", "--disable-sync", "--disable-component-update", "--no-pings",
                    "--window-size=1280,900", "--virtual-time-budget=3000", "--screenshot=" + str(screenshot),
                    "http://127.0.0.1:%d/monitor-preview" % srv.server_port])
                shot = browser_support.settle(preview, preview.returncode == 0 and screenshot.is_file(), "monitor-preview screenshot")
                self.assertEqual(preview.returncode, 0, shot)
                self.assertTrue(screenshot.is_file(), shot)
            finally:
                srv.shutdown()
                srv.server_close()
