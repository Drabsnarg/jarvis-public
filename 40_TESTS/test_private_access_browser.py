"""Real Edge through a synthetic loopback proxy; no TLS/tailnet/phone claim."""
import html
import http.client
import json
import os
import re
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import browser_support  # noqa: E402
from test_a109_sphere_browser import EDGE
import test_private_access as fixtures

ORIGIN, PASSWORD = fixtures.ORIGIN, fixtures.PASSWORD

CAPTURE = """window.privateBrowserErrors=[];
window.addEventListener('error',function(e){privateBrowserErrors.push(e.message||'Resource failed: '+(e.target.src||e.target.href||e.target.tagName));},true);
window.addEventListener('unhandledrejection',function(e){privateBrowserErrors.push(String(e.reason));});
document.addEventListener('securitypolicyviolation',function(e){privateBrowserErrors.push('CSP: '+e.violatedDirective);});
"""

PROBE = r"""(async function(){
var out={errors:window.privateBrowserErrors||[]},pre=document.createElement('pre');pre.id='private-proof';document.body.appendChild(pre);
function show(){pre.textContent=JSON.stringify(out);}
function check(v,m){if(!v)throw Error(m);}
async function wait(fn){for(var i=0;i<300;i++){if(fn())return;await new Promise(r=>setTimeout(r,20));}throw Error('Timed out');}
// v1.1.42 design review r2 M-new-2: Help, Send-with-password, Sign out and Sign out everywhere live in the banner's Phone menu
var phoneMenu=()=>Array.from(document.querySelectorAll('[data-phone-bar] button')).find(b=>b.textContent==='Phone \u25be');
var menuItem=t=>Array.from(document.querySelectorAll('[data-phone-bar] .g-menu [role="menuitem"]')).find(b=>b.textContent===t);
async function openPhoneMenu(){if(!document.querySelector('[data-phone-bar] .g-menu'))phoneMenu().click();await wait(()=>document.querySelector('[data-phone-bar] .g-menu'));}
try{
if(location.pathname==='/login'){
 if(sessionStorage.getItem('signed-in')){
  if(sessionStorage.getItem('expire-stage')!=='waiting'){
   out=JSON.parse(sessionStorage.getItem('private-result')||'{}');out.logout=true;show();return;
  }
  out=JSON.parse(sessionStorage.getItem('private-result'));out.expiryRedirect=true;
  sessionStorage.setItem('private-result',JSON.stringify(out));sessionStorage.setItem('expire-stage','complete');
 }
 sessionStorage.setItem('signed-in','1');
 document.querySelector('input[name="password"]').value='DISPOSABLE_PASSWORD';
 document.querySelector('form').requestSubmit();return;
}
await wait(()=>window.JarvisSphere && JarvisSphere.graph() && JarvisSphere.graph().connected);
if(sessionStorage.getItem('refreshed')){
out=JSON.parse(sessionStorage.getItem('private-result'));out.refreshed=true;
sessionStorage.setItem('private-result',JSON.stringify(out));
if(!sessionStorage.getItem('expire-stage')){
sessionStorage.setItem('expire-stage','waiting');await fetch('/fixture-expire');await fetch('/api/runtime');return;
}
await openPhoneMenu();menuItem('Sign out').click();return;
}
out.sphere=!!document.querySelector('#sphere-canvas canvas');
out.session=!!phoneMenu();
document.getElementById('rail-monitor').click();
await wait(()=>document.querySelector('.system-monitor') && document.querySelector('.system-monitor').textContent.includes('UNAVAILABLE'));
out.monitor=true;
var monitor=document.querySelector('.system-monitor'),bounds=monitor.getBoundingClientRect();
out.viewport=window.innerWidth;out.narrow=bounds.width>100 && monitor.scrollWidth<=bounds.width+2 && (window.innerWidth<=500 || window.innerWidth>=1000);  // the PC run checks the same panel at 1280
var token=document.querySelector('meta[name="jarvis-token"]').content;
var response=await fetch('/api/chat',{method:'POST',headers:{'Content-Type':'application/json','X-Jarvis-Token':token},body:JSON.stringify({action:'send',text:'Synthetic browser message'})});
out.chat=response.ok;
// v1.1.41: a raising request opens the password dialog; Cancel keeps it refused, the password lets it through once
var post=()=>fetch('/api/runtime/resume',{method:'POST',headers:{'Content-Type':'application/json','X-Jarvis-Token':token},body:'{"target":"all"}'});
var dialogOpen=()=>document.querySelector('dialog[open] input[type="password"]');
var pending=post();await wait(dialogOpen);
Array.from(document.querySelectorAll('dialog[open] button')).find(b=>b.textContent==='Cancel').click();
var blocked=await pending;out.localRefused=blocked.status===403 && !document.querySelector('dialog');
pending=post();await wait(dialogOpen);
dialogOpen().value='DISPOSABLE_PASSWORD';
Array.from(document.querySelectorAll('dialog[open] button')).find(b=>b.textContent==='Continue').click();
var raised=await pending;out.stepUp=raised.ok && !document.querySelector('dialog');
// v1.1.42 design review M2 (D169) and r2: every banner control is on top where it is drawn (hit-test its centre; none of
// these is clicked): Forget now in place, then each item of the Phone menu. The banner is one row (<= 64 px) and covers
// neither the rail, the top/bottom bar nor the drawer (open: System Monitor).
var bar=document.querySelector('[data-phone-bar]');check(bar,'no phone banner');
var forget=()=>Array.from(bar.querySelectorAll('button')).find(b=>b.textContent==='Forget now');
await wait(()=>forget() && !forget().hidden);
function hitOk(b){var r=b.getBoundingClientRect(),x=r.left+r.width/2,y=r.top+r.height/2,hit=document.elementFromPoint(x,y);
 return r.width>0 && x>=0 && x<=innerWidth && y>=0 && y<=innerHeight && (hit===b||b.contains(hit));}
var hits={'Forget now':hitOk(forget()),'Phone menu':hitOk(phoneMenu())};
await openPhoneMenu();
['Help','Send my next chat message with my password','Sign out','Sign out everywhere'].forEach(function(t){var b=menuItem(t);hits[t]=!!b&&hitOk(b);if(b&&!hits[t]){var r=b.getBoundingClientRect(),h=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);(out.missed=out.missed||[]).push(t+'@'+Math.round(r.left)+','+Math.round(r.top)+'x'+Math.round(r.width)+':'+(h&&(h.tagName+'.'+h.className+'#'+h.id)));}else if(!b)(out.missed=out.missed||[]).push(t+':absent');});
out.dangerSignOutAll=menuItem('Sign out everywhere').classList.contains('g-danger');
phoneMenu().click();await wait(()=>!document.querySelector('[data-phone-bar] .g-menu'));
out.bannerHits=hits;out.bannerHit=Object.keys(hits).every(k=>hits[k]) && out.dangerSignOutAll;
await wait(()=>document.getElementById('drawer').getBoundingClientRect().top>=bar.getBoundingClientRect().bottom);  // --phone-bar-h follows the banner's height
var br=bar.getBoundingClientRect(),dr=document.getElementById('drawer').getBoundingClientRect(),tb=document.querySelector('.topbar').getBoundingClientRect();
var rb=Array.from(document.querySelectorAll('.rail-btn')).find(b=>{var r=b.getBoundingClientRect();return r.width>0&&r.right<=innerWidth&&r.left>=0;});
var rr=rb.getBoundingClientRect(),rh=document.elementFromPoint(rr.left+rr.width/2,rr.top+rr.height/2);
out.bannerBox={top:Math.round(br.top),bottom:Math.round(br.bottom),height:Math.round(br.height),drawerTop:Math.round(dr.top),topbarTop:Math.round(tb.top)};
out.bannerClear=(rh===rb||rb.contains(rh)) && dr.top>=br.bottom && (tb.top>=br.bottom||tb.bottom<=br.top) && br.height<=64;
// r2 M-new-1: the dashboard System Monitor's X is not under the banner, and pressing it closes the panel
document.getElementById('rail-monitor').click();await wait(()=>document.getElementById('drawer').hidden);
document.getElementById('dashboard-monitor-tab').click();
var dm=document.getElementById('dashboard-monitor');await wait(()=>!dm.hidden && dm.querySelector(':scope > .g-x'));
var mx=dm.querySelector(':scope > .g-x');out.monitorXHit=hitOk(mx);mx.click();await wait(()=>dm.hidden);out.monitorClosed=dm.hidden;
out.navigation=(await fetch('/api/workspaces')).ok && (await fetch('/api/agents/list')).ok;
check(out.sphere && out.session && out.monitor && out.narrow && out.chat && out.localRefused && out.stepUp && out.navigation && out.bannerHit && out.bannerClear && out.monitorXHit && out.monitorClosed,'private page checks');
check(!out.errors.length,'Browser errors: '+out.errors.join('; '));
show();
// Backend lifecycle is tested separately. Save browser evidence across the sign-out redirect.
sessionStorage.setItem('private-result',JSON.stringify(out));
sessionStorage.setItem('refreshed','1');location.reload();
}catch(e){out.error=String(e);show();}
})();""".replace('DISPOSABLE_PASSWORD', PASSWORD)


