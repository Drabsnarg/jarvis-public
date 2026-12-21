"""v1.1.40 (D166): the Control Center page in a real browser: an area turned off is stored, shown and logged."""
import json, re, sys, threading, time, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
import browser_support
from engine_support import temp_home
from test_a109_sphere_browser import EDGE
from jarvis_engine import autonomy, freedoms
from jarvis_gui import runtime, server

SCRIPTS = ("/ui.js", "/shell.js", "/filters.js", "/app.js", "/control-center.js")
LONG_TO = "a.very.long.trusted.address.that.never.breaks.by.itself@example.com"
LONG_SUBJECT = "Subject" + "x" * 90
PROBE = r'''(async function(){var o={phase:"start"},p=document.createElement("pre");p.id="acc-result";document.body.appendChild(p);
function step(s){o.phase=s;p.textContent=JSON.stringify(o);}
async function wait(f){for(var i=0;i<400;i++){if(f())return;await new Promise(function(r){setTimeout(r,25);});}throw Error("timeout "+o.phase);}
function btn(root,text){return Array.prototype.find.call(root.querySelectorAll("button"),function(b){return b.textContent===text;});}
function confirmBtn(){return document.querySelector(".g-btn-confirm");}
// v1.1.42 design review M3 (D169): every button of the Control Center is inside the drawer, without scrolling sideways
function outside(){var d=document.getElementById("drawer").getBoundingClientRect();
  return Array.prototype.filter.call(box.querySelectorAll("button"),function(b){var r=b.getBoundingClientRect();
    return r.width>0&&(r.right>d.right+1||r.left<d.left-1||r.right>innerWidth);}).map(function(b){return b.textContent+"@"+Math.round(b.getBoundingClientRect().right);});}
var box=document.getElementById("control-center-panel");
try{o.width=innerWidth;document.getElementById("rail-settings").click();
var fold=document.querySelector('details[data-fold="set-control-center"]');fold.open=true;
await wait(function(){return box.querySelectorAll("table tr").length>=7;});step("loaded");
o.stopClass=btn(box,"Stop everything").className;o.startClass=btn(box,"Start again").className;
// M3 (first: turning Mail off or Stop everything stops a held email) with a held trusted-list email (long unbroken address and subject): Undo and every button stay in view
var ff=box.querySelector('details[data-fold="set-new-freedoms"]');ff.open=true;
await wait(function(){return btn(box,"Undo")&&btn(box,"Turn on");});step("freedoms");
o.outside=outside();
// design review r2 M-new-3: the same check with the drawer as narrow as on a 390 px phone (362 px; Edge headless stops at ~496)
var dr=document.getElementById("drawer");dr.style.left="14px";dr.style.width="auto";dr.style.right=(innerWidth-376)+"px";await new Promise(function(r){setTimeout(r,100);});
o.drawer362=Math.round(dr.getBoundingClientRect().width);o.outside362=outside();dr.style.left="";dr.style.width="";dr.style.right="";o.undoFirst=btn(box,"Undo").closest("td")===btn(box,"Undo").closest("tr").firstChild;
// L3: Turn on a freedom asks first; Cancel changes nothing
btn(box,"Turn on").click();await wait(confirmBtn);o.turnOnAsks=true;
Array.prototype.find.call(document.querySelectorAll(".g-dialog button"),function(b){return b.textContent==="Cancel";}).click();
await wait(function(){return !confirmBtn();});
var row=Array.prototype.find.call(box.querySelectorAll("table tr"),function(r){return r.firstChild.firstChild&&r.firstChild.firstChild.textContent==="Mail";});
o.before=row.children[1].textContent;row.querySelector("button").click();
await wait(function(){return box.textContent.indexOf("Mail is now off.")>=0;});
row=Array.prototype.find.call(box.querySelectorAll("table tr"),function(r){return r.firstChild.firstChild&&r.firstChild.firstChild.textContent==="Mail";});
o.after=row.children[1].textContent;o.history=box.textContent.indexOf("area=mail,from=on,to=off")>=0;o.locked=box.textContent.indexOf("Deleting forever")>=0;
// M1: Stop everything is red and asks with the app's own red confirm (not window.confirm)
window.confirm=function(){o.nativeConfirm=true;return true;};
btn(box,"Stop everything").click();await wait(confirmBtn);step("stop-confirm");
o.confirmDanger=confirmBtn().classList.contains("g-btn-danger");o.confirmText=confirmBtn().textContent;
confirmBtn().click();
await wait(function(){var n=box.querySelector(".acc-note");return n&&n.textContent.indexOf("Stop")>=0;});o.stop=box.querySelector(".acc-note").textContent;
step("complete");}catch(e){o.error=String(e);o.text=box.textContent.slice(0,400);p.textContent=JSON.stringify(o);}})();'''


