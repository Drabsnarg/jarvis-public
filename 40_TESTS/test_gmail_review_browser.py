"""Visible Gmail Review scan and exact-preview workflow using a fake provider only."""
import html,json,re,threading,unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"20_SRC"))
import browser_support
from engine_support import temp_home
from test_a109_sphere_browser import EDGE
from jarvis_gui import runtime,server

PROBE=r'''(async function(){var o={phase:"start"},p=document.createElement("pre");p.id="gmail-review-result";document.body.appendChild(p);
function step(s){o.phase=s;p.textContent=JSON.stringify(o);}async function wait(f){for(var i=0;i<400;i++){if(f())return;await new Promise(function(r){setTimeout(r,25);});}throw Error("timeout "+o.phase);}
try{await wait(function(){return window.JarvisApi&&window.JarvisApi.get&&window.JarvisApi.post;});window._gmailCalls=[];var g=window.JarvisApi.get,post=window.JarvisApi.post,candidate={id:"fake-1",thread_id:"thread-a",classification:"receipt",confidence:.82,reason:"Subject contains a receipt term; metadata only",sender:"Fixture sender",subject:"Fixture receipt"};window.JarvisApi.get=function(path){window._gmailCalls.push("GET "+path);if(path==="/api/gmail")return Promise.resolve({connected:true,preferences:{scan_limit:10},accounts:[{id:"0123456789abcdef0123456789abcdef",label:"Fixture mailbox",status:"connected"}]});if(path.indexOf("/api/gmail/history")===0)return Promise.resolve({operations:[]});if(path.indexOf("/api/gmail/scan?")===0)return Promise.resolve({scan_id:"abcdef0123456789abcdef01",status:"complete",stage:"complete",scanned:1,total:1,candidates:[candidate]});return g(path);};window.followupTask=null;window.followupPreview=null;window.JarvisApi.post=function(path,b){window._gmailCalls.push("POST "+path);if(path==="/api/personal-tasks"){window.followupTask=b;return Promise.resolve({ok:true,data:{result:{duplicate:false}}});}if(path!=="/api/gmail")return post(path,b);if(b.action==="scan_start")return Promise.resolve({ok:true,data:{scan_id:"abcdef0123456789abcdef01",status:"queued"}});if(b.action==="preview")return Promise.resolve({ok:true,data:{proposal:{affected_count:0,entries:[{message:{classification:"receipt",sender:"Fixture sender",subject:"Fixture receipt $12.00",reason:"Subject contains a receipt term",unsubscribe:"<https://example.test/u>"},operation:b.actions["fake-1"]}],proposal_id:"p",digest:"d",ordered_ids:["fake-1"]}}});throw Error("Unexpected action "+b.action);};window.UI.confirm=function(v){window.followupPreview=v;return Promise.resolve(true);};document.getElementById("rail-gmail").click();await wait(function(){return document.getElementById("gmail-review-panel").textContent.indexOf("Fixture mailbox")>=0;});step("ready");var buttons=Array.from(document.querySelectorAll("#gmail-review-panel button"));buttons.find(function(b){return b.textContent==="Scan Gmail";}).click();await wait(function(){return document.getElementById("gmail-review-panel").textContent.indexOf("receipt · confidence 0.82")>=0;});o.scan=document.getElementById("gmail-review-panel").textContent;step("scanned");buttons=Array.from(document.querySelectorAll("#gmail-review-panel button"));buttons.find(function(b){return b.textContent==="Preview follow-up task";}).click();await wait(function(){return window.followupTask!==null;});o.taskPreview=window.followupPreview;o.task=window.followupTask;o.taskResult=document.getElementById("gmail-review-panel").textContent;document.querySelector('#gmail-review-panel input[type=checkbox]').click();document.querySelector("#gmail-review-panel select[data-message-action]").value="label: JARVIS/Receipt";buttons=Array.from(document.querySelectorAll("#gmail-review-panel button"));buttons.find(function(b){return b.textContent==="Preview selected messages";}).click();await wait(function(){return document.getElementById("gmail-review-panel").textContent.indexOf("Selected Gmail action preview")>=0;});o.preview=document.getElementById("gmail-review-panel").textContent;o.hasConfirm=Array.from(document.querySelectorAll("#gmail-review-panel button")).some(function(b){return /Confirm these exact changes/.test(b.textContent);});step("complete");}catch(e){o.error=String(e);o.text=document.getElementById("gmail-review-panel").textContent;o.calls=window._gmailCalls;p.textContent=JSON.stringify(o);}})();'''

