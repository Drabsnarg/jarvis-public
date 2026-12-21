"""Edge agenda and exact-preview workflow with fake Calendar provider responses."""
import html,json,re,threading,unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"20_SRC"))
import browser_support
from engine_support import temp_home
from test_a109_sphere_browser import EDGE
from jarvis_gui import runtime,server

PROBE=r'''(async function(){var o={phase:"start"},p=document.createElement("pre");p.id="calendar-result";document.body.appendChild(p);function step(s){o.phase=s;p.textContent=JSON.stringify(o);}async function wait(f){for(var i=0;i<400;i++){if(f())return;await new Promise(function(r){setTimeout(r,25);});}throw Error("timeout "+o.phase);}
try{window.JarvisApi.get=function(path){if(path==="/api/calendar")return Promise.resolve({connected:true,state:"current",account:"Fixture account",calendar:"Fixture calendar",events:[{title:"Fixture meeting",start:"2026-11-09T14:00:00-05:00",end:"2026-11-09T14:30:00-05:00",timezone:"America/New_York",source:"Fake provider",state:"conflict",conflict:true}]});return Promise.resolve({});};window.calendarActions=[];window.JarvisApi.post=function(path,body){window.calendarActions.push(body.action);if(body.action==="preview")return Promise.resolve({ok:true,data:{proposal:{id:"preview-id",digest:"digest",account:"Fixture account",calendar:"Fixture calendar",notify_guests:false,event:body.event}}});throw Error("Unexpected Calendar write");};document.getElementById("rail-calendar").click();await wait(function(){return document.getElementById("calendar-panel").textContent.indexOf("Fixture meeting")>=0;});o.agenda=document.getElementById("calendar-panel").textContent;document.querySelector("#calendar-panel summary").click();var inputs=document.querySelectorAll("#calendar-panel input"),ta=document.querySelector("#calendar-panel textarea");inputs[0].value="Review";inputs[1].value="2026-11-09T14:00";inputs[2].value="2026-11-09T14:30";inputs[3].value="America/New_York";inputs[4].value="Room 4";inputs[5].value="guest@example.test";ta.value="Fixture description";inputs[6].value="10";inputs[7].checked=false;Array.from(inputs).forEach(function(x){x.dispatchEvent(new Event("input",{bubbles:true}));});Array.from(document.querySelectorAll("#calendar-panel button")).find(function(b){return b.textContent==="Preview event";}).click();await wait(function(){return document.getElementById("calendar-panel").textContent.indexOf("Exact Calendar preview")>=0;});o.preview=document.getElementById("calendar-panel").textContent;o.actions=window.calendarActions;step("complete");}catch(e){o.error=String(e);o.text=document.getElementById("calendar-panel").textContent;p.textContent=JSON.stringify(o);}})();'''

class CalendarBrowser(unittest.TestCase):
    def setUp(self):
        self.temp=temp_home();self.base,home,volumes=self.temp.__enter__();self.view=runtime.RuntimeView(home,self.base,volumes)
        self.srv=server.GuiServer(0,self.base,runtime_view=self.view);self.thread=threading.Thread(target=self.srv.serve_forever,kwargs={"poll_interval":.01},daemon=True);self.thread.start()

    def tearDown(self):
        self.srv.shutdown();self.srv.server_close();self.thread.join(2);self.assertFalse(self.thread.is_alive());self.assertIsNone(self.srv._notification_thread);self.view.close();self.temp.__exit__(None,None,None)

    def test_agenda_and_event_preview_are_visible_without_confirm(self):
        class Handler(server.Handler):
            def do_GET(h):
                if h.path=="/calendar-test":
                    page=(server.STATIC_DIR/"index.html").read_bytes().replace(server.TOKEN_PLACEHOLDER,h.server.token.encode())
                    return h._send(200,page.replace(b"</body>",b'<script src="/calendar-probe.js"></script></body>'),"text/html; charset=utf-8")
                if h.path=="/calendar-probe.js":return h._send(200,PROBE,"text/javascript; charset=utf-8")
                return super().do_GET()
        self.srv.RequestHandlerClass=Handler
        cp=browser_support.run_edge("calendar",[EDGE,"--headless=new","--user-data-dir="+str(Path(self.base)/"edge-profile"),"--no-first-run","--disable-extensions","--disable-background-networking","--disable-sync","--disable-component-update","--no-pings","--window-size=1000,900","--virtual-time-budget=60000","--dump-dom","http://127.0.0.1:%d/calendar-test"%self.srv.server_port])
        found=re.search(r'<pre id="calendar-result">(.*?)</pre>',cp.stdout,re.S);self.assertIsNotNone(found,browser_support.settle(cp,found is not None,"calendar browser"))
        result=json.loads(html.unescape(found.group(1)));self.assertEqual(result.get("phase"),"complete",result)
        self.assertIn("Fixture meeting",result["agenda"]);self.assertIn("overlaps another event",result["agenda"]);self.assertIn("Google will notify guests: No",result["preview"]);self.assertEqual(result["actions"],["preview"])

if __name__=="__main__":unittest.main()
