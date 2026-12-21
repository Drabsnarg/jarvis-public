"""v1.1.28 (D137) Part A item 2: the close-out rules for every overlay, in real Edge (test-first).

Every overlay (dialog, confirm, command palette, dropdown menu, side drawer, project panel, the dashboard System
Monitor panel, the banner and both toasts) must have: a visible X at its top right that is a keyboard-reachable
<button> with an aria-label; Esc closes the TOP-MOST overlay only; focus returns to the element that opened it; the
scroll position under it is restored; no backdrop is left behind. The page is also SCANNED after each overlay opens:
any visible fixed/absolute element above the page chrome (z-index > 30) that is not part of a declared overlay
([data-overlay]) fails the test, so a new overlay cannot slip in without the rules.

Confirm cards: X, Esc and a click outside are CANCEL, never confirm. Checked on the real send card (approvals.js), the
spam-move switch (agent console, spam-filter) and Gmail Review's Undo buttons, with the page's API answered in the
browser (JarvisApi.get/post replaced by fixtures that record every post): a cancelled confirm posts nothing; only the
explicit button posts. Also CJ's 2026-11-25 bugs: the Send-cards list refreshes by itself (no Refresh click), every
agent console tab is reachable without scrolling at 900 px, and a long task text is not squeezed to one word a line.
"""
import html
import json
import re
import threading
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
import browser_support  # noqa: E402
from engine_support import temp_home  # noqa: E402
from test_a109_sphere_browser import EDGE  # noqa: E402
from jarvis_gui import runtime, server  # noqa: E402

FIXTURE = (Path(__file__).resolve().parent / "v1128_agent_fixture.json").read_text(encoding="utf-8")

