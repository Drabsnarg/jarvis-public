"""v1.1.34 (D150 item 2): a direct #drawer= link opens the side tab only once its script is ready.

The side-tab scripts are served slowly (a cold load), so shell.js's link handler used to fire before
the tab's own listener existed and the tab never fetched its data. No virtual time: the race is real time.
"""
import html,json,re,threading,time,unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"20_SRC"))
import browser_support
from engine_support import temp_home
from test_a109_sphere_browser import EDGE
from jarvis_gui import runtime,server

SLOW=("/search.js","/file-inbox.js","/automations.js","/backup-center.js","/settings.js")
DELAY_S=1.5
HOLD_S=4.0   # keeps the load event (and so the DOM dump) back until the probe has written its result
# drawer name -> (title, API path prefix that only that tab's own listener requests)
CASES={"search":("Search and Knowledge","/api/library"),"gmail":("Gmail Review","/api/gmail"),"automation":("Automation Recipes","/api/automations"),
       "backup":("Backup and Recovery","/api/backup-center"),"files":("File Inbox","/api/file-inbox")}
PROBE=r'''(function(){var img=new Image();img.src="/hold.gif";document.body.appendChild(img);setTimeout(function(){var p=document.createElement("pre");p.id="drawer-result";p.textContent=JSON.stringify({open:document.body.classList.contains("drawer-open"),title:(document.getElementById("drawer-title")||{}).textContent||"",scripts:document.scripts.length});document.body.appendChild(p);},1500);})();'''

class DrawerLinkBrowser(unittest.TestCase):
    def setUp(self):
        self.temp=temp_home();self.base,self.home,self.volumes=self.temp.__enter__();self.view=runtime.RuntimeView(self.home,self.base,self.volumes)
        self.requests=browser_support.Requests()
        class Handler(server.Handler):
            def do_GET(h):
                p=h.path.split("?")[0]
                if p=="/drawer-test":
                    page=(server.STATIC_DIR/"index.html").read_bytes().replace(server.TOKEN_PLACEHOLDER,h.server.token.encode())
                    return h._send(200,page.replace(b"</body>",b'<script src="/drawer-probe.js"></script></body>'),"text/html; charset=utf-8")
                if p=="/drawer-probe.js":return h._send(200,PROBE,"text/javascript; charset=utf-8")
                if p=="/hold.gif":
                    time.sleep(HOLD_S);return h._send(404,"",  "text/plain")
                if p in SLOW:time.sleep(DELAY_S)
                return super().do_GET()
        self.srv=server.GuiServer(0,self.base,runtime_view=self.view);self.srv.RequestHandlerClass=browser_support.recording(Handler,self.requests)
        self.thread=threading.Thread(target=self.srv.serve_forever,kwargs={"poll_interval":.01},daemon=True);self.thread.start()
    def tearDown(self):
        self.srv.shutdown();self.srv.server_close();self.thread.join(2);self.assertFalse(self.thread.is_alive());self.assertIsNone(self.srv._notification_thread);self.view.close();self.temp.__exit__(None,None,None)
    def _check(self,name):
        title,prefix=CASES[name]
        cp=browser_support.run_edge("drawer-link-"+name,[EDGE,"--headless=new","--user-data-dir="+str(Path(self.base)/("edge-profile-"+name)),"--no-first-run","--disable-extensions","--disable-background-networking","--disable-sync","--disable-component-update","--no-pings","--window-size=1000,900","--dump-dom","http://127.0.0.1:%d/drawer-test#drawer=%s"%(self.srv.server_port,name)],self.requests)
        found=re.search(r'<pre id="drawer-result">(.*?)</pre>',cp.stdout,re.S);self.assertIsNotNone(found,browser_support.settle(cp,found is not None,"drawer link "+name))
        result=json.loads(html.unescape(found.group(1)))
        self.assertTrue(result["open"],"drawer %s not open: %s"%(name,result));self.assertEqual(result["title"],title)
        self.assertTrue([p for p in self.requests.paths() if p.split("?")[0].startswith(prefix)],"drawer %s opened but its tab never requested %s; requests: %s"%(name,prefix,self.requests.paths()))
    def test_search_link(self):self._check("search")
    def test_gmail_link(self):self._check("gmail")
    def test_automation_link(self):self._check("automation")
    def test_backup_link(self):self._check("backup")
    def test_files_link(self):self._check("files")

if __name__=="__main__":unittest.main()
