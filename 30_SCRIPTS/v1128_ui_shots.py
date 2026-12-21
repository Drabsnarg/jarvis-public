"""v1.1.28 (D137) builder tool: scripted screenshots of a dashboard on 127.0.0.1, through Edge's DevTools protocol.

  python -B 30_SCRIPTS/v1128_ui_shots.py --port 8799 --spec 30_SCRIPTS/v1128_ui_shots.json --out 70_LOGS/v1128_ui/before

Point it at the throwaway demo (python -B 40_TESTS/demo_fullrun.py --port 8799), never at C:\\Jarvis. Headless Edge,
a throwaway profile in %TEMP%, background networking / sync / component updates / pings off, GPU first
(--use-angle=d3d11, as the browser tests since D124); the WebGL renderer string is printed once. Only
http://127.0.0.1:<port>/ is opened. Each shot = viewport (width x height), a URL fragment (the page's own # options:
drawer, node + overlay + tab, theme, palette), then an optional script (opens a dialog, a menu, a toast), then a
settle wait, then a PNG. Standard library only: a minimal WebSocket client (RFC 6455, masked client frames).
Also --probe runs one script on each shot's page and writes what it returns (JSON) next to the PNG (layout checks).
"""
import argparse
import base64
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

EDGES = [os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), r"Microsoft\Edge\Application\msedge.exe"),
         os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), r"Microsoft\Edge\Application\msedge.exe")]


