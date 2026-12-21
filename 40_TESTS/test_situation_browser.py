"""Edge workflow for Morning/Now/Evening in The Situation using a disposable local database."""
import html,json,re,threading,unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"20_SRC"))
import browser_support
from engine_support import temp_home
from test_a109_sphere_browser import EDGE
from jarvis_engine import capture,commitments,notifications,personal_tasks
from jarvis_gui import runtime,server

PROBE=r'''(async function(){var o={phase:"start"},p=document.createElement("pre");p.id="situation-result";document.body.appendChild(p);
function step(s){o.phase=s;p.textContent=JSON.stringify(o);}async function wait(f){for(var i=0;i<400;i++){if(f())return;await new Promise(function(r){setTimeout(r,25);});}throw Error("timeout "+o.phase);}
try{document.getElementById("rail-situation").click();await wait(function(){return document.getElementById("useful-now").textContent.indexOf("Today and overdue")>=0;});
o.morning=document.getElementById("useful-now").textContent;step("now");document.querySelector('[data-situation-view="now"]').click();await wait(function(){return document.getElementById("useful-now").textContent.indexOf("Ranked actionable items")>=0;});o.now=document.getElementById("situation-next").textContent+document.getElementById("useful-now").textContent;
step("evening");document.querySelector('[data-situation-view="evening"]').click();await wait(function(){return document.getElementById("useful-now").textContent.indexOf("Tomorrow preview")>=0;});o.evening=document.getElementById("useful-now").textContent;step("weekly");document.querySelector('[data-situation-view="weekly"]').click();await wait(function(){return document.getElementById("useful-now").textContent.indexOf("System and backup problems")>=0;});o.weekly=document.getElementById("useful-now").textContent;var generated=await window.JarvisApi.post("/api/weekly-reality",{action:"generate",values:{}});if(!generated.ok)throw Error("weekly save failed");o.savedCount=generated.data.history.length;var schedule=await window.JarvisApi.post("/api/weekly-reality",{action:"settings",values:{enabled:true,weekday:2,time:"08:30"}});if(!schedule.ok)throw Error("weekly schedule save failed");o.settings=(await fetch("/api/weekly-reality").then(function(r){return r.json();})).settings;
var status=await fetch("/api/situation").then(function(r){return r.json();});o.sources=status.sources;
o.railLabelPx=parseFloat(getComputedStyle(document.querySelector(".rail-label")).fontSize);o.railWidth=document.querySelector(".rail").getBoundingClientRect().width;
o.railButtonHeight=document.getElementById("rail-situation").getBoundingClientRect().height;
step("complete");}catch(e){o.error=String(e);o.debug={expanded:document.getElementById("rail-situation").getAttribute("aria-expanded"),drawerHidden:document.getElementById("drawer").hidden,groupHidden:document.querySelector('[data-group="situation"]').hidden,text:document.getElementById("useful-now").textContent};o.api=await fetch("/api/situation").then(function(r){return r.json();});p.textContent=JSON.stringify(o);}})();'''

