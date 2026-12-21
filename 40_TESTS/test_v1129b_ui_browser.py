"""v1.1.29 fix round (D141 item 3) in real Edge (GPU-first renderer, browser_support): computed colours, not CSS text.

The labels on the red (failed) fill: the rail counter, the sphere's failed badge and the critical alert badge, in the
light and the dark theme. In the light theme the label is white; in both themes text vs fill is at least 4.5:1 (WCAG AA,
normal text). The Send button's label on Tally is unchanged in both themes. RED on 67c8948 (light: 3.87:1).
"""
import html
import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import browser_support  # noqa: E402
from test_a109_sphere_browser import EDGE  # noqa: E402
import test_v1129_ui_browser as ub  # noqa: E402  (module import: its TestCase is not collected twice)
from jarvis_gui import server  # noqa: E402

PROBE = r'''
(function(){var out={phase:"start",themes:{}},pre=document.createElement("pre");pre.id="v1129b-result";
function show(){pre.textContent=JSON.stringify(out);}
function sleep(ms){return new Promise(function(r){setTimeout(r,ms);});}
async function wait(f,label){for(var i=0;i<600;i++){var v;try{v=f();}catch(e){v=false;}if(v)return v;await sleep(25);}throw Error("timeout: "+label);}
(async function(){document.body.appendChild(pre);
try{
await wait(function(){return window.UI&&document.getElementById("overall");},"page ready");
var box=document.createElement("div");box.style.cssText="position:fixed;left:240px;top:240px;z-index:1";
box.innerHTML='<span id="b-rail" class="rail-badge">3</span> <span id="b-sphere" class="s-badge sb-failed" style="position:static">2</span> '+
  '<span id="b-crit" class="badge badge-critical">Urgent</span> <button id="b-send" class="g-btn g-btn-send" type="button">Send</button>';
document.body.appendChild(box);await document.fonts.ready;
for(const theme of ["light","dark"]){document.documentElement.setAttribute("data-theme",theme);await sleep(150);
  var row={};["b-rail","b-sphere","b-crit","b-send"].forEach(function(id){var s=getComputedStyle(document.getElementById(id));
    row[id]={color:s.color,background:s.backgroundColor};});out.themes[theme]=row;}
out.phase="complete";}catch(e){out.error=String(e&&e.message||e);}show();})();})();
'''


def rgb(text):
    v = [float(x) for x in re.findall(r"[\d.]+", text)[:3]]
    return tuple(v)


def luminance(c):
    def ch(x):
        x /= 255.0
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(x) for x in c)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(a, b):
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


class RedFillLabelsInEdge(unittest.TestCase):
    setUp = ub.StatusTagsInEdge.setUp  # the same scratch home, runtime view and GUI server
    tearDown = ub.StatusTagsInEdge.tearDown

    def probe(self):
        class Handler(server.Handler):
            def do_GET(h):
                if h.path == "/v1129b-test":
                    page = (server.STATIC_DIR / "index.html").read_bytes().replace(server.TOKEN_PLACEHOLDER, h.server.token.encode())
                    return h._send(200, page, "text/html; charset=utf-8")
                if h.path == "/busy.js":
                    return h._send(200, (server.STATIC_DIR / "busy.js").read_bytes() + b"\n" + PROBE.encode("utf-8"),
                                   "text/javascript; charset=utf-8")
                return super().do_GET()
        self.srv.RequestHandlerClass = Handler
        cp = browser_support.run_edge("v1129b-redfill", [
            EDGE, "--headless=new", "--user-data-dir=" + str(Path(self.base) / "edge-profile"), "--no-first-run",
            "--disable-extensions", "--disable-background-networking", "--disable-sync", "--disable-component-update",
            "--no-pings", "--window-size=1600,1000", "--virtual-time-budget=60000", "--dump-dom",
            "http://127.0.0.1:%d/v1129b-test" % self.srv.server_port])
        found = re.search(r'<pre id="v1129b-result">(.*?)</pre>', cp.stdout, re.S)
        self.assertIsNotNone(found, browser_support.settle(cp, found is not None, "v1129b red fill"))
        result = json.loads(html.unescape(found.group(1)))
        print("V1129B RED FILL: %s" % json.dumps(result), file=sys.stderr, flush=True)
        return result

    def test_labels_on_the_red_fill_pass_in_both_themes(self):  # RED: light 3.87:1, dark text
        r = self.probe()
        self.assertEqual(r.get("phase"), "complete", r)
        for theme, row in r["themes"].items():
            for ident, s in row.items():
                with self.subTest(theme=theme, badge=ident):
                    self.assertGreaterEqual(ratio(rgb(s["color"]), rgb(s["background"])), 4.5, s)
        for ident in ("b-rail", "b-sphere", "b-crit"):
            self.assertEqual(rgb(r["themes"]["light"][ident]["color"]), (255.0, 255.0, 255.0), ident)
            self.assertEqual(rgb(r["themes"]["light"][ident]["background"]), (216.0, 58.0, 32.0), "the fill is unchanged")
        self.assertEqual(rgb(r["themes"]["light"]["b-send"]["color"]), (11.0, 26.0, 24.0), "Send's label unchanged")


if __name__ == "__main__":
    unittest.main()
