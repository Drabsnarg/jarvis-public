"""Real Edge workflow for palette keyboard access, favorites, previewed task creation, and persisted settings."""
import html
import json
import re
import threading
import unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"20_SRC"))
import browser_support
from engine_support import temp_home
from test_a109_sphere_browser import EDGE
from jarvis_gui import runtime, server

PROBE=r'''(async function(){var out={phase:"start"},pre=document.createElement("pre");pre.id="palette-result";document.body.appendChild(pre);
function step(s){out.phase=s;pre.textContent=JSON.stringify(out);}function ok(v,m){if(!v)throw Error(m);}
async function wait(f){var n=(out.waits=(out.waits||0)+1);for(var i=0;i<400;i++){if(await f())return;await new Promise(function(r){setTimeout(r,25);});}throw Error("timeout "+out.phase+" at wait "+n);}
try{
await wait(function(){return document.getElementById("palette-open")&&window.JarvisApi&&window.JarvisApi.get;});document.getElementById("palette-open").click();await wait(function(){return document.querySelector(".pal-input")&&document.querySelectorAll(".pal-item").length;});
var input=document.querySelector(".pal-input");await wait(function(){return window.JarvisPalette.items().length>10;});
input.value="Daily Operations Brief";input.dispatchEvent(new Event("input",{bubbles:true}));
await wait(function(){return Array.from(document.querySelectorAll(".pal-item")).some(function(x){return x.textContent.indexOf("Daily Operations Brief")>=0;});});
Array.from(document.querySelectorAll(".pal-item")).find(function(x){return x.textContent.indexOf("Daily Operations Brief")>=0;}).click();
await wait(function(){return document.getElementById("rail-situation").getAttribute("aria-expanded")==="true";});out.dailyBrief=true;
document.getElementById("palette-open").click();await wait(function(){return document.querySelector(".pal-input");});input=document.querySelector(".pal-input");
input.value="Open Today";input.dispatchEvent(new Event("input",{bubbles:true}));await wait(function(){return Array.from(document.querySelectorAll(".pal-item")).some(function(x){return x.textContent.indexOf("Today")>=0;});});
input.dispatchEvent(new KeyboardEvent("keydown",{key:"f",ctrlKey:true,bubbles:true}));
 await wait(async function(){var settings=await fetch("/api/command-palette").then(function(r){return r.json();});return settings.settings.favorites.indexOf("today")>=0;});out.favorite=true;
input.value="create task Phase Two Browser Fixture";input.dispatchEvent(new Event("input",{bubbles:true}));await wait(function(){return Array.from(document.querySelectorAll(".pal-item")).some(function(x){return x.textContent.indexOf("Create a personal task")>=0;});});
Array.from(document.querySelectorAll(".pal-item")).find(function(x){return x.textContent.indexOf("Create a personal task")>=0;}).click();
await wait(function(){return Array.from(document.querySelectorAll(".g-dialog")).some(function(x){return x.textContent.indexOf("Phase Two Browser Fixture")>=0;});});
var before=await fetch("/api/personal-tasks?view=all").then(function(r){return r.json();});ok(!before.tasks.some(function(t){return t.title==="Phase Two Browser Fixture";}),"task was saved before confirmation");out.preview=true;
Array.from(document.querySelectorAll(".g-dialog button")).find(function(x){return x.textContent==="Create task";}).click();
await wait(async function(){var r=await fetch("/api/personal-tasks?view=all").then(function(x){return x.json();});return r.tasks.some(function(t){return t.title==="Phase Two Browser Fixture";});});out.created=true;
var recent=await fetch("/api/command-palette").then(function(r){return r.json();});ok(recent.settings.recent.indexOf("create-task")>=0,"recent action did not persist");out.recent=true;
await wait(function(){return document.getElementById("palette-open")&&window.JarvisApi&&window.JarvisApi.get;});document.getElementById("palette-open").click();await wait(function(){return document.querySelector(".pal-input");});input=document.querySelector(".pal-input");input.value="command palette settings";input.dispatchEvent(new Event("input",{bubbles:true}));await wait(function(){return Array.from(document.querySelectorAll(".pal-item")).some(function(x){return x.textContent.indexOf("Open Command palette settings")>=0;});});Array.from(document.querySelectorAll(".pal-item")).find(function(x){return x.textContent.indexOf("Open Command palette settings")>=0;}).click();await wait(function(){return document.querySelector('input[aria-label="Global shortcut"]');});
var shortcut=document.querySelector('input[aria-label="Global shortcut"]');shortcut.value="Ctrl+Shift+K";Array.from(document.querySelectorAll(".g-dialog button")).find(function(x){return x.textContent==="Save settings";}).click();
 await wait(async function(){var prefs=await fetch("/api/command-palette").then(function(r){return r.json();});return prefs.settings.shortcut==="Ctrl+Shift+K";});out.settings=true;
step("complete");}catch(e){out.error=String(e);out.pageTail=document.body.innerText.slice(-800);pre.textContent=JSON.stringify(out);}})();'''

class PaletteBrowser(unittest.TestCase):
    def setUp(self):
        self.temp=temp_home();self.base,home,volumes=self.temp.__enter__();self.view=runtime.RuntimeView(home,self.base,volumes)
        self.srv=server.GuiServer(0,self.base,runtime_view=self.view);self.thread=threading.Thread(target=self.srv.serve_forever,kwargs={"poll_interval":.01},daemon=True);self.thread.start()

    def tearDown(self):
        self.srv.shutdown();self.srv.server_close();self.thread.join(2);self.assertFalse(self.thread.is_alive());self.assertIsNone(self.srv._notification_thread);self.view.close();self.temp.__exit__(None,None,None)

    def test_keyboard_favorite_task_preview_and_settings(self):
        class Handler(server.Handler):
            def do_GET(h):
                if h.path=="/palette-test":
                    page=(server.STATIC_DIR/"index.html").read_bytes().replace(server.TOKEN_PLACEHOLDER,h.server.token.encode())
                    page=browser_support.preload_scripts(page,("/ui.js","/shell.js","/filters.js","/app.js","/palette.js"))
                    return h._send(200,page,"text/html; charset=utf-8")
                if h.path=="/palette.js":return h._send(200,(server.STATIC_DIR/"palette.js").read_bytes()+b"\n"+PROBE.encode("utf-8"),"text/javascript; charset=utf-8")
                return super().do_GET()
        self.srv.RequestHandlerClass=Handler
        cp=browser_support.run_edge("palette",[EDGE,"--headless=new","--user-data-dir="+str(Path(self.base)/"edge-profile"),"--no-first-run","--disable-extensions","--disable-background-networking","--disable-sync","--disable-component-update","--no-pings","--window-size=1000,900","--virtual-time-budget=60000","--dump-dom","http://127.0.0.1:%d/palette-test"%self.srv.server_port])
        found=re.search(r'<pre id="palette-result">(.*?)</pre>',cp.stdout,re.S)
        self.assertIsNotNone(found,browser_support.settle(cp,found is not None,"palette browser"))
        result=json.loads(html.unescape(found.group(1)));self.assertEqual(result.get("phase"),"complete",result)
        self.assertTrue(all(result.get(k) for k in ("dailyBrief","favorite","preview","created","recent","settings")),result)
        self.assertNotIn("Uncaught",cp.stderr)


if __name__=="__main__":unittest.main()