@unittest.skipUnless(EDGE and os.name=='nt','Edge is not installed')
class PrivateBrowser(unittest.TestCase):
    @browser_support.m1_retry
    def test_navigation_monitor_chat_logout_and_narrow_view(self):
        self.run_private('390,844')

    # not @m1_retry: D90 allows retries only for the tests M1 has hit (M1_TESTS)
    def test_same_at_pc_width(self):  # v1.1.42 design review r2: the banner and the monitor X at 1280 px too
        self.run_private('1280,900')

    def run_private(self,size):
        case=fixtures.PrivateAccess();case.setUp()
        self.addCleanup(case.doCleanups)
        case.srv.integration_preview=False
        backend=case.srv
        class Proxy(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_GET(self):self.forward()
            def do_POST(self):self.forward()
            def forward(self):
                if self.path=='/fixture-capture.js':
                    body=CAPTURE.encode();self.send_response(200)
                    self.send_header('Content-Type','text/javascript');self.send_header('Content-Length',str(len(body)))
                    self.end_headers();self.wfile.write(body);return
                if self.path=='/fixture-expire':
                    case.now+=fixtures.access.SESSION_SECONDS+1  # v1.1.41: 12-hour sessions
                    self.send_response(200);self.send_header('Content-Length','0');self.end_headers();return
                if self.path=='/fixture-probe.js':
                    body=PROBE.encode();self.send_response(200)
                    self.send_header('Content-Type','text/javascript');self.send_header('Content-Length',str(len(body)))
                    self.end_headers();self.wfile.write(body);return
                # Simulate proxy header rewriting only. This fixture does not prove provenance.
                headers={k:v for k,v in self.headers.items() if k.lower() not in ('host','origin','connection','x-forwarded-proto')}
                headers.update(Host=ORIGIN[8:]);headers['X-Forwarded-Proto']='https'
                incoming=self.headers.get('Origin')
                if incoming:
                    headers['Origin']=ORIGIN if incoming=='http://127.0.0.1:%d'%self.server.server_port else incoming
                body=self.rfile.read(int(self.headers.get('Content-Length','0')))
                c=http.client.HTTPConnection('127.0.0.1',backend.server_port,timeout=15)
                try:
                    c.request(self.command,self.path,body,headers);r=c.getresponse();data=r.read()
                    if r.status==200 and r.getheader('Content-Type','').startswith('text/html'):
                        data=data.replace(b'<head>',b'<head><script src="/fixture-capture.js"></script>')
                        data=data.replace(b'</body>',b'<script src="/fixture-probe.js"></script></body>')
                    self.send_response(r.status)
                    for k,v in r.getheaders():
                        if k.lower() not in ('content-length','connection','server','date'):self.send_header(k,v)
                    self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
                finally:c.close()
        proxy=ThreadingHTTPServer(('127.0.0.1',0),Proxy)
        proxy.daemon_threads=True
        thread=threading.Thread(target=proxy.serve_forever,kwargs={'poll_interval':.01},daemon=True);thread.start()
        self.addCleanup(proxy.server_close);self.addCleanup(proxy.shutdown)
        args=[EDGE,'--headless=new',  # renderer flags: browser_support (D124, GPU first)
            '--user-data-dir='+str(Path(case.base)/'profile'),'--no-first-run','--disable-extensions',
            '--disable-background-networking','--disable-sync','--disable-component-update','--no-pings',
            '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1',
            '--force-prefers-reduced-motion','--window-size='+size,'--virtual-time-budget=30000','--dump-dom',
            'http://127.0.0.1:%d/'%proxy.server_port]
        cp=browser_support.run_edge('private',args)
        match=re.search(r'<pre id="private-proof">(.*?)</pre>',cp.stdout,re.S)
        self.assertIsNotNone(match,browser_support.settle(cp,match is not None,'private-proof'))
        data=json.loads(html.unescape(match.group(1)));print('PRIVATE BROWSER '+json.dumps(data),flush=True)
        self.assertNotIn('error',data,data)
        for key in ('sphere','session','monitor','narrow','chat','localRefused','stepUp','navigation','bannerHit','bannerClear','monitorXHit','monitorClosed','refreshed','expiryRedirect','logout'):
            self.assertTrue(data.get(key),(key,data))
        self.assertEqual(case.conn.execute('SELECT COUNT(*) FROM chat_message').fetchone()[0],1)
        self.assertEqual(backend.sessions.tokens,{})
        steps=[d for (d,) in case.conn.execute("SELECT detail FROM action_log WHERE code='phone_action' AND detail LIKE 'route=api.runtime.resume%'")]
        self.assertEqual(steps,['route=api.runtime.resume,action=-,step_up=yes'])
