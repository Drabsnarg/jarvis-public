"""Local interaction logging from Contact Memory using disposable data."""
import html,json,re,threading,unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"20_SRC"))
import browser_support
from engine_support import temp_home
from test_a109_sphere_browser import EDGE
from jarvis_engine import contacts
from jarvis_gui import runtime,server

PROBE=r'''(async function(){var o={phase:"start"},p=document.createElement("pre");p.id="contact-result";document.body.appendChild(p);async function wait(f){for(var i=0;i<300;i++){if(f())return;await new Promise(function(r){setTimeout(r,25);});}throw Error("timeout");}try{document.getElementById("rail-situation").click();await wait(function(){return document.getElementById("contact-list").textContent.indexOf("Fixture Contact")>=0;});var d=Array.from(document.querySelectorAll("#contact-list summary")).find(function(x){return x.textContent==="Log interaction";});d.click();var area=document.querySelector("#contact-list textarea");area.value="Discussed the onboarding review";Array.from(document.querySelectorAll("#contact-list button")).find(function(x){return x.textContent==="Save interaction";}).click();await wait(function(){return document.getElementById("contact-list").textContent.indexOf("Discussed the onboarding review")>=0;});o.items=(await fetch("/api/contacts").then(function(r){return r.json();})).items;o.phase="complete";}catch(e){o.error=String(e);o.text=document.getElementById("contact-list").textContent;}p.textContent=JSON.stringify(o);})();'''

class ContactBrowser(unittest.TestCase):
    def setUp(self):
        self.temp=temp_home();self.base,self.home,self.volumes=self.temp.__enter__();self.view=runtime.RuntimeView(self.home,self.base,self.volumes)
        with self.view._store().connect() as c:contacts.add(c,{"name":"Fixture Contact","organization":"Cedar","notes":"","last_interaction":None,"follow_up":None})
        self.srv=server.GuiServer(0,self.base,runtime_view=self.view);self.thread=threading.Thread(target=self.srv.serve_forever,kwargs={"poll_interval":.01},daemon=True);self.thread.start()
    def tearDown(self):
        self.srv.shutdown();self.srv.server_close();self.thread.join(2);self.assertFalse(self.thread.is_alive());self.assertIsNone(self.srv._notification_thread);self.view.close();self.temp.__exit__(None,None,None)
    def test_contact_interaction_is_logged_and_recovered(self):
        class Handler(server.Handler):
            def do_GET(h):
                if h.path=="/contact-test":
                    page=(server.STATIC_DIR/"index.html").read_bytes().replace(server.TOKEN_PLACEHOLDER,h.server.token.encode())
                    page=browser_support.retain_scripts(page,("/ui.js","/shell.js","/filters.js","/app.js","/contacts.js"))
                    page=browser_support.preload_scripts(page,("/ui.js","/shell.js","/filters.js","/app.js","/contacts.js","/contact-probe.js"))
                    return h._send(200,page.replace(b"</body>",b'<script src="/contact-probe.js"></script></body>'),"text/html; charset=utf-8")
                if h.path=="/contact-probe.js":return h._send(200,PROBE,"text/javascript; charset=utf-8")
                return super().do_GET()
        requests=browser_support.Requests();self.srv.RequestHandlerClass=browser_support.recording(Handler,requests)
        cp=browser_support.run_edge("contact-memory",[EDGE,"--headless=new","--user-data-dir="+str(Path(self.base)/"edge-profile"),"--no-first-run","--disable-extensions","--disable-background-networking","--disable-sync","--disable-component-update","--no-pings","--window-size=1000,900","--virtual-time-budget=60000","--dump-dom","http://127.0.0.1:%d/contact-test"%self.srv.server_port],requests=requests)
        for path in ("/ui.js","/shell.js","/filters.js","/app.js","/contacts.js","/contact-probe.js"):
            self.assertIn((path,"200"),requests.all(),"required browser fixture asset was not served: "+path)
        found=re.search(r'<pre id="contact-result">(.*?)</pre>',cp.stdout,re.S);self.assertIsNotNone(found,browser_support.settle(cp,found is not None,"contacts browser"))
        result=json.loads(html.unescape(found.group(1)));self.assertEqual(result.get("phase"),"complete",result);self.assertEqual(result["items"][0]["interactions"],1);self.assertEqual(result["items"][0]["recent_interactions"][0]["summary"],"Discussed the onboarding review")

if __name__=="__main__":unittest.main()
