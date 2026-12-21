"""Dashboard preview, confirmation and Undo using one disposable file fixture."""
import html,json,re,threading,tempfile,unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"20_SRC"))
import browser_support
from engine_support import temp_home
from test_a109_sphere_browser import EDGE
from jarvis_engine import local_context_mcp
from jarvis_gui import runtime,server

PROBE=r'''(async function(){var o={phase:"start"},p=document.createElement("pre");p.id="inbox-result";document.body.appendChild(p);function step(s){o.phase=s;p.textContent=JSON.stringify(o);}async function wait(f){for(var i=0;i<400;i++){if(f())return;await new Promise(function(r){setTimeout(r,25);});}throw Error("timeout "+o.phase);}try{o.phase="drawer";document.getElementById("rail-files").click();await wait(function(){return document.getElementById("file-inbox-root").options.length>0;});o.phase="add";document.getElementById("file-inbox-add").click();await wait(function(){return document.getElementById("file-inbox-state").textContent.indexOf("folder(s)")>=0&& !document.getElementById("file-inbox-scan").disabled;});o.phase="scan";document.getElementById("file-inbox-scan").click();await wait(function(){return document.getElementById("file-inbox-results").textContent.indexOf("fixture.txt")>=0;});o.phase="preview_button";var b=Array.from(document.querySelectorAll("#file-inbox-results button")).find(function(x){return x.textContent==="Preview move";});b.click();await wait(function(){return document.getElementById("file-inbox-preview").textContent.indexOf("Exact move preview")>=0;});o.phase="confirm";o.preview=document.getElementById("file-inbox-preview").textContent;document.querySelector("#file-inbox-preview button").click();await wait(function(){return document.getElementById("file-inbox-preview").textContent.indexOf("Move completed")>=0;});o.phase="undo_button";o.moved=document.getElementById("file-inbox-preview").textContent;await wait(function(){return document.getElementById("file-inbox-history").textContent.indexOf("Undo move")>=0;});document.querySelector("#file-inbox-history button").click();await wait(function(){return document.getElementById("file-inbox-history").textContent.indexOf("undone")>=0;});o.phase="done_undo";o.undo=document.getElementById("file-inbox-history").textContent;step("complete");}catch(e){o.error=String(e);o.state=document.getElementById("file-inbox-state").textContent;o.previewText=document.getElementById("file-inbox-preview").textContent;p.textContent=JSON.stringify(o);}})();'''

class FileInboxBrowser(unittest.TestCase):
    def setUp(self):
        self.temp=temp_home();self.base,self.home,self.volumes=self.temp.__enter__();self.view=runtime.RuntimeView(self.home,self.base,self.volumes)
        self.fixtures=tempfile.TemporaryDirectory(prefix="jarvis-inbox-browser-");self.root=Path(self.fixtures.name);(self.root/"fixture.txt").write_text("fixture only",encoding="utf-8")
        with self.view._store().connect() as c:local_context_mcp.save_settings(c,{"allowed_folders":[str(self.root)],"sources":local_context_mcp.DEFAULT_SETTINGS["sources"],"recency_days":14})
        self.srv=server.GuiServer(0,self.base,runtime_view=self.view);self.thread=threading.Thread(target=self.srv.serve_forever,kwargs={"poll_interval":.01},daemon=True);self.thread.start()
    def tearDown(self):
        self.srv.shutdown();self.srv.server_close();self.thread.join(2);self.assertFalse(self.thread.is_alive());self.assertIsNone(self.srv._notification_thread);self.view.close();self.fixtures.cleanup();self.temp.__exit__(None,None,None)
    def test_preview_confirm_journal_and_undo_in_installed_dashboard(self):
        class Handler(server.Handler):
            def do_GET(h):
                if h.path=="/inbox-test":
                    page=(server.STATIC_DIR/"index.html").read_bytes().replace(server.TOKEN_PLACEHOLDER,h.server.token.encode())
                    return h._send(200,page.replace(b"</body>",b'<script src="/inbox-probe.js"></script></body>'),"text/html; charset=utf-8")
                if h.path=="/inbox-probe.js":return h._send(200,PROBE,"text/javascript; charset=utf-8")
                return super().do_GET()
        self.srv.RequestHandlerClass=Handler
        cp=browser_support.run_edge("file-inbox",[EDGE,"--headless=new","--user-data-dir="+str(Path(self.base)/"edge-profile"),"--no-first-run","--disable-extensions","--disable-background-networking","--disable-sync","--disable-component-update","--no-pings","--window-size=1000,900","--virtual-time-budget=60000","--dump-dom","http://127.0.0.1:%d/inbox-test"%self.srv.server_port])
        found=re.search(r'<pre id="inbox-result">(.*?)</pre>',cp.stdout,re.S);self.assertIsNotNone(found,browser_support.settle(cp,found is not None,"file inbox browser"))
        result=json.loads(html.unescape(found.group(1)));self.assertEqual(result.get("phase"),"complete",result);self.assertIn("From: fixture.txt",result["preview"]);self.assertIn("undone",result["undo"]);self.assertTrue((self.root/"fixture.txt").exists())

if __name__=="__main__":unittest.main()