PROBE = r'''
(function(){var out={phase:"start",results:{},stray:[]},pre=document.createElement("pre");pre.id="v1128-result";
function show(){pre.textContent=JSON.stringify(out);}
function sleep(ms){return new Promise(function(r){setTimeout(r,ms);});}
async function wait(f,label){for(var i=0;i<600;i++){var v;try{v=f();}catch(e){v=false;}if(v)return v;await sleep(25);}throw Error("timeout: "+(typeof label==="function"?label():label));}
function ok(v,m){if(!v)throw Error(m);}
function vis(e){if(!e||!e.isConnected||e.hidden)return false;var s=getComputedStyle(e);if(s.display==="none"||s.visibility==="hidden"||parseFloat(s.opacity)===0)return false;var r=e.getBoundingClientRect();return r.width>0&&r.height>0;}
// v1.1.30 (D145): "opens" is the page's own state, not paint progress. Under --virtual-time-budget Edge draws frames
// rarely, so a fade-in can sit at opacity 0 for seconds (the toast for up to 4 s of its 4.5 s life: the v1.1.29 D4 failure).
// Shown = in the layout and either visible or animating in (a running CSS animation / transition on it).
function animating(e){try{return e.getAnimations().some(function(a){return a.playState==="running";});}catch(x){return false;}}
function shown(e){if(!e||!e.isConnected||e.hidden)return false;var s=getComputedStyle(e);if(s.display==="none"||s.visibility==="hidden")return false;
  var r=e.getBoundingClientRect();return r.width>0&&r.height>0&&(parseFloat(s.opacity)>0||animating(e));}
function esc(){var t=document.activeElement||document.body;t.dispatchEvent(new KeyboardEvent("keydown",{key:"Escape",bubbles:true,cancelable:true}));}
function desc(e){return e.tagName.toLowerCase()+(e.id?"#"+e.id:"")+(e.className&&typeof e.className==="string"?"."+e.className.trim().split(/\s+/).join("."):"");}
function scrims(){return Array.from(document.querySelectorAll(".g-scrim,.pal-scrim,#scrim")).filter(vis).map(desc);}
// ---- the overlay scan: anything floating above the chrome must belong to a declared overlay, and each declared one has its X
function scan(where){Array.from(document.querySelectorAll("body *")).forEach(function(e){if(!vis(e))return;var s=getComputedStyle(e);
  if(s.position!=="fixed"&&s.position!=="absolute")return;var z=parseInt(s.zIndex,10);if(!(z>30))return;
  if(e.closest("[data-overlay]"))return;var d=desc(e)+" (z "+z+", during "+where+")";if(out.stray.indexOf(d)<0)out.stray.push(d);});
  Array.from(document.querySelectorAll("[data-overlay]")).forEach(function(o){if(!vis(o)||o.getAttribute("data-overlay")==="backdrop")return;
  try{checkX(o);}catch(e){var d=desc(o)+": "+e.message+" (during "+where+")";if(out.stray.indexOf(d)<0)out.stray.push(d);}});}
function xOf(o){return Array.from(o.querySelectorAll("[data-overlay-close]")).filter(function(b){return b.closest("[data-overlay]")===o;})[0];}
function checkX(o){var x=xOf(o);ok(x,"no X button ([data-overlay-close])");ok(x.tagName==="BUTTON","the X is not a button");
  ok(vis(x),"the X is not visible");ok((x.getAttribute("aria-label")||"").trim().length>2,"the X has no aria-label");ok(x.tabIndex>=0,"the X is not keyboard reachable");
  var g=(getComputedStyle(x,"::before").content||"")+(x.textContent||"");ok(/×|✕|x/i.test(g),"the X shows no X");
  var r=o.getBoundingClientRect(),b=x.getBoundingClientRect();ok(b.right>=r.right-72&&b.top<=r.top+72,"the X is not at the top right ("+Math.round(b.left-r.left)+","+Math.round(b.top-r.top)+" in "+Math.round(r.width)+"x"+Math.round(r.height)+")");return x;}
// ---- one overlay's whole contract: open (from a focused opener), X, scan, Esc closes, focus back, no backdrop; again with the X
async function contract(name,opener,openFn,find,opts){opts=opts||{};
  for(var how of ["esc","x"]){opener.focus();ok(document.activeElement===opener,name+": the opener cannot take focus");
    await openFn();var o=await wait(function(){var f=find();return shown(f)&&f;},name+" opens");
    ok(o.hasAttribute("data-overlay"),name+": not declared as an overlay (data-overlay)");checkX(o);scan(name);
    if(how==="esc")esc();else xOf(o).click();
    // v1.1.30 (D145): closed = the overlay gone AND its backdrop gone, polled together. The panel fades out and app.js
    // hides it (and so #scrim) 240 ms later (0 ms with reduced motion); checking the scrim the moment the fade read as
    // 0 caught that window. A backdrop still there after the whole wait is a real leftover and fails as before.
    try{await wait(function(){return !vis(find())&&!scrims().length;},name+" closes on "+how);}
    catch(e){ok(!vis(find()),name+" did not close on "+how);ok(!scrims().length,name+": backdrop left after "+how+": "+scrims().join(","));throw e;}
    if(!opts.passive)ok(document.activeElement===opener,name+": focus did not return to the opener after "+how+" (it is on "+desc(document.activeElement||document.body)+")");}
}
async function check(name,f){out.phase=name;show();try{await f();out.results[name]="ok";}catch(e){out.results[name]=String(e&&e.message||e);}
  try{while(window.UI&&UI.top())UI.top().close();}catch(e){}if(window.JarvisDrawer)JarvisDrawer(null);await sleep(60);show();}
// ---- the page's API answered here: fixtures for the cards, the spam-filter agent and Gmail Review; every post recorded
var posts=[],realGet,realPost,fx={send:{connected:true,cards:[]}};
function card(){return {id:"sc1",state:"pending",agent:"send-card-check",expires:Date.now()/1000+3600,digest:"dg1",
  preview:{subject:"Fixture subject",account:"cj@example.test",to:["someone@example.test"],cc:[],bcc:[],attachments:[],body:"Fixture body."}};}
function mock(){realGet=JarvisApi.get;realPost=JarvisApi.post;
  JarvisApi.get=function(p){
    if(p==="/api/send")return Promise.resolve(JSON.parse(JSON.stringify(fx.send)));
    if(p.indexOf("/api/agents/detail?name=spam-filter")===0)return Promise.resolve(JSON.parse(FIXTURE));
    if(p==="/api/gmail")return Promise.resolve({connected:true,accounts:[{id:"acct1",label:"Fixture Gmail",status:"connected"}],preferences:{scan_limit:10,undo_enabled:true}});
    if(p.indexOf("/api/gmail/history")===0)return Promise.resolve({operations:[{operation_id:"op1",kind:"agent",agent:"spam-filter",op:"move_spam",created:Date.now()/1000,task_id:7,proposal_digest:"pd1",
      results:[{id:"m1",action:"move_spam",status:"moved_spam"},{id:"m2",action:"move_spam",status:"moved_spam"}]}]});
    if(p.indexOf("/api/gmail/proposals")===0)return Promise.resolve({proposals:[]});
    return realGet.apply(this,arguments);};
  JarvisApi.post=function(p,b){posts.push({path:p,body:b});return Promise.resolve({ok:true,status:200,data:{message:"fixture ok",operation:{results:[]},operations:[]}});};}
function posted(f){return posts.filter(f);}
async function cancelsEveryWay(name,trigger,isThePost){
  for(var how of ["esc","x","outside"]){posts.length=0;var before=UI.top();await trigger();
    var c=await wait(function(){var t=UI.top();return t&&t!==before&&/confirm/i.test(t.box.textContent)&&t;},name+": the confirm opens ("+how+")");
    if(how==="esc")esc();else if(how==="x"){var x=xOf(c.box)||c.box.querySelector('[aria-label="Close"]');ok(x,name+": the confirm has no X");x.click();}else c.scrim.click();
    await wait(function(){return UI.top()!==c;},name+": the confirm closes on "+how);await sleep(80);
    ok(!posted(isThePost).length,name+": "+how+" CONFIRMED (a post went out): "+JSON.stringify(posts));}
  posts.length=0;var before2=UI.top();await trigger();
  var c2=await wait(function(){var t=UI.top();return t&&t!==before2&&/confirm/i.test(t.box.textContent)&&t;},name+": the confirm opens (button)");
  var okBtn=Array.from(c2.box.querySelectorAll("button")).filter(function(b){return !b.hasAttribute("data-overlay-close")&&!/^(cancel|close)$/i.test(b.textContent.trim());}).pop();
  okBtn.click();await wait(function(){return posted(isThePost).length;},name+": the explicit button posts");}
function btnByText(root,re){return Array.from(root.querySelectorAll("button")).filter(function(b){return re.test(b.textContent)&&vis(b);})[0];}
function notReady(){var m=[],done={};["UI","JarvisApi","JarvisDrawer"].forEach(function(k){if(!window[k])m.push("window."+k);});if(!document.getElementById("palette-open"))m.push("#palette-open");if(!document.querySelector("#jarvis-menu-slot button"))m.push("#jarvis-menu-slot button");performance.getEntriesByType("resource").forEach(function(e){done[new URL(e.name).pathname]=1;});return "page ready: missing "+JSON.stringify(m)+"; page scripts with no completed fetch "+JSON.stringify(Array.from(document.scripts).map(function(x){return x.getAttribute("src");}).filter(function(x){return x&&!done[x.split("?")[0]];}))+"; readyState "+document.readyState;}
(async function(){document.body.appendChild(pre);
try{
await wait(function(){return window.UI&&window.JarvisApi&&window.JarvisDrawer&&document.getElementById("palette-open")&&document.querySelector("#jarvis-menu-slot button");},notReady);
mock();
out.reduced_motion=!!(window.matchMedia&&matchMedia("(prefers-reduced-motion: reduce)").matches);
var dock=document.createElement("div");dock.id="v1128-openers";dock.style.cssText="position:fixed;left:150px;bottom:40px;z-index:1;display:flex;gap:4px";
["dlg","cfm","toast","ltoast","banner","panel"].forEach(function(k){var b=document.createElement("button");b.type="button";b.id="op-"+k;b.textContent=k;dock.appendChild(b);});
document.body.appendChild(dock);
function q(id){return document.getElementById(id);}
await check("dialog",function(){return contract("dialog",q("op-dlg"),function(){UI.dialog({title:"Fixture dialog",build:function(b){b.appendChild(UI.btn("Inside"));}});},function(){var t=UI.top();return t&&t.box;});});
await check("confirm",function(){return contract("confirm",q("op-cfm"),function(){UI.confirm({title:"Fixture confirm?",text:"x",ok:"Do it"});},function(){var t=UI.top();return t&&t.box;});});
await check("confirm_resolves_false_on_x_esc_outside",async function(){for(var how of ["esc","x","outside"]){var p=UI.confirm({title:"Q?",text:"q",ok:"Yes"}),t=await wait(function(){return UI.top();},"confirm");
  if(how==="esc")esc();else if(how==="x")(xOf(t.box)||t.box.querySelector('[aria-label="Close"]')).click();else t.scrim.click();ok((await p)===false,how+" did not cancel");}});
await check("palette",function(){return contract("palette",q("palette-open"),function(){q("palette-open").click();},function(){return document.querySelector(".pal");});});
await check("menu",function(){var b=document.querySelector("#jarvis-menu-slot button");return contract("menu",b,function(){b.click();},function(){return document.querySelector(".g-menu");});});
await check("drawer",function(){var b=q("rail-agents");return contract("drawer",b,function(){b.click();},function(){return q("drawer");});});
await check("project_panel",function(){return contract("project panel",q("op-panel"),function(){if(window.JarvisPanel)JarvisPanel.open("Fixture panel",function(b){b.textContent="fixture";});},function(){return q("panel");});});
await check("system_monitor_panel",function(){var b=q("dashboard-monitor-tab");return contract("System Monitor panel",b,function(){b.click();},function(){return q("dashboard-monitor");});});
// v1.1.29 fix round: each opening gets its own text. app.js keeps a DISMISSED text hidden until the text changes (D137),
// so re-showing the same text after Esc stayed hidden; the old check passed only when the page's 30 s refresh redrew
// the snapshot's own banner inside the 15 s wait (70_LOGS/v1129b_overlay_banner.md). That rule is checked on its own below.
var bannerN=0;
await check("banner",function(){return contract("banner",q("op-banner"),function(){if(window.JarvisBanner)JarvisBanner.show("Fixture banner "+(++bannerN)+": the engine is paused.");},function(){return q("banner");},{passive:true});});
await check("banner_dismissed_text_stays_hidden",async function(){var b=q("banner");JarvisBanner.show("Fixture banner D: dismissed once.");
  await wait(function(){return vis(b);},"banner D opens");xOf(b).click();await wait(function(){return !vis(b);},"banner D closes");
  JarvisBanner.show("Fixture banner D: dismissed once.");await sleep(300);ok(!vis(b),"a dismissed text came back");
  JarvisBanner.show("Fixture banner E: a new text.");await wait(function(){return vis(b)&&b.getAttribute("data-text")==="Fixture banner E: a new text.";},"a new text shows");
  xOf(b).click();await wait(function(){return !vis(b);},"banner E closes");});
await check("glass_toast",function(){return contract("glass toast",q("op-toast"),function(){UI.toast("Fixture toast");},function(){return q("g-toast");},{passive:true});});
await check("legacy_toast",function(){return contract("legacy toast",q("op-ltoast"),function(){if(window.JarvisToast)JarvisToast("Fixture legacy toast");},function(){return q("toast");},{passive:true});});
await check("esc_closes_only_the_top_most",async function(){q("rail-agents").click();await wait(function(){return vis(q("drawer"));},"drawer");
  var inner=btnByText(q("drawer"),/New agent|Set up research helper/);inner.focus();UI.dialog({title:"On top"});await wait(function(){return UI.top();},"dialog");
  esc();await wait(function(){return !UI.top();},"dialog closes");ok(vis(q("drawer")),"Esc closed the drawer under the dialog too");ok(document.activeElement===inner,"focus did not return inside the drawer");
  esc();await wait(function(){return !vis(q("drawer"));},"second Esc closes the drawer");});
await check("scroll_restores",async function(){q("rail-settings").click();await wait(function(){return vis(q("drawer"));},"drawer");var d=q("drawer");
  Array.from(d.querySelectorAll("details.fold")).forEach(function(x){x.open=true;});await sleep(100);d.scrollTop=d.scrollHeight;await sleep(50);var top=d.scrollTop;ok(top>100,"the drawer does not scroll ("+top+")");
  var deep=Array.from(d.querySelectorAll("button,select")).filter(function(b){var r=b.getBoundingClientRect();return vis(b)&&r.top>0&&r.bottom<innerHeight;}).pop();deep.focus();UI.dialog({title:"Scroll fixture"});
  await wait(function(){return UI.top();},"dialog");d.scrollTop=0;esc();await wait(function(){return !UI.top();},"closes");await sleep(50);
  ok(Math.abs(d.scrollTop-top)<=2,"the drawer scroll was not restored ("+d.scrollTop+" vs "+top+")");ok(document.activeElement===deep,"focus did not return");});
// ---- confirm cards: X / Esc / outside = cancel
await check("send_card_cancels",async function(){fx.send={connected:true,cards:[card()]};q("rail-agents").click();
  var b=await wait(function(){return btnByText(q("send-cards"),/Send this exact message/);},"the send card shows");
  await cancelsEveryWay("send card",function(){btnByText(q("send-cards"),/Send this exact message/).click();},function(p){return p.path==="/api/send"&&p.body&&p.body.action==="confirm";});});
await check("send_cards_refresh_by_themselves",async function(){fx.send={connected:true,cards:[]};q("rail-agents").click();
  await wait(function(){return /No send cards/.test(q("send-cards").textContent);},"empty list");fx.send={connected:true,cards:[card()]};
  await wait(function(){return btnByText(q("send-cards"),/Send this exact message/);},"the new card appears with no Refresh click");});
await check("spam_move_switch_cancels",async function(){JarvisAgentConsole.open("spam-filter");var dlg=await wait(function(){var t=UI.top();return t&&t.box.querySelector('[role="tab"]')&&t;},"console");
  var save=null;for(var t of Array.from(dlg.box.querySelectorAll('[role="tab"]'))){t.click();await sleep(40);save=btnByText(dlg.box,/Save Gmail safety/);if(save)break;}ok(save,"no Save Gmail safety button");
  function sw(){return Array.from(dlg.box.querySelectorAll('input[type="checkbox"]')).filter(function(c){return /Move high-confidence spam/.test(c.parentNode.textContent);})[0];}ok(sw(),"no spam-move switch");
  await cancelsEveryWay("spam-move switch",function(){sw().checked=true;btnByText(dlg.box,/Save Gmail safety/).click();},function(p){return p.body&&p.body.action==="grant";});
  ok(posted(function(p){return p.body&&p.body.action==="grant"&&p.body.scope.ops.indexOf("move_spam")>=0;}).length,"the confirmed save did not turn move_spam on");
  await wait(function(){return sw()&&btnByText(dlg.box,/Save Gmail safety/);},"the console shows again");sw().checked=true;btnByText(dlg.box,/Save Gmail safety/).click();
  await wait(function(){var t=UI.top();return t&&t!==dlg&&t;},"confirm");esc();await wait(function(){return UI.top()===dlg;},"closed");ok(sw().checked===false,"a cancelled confirm left the switch ticked");});
await check("spam_safety_save_without_switch_change_needs_no_confirm",async function(){JarvisAgentConsole.open("spam-filter");var dlg=await wait(function(){var t=UI.top();return t&&t.box.querySelector('[role="tab"]')&&t;},"console");
  var save=null;for(var t of Array.from(dlg.box.querySelectorAll('[role="tab"]'))){t.click();await sleep(40);save=btnByText(dlg.box,/Save Gmail safety/);if(save)break;}posts.length=0;save.click();
  await wait(function(){return posted(function(p){return p.body&&p.body.action==="grant";}).length;},"saved at once");ok(UI.top()===dlg,"a confirm opened although the switch did not change");});
// v1.1.42 design review L4 (D169, replaces D137's confirm card): one Undo rule, Undo acts at once with no confirm
await check("gmail_undo_acts_at_once",async function(){q("rail-gmail").click();var b=await wait(function(){return btnByText(q("drawer"),/Undo this message/);},"Gmail Review history");
  var isUndo=function(p){return p.path==="/api/gmail"&&p.body&&/^undo/.test(p.body.action);};
  for(var re of [/Undo this message/,/Undo the whole batch/,/Undo this whole run/]){posts.length=0;var before=UI.top();
    var u=await wait(function(){return btnByText(q("drawer"),re);},"the "+re+" button");u.click();
    await wait(function(){return posted(isUndo).length;},re+" posts at once");ok(UI.top()===before,re+" opened a confirm");
    // design review r2 L-r2-2: a second press sends nothing (the buttons stay disabled after the answer)
    await sleep(80);ok(u.disabled,re+" stayed pressable");u.click();await sleep(80);ok(posted(isUndo).length===1,re+" posted twice");
    Array.from(q("drawer").querySelectorAll("button")).forEach(function(b){b.disabled=false;});}});
// ---- CJ's bugs
await check("long_task_text_is_not_one_word_a_line",async function(){JarvisAgentConsole.open("spam-filter");var dlg=await wait(function(){var t=UI.top();return t&&t.box.querySelector('[role="tab"]')&&t;},"console");
  btnByText(dlg.box,/^Tasks$/).click();var s=await wait(function(){return Array.from(dlg.box.querySelectorAll(".g-list .g-grow")).filter(function(x){return /Filter spam from my inbox/.test(x.textContent);})[0];},"task row");
  ok(s.getBoundingClientRect().width>=220,"the task text is squeezed to "+Math.round(s.getBoundingClientRect().width)+" px");});
await check("every_agent_tab_reachable",async function(){JarvisAgentConsole.open("spam-filter");var dlg=await wait(function(){var t=UI.top();return t&&t.box.querySelector('[role="tab"]')&&t;},"console");
  var r=dlg.box.getBoundingClientRect(),hidden=Array.from(dlg.box.querySelectorAll('[role="tab"]')).filter(function(t){var b=t.getBoundingClientRect();var clip=t.closest(".g-tabs").getBoundingClientRect();
    return b.width===0||b.left<clip.left-1||b.right>clip.right+1||b.left<r.left||b.right>r.right;}).map(function(t){return t.textContent;});ok(!hidden.length,"tabs cut off at "+innerWidth+" px: "+hidden.join(", "));});
await check("drawer_head_is_opaque",async function(){q("rail-agents").click();await wait(function(){return vis(q("drawer"));},"drawer");
  var h=q("drawer").querySelector(".drawer-head"),cs=getComputedStyle(h),m=/rgba?\(([^)]+)\)/.exec(cs.backgroundColor),a=m?m[1].split(",").map(Number):[];
  ok(m&&(a.length<4||a[3]===1),"the sticky drawer head is see-through: "+cs.backgroundColor);ok(!cs.backdropFilter||cs.backdropFilter==="none","the drawer head still blurs what scrolls under it");});
await check("card_decision_says_what_was_accepted",async function(){JarvisAgentConsole.open("spam-filter");var dlg=await wait(function(){var t=UI.top();return t&&t.box.querySelector('[role="tab"]')&&t;},"console");
  btnByText(dlg.box,/^Activity$/).click();var row=await wait(function(){return Array.from(dlg.box.querySelectorAll(".g-list .g-grow")).filter(function(x){return /accepted/i.test(x.textContent);})[0];},"activity row");
  ok(/You accepted spam-filter's proposal: “Unsubscribe from the fixture newsletter”/.test(row.textContent),"unclear wording: "+row.textContent);
  ok(!/agent card accepted/.test(row.textContent),"still the raw code: "+row.textContent);});
out.stray.length&&(out.results.overlay_scan="undeclared or unclosable overlays: "+out.stray.join(" | "));if(!out.stray.length)out.results.overlay_scan="ok";
out.phase="complete";}catch(e){out.error=String(e&&e.message||e);}show();})();})();
'''


