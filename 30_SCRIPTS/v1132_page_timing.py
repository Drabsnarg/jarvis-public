"""v1.1.32 (D146) speed baseline: every dashboard page and every agent page timed in a real browser, read-only.

Headless Edge on the real GPU (--use-angle=d3d11, as 30_SCRIPTS/v1128_ui_shots.py), driven through the DevTools protocol
with the standard-library client of v1128_ui_shots. Nothing is clicked that changes anything: pages are opened through
the dashboard's own openers (window.JarvisDrawer(name), window.JarvisAgentConsole.open("agent:<name>")) and only GET
requests happen (the page's own).

Per page and run:
  shell_ms    the panel (side tab or agent dialog) is on screen
  content_ms  the panel shows content beyond its title and no "Loading" text
  loaded_ms   content shown AND every request the page started since the open has finished (300 ms quiet)
  requests    each request started in the window: url, client time, server time (DevTools: headers received minus
              request sent), bytes on the wire, status
  long_tasks  main-thread tasks over 50 ms in the window (count, total ms, worst ms)
COLD = a new browser context (empty cache) loading the dashboard with the page in the address (#drawer=x or
#node=agent:x&overlay=1), timed from navigation start. WARM = the page opened in an already loaded dashboard, timed
from the open call. Model calls: /api/calls is read before and after the whole run (a page open must make none).

Usage: python -B 30_SCRIPTS/v1132_page_timing.py --base http://127.0.0.1:8765 --runs 3 --out 70_LOGS/x.json
       [--only drawer:agents,agent:inbox-watcher] [--mode cold,warm]
"""
import argparse
import json
import os
import shutil
import statistics
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import v1128_ui_shots as cdp  # noqa: E402

DRAWERS = ["chat", "situation", "gmail", "calendar", "search", "research", "files", "automation", "backup", "notify",
           "board", "agents", "settings", "health", "monitor"]

INSTRUMENT = r"""
(function () {
  if (window.__jt) return;
  var J = window.__jt = { reqs: [], long: [], graph: null, t0: 0, sel: null, rec: null };
  var of = window.fetch;
  window.fetch = function (input, init) {
    var url = typeof input === "string" ? input : (input && input.url) || "";
    var rec = { url: url, method: (init && init.method) || "GET", start: performance.now(), end: null, status: null, bytes: null };
    J.reqs.push(rec);
    return of.apply(this, arguments).then(function (r) {
      rec.status = r.status; rec.headers = performance.now();
      r.clone().arrayBuffer().then(function (b) { rec.bytes = b.byteLength; rec.end = performance.now(); },
                                   function () { rec.end = performance.now(); });
      return r;
    }, function (e) { rec.end = performance.now(); rec.error = String(e); throw e; });
  };
  try {
    new PerformanceObserver(function (l) { l.getEntries().forEach(function (e) { J.long.push([e.startTime, e.duration]); }); })
      .observe({ type: "longtask", buffered: true });
  } catch (e) {}
  document.addEventListener("jarvis:graph", function () { if (J.graph === null) J.graph = performance.now(); });
  function panel(sel) {
    if (sel === "dialog") { var d = document.querySelectorAll(".g-dialog"); return d.length ? d[d.length - 1] : null; }
    if (sel === "home") return document.body;
    var p = document.getElementById("drawer");
    return p && !p.hidden ? p : null;
  }
  function visible(p) { if (!p) return false; var r = p.getBoundingClientRect(); return r.width > 0 && r.height > 0; }
  J.watch = function (t0, sel, quietMs, maxMs) {
    J.t0 = t0; J.sel = sel;
    var R = J.rec = { shell: null, content: null, loaded: null, timeout: false, done: false };
    var quietSince = null;
    (function tick() {
      var now = performance.now(), p = panel(sel);
      if (R.shell === null && visible(p)) R.shell = now;
      var text = p ? (p.innerText || "") : "";
      var group = sel === "home" ? null : (sel === "dialog" ? p : document.querySelector('.drawer-group:not([hidden])'));
      var gtext = group ? (group.innerText || "") : text;
      var loading = /Loading/.test(gtext);
      var filled = sel === "home" ? J.graph !== null : (gtext.replace(/\s+/g, " ").trim().length > 40 && !loading);
      if (R.content === null && R.shell !== null && filled) R.content = now;
      var pending = J.reqs.some(function (r) { return r.start >= t0 && r.end === null; });
      if (R.content !== null && !pending) { if (quietSince === null) quietSince = now; } else quietSince = null;
      if (quietSince !== null && now - quietSince >= quietMs) {
        var ends = J.reqs.filter(function (r) { return r.start >= t0 && r.end !== null; }).map(function (r) { return r.end; });
        R.loaded = Math.max.apply(null, [R.content].concat(ends)); R.done = true; return;
      }
      if (now - t0 > maxMs) { R.timeout = true; R.done = true; return; }
      setTimeout(tick, 15);
    })();
  };
  J.result = function () {
    var t0 = J.t0, R = J.rec;
    function rel(x) { return x === null ? null : Math.round((x - t0) * 10) / 10; }
    var lt = J.long.filter(function (l) { return l[0] >= t0 && (R.loaded === null || l[0] <= R.loaded); });
    return { shell_ms: rel(R.shell), content_ms: rel(R.content), loaded_ms: rel(R.loaded), timeout: R.timeout,
             long_tasks: { count: lt.length, total_ms: Math.round(lt.reduce(function (a, l) { return a + l[1]; }, 0)),
                           worst_ms: Math.round(lt.reduce(function (a, l) { return Math.max(a, l[1]); }, 0)) },
             reqs: J.reqs.filter(function (r) { return r.start >= t0 && (R.loaded === null || r.start <= R.loaded); })
               .map(function (r) { return { url: r.url, method: r.method, start: rel(r.start), client_ms: r.end === null ? null : Math.round(r.end - r.start),
                                            status: r.status, bytes: r.bytes }; }) };
  };
})();
"""