class WS:
    def __init__(self, url):
        assert url.startswith("ws://")
        hostport, path = url[5:].split("/", 1)
        host, port = hostport.split(":")
        self.s = socket.create_connection((host, int(port)), timeout=120)
        key = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall(("GET /%s HTTP/1.1\r\nHost: %s\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                        "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n" % (path, hostport, key)).encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            buf += self.s.recv(4096)
        head, self.rest = buf.split(b"\r\n\r\n", 1)
        if b" 101 " not in head.split(b"\r\n")[0]:
            raise RuntimeError("websocket refused: %r" % head[:120])
        self.n = 0

    def _read(self, k):
        while len(self.rest) < k:
            chunk = self.s.recv(1 << 20)
            if not chunk:
                raise RuntimeError("websocket closed")
            self.rest += chunk
        out, self.rest = self.rest[:k], self.rest[k:]
        return out

    def send(self, obj):
        data = json.dumps(obj).encode()
        hdr = bytearray([0x81])
        n = len(data)
        if n < 126:
            hdr.append(0x80 | n)
        elif n < 65536:
            hdr += bytes([0x80 | 126]) + struct.pack(">H", n)
        else:
            hdr += bytes([0x80 | 127]) + struct.pack(">Q", n)
        mask = os.urandom(4)
        self.s.sendall(bytes(hdr) + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def recv(self):
        msg = b""
        while True:
            b1, b2 = self._read(2)
            n = b2 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._read(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._read(8))[0]
            payload = self._read(n)
            op = b1 & 0x0F
            if op == 9:  # ping
                continue
            msg += payload
            if b1 & 0x80:
                return json.loads(msg.decode("utf-8"))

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


def evaluate(ws, expr, await_promise=True):
    r = ws.call("Runtime.evaluate", expression=expr, awaitPromise=await_promise, returnByValue=True)
    if r.get("exceptionDetails"):
        return {"__error": r["exceptionDetails"].get("exception", {}).get("description") or str(r["exceptionDetails"])[:300]}
    return r.get("result", {}).get("value")


def start_edge(port, profile, cpu=False):
    edge = next((p for p in EDGES if os.path.isfile(p)), None)
    if not edge:
        sys.exit("REFUSED: Edge was not found")
    flags = ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"] if cpu else ["--use-angle=d3d11"]
    args = [edge] + flags + ["--headless=new", "--remote-debugging-port=%d" % port, "--user-data-dir=" + profile,
                             "--no-first-run", "--disable-extensions", "--disable-background-networking", "--disable-sync",
                             "--disable-component-update", "--no-pings", "--disable-default-apps", "--hide-scrollbars",
                             "--remote-allow-origins=http://127.0.0.1:%d" % port, "about:blank"]
    p = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(100):
        try:
            tabs = json.loads(urllib.request.urlopen("http://127.0.0.1:%d/json/list" % port, timeout=2).read())
            page = next(t for t in tabs if t.get("type") == "page")
            return p, page["webSocketDebuggerUrl"]
        except Exception:
            time.sleep(0.2)
    p.kill()
    sys.exit("REFUSED: Edge's DevTools endpoint did not answer")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8799)
    ap.add_argument("--spec", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", default="")
    ap.add_argument("--probe", default="", help="a JS file whose expression value is saved per shot as <name>.json")
    ap.add_argument("--cpu", action="store_true")
    ap.add_argument("--jpeg", type=int, default=0, help="JPEG quality (e.g. 85) instead of PNG")
    a = ap.parse_args()
    spec = json.loads(Path(a.spec).read_text(encoding="utf-8"))
    only = set(filter(None, a.only.split(",")))
    probe = Path(a.probe).read_text(encoding="utf-8") if a.probe else None
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    base = "http://127.0.0.1:%d/" % a.port
    profile = tempfile.mkdtemp(prefix="jx-v1128-shots-")
    dbg = 9300 + (os.getpid() % 500)
    proc, wsurl = start_edge(dbg, profile, a.cpu)
    ws = WS(wsurl)
    try:
        ws.call("Page.enable")
        ws.call("Runtime.enable")
        ws.call("Page.navigate", url="about:blank")
        gl = evaluate(ws, "(function(){var g=document.createElement('canvas').getContext('webgl');if(!g)return 'no webgl';"
                          "var e=g.getExtension('WEBGL_debug_renderer_info');return e?g.getParameter(e.UNMASKED_RENDERER_WEBGL):g.getParameter(g.RENDERER);})()")
        print("RENDERER", gl, flush=True)
        (out / "_renderer.txt").write_text(str(gl) + "\n", encoding="utf-8")
        for shot in spec["shots"]:
            name = shot["name"]
            if only and name not in only:
                continue
            w, h = shot.get("size", [1600, 1000])
            ws.call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=1, mobile=False)
            theme = shot.get("theme", "dark")
            # the saved theme lives in localStorage; set it before the page script reads it
            ws.call("Page.navigate", url=base + "favicon.ico")
            time.sleep(0.3)
            evaluate(ws, "try{localStorage.setItem('jarvis-gui-theme',%s)}catch(e){}" % json.dumps(theme), False)
            for k, v in (shot.get("storage") or {}).items():
                evaluate(ws, "try{localStorage.setItem(%s,%s)}catch(e){}" % (json.dumps(k), json.dumps(v)), False)
            frag = shot.get("hash", "")
            if theme == "light":
                frag = (frag + "&" if frag else "") + "theme=light"
            ws.call("Page.navigate", url=base + ("#" + frag if frag else ""))
            time.sleep(shot.get("load_s", 3.0))
            if shot.get("js"):
                r = evaluate(ws, "(async function(){%s})()" % shot["js"])
                if isinstance(r, dict) and r.get("__error"):
                    print("JS-ERROR", name, r["__error"][:200], flush=True)
            time.sleep(shot.get("settle_s", 1.5))
            if a.jpeg:
                png = ws.call("Page.captureScreenshot", format="jpeg", quality=a.jpeg)["data"]
                path = out / (name + ".jpg")
            else:
                png = ws.call("Page.captureScreenshot", format="png")["data"]
                path = out / (name + ".png")
            path.write_bytes(base64.b64decode(png))
            line = "SHOT %s %dx%d %s %d bytes" % (name, w, h, theme, path.stat().st_size)
            if probe:
                res = evaluate(ws, probe)
                (out / (name + ".json")).write_text(json.dumps(res, indent=1), encoding="utf-8")
                line += " probe=%s" % (json.dumps(res)[:160] if not isinstance(res, dict) else
                                       json.dumps({k: res[k] for k in list(res)[:4]})[:160])
            print(line, flush=True)
    finally:
        try:
            ws.call("Browser.close")
        except Exception:
            pass
        try:
            proc.wait(15)
        except Exception:
            proc.kill()
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    main()