class OverlayCloseOut(unittest.TestCase):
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

    def run_probe(self, width, height, motion=None):
        """motion: None = the page takes prefers-reduced-motion from Windows (it changes, e.g. a remote session turns
        animations off); "reduce" / "no-reduce" force it, so each close-out run is the same whatever the PC's setting
        (v1.1.30, D145: 70_LOGS/v1130a_overlay_cause.md)."""
        probe = PROBE.replace("JSON.parse(FIXTURE)", "JSON.parse(" + json.dumps(FIXTURE) + ")")
        motion_flag = {None: [], "reduce": ["--force-prefers-reduced-motion"],
                       "no-reduce": ["--force-prefers-no-reduced-motion"]}[motion]

        class Handler(server.Handler):
            def do_GET(h):
                if h.path == "/v1128-test":
                    page = (server.STATIC_DIR / "index.html").read_bytes().replace(server.TOKEN_PLACEHOLDER, h.server.token.encode())
                    return h._send(200, page, "text/html; charset=utf-8")
                if h.path == "/busy.js":
                    return h._send(200, (server.STATIC_DIR / "busy.js").read_bytes() + b"\n" + probe.encode("utf-8"),
                                   "text/javascript; charset=utf-8")
                return super().do_GET()
        self.srv.RequestHandlerClass = Handler
        cp = browser_support.run_edge("v1128-overlays-%d" % width, [
            EDGE, "--headless=new", "--user-data-dir=" + str(Path(self.base) / ("edge-profile-%d" % width)), "--no-first-run",
            "--disable-extensions", "--disable-background-networking", "--disable-sync", "--disable-component-update",
            "--no-pings", "--window-size=%d,%d" % (width, height), "--virtual-time-budget=180000", "--dump-dom"]
            + motion_flag + ["http://127.0.0.1:%d/v1128-test" % self.srv.server_port])
        found = re.search(r'<pre id="v1128-result">(.*?)</pre>', cp.stdout, re.S)
        self.assertIsNotNone(found, browser_support.settle(cp, found is not None, "v1128 overlays"))
        result = json.loads(html.unescape(found.group(1)))
        print("V1128 OVERLAYS %d%s: %s" % (width, " " + motion if motion else "", json.dumps(result)), file=sys.stderr, flush=True)
        return result

    def close_out_at_1280(self, motion):
        result = self.run_probe(1280, 900, motion)
        self.assertEqual(result.get("phase"), "complete", result)
        self.assertEqual(result.get("reduced_motion"), motion == "reduce", "the forced motion mode did not reach the page")
        failed = {k: v for k, v in result["results"].items() if v != "ok"}
        self.assertEqual(failed, {}, json.dumps(failed, indent=1))
        self.assertGreaterEqual(len(result["results"]), 24, "every check ran (v1.1.29 fix round: + banner_dismissed_text_stays_hidden)")

    def test_every_overlay_follows_the_close_out_rules_at_1280(self):
        self.close_out_at_1280("no-reduce")

    def test_every_overlay_follows_the_close_out_rules_at_1280_reduced_motion(self):
        # v1.1.30 (D145): with Windows animations off (a remote session does this) the panel closes on a 0 ms timer and
        # the toast has no fade; the same close-out rules hold
        self.close_out_at_1280("reduce")

    def test_tabs_and_task_text_at_900(self):
        result = self.run_probe(900, 800)
        self.assertEqual(result.get("phase"), "complete", result)
        for k in ("every_agent_tab_reachable", "long_task_text_is_not_one_word_a_line"):
            self.assertEqual(result["results"].get(k), "ok", result["results"].get(k))


if __name__ == "__main__":
    unittest.main()