class ControlCenterBrowser(unittest.TestCase):
    def setUp(self):
        self.fx = temp_home(); self.base, self.home, self.volumes = self.fx.__enter__()
        self.view = runtime.RuntimeView(self.home, self.base, self.volumes)
        self.srv = server.GuiServer(0, self.base, runtime_view=self.view)
        self.thread = threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": .01}, daemon=True); self.thread.start()

    def tearDown(self):
        self.srv.shutdown(); self.srv.server_close(); self.thread.join(2); self.view.close(); self.fx.__exit__(None, None, None)

    def run_probe(self, size):
        with self.view._store().connect() as c:  # a held trusted-list email (the core is not running, so it stays held)
            c.execute("INSERT INTO trusted_hold (created, release_at, agent, task_id, account, to_addr, subject, body, state, state_ts) "
                      "VALUES (?,?,?,?,?,?,?,?, 'held', ?)", ("2026-12-15T10:00:00Z", time.time() + 3600, "helper", None, "cj@example.com",
                                                            LONG_TO, LONG_SUBJECT, "Body " + "y" * 200, "2026-12-15T10:00:00Z"))
            c.commit()
        class Handler(server.Handler):
            def do_GET(h):
                if h.path == "/acc-test":
                    page = (server.STATIC_DIR / "index.html").read_bytes().replace(server.TOKEN_PLACEHOLDER, h.server.token.encode())
                    page = browser_support.retain_scripts(page, SCRIPTS)
                    page = browser_support.preload_scripts(page, SCRIPTS + ("/acc-probe.js",))
                    return h._send(200, page.replace(b"</body>", b'<script src="/acc-probe.js"></script></body>'), "text/html; charset=utf-8")
                if h.path == "/acc-probe.js":
                    return h._send(200, PROBE, "text/javascript; charset=utf-8")
                return super().do_GET()
        requests = browser_support.Requests(); self.srv.RequestHandlerClass = browser_support.recording(Handler, requests)
        cp = browser_support.run_edge("control-center", [EDGE, "--headless=new", "--user-data-dir=" + str(Path(self.base) / "edge-profile"),
              "--no-first-run", "--disable-extensions", "--disable-background-networking", "--disable-sync", "--disable-component-update",
              "--no-pings", "--window-size=" + size, "--virtual-time-budget=60000", "--dump-dom",
              "http://127.0.0.1:%d/acc-test" % self.srv.server_port], requests=requests)
        found = re.search(r'<pre id="acc-result">(.*?)</pre>', cp.stdout, re.S)
        self.assertIsNotNone(found, browser_support.settle(cp, found is not None, "control center browser"))
        result = json.loads(__import__("html").unescape(found.group(1)))
        self.assertEqual(result.get("phase"), "complete", result)
        self.assertEqual((result["before"], result["after"], result["history"], result["locked"]), ("On", "Off", True, True))
        self.assertTrue(result["stop"].startswith("Stopped."), result["stop"])  # audit r1 HIGH 1: Stop really asks to pause all
        # v1.1.42 design review M1/M3/L3 (D169)
        self.assertIn("g-btn-danger", result["stopClass"]); self.assertIn("g-btn-primary", result["startClass"])
        self.assertTrue(result["confirmDanger"], result); self.assertEqual(result["confirmText"], "Stop everything")
        self.assertNotIn("nativeConfirm", result)
        self.assertEqual(result["outside"], [], result); self.assertEqual(result["outside362"], [], result); self.assertEqual(result["drawer362"], 362, result); self.assertTrue(result["undoFirst"], result)
        self.assertTrue(result["turnOnAsks"], result)
        self.assertIn(("/api/runtime/pause", "200"), requests.all())
        with self.view._store().connect() as c:
            self.assertEqual(autonomy.levels(c)["mail"], "off")
            self.assertFalse(freedoms.settings(c)["switches"]["trusted_send"])  # the cancelled Turn on changed nothing
        return result

    def test_turn_mail_off_pc(self):
        self.run_probe("1280,900")

    def test_turn_mail_off_phone(self):
        self.assertLessEqual(self.run_probe("390,844")["width"], 500)  # Edge headless stops at about 496 px


if __name__ == "__main__":
    unittest.main()
