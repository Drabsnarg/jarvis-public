"""v1.1.28 (D137) Part A item 10: Settings -> Appearance -> "Centerpiece: Sphere | Drabsnarg D (3D)", in real Edge.

1. Everything the sphere does keeps working in D mode: the A109 self-test (node placement, labels on free spots, the
   tree's lines with a particle that stays on the drawn ribbon, hover and keyboard reveal) runs unchanged with
   #centerpiece=d (DModeSelfTest subclasses test_a109_sphere_browser.SphereSelfTest; collapsed, everything expanded,
   and the densest reveal state).
2. The switch (CenterpieceSwitch): the default is Sphere; the Settings radio switches live (no reload) and is saved;
   with the mark drawn, a pointer over every visible part still picks that part (the mark is never picked); Recenter
   goes back to the start view; Edit layout turns on and off; the legend is there; the frame mode is one of the
   sphere's own.
3. The cost (40_TESTS/test_v1128_centerpiece_perf.py measures it in real time).
"""
import html
import json
import os
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import browser_support  # noqa: E402
import test_a109_sphere_browser as a109s  # noqa: E402

PROBE = r'''
(function(){var out={phase:"start"},pre=document.createElement("pre");pre.id="cp-result";
function show(){pre.textContent=JSON.stringify(out);}
function sleep(ms){return new Promise(function(r){setTimeout(r,ms);});}
async function wait(f,label){for(var i=0;i<800;i++){var v;try{v=f();}catch(e){v=false;}if(v)return v;await sleep(25);}throw Error("timeout: "+label);}
function ok(v,m){if(!v)throw Error(m);}
(async function(){document.body.appendChild(pre);window.__noReload="still here";
try{
await wait(function(){return window.JarvisSphere&&window.JarvisSphere.available&&JarvisSphere.visibleIds&&JarvisSphere.visibleIds().length>=6&&document.documentElement.getAttribute("data-sphere-settled")==="1";},"sphere settled");
out.defaultAttr=document.documentElement.getAttribute("data-centerpiece");out.defaultMode=JarvisSphere.stats.centerpiece;
// switch live from Settings -> Appearance
JarvisDrawer("settings");var fold=document.querySelector('details.fold[data-fold="set-appearance"]');fold.open=true;
var radio=document.querySelector('input[name="centerpiece"][value="d"]');ok(radio,"no Drabsnarg D radio");radio.click();
await wait(function(){return JarvisSphere.stats.centerpiece==="d";},"D mode live");
out.liveMode=JarvisSphere.stats.centerpiece;out.noReload=window.__noReload;
try{out.saved=localStorage.getItem("jarvis-centerpiece");}catch(e){out.saved="(storage unavailable)";}
JarvisDrawer(null);await sleep(300);
await wait(function(){return document.documentElement.getAttribute("data-sphere-settled")==="1";},"settled in D");
// every visible part is still picked by a pointer over it (the mark never takes a pick)
var ids=JarvisSphere.visibleIds(),bad=[];ids.forEach(function(id){var p=JarvisSphere.screenOf(id);if(!p)return;var got=JarvisSphere.pickAt(p.x,p.y);if(got!==id)bad.push(id+"->"+got);});
out.picked=ids.length;out.pickMisses=bad;
// Recenter, Edit layout, legend, frame mode
var start=JarvisSphere.view();document.getElementById("sphere-recenter").click();await sleep(1500);var v=JarvisSphere.view();
out.recenter={theta:Math.round(v.theta*1000)/1000,phi:Math.round(v.phi*1000)/1000};
var edit=document.getElementById("sphere-edit");edit.click();await sleep(150);out.editOn=edit.getAttribute("aria-pressed")==="true"&&document.getElementById("sphere").classList.contains("s-editing");
edit.click();await sleep(150);out.editOff=edit.getAttribute("aria-pressed")==="false";
var lg=document.querySelector(".sphere-legend");out.legend=!!(lg&&lg.getBoundingClientRect().height>10);
out.mode=JarvisSphere.stats.mode;
// and back to the sphere, live
JarvisDrawer("settings");document.querySelector('details.fold[data-fold="set-appearance"]').open=true;
document.querySelector('input[name="centerpiece"][value="sphere"]').click();
await wait(function(){return JarvisSphere.stats.centerpiece==="sphere";},"sphere again");out.back=JarvisSphere.stats.centerpiece;
out.phase="complete";}catch(e){out.error=String(e&&e.message||e);}show();})();})();
'''