class Page(cdp.WS):
    """The v1128 client, keeping DevTools events instead of dropping them."""

    def __init__(self, url):
        super().__init__(url)
        self.events = []

    def call(self, method, **params):
        self.n += 1
        mid = self.n
        self.send({"id": mid, "method": method, "params": params})
        while True:
            m = self.recv()
            if m.get("id") == mid:
                if "error" in m:
                    raise RuntimeError("%s: %s" % (method, m["error"]))
                return m.get("result", {})
            if "method" in m:
                self.events.append(m)

    def server_times(self):
        """requestId -> url, server ms (headers received minus request sent), bytes on the wire."""
        out = {}
        for e in self.events:
            p = e.get("params", {})
            rid = p.get("requestId")
            if e["method"] == "Network.requestWillBeSent":
                out.setdefault(rid, {})["url"] = p["request"]["url"]
            elif e["method"] == "Network.responseReceived":
                t = p["response"].get("timing") or {}
                if t:
                    hs = t.get("receiveHeadersStart", -1)
                    hs = hs if hs and hs > 0 else t.get("receiveHeadersEnd", 0)
                    out.setdefault(rid, {})["server_ms"] = round(hs - t.get("sendEnd", 0), 1)
            elif e["method"] == "Network.loadingFinished":
                out.setdefault(rid, {})["wire_bytes"] = p.get("encodedDataLength")
        return out


def get_json(base, path):
    return json.loads(urllib.request.urlopen(base + path, timeout=60).read())


def wait_done(page, max_s):
    end = time.time() + max_s
    while time.time() < end:
        if cdp.evaluate(page, "window.__jt && window.__jt.rec && window.__jt.rec.done") is True:
            return True
        time.sleep(0.2)
    return False


def attach_server_times(res, page):
    st = page.server_times()
    by_url = {}
    for v in st.values():
        if "url" in v and "server_ms" in v:
            by_url.setdefault(v["url"].split("#")[0], []).append(v)
    for r in res["reqs"]:
        cands = [v for k, v in by_url.items() if k.endswith(r["url"]) or r["url"].endswith(k)]
        flat = [v for c in cands for v in c]
        if flat:
            v = flat.pop(0)
            r["server_ms"], r["wire_bytes"] = v.get("server_ms"), v.get("wire_bytes")
            for c in cands:
                if v in c:
                    c.remove(v)
    return res


