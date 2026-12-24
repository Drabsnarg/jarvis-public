"""v1.1.28 (D137) Part A item 10: the cost of each centerpiece, measured in real time on the GPU (not virtual time).

The A109 sphere fixture server (test_a109_sphere_browser.SphereSelfTest's seeded graph) is opened in headless Edge with
the renderer browser_support selects (GPU first, D3D11; the selection is printed), driven through the DevTools protocol
(30_SCRIPTS/v1128_ui_shots.py's standard-library client). For each centerpiece, alternating sphere, d, sphere, d:
  ACTIVE window: the page is kept busy (a resize every 300 ms keeps the frame loop at full speed, as CJ's dragging does);
                 frames drawn, mean frame time (the sphere's own stats.frameMs), triangles and draw calls per frame;
  IDLE window:   nothing happens, counted from IDLE_MS + 2 s after the last kick; frames drawn (LOW_FPS or still).
Both windows also sample Edge's CPU (every process Edge started, psutil) and the GPU's utilisation (nvidia-smi, the
whole card: CJ uses the PC meanwhile, so it is reported, not asserted). The numbers are printed (V1128 PERF) and,
with JARVIS_V1128_PERF_OUT set, written there as JSON. D must not be heavier: no more idle frames than the sphere,
and frame time and Edge CPU within the measurement's noise of the sphere's. On GitHub's shared computer (slow, no
graphics card) both must still come up and the idle frames still count, but frame time and CPU are not judged.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[0] / "30_SCRIPTS"))
sys.path.insert(0, str(HERE.parents[0] / "20_SRC"))
import browser_support  # noqa: E402
import test_a109_sphere_browser as a109s  # noqa: E402
import v1128_ui_shots as cdp  # noqa: E402
import psutil  # noqa: E402  (vendored in 20_SRC)

ACTIVE_S, IDLE_S = 8.0, 8.0
READY_S = 120.0  # GitHub's computer draws in software and can need more than 30 s; a page that never comes up still fails
SHARED_PC = os.environ.get("GITHUB_ACTIONS") == "true"


def gpu_util():
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=5).stdout.strip().splitlines()
        return float(out[0]) if out else None
    except Exception:
        return None


def tree(pid):
    try:
        p = psutil.Process(pid)
        return [p] + p.children(recursive=True)
    except psutil.Error:
        return []


def cpu_seconds(procs):
    total = 0.0
    for p in procs:
        try:
            t = p.cpu_times()
            total += t.user + t.system
        except psutil.Error:
            pass
    return total


class CenterpieceCost(a109s.SphereSelfTest):
    test_collapsed = test_everything_expanded = test_collapsed_at_1280 = test_expanded_at_1280 = None
    test_one_big_group_expanded = test_hover_and_keyboard_reveal_labels = None
    test_a_malformed_palette_link_is_ignored_safely = None

    def measure(self, ws, proc, mode):
        self.n = getattr(self, "n", 0) + 1  # a new URL each run: a hash-only change would not load the page again
        ws.call("Page.navigate", url="http://127.0.0.1:%d/?run=%d#centerpiece=%s" % (self.srv.server_port, self.n, mode))
        t0 = time.monotonic()
        while time.monotonic() - t0 < READY_S:
            ready = cdp.evaluate(ws, "!!(window.JarvisSphere&&JarvisSphere.stats&&JarvisSphere.stats.centerpiece===%s&&"
                                     "JarvisSphere.visibleIds&&JarvisSphere.visibleIds().length>=6)" % json.dumps(mode), False)
            if ready is True:
                break
            time.sleep(0.25)
        took = time.monotonic() - t0
        print("V1128 READY %s after %.1f s: %s" % (mode, took, ready), file=sys.stderr, flush=True)
        if ready is not True:
            state = cdp.evaluate(ws, "JSON.stringify({ready:document.readyState,stats:window.JarvisSphere&&JarvisSphere.stats,"
                                     "ids:window.JarvisSphere&&JarvisSphere.visibleIds&&JarvisSphere.visibleIds().length})", False)
            self.fail("the sphere page did not come up in %s mode within %d s: %r, page %s" % (mode, READY_S, ready, state))
        time.sleep(3.0)  # first frames, fonts, the graph
        out = {"mode": mode}
        for window, busy, secs in (("active", True, ACTIVE_S), ("idle", False, IDLE_S)):
            if not busy:  # the frame loop stays at full speed for core.IDLE_MS after the last kick: count after it
                idle_ms = cdp.evaluate(ws, "window.JarvisSphereCore.IDLE_MS", False) or 6000
                time.sleep(idle_ms / 1000.0 + 2.0)
            procs = tree(proc.pid)
            f0 = cdp.evaluate(ws, "JarvisSphere.stats.frames", False)
            c0, w0, gpu = cpu_seconds(procs), time.monotonic(), []
            if busy:
                cdp.evaluate(ws, "window.__kick=setInterval(function(){window.dispatchEvent(new Event('resize'));},300);1", False)
            while time.monotonic() - w0 < secs:
                g = gpu_util()
                if g is not None:
                    gpu.append(g)
                time.sleep(1.0)
            if busy:
                cdp.evaluate(ws, "clearInterval(window.__kick);1", False)
            el = time.monotonic() - w0
            s = cdp.evaluate(ws, "JSON.stringify(JarvisSphere.stats)", False)
            stats = json.loads(s)
            out[window] = {"seconds": round(el, 2), "frames": stats["frames"] - f0, "fps": round((stats["frames"] - f0) / el, 1),
                           "frame_ms": stats["frameMs"], "triangles": stats.get("triangles"), "calls": stats.get("calls"),
                           "mode_at_end": stats["mode"], "edge_cpu_pct": round(100.0 * (cpu_seconds(procs) - c0) / el, 1),
                           "gpu_util_pct_mean": round(sum(gpu) / len(gpu), 1) if gpu else None,
                           "gpu_util_pct_max": max(gpu) if gpu else None}
        return out

    def test_the_d_is_not_heavier_than_the_sphere(self):
        r = browser_support.renderer()
        print("EDGE RENDERER (v1128 perf): %s" % r.describe(), file=sys.stderr, flush=True)
        profile = tempfile.mkdtemp(prefix="jx-v1128-perf-")
        edge = cdp.EDGES[:]
        proc, wsurl = cdp.start_edge(9300 + (os.getpid() % 500), profile, cpu=r.fallback or r.mode == "cpu")
        ws = cdp.WS(wsurl)
        runs = []
        try:
            ws.call("Page.enable")
            ws.call("Runtime.enable")
            ws.call("Emulation.setDeviceMetricsOverride", width=1600, height=1000, deviceScaleFactor=1, mobile=False)
            gl = cdp.evaluate(ws, "(function(){var g=document.createElement('canvas').getContext('webgl');if(!g)return 'no webgl';"
                                  "var e=g.getExtension('WEBGL_debug_renderer_info');return e?g.getParameter(e.UNMASKED_RENDERER_WEBGL):''})()", False)
            for mode in ("sphere", "d", "sphere", "d"):
                runs.append(self.measure(ws, proc, mode))
        finally:
            try:
                ws.call("Browser.close")
            except Exception:
                pass
            try:
                proc.wait(20)
            except Exception:
                proc.kill()
            shutil.rmtree(profile, ignore_errors=True)
        del edge

        def mean(mode, window, key):
            vals = [x[window][key] for x in runs if x["mode"] == mode and x[window][key] is not None]
            return round(sum(vals) / len(vals), 2) if vals else None
        summary = {"renderer": gl, "renderer_selected": r.describe(), "active_s": ACTIVE_S, "idle_s": IDLE_S, "runs": runs}
        for mode in ("sphere", "d"):
            summary[mode] = {w: {k: mean(mode, w, k) for k in ("frames", "fps", "frame_ms", "triangles", "calls", "edge_cpu_pct",
                                                              "gpu_util_pct_mean")} for w in ("active", "idle")}
        print("V1128 PERF %s" % json.dumps(summary), file=sys.stderr, flush=True)
        if os.environ.get("JARVIS_V1128_PERF_OUT"):
            Path(os.environ["JARVIS_V1128_PERF_OUT"]).write_text(json.dumps(summary, indent=1), encoding="utf-8")
        s, d = summary["sphere"], summary["d"]
        # the D never keeps the loop running by itself: idle frames no more than the sphere's (plus timing jitter)
        self.assertLessEqual(d["idle"]["frames"], s["idle"]["frames"] * 1.15 + 3, summary)
        if SHARED_PC:
            # a plain return, not a skip: the retry step in .github/scripts counts only a full OK as passed
            print("V1128 frame time and CPU are not judged on GitHub's computer", file=sys.stderr, flush=True)
            return
        # a frame costs about the same (the mean over 30 frames; generous for a shared PC)
        self.assertLessEqual(d["active"]["frame_ms"], s["active"]["frame_ms"] * 1.5 + 0.5, summary)
        self.assertLessEqual(d["active"]["edge_cpu_pct"], s["active"]["edge_cpu_pct"] * 1.3 + 3, summary)
        self.assertLessEqual(d["idle"]["edge_cpu_pct"], s["idle"]["edge_cpu_pct"] * 1.3 + 3, summary)


if __name__ == "__main__":
    unittest.main()
