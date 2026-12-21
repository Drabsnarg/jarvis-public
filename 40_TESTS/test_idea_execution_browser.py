"""Edge workflow from a captured idea into stage/evidence/contact/task tracking."""
import html,json,re,threading,unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"20_SRC"))
import browser_support
from engine_support import temp_home
from test_a109_sphere_browser import EDGE
from jarvis_engine import capture,contacts,personal_tasks
from jarvis_gui import runtime,server

PROBE=r'''(async function(){var o={phase:"start"},p=document.createElement("pre");p.id="idea-result";document.body.appendChild(p);function step(s){o.phase=s;p.textContent=JSON.stringify(o);}async function wait(f){for(var i=0;i<300;i++){if(f())return;await new Promise(function(r){setTimeout(r,25);});}throw Error("timeout "+o.phase);}try{var originalPost=window.JarvisApi.post;window.ideaUpdateResponse=null;window.JarvisApi.post=function(path,b){return originalPost(path,b).then(function(r){if(path==="/api/idea-path"&&b.action==="update")window.ideaUpdateResponse=r;return r;});};document.getElementById("rail-situation").click();await wait(function(){return document.querySelectorAll("#capture-recent article").length>0;});var track=Array.from(document.querySelectorAll("#capture-recent button")).find(function(b){return b.textContent==="Track in Idea to Execution";});if(!track)throw Error("captured idea tracking action unavailable");track.click();await wait(function(){return document.getElementById("idea-execution-list").textContent.indexOf("Captured fixture idea")>=0&&document.querySelectorAll("#idea-execution-list article").length>0;});var row=document.querySelector("#idea-execution-list article"),sels=row.querySelectorAll("select"),areas=row.querySelectorAll("textarea");sels[0].value="researching";sels[1].value=(await fetch("/api/contacts").then(function(r){return r.json();})).items[0].id;sels[2].value=(await fetch("/api/personal-tasks?view=all").then(function(r){return r.json();})).tasks[0].id;areas[0].value="Users repeat setup";areas[1].value="Save support time";areas[2].value="Three customer interviews planned";areas[3].value="Interview before building";areas[6].value="Ask three customers";Array.from(row.querySelectorAll("button")).find(function(b){return b.textContent==="Save idea details";}).click();var saved,seen=false;for(var j=0;j<80;j++){saved=await fetch("/api/idea-path").then(function(r){return r.json();});o.polls=j+1;if(saved.items[0].next_action==="Ask three customers"){seen=true;break;}await new Promise(function(r){setTimeout(r,25);});}o.items=saved.items;o.response=window.ideaUpdateResponse;if(!seen)throw Error("saved idea not visible after "+o.polls+" polls; update response="+JSON.stringify(window.ideaUpdateResponse));step("complete");}catch(e){o.error=String(e);o.text=document.getElementById("idea-execution-list").textContent;p.textContent=JSON.stringify(o);}})();'''

class IdeaExecutionBrowser(unittest.TestCase):
    def setUp(self):
        self.temp=temp_home();self.base,self.home,self.volumes=self.temp.__enter__();self.view=runtime.RuntimeView(self.home,self.base,self.volumes)
        with self.view._store().connect() as c:
            self.person=contacts.add(c,{"name":"Fixture Contact","organization":"Fixture Co","notes":"","last_interaction":None,"follow_up":None})["contact"]
            self.task=personal_tasks.create(c,{"title":"Fixture idea task"})
            capture.add(c,{"content":"Captured fixture idea","category":"idea","source":"situation","contact_id":self.person["id"]})
        self.srv=server.GuiServer(0,self.base,runtime_view=self.view);self.thread=threading.Thread(target=self.srv.serve_forever,kwargs={"poll_interval":.01},daemon=True);self.thread.start()
    def tearDown(self):
        self.srv.shutdown();self.srv.server_close();self.thread.join(2);self.assertFalse(self.thread.is_alive());self.assertIsNone(self.srv._notification_thread);self.view.close();self.temp.__exit__(None,None,None)
    def test_capture_to_measured_fields_and_existing_links(self):
        class Handler(server.Handler):
            def do_GET(h):
                if h.path=="/idea-test":
                    page=(server.STATIC_DIR/"index.html").read_bytes().replace(server.TOKEN_PLACEHOLDER,h.server.token.encode())
                    return h._send(200,page.replace(b"</body>",b'<script src="/idea-probe.js"></script></body>'),"text/html; charset=utf-8")
                if h.path=="/idea-probe.js":return h._send(200,PROBE,"text/javascript; charset=utf-8")
                return super().do_GET()
        self.srv.RequestHandlerClass=Handler
        cp=browser_support.run_edge("idea-execution",[EDGE,"--headless=new","--user-data-dir="+str(Path(self.base)/"edge-profile"),"--no-first-run","--disable-extensions","--disable-background-networking","--disable-sync","--disable-component-update","--no-pings","--window-size=1000,900","--virtual-time-budget=60000","--dump-dom","http://127.0.0.1:%d/idea-test"%self.srv.server_port])
        found=re.search(r'<pre id="idea-result">(.*?)</pre>',cp.stdout,re.S);self.assertIsNotNone(found,browser_support.settle(cp,found is not None,"idea execution browser"))
        result=json.loads(html.unescape(found.group(1)));self.assertEqual(result.get("phase"),"complete",result);item=result["items"][0]
        def field(name,actual,expected):self.assertEqual(actual,expected,"idea field %s after the save (polls=%s): %s"%(name,result.get("polls"),result))
        field("stage",item["stage"],"researching");field("problem",item["problem"],"Users repeat setup");field("expected_value",item["expected_value"],"Save support time");field("evidence",item["evidence"],"Three customer interviews planned");field("next_action",item["next_action"],"Ask three customers");field("contact_id",item["contact_id"],self.person["id"]);field("task_id",item["task_id"],self.task["id"]);field("stage_history[0].to_stage (newest journal entry)",item["stage_history"][0]["to_stage"],"researching")

if __name__=="__main__":unittest.main()
