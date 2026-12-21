"""Fake-conversation reply proposal and editable local approval preview."""
import html,json,re,threading,unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"20_SRC"))
import browser_support
from engine_support import temp_home
from test_a109_sphere_browser import EDGE
from jarvis_gui import runtime,server
from jarvis_engine import contacts

PROBE=r'''(async function(){var o={phase:"start"},p=document.createElement("pre");p.id="reply-result";document.body.appendChild(p);function step(s){o.phase=s;p.textContent=JSON.stringify(o);}async function wait(f){for(var i=0;i<300;i++){if(f())return;await new Promise(function(r){setTimeout(r,25);});}throw Error("timeout "+o.phase);}try{document.getElementById("rail-gmail").click();await wait(function(){return document.getElementById("reply-drafts-panel").textContent.indexOf("fake conversations")>=0&&document.querySelector("#reply-drafts-content button");});var b=Array.from(document.querySelectorAll("#reply-drafts-content button")).find(function(x){return x.textContent==="Propose local reply";});b.click();await wait(function(){return document.getElementById("reply-drafts-content").textContent.indexOf("Exact local review preview")>=0;});var area=document.querySelector("#reply-drafts-content textarea"),save=Array.from(document.querySelectorAll("#reply-drafts-content button")).find(function(x){return x.textContent==="Save local revision";});area.value="Fixture reply edited locally.";save.click();await wait(function(){return document.getElementById("reply-drafts-content").textContent.indexOf("Fixture reply edited locally.")>=0;});o.preview=document.getElementById("reply-drafts-content").textContent;o.sendButtons=Array.from(document.querySelectorAll("#reply-drafts-content button")).filter(function(x){return /send|gmail draft|submit to provider/i.test(x.textContent);}).length;step("complete");}catch(e){o.error=String(e);o.text=document.getElementById("reply-drafts-content").textContent;p.textContent=JSON.stringify(o);}})();'''

class ReplyDraftBrowser(unittest.TestCase):
    def setUp(self):
        self.temp=temp_home();self.base,self.home,self.volumes=self.temp.__enter__();self.view=runtime.RuntimeView(self.home,self.base,self.volumes)
        with self.view._store().connect() as c:contacts.add(c,{"name":"Fixture Contact","organization":"Fixture Co","notes":"","last_interaction":None,"follow_up":None})
        self.srv=server.GuiServer(0,self.base,runtime_view=self.view);self.thread=threading.Thread(target=self.srv.serve_forever,kwargs={"poll_interval":.01},daemon=True);self.thread.start()
    def tearDown(self):
        self.srv.shutdown();self.srv.server_close();self.thread.join(2);self.assertFalse(self.thread.is_alive());self.assertIsNone(self.srv._notification_thread);self.view.close();self.temp.__exit__(None,None,None)
    def test_fake_reply_edit_and_local_preview(self):
        class Handler(server.Handler):
            def do_GET(h):
                if h.path=="/reply-test":
                    page=(server.STATIC_DIR/"index.html").read_bytes().replace(server.TOKEN_PLACEHOLDER,h.server.token.encode())
                    return h._send(200,page.replace(b"</body>",b'<script src="/reply-probe.js"></script></body>'),"text/html; charset=utf-8")
                if h.path=="/reply-probe.js":return h._send(200,PROBE,"text/javascript; charset=utf-8")
                return super().do_GET()
        self.srv.RequestHandlerClass=Handler
        cp=browser_support.run_edge("reply-draft",[EDGE,"--headless=new","--user-data-dir="+str(Path(self.base)/"edge-profile"),"--no-first-run","--disable-extensions","--disable-background-networking","--disable-sync","--disable-component-update","--no-pings","--window-size=1000,900","--virtual-time-budget=60000","--dump-dom","http://127.0.0.1:%d/reply-test"%self.srv.server_port])
        found=re.search(r'<pre id="reply-result">(.*?)</pre>',cp.stdout,re.S);self.assertIsNotNone(found,browser_support.settle(cp,found is not None,"reply draft browser"))
        result=json.loads(html.unescape(found.group(1)));self.assertEqual(result.get("phase"),"complete",result);self.assertIn("fixture-thread-1",result["preview"]);self.assertIn("Fixture reply edited locally.",result["preview"]);self.assertIn("separate CJ acceptance",result["preview"]);self.assertEqual(result["sendButtons"],0)

if __name__=="__main__":unittest.main()
