"""Backup verification and restore-command preview in the dashboard, using a disposable fake archive."""
import dataclasses,hashlib,json,os,re,sqlite3,tempfile,threading,unittest,zipfile
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"20_SRC"))
import browser_support
from engine_support import temp_home
from test_a109_sphere_browser import EDGE
from jarvis_engine import db
from jarvis_engine.config import BackupConfig
from jarvis_gui import runtime,server

PROBE=r'''(async function(){var o={phase:"start"},p=document.createElement("pre");p.id="backup-result";document.body.appendChild(p);function step(s){o.phase=s;p.textContent=JSON.stringify(o);}async function wait(f){for(var i=0;i<400;i++){if(f())return;await new Promise(function(r){setTimeout(r,25);});}throw Error("timeout "+o.phase);}try{document.getElementById("rail-backup").click();await wait(function(){return document.getElementById("backup-center-status").textContent.indexOf("jarvis-backup-20261109-000000.jvbk")>=0;});var row=document.querySelector("#backup-center-status article");row.querySelector("button").click();await wait(function(){return document.getElementById("backup-center-state").textContent.indexOf("Verified encrypted archive")>=0;});o.verified=document.getElementById("backup-center-status").textContent;row=document.querySelector("#backup-center-status article");row.querySelectorAll("button")[1].click();await wait(function(){return document.getElementById("backup-restore-preview").textContent.indexOf("not executed")>=0;});o.preview=document.getElementById("backup-restore-preview").textContent;step("complete");}catch(e){o.error=String(e);o.state=document.getElementById("backup-center-state").textContent;p.textContent=JSON.stringify(o);}})();'''

class BackupCenterBrowser(unittest.TestCase):
    def setUp(self):
        self.fx=temp_home();self.base,self.home,self.volumes=self.fx.__enter__();self.folder=tempfile.TemporaryDirectory(prefix="jarvis-backup-browser-");self.path=Path(self.folder.name);self.name="jarvis-backup-20261109-000000.jvbk";(self.path/self.name).write_bytes(b"fixture encrypted content")
        cfg=__import__("jarvis_engine.config",fromlist=["load"]).load();cfg=dataclasses.replace(cfg,backup=BackupConfig(str(self.path),14,None));self.view=runtime.RuntimeView(self.home,self.base,self.volumes,cfg=cfg)
        with self.view._store().connect() as c:mem=sqlite3.connect(":memory:");c.backup(mem);self.bundle=self._bundle(mem.serialize());mem.close()
        self.view._backup_key_reader=lambda:"fixture-key"
        self.view._backup_crypt=lambda mode,src,dst,key:Path(dst).write_bytes(self.bundle)
        self.srv=server.GuiServer(0,self.base,runtime_view=self.view);self.thread=threading.Thread(target=self.srv.serve_forever,kwargs={"poll_interval":.01},daemon=True);self.thread.start()
    def _bundle(self,data):
        files={"jarvis.db":data,"config/default_config.json":b"{}","config/registry.json":b"{}"};info={"format":"jarvis-backup/1","created":"2026-11-09T00:00:00+00:00","schema":db.SCHEMA_VERSION,"release":"fixture","files":{k:hashlib.sha256(v).hexdigest() for k,v in files.items()}};import io;b=io.BytesIO()
        with zipfile.ZipFile(b,"w") as z:
            for k,v in files.items():z.writestr(k,v)
            z.writestr("BACKUP.json",json.dumps(info))
        return b.getvalue()
    def tearDown(self):self.srv.shutdown();self.srv.server_close();self.thread.join(2);self.assertFalse(self.thread.is_alive());self.assertIsNone(self.srv._notification_thread);self.view.close();self.folder.cleanup();self.fx.__exit__(None,None,None)
    def test_verify_and_restore_preview_never_execute_restore(self):
        class Handler(server.Handler):
            def do_GET(h):
                if h.path=="/backup-test":
                    page=(server.STATIC_DIR/"index.html").read_bytes().replace(server.TOKEN_PLACEHOLDER,h.server.token.encode())
                    page=browser_support.retain_scripts(page,("/ui.js","/shell.js","/filters.js","/app.js","/backup-center.js"))
                    page=browser_support.preload_scripts(page,("/ui.js","/shell.js","/filters.js","/app.js","/backup-center.js","/backup-probe.js"))
                    return h._send(200,page.replace(b"</body>",b'<script src="/backup-probe.js"></script></body>'),"text/html; charset=utf-8")
                if h.path=="/backup-probe.js":return h._send(200,PROBE,"text/javascript; charset=utf-8")
                return super().do_GET()
        requests=browser_support.Requests();self.srv.RequestHandlerClass=browser_support.recording(Handler,requests)
        cp=browser_support.run_edge("backup-center",[EDGE,"--headless=new","--user-data-dir="+str(Path(self.base)/"edge-profile"),"--no-first-run","--disable-extensions","--disable-background-networking","--disable-sync","--disable-component-update","--no-pings","--window-size=1000,900","--virtual-time-budget=60000","--dump-dom","http://127.0.0.1:%d/backup-test"%self.srv.server_port],requests=requests)
        for path in ("/ui.js","/shell.js","/filters.js","/app.js","/backup-center.js","/backup-probe.js"):
            self.assertIn((path,"200"),requests.all(),"required browser fixture asset was not served: "+path)
        found=re.search(r'<pre id="backup-result">(.*?)</pre>',cp.stdout,re.S);self.assertIsNotNone(found,browser_support.settle(cp,found is not None,"backup center browser"));result=json.loads(__import__("html").unescape(found.group(1)));self.assertEqual(result.get("phase"),"complete",result);self.assertIn("not executed",result["preview"]);self.assertIn("restore-jarvis.ps1",result["preview"])

if __name__=="__main__":unittest.main()