class DModeSelfTest(a109s.SphereSelfTest):
    """The A109 self-test, unchanged, with the Drabsnarg D drawn (#centerpiece=d)."""

    def edge(self, frag, name, size="1600,1000", selftest=True):
        return super().edge(frag + "&centerpiece=d", "d-" + name, size, selftest)

    def run_page(self, frag, name, size="1600,1000"):
        got = super().run_page(frag, name, size)
        self.assertEqual(got.get("centerpiece"), "d", "the self-test ran with the D drawn")
        return got

    # the D's own subset of the A109 states (collapsed, everything expanded, the densest reveal); the rest stay A109's
    test_collapsed_at_1280 = None
    test_expanded_at_1280 = None
    test_one_big_group_expanded = None
    test_a_malformed_palette_link_is_ignored_safely = None


class CenterpieceSwitch(a109s.SphereSelfTest):
    test_collapsed = test_everything_expanded = test_collapsed_at_1280 = test_expanded_at_1280 = None
    test_one_big_group_expanded = test_hover_and_keyboard_reveal_labels = None
    test_a_malformed_palette_link_is_ignored_safely = None

    def test_switch_live_saved_and_everything_still_works(self):
        srv = self.srv
        base = srv.RequestHandlerClass

        class Handler(base):
            def do_GET(h):
                if h.path == "/busy.js":
                    from jarvis_gui import server
                    return h._send(200, (server.STATIC_DIR / "busy.js").read_bytes() + b"\n" + PROBE.encode("utf-8"),
                                   "text/javascript; charset=utf-8")
                return super().do_GET()
        srv.RequestHandlerClass = Handler
        try:
            url = "http://127.0.0.1:%d/#selftest=1" % srv.server_port  # frames from a timer under virtual time
            args = [a109s.EDGE, "--headless=new", "--user-data-dir=" + os.path.join(self.profiles, "cp-switch"),
                    "--no-first-run", "--disable-extensions", "--disable-background-networking", "--disable-sync",
                    "--disable-component-update", "--no-pings", "--disable-default-apps", "--window-size=1600,1000",
                    "--virtual-time-budget=30000", "--dump-dom", url]
            cp = browser_support.run_edge("v1128-centerpiece", args, self.requests)
        finally:
            srv.RequestHandlerClass = base
        m = re.search(r'<pre id="cp-result">(.*?)</pre>', cp.stdout, re.S)
        self.assertIsNotNone(m, browser_support.settle(cp, m is not None, "v1128 centerpiece"))
        got = json.loads(html.unescape(m.group(1)))
        print("V1128 CENTERPIECE: %s" % json.dumps(got), file=sys.stderr, flush=True)
        self.assertEqual(got.get("phase"), "complete", got)
        self.assertEqual((got["defaultAttr"], got["defaultMode"]), ("sphere", "sphere"), "the default is the sphere")
        self.assertEqual((got["liveMode"], got["noReload"]), ("d", "still here"), "switched live, no reload")
        self.assertEqual(got["saved"], "d", "the choice is saved on this device")
        self.assertGreaterEqual(got["picked"], 6)
        self.assertEqual(got["pickMisses"], [], "with the D drawn, every part is still picked under the pointer")
        self.assertAlmostEqual(got["recenter"]["theta"], 0.18, places=2)
        self.assertAlmostEqual(got["recenter"]["phi"], 1.38, places=2)
        self.assertTrue(got["editOn"] and got["editOff"], got)
        self.assertTrue(got["legend"], got)
        self.assertIn(got["mode"], ("smooth", "low", "still", "paused"))
        self.assertEqual(got["back"], "sphere", "and back to the sphere, live")
        self.assertNotIn("Uncaught", cp.stderr)


if __name__ == "__main__":
    unittest.main()
