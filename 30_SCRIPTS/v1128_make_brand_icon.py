"""v1.1.28 (D137): draw 20_SRC/jarvis_gui/static/jarvis.ico (the tray icon and the desktop shortcut's icon) from CJ's app
icon, static/brand/drabsnarg-app-icon.svg (copied unchanged from the brand pack).

  python -B 30_SCRIPTS/v1128_make_brand_icon.py

Headless Edge (DevTools protocol, the same minimal client as v1128_ui_shots.py) renders the SVG at 16, 24, 32, 48, 64 and
256 px on a transparent background; each size is stored as a PNG inside the .ico (Windows Vista and later read PNG icon
entries), as make_jarvis_icon.py did for the A109 mark. Nothing but that one file is written; it prints its SHA-256.
"""
import base64
import hashlib
import json
import os
import shutil
import struct
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import v1128_ui_shots as shots  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SVG = ROOT / "20_SRC" / "jarvis_gui" / "static" / "brand" / "drabsnarg-app-icon.svg"
OUT = ROOT / "20_SRC" / "jarvis_gui" / "static" / "jarvis.ico"
SIZES = (16, 24, 32, 48, 64, 256)


def render(ws, size, svg_b64):
    ws.call("Emulation.setDeviceMetricsOverride", width=size, height=size, deviceScaleFactor=1, mobile=False)
    ws.call("Emulation.setDefaultBackgroundColorOverride", color={"r": 0, "g": 0, "b": 0, "a": 0})
    page = ("<!doctype html><html><head><style>html,body{margin:0;background:transparent}img{display:block;width:%dpx;"
            "height:%dpx}</style></head><body><img src=\"data:image/svg+xml;base64,%s\"></body></html>" % (size, size, svg_b64))
    ws.call("Page.navigate", url="data:text/html;base64," + base64.b64encode(page.encode()).decode())
    time.sleep(0.6)
    data = ws.call("Page.captureScreenshot", format="png", clip={"x": 0, "y": 0, "width": size, "height": size, "scale": 1})["data"]
    png = base64.b64decode(data)
    w, h = struct.unpack(">II", png[16:24])
    assert (w, h) == (size, size), (w, h, size)
    return png


def main():
    svg_b64 = base64.b64encode(SVG.read_bytes()).decode()
    profile = tempfile.mkdtemp(prefix="jx-v1128-icon-")
    proc, wsurl = shots.start_edge(9300 + (os.getpid() % 500), profile)
    ws = shots.WS(wsurl)
    try:
        ws.call("Page.enable")
        pngs = [render(ws, s, svg_b64) for s in SIZES]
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
    head = struct.pack("<HHH", 0, 1, len(SIZES))
    offset = 6 + 16 * len(SIZES)
    entries, blobs = b"", b""
    for s, png in zip(SIZES, pngs):
        entries += struct.pack("<BBBBHHII", s % 256, s % 256, 0, 0, 1, 32, len(png), offset + len(blobs))
        blobs += png
    OUT.write_bytes(head + entries + blobs)
    print(json.dumps({"written": str(OUT), "bytes": OUT.stat().st_size, "sizes": SIZES,
                      "sha256": hashlib.sha256(OUT.read_bytes()).hexdigest()}))


if __name__ == "__main__":
    main()