def page_url(base, kind, name):
    if kind == "home":
        return base + "/"
    if kind == "drawer":
        return base + "/#drawer=" + name
    return base + "/#node=agent:" + name + "&overlay=1"


def cold_run(browser, port, base, kind, name, max_s):
    ctx = browser.call("Target.createBrowserContext")["browserContextId"]
    tid = browser.call("Target.createTarget", url="about:blank", browserContextId=ctx)["targetId"]
    try:
        page = Page("ws://127.0.0.1:%d/devtools/page/%s" % (port, tid))
        page.call("Network.enable")
        page.call("Network.setCacheDisabled", cacheDisabled=False)
        page.call("Page.enable")
        sel = "home" if kind == "home" else ("drawer" if kind == "drawer" else "dialog")
        page.call("Page.addScriptToEvaluateOnNewDocument",
                  source=INSTRUMENT + "\nwindow.__jt.watch(0, %s, 300, %d);" % (json.dumps(sel), max_s * 1000))
        page.call("Page.navigate", url=page_url(base, kind, name))
        ok = wait_done(page, max_s + 5)
        res = cdp.evaluate(page, "window.__jt.result()") if ok else {"timeout": True}
        nav = cdp.evaluate(page, "(function(){var n=performance.getEntriesByType('navigation')[0];var p=performance.getEntriesByName('first-contentful-paint')[0];"
                                 "return {html_ttfb:n?Math.round(n.responseStart):null,dcl:n?Math.round(n.domContentLoadedEventEnd):null,load:n?Math.round(n.loadEventEnd):null,fcp:p?Math.round(p.startTime):null};})()")
        res["nav"] = nav
        res = attach_server_times(res, page) if ok else res
        page.s.close()
        return res
    finally:
        browser.call("Target.closeTarget", targetId=tid)
        browser.call("Target.disposeBrowserContext", browserContextId=ctx)


def warm_session(browser, port, base, max_s):
    ctx = browser.call("Target.createBrowserContext")["browserContextId"]
    tid = browser.call("Target.createTarget", url="about:blank", browserContextId=ctx)["targetId"]
    page = Page("ws://127.0.0.1:%d/devtools/page/%s" % (port, tid))
    page.call("Network.enable")
    page.call("Page.enable")
    page.call("Page.addScriptToEvaluateOnNewDocument", source=INSTRUMENT + "\nwindow.__jt.watch(0, 'home', 300, %d);" % (max_s * 1000))
    page.call("Page.navigate", url=base + "/")
    wait_done(page, max_s + 5)
    time.sleep(2.0)
    return ctx, tid, page


def warm_open(page, kind, name, max_s):
    page.events.clear()
    sel = "drawer" if kind == "drawer" else "dialog"
    opener = ("window.JarvisDrawer(%s)" % json.dumps(name) if kind == "drawer"
              else "window.JarvisAgentConsole.open(%s)" % json.dumps("agent:" + name))
    cdp.evaluate(page, "(function(){var t=performance.now();window.__jt.watch(t,%s,300,%d);%s;return t;})()"
                 % (json.dumps(sel), max_s * 1000, opener))
    ok = wait_done(page, max_s + 5)
    res = cdp.evaluate(page, "window.__jt.result()") if ok else {"timeout": True}
    res = attach_server_times(res, page) if ok else res
    closer = "window.JarvisDrawer(null)" if kind == "drawer" else "(function(){var t=window.UI&&window.UI.top();if(t)t.close();})()"
    cdp.evaluate(page, closer)
    time.sleep(1.0)
    return res