class GmailReviewBrowser(unittest.TestCase):
    def setUp(self):
        self.temp=temp_home();self.base,home,volumes=self.temp.__enter__();self.view=runtime.RuntimeView(home,self.base,volumes)
        self.srv=server.GuiServer(0,self.base,runtime_view=self.view);self.thread=threading.Thread(target=self.srv.serve_forever,kwargs={"poll_interval":.01},daemon=True);self.thread.start()

    def tearDown(self):
        self.srv.shutdown();self.srv.server_close();self.thread.join(2);self.assertFalse(self.thread.is_alive());self.assertIsNone(self.srv._notification_thread);self.view.close();self.temp.__exit__(None,None,None)

    def test_visible_review_scans_and_previews_without_confirming(self):
        class Handler(server.Handler):
            def do_GET(h):
                if h.path=="/gmail-review-test":
                    page=(server.STATIC_DIR/"index.html").read_bytes().replace(server.TOKEN_PLACEHOLDER,h.server.token.encode())
                    return h._send(200,page,"text/html; charset=utf-8")
                if h.path=="/settings.js":return h._send(200,(server.STATIC_DIR/"settings.js").read_bytes()+b"\n"+PROBE.encode("utf-8"),"text/javascript; charset=utf-8")
                return super().do_GET()
        self.srv.RequestHandlerClass=Handler
        cp=browser_support.run_edge("gmail-review",[EDGE,"--headless=new","--user-data-dir="+str(Path(self.base)/"edge-profile"),"--no-first-run","--disable-extensions","--disable-background-networking","--disable-sync","--disable-component-update","--no-pings","--window-size=1000,900","--virtual-time-budget=60000","--dump-dom","http://127.0.0.1:%d/gmail-review-test"%self.srv.server_port])
        found=re.search(r'<pre id="gmail-review-result">(.*?)</pre>',cp.stdout,re.S);self.assertIsNotNone(found,browser_support.settle(cp,found is not None,"gmail review browser"))
        result=json.loads(html.unescape(found.group(1)));self.assertEqual(result.get("phase"),"complete",result)
        self.assertIn("receipt · confidence 0.82",result["scan"]);self.assertIn("Thread · 1 scanned message",result["scan"]);self.assertIn("Selected Gmail action preview",result["preview"]);self.assertIn("label: JARVIS/Receipt",result["preview"]);# v1.1.20 (D99 row 7, CJ policy; not a weakened test): the exact preview now offers CJ's Confirm button and
        # still changes nothing by itself (the fake post throws on any action but scan_start/preview, so an
        # unclicked confirm would fail this run)
        self.assertTrue(result["hasConfirm"]);self.assertIn("Nothing has changed yet",result["preview"]);self.assertIn("Receipt metadata preview (subject only): $12.00",result["preview"]);self.assertIn("not opened: https://example.test/u",result["preview"]);self.assertNotIn("Confirm: move these messages",result["preview"])
        self.assertEqual(result["task"]["source_type"],"manual");self.assertEqual(result["task"]["source_reference"],"gmail-thread:thread-a");self.assertIn("Fixture receipt",result["task"]["title"]);self.assertIn("This creates a local JARVIS task only",result["taskPreview"]["text"]);self.assertIn("Follow-up task created locally",result["taskResult"])

if __name__=="__main__":unittest.main()
