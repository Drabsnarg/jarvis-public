"""Installed dashboard controls for Universal Search and explicit local knowledge indexing."""
import html,json,re,threading,unittest,tempfile
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"20_SRC"))
import browser_support
from engine_support import temp_home
from test_a109_sphere_browser import EDGE
from jarvis_engine import local_context_mcp
from jarvis_gui import runtime,server

PROBE=r'''(async function(){var o={phase:"start"},p=document.createElement("pre");p.id="search-result";document.body.appendChild(p);function step(s){o.phase=s;p.textContent=JSON.stringify(o);}async function wait(f){for(var i=0;i<400;i++){if(f())return;await new Promise(function(r){setTimeout(r,25);});}throw Error("timeout "+o.phase);}try{window.UI.confirm=function(){return Promise.resolve(true);};await window.JarvisApi.post("/api/idea-path",{action:"create",values:{title:"Search fixture idea",stage:"captured"}});document.getElementById("rail-search").click();await wait(function(){return document.getElementById("library-root").options.length>0&&Array.from(document.querySelectorAll("#search-source-settings label")).some(function(l){return l.textContent.indexOf("Knowledge Library")>=0;});});Array.from(document.querySelectorAll("#search-source-settings label")).filter(function(l){return l.textContent.indexOf("Knowledge Library")>=0;})[0].querySelector("input").checked=true;document.querySelector("#search-source-settings button").click();await wait(function(){return !!document.querySelector("#search-source-settings").getAttribute("aria-label")&&document.querySelector("#search-source-settings").getAttribute("aria-label").indexOf("saved")>=0;});document.getElementById("library-add").click();await wait(function(){return document.getElementById("library-roots").textContent.indexOf("jarvis-search-fixture")>=0;});document.querySelector("#library-roots button").click();await wait(function(){return document.getElementById("library-state").textContent.indexOf("1 files")>=0;});document.getElementById("universal-search-query").value="unique-needle";document.getElementById("universal-search-form").dispatchEvent(new Event("submit",{bubbles:true,cancelable:true}));await wait(function(){return document.getElementById("universal-search-results").textContent.indexOf("unique-needle")>=0;});document.getElementById("library-question").value="unique-needle";document.getElementById("library-ask-form").dispatchEvent(new Event("submit",{bubbles:true,cancelable:true}));await wait(function(){return document.getElementById("library-answer").textContent.indexOf("line 1")>=0;});o.search=document.getElementById("universal-search-results").textContent;o.answer=document.getElementById("library-answer").textContent;await wait(function(){return Array.from(document.querySelectorAll("#universal-search-results button")).some(function(b){return b.textContent==="Link to idea evidence";});});Array.from(document.querySelectorAll("#universal-search-results button")).find(function(b){return b.textContent==="Link to idea evidence";}).click();await wait(async function(){return true;});await new Promise(function(r){setTimeout(r,200);});o.ideaEvidence=(await fetch("/api/idea-path").then(function(r){return r.json();})).items[0].evidence;step("complete");}catch(e){o.error=String(e);o.debug=document.getElementById("library-state").textContent;o.roots=document.getElementById("library-roots").textContent;p.textContent=JSON.stringify(o);}})();'''

class SearchLibraryBrowser(unittest.TestCase):
    def setUp(self):
        self.temp=temp_home();self.base,self.home,self.volumes=self.temp.__enter__();self.view=runtime.RuntimeView(self.home,self.base,self.volumes)
        self.fixtures=tempfile.TemporaryDirectory(prefix="jarvis-search-fixture-");self.root=Path(self.fixtures.name);(self.root/"fixture.md").write_text("unique-needle source line\n",encoding="utf-8")
        with self.view._store().connect() as c:local_context_mcp.save_settings(c,{"allowed_folders":[str(self.root)],"sources":local_context_mcp.DEFAULT_SETTINGS["sources"],"recency_days":14})
        self.srv=server.GuiServer(0,self.base,runtime_view=self.view);self.thread=threading.Thread(target=self.srv.serve_forever,kwargs={"poll_interval":.01},daemon=True);self.thread.start()

    def tearDown(self):
        self.srv.shutdown();self.srv.server_close();self.thread.join(2);self.assertFalse(self.thread.is_alive());self.assertIsNone(self.srv._notification_thread);self.view.close();self.fixtures.cleanup();self.temp.__exit__(None,None,None)

    def test_search_and_cited_library_workflow(self):
        scripts = ("/ui.js", "/shell.js", "/filters.js", "/app.js", "/search.js")

        class Handler(server.Handler):
            def do_GET(h):
                if h.path=="/search-test":
                    page=(server.STATIC_DIR/"index.html").read_bytes().replace(server.TOKEN_PLACEHOLDER,h.server.token.encode())
                    page=browser_support.retain_scripts(page,scripts)
                    page=browser_support.preload_scripts(page,scripts+("/search-probe.js",))
                    return h._send(200,page.replace(b"</body>",b'<script src="/search-probe.js"></script></body>'),"text/html; charset=utf-8")
                if h.path=="/search-probe.js":return h._send(200,PROBE,"text/javascript; charset=utf-8")
                return super().do_GET()
        requests=browser_support.Requests()
        self.srv.RequestHandlerClass=browser_support.recording(Handler,requests)
        cp=browser_support.run_edge("search",[EDGE,"--headless=new","--user-data-dir="+str(Path(self.base)/"edge-profile"),"--no-first-run","--disable-extensions","--disable-background-networking","--disable-sync","--disable-component-update","--no-pings","--window-size=1000,900","--virtual-time-budget=60000","--dump-dom","http://127.0.0.1:%d/search-test"%self.srv.server_port],requests)
        found=re.search(r'<pre id="search-result">(.*?)</pre>',cp.stdout,re.S);self.assertIsNotNone(found,browser_support.settle(cp,found is not None,"search browser"))
        result=json.loads(html.unescape(found.group(1)));self.assertEqual(result.get("phase"),"complete",result);self.assertIn("unique-needle",result["search"]);self.assertIn("line 1",result["answer"]);self.assertIn("unique-needle",result["ideaEvidence"]);self.assertIn("library",result["ideaEvidence"])
        for path in scripts + ("/search-probe.js",):
            self.assertIn((path,"200"),requests.all(),"required browser fixture asset was not served: "+path)


if __name__=="__main__":unittest.main()