def summarize(runs):
    def col(k):
        v = [r.get(k) for r in runs if isinstance(r.get(k), (int, float))]
        return {"min": min(v), "median": statistics.median(v), "max": max(v)} if v else None
    return {"shell_ms": col("shell_ms"), "content_ms": col("content_ms"), "loaded_ms": col("loaded_ms"),
            "timeouts": sum(1 for r in runs if r.get("timeout"))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8765")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", default="")
    ap.add_argument("--mode", default="cold,warm")
    ap.add_argument("--max-s", type=int, default=60)
    ap.add_argument("--port", type=int, default=9400 + os.getpid() % 300)
    a = ap.parse_args()
    agents = [x["name"] for x in get_json(a.base, "/api/agents/list").get("agents", []) if not x.get("broken")]
    pages = [("home", "")] + [("drawer", d) for d in DRAWERS] + [("agent", n) for n in agents]
    if a.only:
        want = set(a.only.split(","))
        pages = [p for p in pages if "%s:%s" % p in want or p[0] in want]
    calls_before = get_json(a.base, "/api/calls")
    profile = tempfile.mkdtemp(prefix="v1132-edge-", dir=str(HERE.parent / "70_LOGS" / "v1132_scratch"))
    proc, _ = cdp.start_edge(a.port, profile)
    out = {"base": a.base, "started": time.strftime("%Y-%m-%d %H:%M:%S %z"), "agents": agents, "pages": {}}
    try:
        ver = json.loads(urllib.request.urlopen("http://127.0.0.1:%d/json/version" % a.port, timeout=5).read())
        out["browser"] = ver.get("Browser")
        browser = Page(ver["webSocketDebuggerUrl"])
        modes = a.mode.split(",")
        if "cold" in modes:
            for kind, name in pages:
                key = "%s:%s" % (kind, name)
                runs = []
                for i in range(a.runs):
                    r = cold_run(browser, a.port, a.base, kind, name, a.max_s)
                    runs.append(r)
                    print("COLD %-28s run %d shell %s content %s loaded %s reqs %d" % (
                        key, i + 1, r.get("shell_ms"), r.get("content_ms"), r.get("loaded_ms"), len(r.get("reqs", []))), flush=True)
                out["pages"].setdefault(key, {})["cold"] = {"runs": runs, "summary": summarize(runs)}
        if "warm" in modes:
            ctx, tid, page = warm_session(browser, a.port, a.base, a.max_s)
            gl = cdp.evaluate(page, "(function(){try{var c=document.createElement('canvas').getContext('webgl');var e=c.getExtension('WEBGL_debug_renderer_info');return c.getParameter(e.UNMASKED_RENDERER_WEBGL);}catch(x){return String(x);}})()")
            out["renderer"] = gl
            print("RENDERER", gl, flush=True)
            for kind, name in pages:
                if kind == "home":
                    continue
                key = "%s:%s" % (kind, name)
                runs = []
                for i in range(a.runs):
                    r = warm_open(page, kind, name, a.max_s)
                    runs.append(r)
                    print("WARM %-28s run %d shell %s content %s loaded %s reqs %d" % (
                        key, i + 1, r.get("shell_ms"), r.get("content_ms"), r.get("loaded_ms"), len(r.get("reqs", []))), flush=True)
                out["pages"].setdefault(key, {})["warm"] = {"runs": runs, "summary": summarize(runs)}
            page.s.close()
            browser.call("Target.closeTarget", targetId=tid)
            browser.call("Target.disposeBrowserContext", browserContextId=ctx)
    finally:
        proc.kill()
        time.sleep(1.0)
        shutil.rmtree(profile, ignore_errors=True)
    calls_after = get_json(a.base, "/api/calls")
    out["calls_today_before"] = len(calls_before.get("today", []) or [])
    out["calls_today_after"] = len(calls_after.get("today", []) or [])
    out["recent_before"] = [c.get("id") or c.get("ts") for c in (calls_before.get("recent") or [])][:50]
    out["recent_after"] = [c.get("id") or c.get("ts") for c in (calls_after.get("recent") or [])][:50]
    out["finished"] = time.strftime("%Y-%m-%d %H:%M:%S %z")
    Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("WROTE", a.out)


if __name__ == "__main__":
    main()
