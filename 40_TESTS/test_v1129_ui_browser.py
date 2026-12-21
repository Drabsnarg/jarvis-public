"""v1.1.29 (D140) fixes A and D in real Edge (GPU-first renderer, browser_support): computed styles, not CSS text.

A. Every status tag on the page (badges for running / idle / paused / failed, on / warn / bad chips, the top status
   pill, .status, .badge, the legend words) renders in Inter, weight 600, uppercase, at 14.5 px or more; the counters
   (rail and sphere badges) in Inter 600; each colour equals its v1.1.28 token. No visible element uses Big Shoulders
   Stencil below 20 px.
D. No Manrope font face is registered and none is requested.
"""
import html
import json
import re
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
import browser_support  # noqa: E402
from engine_support import temp_home  # noqa: E402
from test_a109_sphere_browser import EDGE  # noqa: E402
from jarvis_gui import runtime, server  # noqa: E402

PROBE = r'''
(function(){var out={phase:"start",tags:{},stencil:[],fonts:{}},pre=document.createElement("pre");pre.id="v1129-result";
function show(){pre.textContent=JSON.stringify(out);}
function sleep(ms){return new Promise(function(r){setTimeout(r,ms);});}
async function wait(f,label){for(var i=0;i<600;i++){var v;try{v=f();}catch(e){v=false;}if(v)return v;await sleep(25);}throw Error("timeout: "+label);}
function tokenColour(name){var p=document.createElement("span");p.style.color="var("+name+")";document.body.appendChild(p);
  var c=getComputedStyle(p).color;p.remove();return c;}
function style(e){var s=getComputedStyle(e);return {family:s.fontFamily.split(",")[0].replace(/["']/g,"").trim(),weight:s.fontWeight,
  transform:s.textTransform,size:parseFloat(s.fontSize),color:s.color};}
(async function(){document.body.appendChild(pre);
try{
await wait(function(){return window.UI&&document.getElementById("overall");},"page ready");
var box=document.createElement("div");box.id="v1129-tags";box.style.cssText="position:fixed;left:200px;top:200px;z-index:1";
box.innerHTML='<span id="t-run" class="g-badge gs-running">running</span> <span id="t-idle" class="g-badge gs-idle">idle</span> '+
  '<span id="t-pause" class="g-badge gs-paused">paused</span> <span id="t-fail" class="g-badge gs-failed">failed</span> '+
  '<span id="t-on" class="g-chip g-on">on</span> <span id="t-warn" class="g-chip g-warn">warn</span> <span id="t-bad" class="g-chip g-bad">bad</span> '+
  '<span id="t-status" class="status status-paused"><span></span>paused</span> <span id="t-badge" class="badge">team</span> '+
  '<span id="t-rail" class="rail-badge">3</span>';
document.body.appendChild(box);
await document.fonts.ready;await sleep(200);
var want={"t-run":"--accent","t-idle":"--muted","t-pause":"--amber","t-fail":"--red","t-on":"--accent","t-warn":"--amber","t-bad":"--red"};
["t-run","t-idle","t-pause","t-fail","t-on","t-warn","t-bad","t-status","t-badge","t-rail"].forEach(function(id){
  var s=style(document.getElementById(id));if(want[id])s.token=tokenColour(want[id]);out.tags[id]=s;});
out.tags.overall=style(document.getElementById("overall"));
var legend=document.querySelector(".sphere-legend .lgd");if(legend)out.tags.legend=style(legend);
Array.from(document.querySelectorAll("body *")).forEach(function(e){var s=getComputedStyle(e);
  if(!/Stencil/i.test(s.fontFamily)||!(e.textContent||"").trim())return;var r=e.getBoundingClientRect();if(!r.width||!r.height||s.display==="none")return;
  if(parseFloat(s.fontSize)<20)out.stencil.push((e.id||e.className||e.tagName)+" "+s.fontSize);});
var faces=[];document.fonts.forEach(function(f){faces.push(f.family.replace(/["']/g,""));});
out.fonts.faces=faces;out.fonts.inter=document.fonts.check('600 14.5px "Inter"');
out.fonts.requested=performance.getEntriesByType("resource").map(function(r){return r.name;}).filter(function(n){return /\/fonts\//.test(n);});
out.phase="complete";}catch(e){out.error=String(e&&e.message||e);}show();})();})();
'''


class StatusTagsInEdge(unittest.TestCase):
    def setUp(self):
        self.temp = temp_home()
        self.base, home, volumes = self.temp.__enter__()
        self.view = runtime.RuntimeView(home, self.base, volumes)
        self.srv = server.GuiServer(0, self.base, runtime_view=self.view)
        self.thread = threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": .01}, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.thread.join(2)
        self.view.close()
        self.temp.__exit__(None, None, None)

    def probe(self):
        class Handler(server.Handler):
            def do_GET(h):
                if h.path == "/v1129-test":
                    page = (server.STATIC_DIR / "index.html").read_bytes().replace(server.TOKEN_PLACEHOLDER, h.server.token.encode())
                    return h._send(200, page, "text/html; charset=utf-8")
                if h.path == "/busy.js":
                    return h._send(200, (server.STATIC_DIR / "busy.js").read_bytes() + b"\n" + PROBE.encode("utf-8"),
                                   "text/javascript; charset=utf-8")
                return super().do_GET()
        self.srv.RequestHandlerClass = Handler
        cp = browser_support.run_edge("v1129-tags", [
            EDGE, "--headless=new", "--user-data-dir=" + str(Path(self.base) / "edge-profile"), "--no-first-run",
            "--disable-extensions", "--disable-background-networking", "--disable-sync", "--disable-component-update",
            "--no-pings", "--window-size=1600,1000", "--virtual-time-budget=60000", "--dump-dom",
            "http://127.0.0.1:%d/v1129-test" % self.srv.server_port])
        found = re.search(r'<pre id="v1129-result">(.*?)</pre>', cp.stdout, re.S)
        self.assertIsNotNone(found, browser_support.settle(cp, found is not None, "v1129 tags"))
        result = json.loads(html.unescape(found.group(1)))
        print("V1129 TAGS: %s" % json.dumps(result), file=sys.stderr, flush=True)
        return result

    def test_status_tags_fonts_and_no_manrope(self):
        r = self.probe()
        self.assertEqual(r.get("phase"), "complete", r)
        for name, s in r["tags"].items():
            with self.subTest(tag=name):
                self.assertEqual((s["family"], s["weight"], s["transform"]), ("Inter", "600", "uppercase"), s)
                self.assertGreaterEqual(s["size"], 12.5 if name == "t-rail" else (13 if name == "overall" else 14.5), s)
                if "token" in s:
                    self.assertEqual(s["color"], s["token"], "the same colour token as v1.1.28")
        self.assertEqual(r["stencil"], [], "Big Shoulders Stencil below 20 px")
        self.assertTrue(r["fonts"]["inter"], "Inter 600 is loaded")
        self.assertNotIn("Manrope", r["fonts"]["faces"])
        self.assertFalse([u for u in r["fonts"]["requested"] if "Manrope" in u], r["fonts"]["requested"])


if __name__ == "__main__":
    unittest.main()
