"""Real Edge regression: unchanged graph polls stay calm; changed visuals still render."""
import html
import json
import os
import re
import threading
import unittest
from pathlib import Path

import browser_support
import test_private_access as fixtures
from test_a109_sphere_browser import EDGE
from jarvis_gui import server

PROBE = r"""(async function(){
 const out={},pre=document.createElement('pre');pre.id='refresh-proof';document.body.appendChild(pre);
 const wait=async fn=>{for(let i=0;i<800;i++){if(fn())return;await new Promise(r=>setTimeout(r,20));}throw Error('wait timed out');};
 const check=(v,m)=>{if(!v)throw Error(m);};
 try {
  await wait(()=>window.JarvisSphere?.graph()?.connected);
  await new Promise(r=>setTimeout(r,7200));
  await wait(()=>JarvisSphere.stats.mode!=='smooth');
  let events=0;document.addEventListener('jarvis:graph',()=>events++);
  const before=JarvisSphere.graph().fixture_counter;
  JarvisSphere.reload();await wait(()=>JarvisSphere.graph().fixture_counter>before);
  await new Promise(r=>setTimeout(r,250));
  out.unchangedCalm=JarvisSphere.stats.mode!=='smooth';
  out.runtimeFresh=events>0;
  check(out.unchangedCalm,'Unchanged graph restarted full-rate rendering');
  check(out.runtimeFresh,'Fresh nonvisual graph was not dispatched');
  await fetch('/fixture-change');
  const previous=JarvisSphere.graph().fixture_counter;
  JarvisSphere.reload();await wait(()=>JarvisSphere.graph().fixture_counter>previous);
  await wait(()=>Array.from(document.querySelectorAll('.s-name')).some(n=>n.textContent.includes('Changed visual label')));
  out.changedRendered=true;
 }catch(e){out.error=String(e);}
 pre.textContent=JSON.stringify(out);
})();"""


@unittest.skipUnless(EDGE and os.name == 'nt', 'Edge is not installed')
class SphereRefreshBrowser(unittest.TestCase):
    def test_unchanged_poll_does_not_restart_animation_but_visual_updates_render(self):
        case = fixtures.PrivateAccess()
        case.setUp()
        self.addCleanup(case.doCleanups)
        scripts = ('/ui.js', '/shell.js', '/filters.js', '/app.js', '/sphere-core.js', '/sphere.js')

        class Handler(server.Handler):
            def _send(self, code, body, ctype, csp=server.CSP):
                if self.path == '/' and code == 200:
                    body = browser_support.retain_scripts(body, scripts)
                    body = browser_support.preload_scripts(body, scripts[:-1])
                    module_preload = b'<link rel="modulepreload" href="/sphere.js">'
                    body = body.replace(b'</head>', module_preload + b'</head>', 1)
                return super()._send(code, body, ctype, csp)

            def do_GET(self):
                if self.path == '/fixture-change':
                    self.server.changed = True
                    return self._json(200, {'ok': True})
                if self.path == '/sphere.js':
                    source = (server.STATIC_DIR / 'sphere.js').read_bytes()
                    return self._send(200, source + b'\n' + PROBE.encode('utf-8'), 'text/javascript; charset=utf-8')
                return super().do_GET()

            def _runtime_graph(self):
                graph = self.server.runtime.graph([])
                self.server.counter += 1
                graph['fixture_counter'] = self.server.counter
                if self.server.changed:
                    graph['sphere']['nodes'][0]['label'] = 'Changed visual label'
                return self._json(200, graph)

        srv = server.GuiServer(0, case.base, label_reader=lambda p:'AITOOLS',
                               runtime_view=case.srv.runtime, key_present=lambda p:False)
        requests = browser_support.Requests()
        srv.counter, srv.changed = 0, False
        srv.RequestHandlerClass = browser_support.recording(Handler, requests)
        threading.Thread(target=srv.serve_forever, kwargs={'poll_interval':.01}, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        cp = browser_support.run_edge('refresh', [EDGE, '--headless=new',  # renderer: browser_support (D124)
            '--user-data-dir='+str(Path(case.base)/'refresh-profile'),
            '--no-first-run', '--disable-extensions', '--disable-background-networking',
            '--disable-sync', '--disable-component-update', '--no-pings',
            '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1',
            '--force-prefers-reduced-motion', '--virtual-time-budget=30000', '--enable-logging=stderr',
            '--dump-dom', 'http://127.0.0.1:%d/#selftest=1' % srv.server_port], requests)
        match = re.search(r'<pre id="refresh-proof">(.*?)</pre>', cp.stdout, re.S)
        why = browser_support.settle(cp, match is not None, 'refresh-proof')
        self.assertIsNotNone(match, why)
        result = json.loads(html.unescape(match.group(1)))
        self.assertNotIn('error', result, result)
        self.assertTrue(result.get('unchangedCalm'), result)
        self.assertTrue(result.get('runtimeFresh'), result)
        self.assertTrue(result.get('changedRendered'), result)
        for path in scripts + ('/sphere.js',):
            self.assertIn((path, '200'), requests.all(), 'required browser fixture asset was not served: ' + path)