class SituationBrowser(unittest.TestCase):
    def setUp(self):
        self.temp=temp_home();self.base,home,volumes=self.temp.__enter__();self.view=runtime.RuntimeView(home,self.base,volumes)
        self.srv=server.GuiServer(0,self.base,runtime_view=self.view);self.thread=threading.Thread(target=self.srv.serve_forever,kwargs={"poll_interval":.01},daemon=True);self.thread.start()

    def tearDown(self):
        self.srv.shutdown();self.srv.server_close();self.thread.join(2);self.assertFalse(self.thread.is_alive());self.assertIsNone(self.srv._notification_thread);self.view.close();self.temp.__exit__(None,None,None)

    def test_day_views_render_source_data_and_explanations(self):
        self.view.gmail_connections=lambda:{"connected":True,"accounts":[{"status":"connected","label":"Fixture mailbox"}]}
        self.view._brief_gmail=lambda stamp:{"state":"connected","fetched_at":stamp,"accounts":[{"id":"a"*32,"label":"Gmail account 1","state":"connected"}],
            "important_unread":[{"id":"m1","subject":"Important fixture mail","sender":"Avery","received":stamp,"account":"Gmail account 1","fetched_at":stamp,"kind":"fact"}],
            "needs_reply":[{"id":"m2","subject":"Please reply fixture?","sender":"Blair","received":stamp,"account":"Gmail account 1","fetched_at":stamp,"kind":"suggestion","reason":"asks a question"}]}
        self.view._gmail_scan_jobs["fixture"]={"status":"complete","scanned":5,"total":10,"updated":1}
        with self.view._store().connect() as conn:
            dt=__import__("datetime");now=dt.datetime.now(dt.timezone.utc);due=(now+dt.timedelta(hours=2)).isoformat().replace("+00:00","Z")
            personal_tasks.create(conn,{"title":"Situation browser task","due_utc":due})
            done=personal_tasks.create(conn,{"title":"Situation completed fixture"});conn.execute("UPDATE personal_task SET status='completed',updated_at=?,active_dedupe=NULL WHERE id=?",(now.isoformat().replace("+00:00","Z"),done["id"]))
            past=(now-dt.timedelta(days=1)).isoformat().replace("+00:00","Z");future=(now+dt.timedelta(days=2)).isoformat().replace("+00:00","Z")
            commitments.add(conn,{"text":"Situation overdue promise","direction":"owed","owner":"CJ","contact":"","source":"dashboard","due_at":past,"next_followup":past})
            commitments.add(conn,{"text":"Situation waiting response","direction":"waiting","owner":"Fixture contact","contact":"Fixture contact","source":"gmail","due_at":None,"next_followup":future})
            idea=capture.add(conn,{"content":"Situation weekly idea","category":"idea","source":"situation"});capture.update(conn,idea["id"],{"status":"done"})
            notifications.emit(conn,priority="high",category="connector",source="gmail",source_key="fake-status",
                title="Gmail status needs review",explanation="Connection state is available for review.")
        class Handler(server.Handler):
            def do_GET(h):
                if h.path=="/situation-test":
                    page=(server.STATIC_DIR/"index.html").read_bytes().replace(server.TOKEN_PLACEHOLDER,h.server.token.encode())
                    page=browser_support.preload_scripts(page,("/ui.js","/shell.js","/filters.js","/app.js","/useful-now.js",
                                                               "/personal-tasks.js","/contacts.js","/commitments.js","/capture.js",
                                                               "/notifications.js","/situation-probe.js"))
                    return h._send(200,page.replace(b"</body>",b'<script src="/situation-probe.js"></script></body>'),"text/html; charset=utf-8")
                if h.path=="/situation-probe.js":return h._send(200,PROBE,"text/javascript; charset=utf-8")
                return super().do_GET()
        self.srv.RequestHandlerClass=Handler
        cp=browser_support.run_edge("situation",[EDGE,"--headless=new","--user-data-dir="+str(Path(self.base)/"edge-profile"),"--no-first-run","--disable-extensions","--disable-background-networking","--disable-sync","--disable-component-update","--no-pings","--window-size=1000,900","--virtual-time-budget=60000","--dump-dom","http://127.0.0.1:%d/situation-test"%self.srv.server_port])
        found=re.search(r'<pre id="situation-result">(.*?)</pre>',cp.stdout,re.S);self.assertIsNotNone(found,browser_support.settle(cp,found is not None,"situation browser"))
        result=json.loads(html.unescape(found.group(1)));self.assertEqual(result.get("phase"),"complete",result)
        self.assertIn("Situation browser task",result["morning"]);self.assertIn("Daily Gmail brief",result["morning"]);self.assertIn("Important fixture mail",result["morning"]);self.assertIn("Please reply fixture?",result["morning"]);self.assertIn("Gmail · complete · 5 reviewed",result["morning"])
        self.assertIn("NEXT MOVE",result["now"]);self.assertIn("Situation browser task",result["now"]);self.assertIn("Tomorrow preview",result["evening"])
        self.assertIn("Situation completed fixture",result["weekly"]);self.assertIn("Situation overdue promise",result["weekly"]);self.assertIn("Situation waiting response",result["weekly"]);self.assertIn("Situation weekly idea",result["weekly"]);self.assertEqual(result["savedCount"],1);self.assertTrue(result["settings"]["enabled"]);self.assertEqual(result["settings"]["time"],"08:30")
        self.assertIn("gmail",result["sources"]);self.assertIn("calendar",result["sources"]);self.assertNotIn("Situation browser task",cp.stderr)
        self.assertGreaterEqual(result["railLabelPx"],14);self.assertGreaterEqual(result["railWidth"],108)
        self.assertGreaterEqual(result["railButtonHeight"],44)


if __name__=="__main__":unittest.main()
