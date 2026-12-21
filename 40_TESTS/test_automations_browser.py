"""Recipe builder, pause/enable and dry-run UI with no external actions."""
import html,json,re,threading,unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"20_SRC"))
import browser_support
from engine_support import temp_home
from test_a109_sphere_browser import EDGE
from jarvis_gui import runtime,server

PROBE=r'''(async function(){var o={phase:"start"},p=document.createElement("pre");p.id="recipes-result";document.body.appendChild(p);function step(s){o.phase=s;p.textContent=JSON.stringify(o);}async function wait(f){for(var i=0;i<400;i++){if(f())return;await new Promise(function(r){setTimeout(r,25);});}throw Error("timeout "+o.phase);}try{document.getElementById("rail-automation").click();await wait(function(){return document.getElementById("automation-recipes").textContent.indexOf("A task is overdue")>=0;});document.getElementById("automation-name").value="Fixture recipe";document.getElementById("automation-trigger").value="overdue_task";document.getElementById("automation-add-form").dispatchEvent(new Event("submit",{bubbles:true,cancelable:true}));await wait(function(){return document.getElementById("automation-recipes").textContent.indexOf("Fixture recipe")>=0;});var row=Array.from(document.querySelectorAll("#automation-recipes article")).find(function(x){return x.textContent.indexOf("Fixture recipe")>=0;});row.querySelectorAll("button")[0].click();await wait(function(){return Array.from(document.querySelectorAll("#automation-recipes article")).some(function(x){return x.textContent.indexOf("Fixture recipe")>=0&&x.textContent.indexOf("On ")>=0;});});row=Array.from(document.querySelectorAll("#automation-recipes article")).find(function(x){return x.textContent.indexOf("Fixture recipe")>=0;});row.querySelectorAll("button")[1].click();await wait(function(){return document.getElementById("automation-state").textContent.indexOf("Sample result:")>=0;});o.text=document.getElementById("automation-state").textContent;o.item=row.textContent;step("complete");}catch(e){o.error=String(e);o.state=document.getElementById("automation-state").textContent;o.recipes=document.getElementById("automation-recipes").textContent;p.textContent=JSON.stringify(o);}})();'''

class AutomationBrowser(unittest.TestCase):
    def setUp(self):self.fx=temp_home();self.base,self.home,self.volumes=self.fx.__enter__();self.view=runtime.RuntimeView(self.home,self.base,self.volumes);self.srv=server.GuiServer(0,self.base,runtime_view=self.view);self.thread=threading.Thread(target=self.srv.serve_forever,kwargs={"poll_interval":.01},daemon=True);self.thread.start()
    def tearDown(self):self.srv.shutdown();self.srv.server_close();self.thread.join(2);self.assertFalse(self.thread.is_alive());self.assertIsNone(self.srv._notification_thread);self.view.close();self.fx.__exit__(None,None,None)
    def test_recipe_builder_enable_and_dry_run(self):
        class Handler(server.Handler):
            def do_GET(h):
                if h.path=="/recipes-test":
                    page=(server.STATIC_DIR/"index.html").read_bytes().replace(server.TOKEN_PLACEHOLDER,h.server.token.encode())
                    page=browser_support.retain_scripts(page,("/ui.js","/shell.js","/filters.js","/app.js","/automations.js"))
                    page=browser_support.preload_scripts(page,("/ui.js","/shell.js","/filters.js","/app.js","/automations.js","/recipes-probe.js"))
                    return h._send(200,page.replace(b"</body>",b'<script src="/recipes-probe.js"></script></body>'),"text/html; charset=utf-8")
                if h.path=="/recipes-probe.js":return h._send(200,PROBE,"text/javascript; charset=utf-8")
                return super().do_GET()
        requests=browser_support.Requests();self.srv.RequestHandlerClass=browser_support.recording(Handler,requests)
        cp=browser_support.run_edge("automations",[EDGE,"--headless=new","--user-data-dir="+str(Path(self.base)/"edge-profile"),"--no-first-run","--disable-extensions","--disable-background-networking","--disable-sync","--disable-component-update","--no-pings","--window-size=1000,900","--virtual-time-budget=60000","--dump-dom","http://127.0.0.1:%d/recipes-test"%self.srv.server_port],requests=requests)
        for path in ("/ui.js","/shell.js","/filters.js","/app.js","/automations.js","/recipes-probe.js"):
            self.assertIn((path,"200"),requests.all(),"required browser fixture asset was not served: "+path)
        found=re.search(r'<pre id="recipes-result">(.*?)</pre>',cp.stdout,re.S);self.assertIsNotNone(found,browser_support.settle(cp,found is not None,"automation browser"));result=json.loads(html.unescape(found.group(1)));self.assertEqual(result.get("phase"),"complete",result);self.assertIn("No action was taken",result["text"]);self.assertIn("On ",result["item"])

if __name__=="__main__":unittest.main()
