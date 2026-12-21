"""Exercise task creation, view changes, completion and snooze through the actual local GUI."""
import html
import json
import re
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
import browser_support
from engine_support import temp_home
from test_a109_sphere_browser import EDGE
from jarvis_engine import db
from jarvis_gui import runtime, server

PROBE = r"""
(async function(){var out={phase:'start',errors:[]},p=document.createElement('pre');p.id='task-test';document.body.appendChild(p);
function step(x){out.phase=x;p.textContent=JSON.stringify(out);}
function check(x,m){if(!x)throw Error(m);}
async function wait(fn){for(var i=0;i<200;i++){if(fn())return;await new Promise(function(r){setTimeout(r,25);});}throw Error('timeout '+out.phase);}
try{
step('open tasks');document.getElementById('rail-board').click();await wait(function(){return document.getElementById('personal-tasks').textContent.indexOf('Add a personal task')>=0;});
var box=document.getElementById('personal-tasks'),inputs=box.querySelectorAll('input');inputs[0].value='Browser task workflow';
var d=new Date(Date.now()+3600000);inputs[2].value=new Date(d.getTime()-d.getTimezoneOffset()*60000).toISOString().slice(0,16);
Array.from(box.querySelectorAll('button')).find(function(b){return b.textContent==='Add task';}).click();
await wait(function(){return box.textContent.indexOf('Browser task workflow')>=0;});out.created=true;
function tab(name){Array.from(box.querySelectorAll('button')).find(function(b){return b.textContent===name;}).click();}
step('complete');var card=Array.from(box.querySelectorAll('article')).find(function(x){return x.textContent.indexOf('Browser task workflow')>=0;});
check(card,'task card missing');Array.from(card.querySelectorAll('button')).find(function(b){return b.textContent==='Complete';}).click();
tab('Completed');await wait(function(){return box.textContent.indexOf('Browser task workflow')>=0;});out.completed=true;
card=Array.from(box.querySelectorAll('article')).find(function(x){return x.textContent.indexOf('Browser task workflow')>=0;});Array.from(card.querySelectorAll('button')).find(function(b){return b.textContent==='Reopen';}).click();
tab('Today');await wait(function(){return box.textContent.indexOf('Browser task workflow')>=0;});out.reopened=true;
card=Array.from(box.querySelectorAll('article')).find(function(x){return x.textContent.indexOf('Browser task workflow')>=0;});Array.from(card.querySelectorAll('button')).find(function(b){return b.textContent==='Snooze 1 hour';}).click();
tab('Snoozed');await wait(function(){return box.textContent.indexOf('Browser task workflow')>=0;});out.snoozed=true;
step('save settings');var detail=box.querySelector('details');detail.open=true;var fields=box.querySelectorAll('input[type=time]');fields[0].value='21:00';fields[1].value='07:00';
Array.from(box.querySelectorAll('button')).find(function(b){return b.textContent==='Save reminder settings';}).click();await new Promise(function(r){setTimeout(r,200);});
var response=await fetch('/api/personal-tasks?view=all');var state=await response.json();out.settings=state.settings.quiet_start==='21:00'&&state.settings.quiet_end==='07:00';
check(out.settings,'settings were not saved');step('complete');
}catch(e){out.error=String(e);step('failed');}})();
"""


class PersonalTaskBrowser(unittest.TestCase):
    def test_create_view_complete_reopen_snooze_and_settings(self):
        with temp_home() as (base, home, vols):
            view = runtime.RuntimeView(home, base, vols)
            srv = server.GuiServer(0, base, runtime_view=view)
            class Handler(server.Handler):
                def do_GET(self):
                    if self.path == '/task-test':
                        page=(server.STATIC_DIR/'index.html').read_bytes().replace(server.TOKEN_PLACEHOLDER,srv.token.encode())
                        page=browser_support.retain_scripts(page,('/ui.js','/shell.js','/filters.js','/app.js','/personal-tasks.js'))
                        page=browser_support.preload_scripts(page,('/ui.js','/shell.js','/filters.js','/app.js','/personal-tasks.js'))
                        return self._send(200,page,'text/html; charset=utf-8')
                    if self.path == '/personal-tasks.js':
                        source=(server.STATIC_DIR/'personal-tasks.js').read_bytes()+b'\n'+PROBE.encode('utf-8')
                        return self._send(200,source,'text/javascript; charset=utf-8')
                    return super().do_GET()
            requests=browser_support.Requests()
            srv.RequestHandlerClass=browser_support.recording(Handler,requests)
            thread=threading.Thread(target=srv.serve_forever,kwargs={'poll_interval':.01},daemon=True);thread.start()
            try:
                cp=browser_support.run_edge('personal-tasks',[EDGE,'--headless=new','--user-data-dir='+str(Path(base)/'edge-profile'),
                    '--no-first-run','--disable-extensions','--disable-background-networking','--disable-sync','--disable-component-update',
                    '--no-pings','--force-prefers-reduced-motion','--window-size=900,900','--virtual-time-budget=45000','--dump-dom',
                    'http://127.0.0.1:%d/task-test'%srv.server_port],requests=requests)
                for path in ('/ui.js','/shell.js','/filters.js','/app.js','/personal-tasks.js'):
                    self.assertIn((path,'200'),requests.all(),'required browser fixture asset was not served: '+path)
                found=re.search(r'<pre id="task-test">(.*?)</pre>',cp.stdout,re.S)
                self.assertIsNotNone(found,browser_support.settle(cp,found is not None,'personal-task-ui'))
                evidence=json.loads(html.unescape(found.group(1)))
                self.assertEqual(evidence.get('phase'),'complete',evidence)
                for key in ('created','completed','reopened','snoozed','settings'):
                    self.assertTrue(evidence.get(key),evidence)
                with view._store().connect() as conn:
                    self.assertEqual(conn.execute('SELECT max(version) FROM schema_version').fetchone()[0],db.SCHEMA_VERSION)
            finally:
                srv.shutdown();srv.server_close();thread.join(2);view.close()


if __name__=='__main__':unittest.main()
