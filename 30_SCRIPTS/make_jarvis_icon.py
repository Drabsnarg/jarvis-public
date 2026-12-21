"""A109 PART 2: draw Jarvis's own window icon (stdlib only) into 20_SRC/jarvis_gui/static/jarvis.ico.

The mark matches static/icon.svg: a mint hexagon outline (the site's brand style, not CJ's logo) with
a glowing round core. Each size is drawn with 4x4 supersampling and stored as a PNG inside the .ico
(Windows Vista and later read PNG icon entries). Run from anywhere:
    python 30_SCRIPTS/make_jarvis_icon.py
It writes only that one file, and prints its SHA-256.
"""
import hashlib
import math
import struct
import zlib
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "20_SRC" / "jarvis_gui" / "static" / "jarvis.ico"
SIZES = (16, 24, 32, 48, 64, 256)
MINT, DEEP = (0xB5, 0xE8, 0xC4), (0x10, 0x15, 0x16)
# the hexagon of icon.svg (viewBox 0 0 48 48)
HEX = [(14, 6), (34, 6), (44, 16), (44, 32), (34, 42), (14, 42), (4, 32), (4, 16)]


def _seg_dist(px, py, a, b):
    (ax, ay), (bx, by) = a, b
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _inside(px, py):
    hit = False
    for i in range(len(HEX)):
        (x1, y1), (x2, y2) = HEX[i], HEX[(i + 1) % len(HEX)]
        if (y1 > py) != (y2 > py) and px < (x2 - x1) * (py - y1) / (y2 - y1) + x1:
            hit = not hit
    return hit


def sample(x, y):
    """(r, g, b, a) 0-1 at a point of the 48x48 design."""
    edge = min(_seg_dist(x, y, HEX[i], HEX[(i + 1) % len(HEX)]) for i in range(len(HEX)))
    inside = _inside(x, y)
    r = math.hypot(x - 24, y - 24)
    layers = []  # back to front: body, glow, core, rim
    if inside:
        layers.append((DEEP, 0.92))
        layers.append((MINT, 0.38 * max(0.0, 1 - r / 17) ** 2))  # the soft glow round the core
        if r <= 8.5:
            layers.append((MINT, 1.0))
        elif r <= 10:
            layers.append((MINT, (10 - r) / 1.5))
    if edge <= 1.8:
        layers.append((MINT, 1.0))
    out_c, out_a = (0.0, 0.0, 0.0), 0.0
    for c, a in layers:
        a = max(0.0, min(1.0, a))
        cc = tuple(v / 255 for v in c)
        na = a + out_a * (1 - a)
        if na > 0:
            out_c = tuple((cc[i] * a + out_c[i] * out_a * (1 - a)) / na for i in range(3))
        out_a = na
    return out_c + (out_a,)


def render(size, ss=4):
    rows = []
    for j in range(size):
        row = bytearray([0])
        for i in range(size):
            acc = [0.0, 0.0, 0.0, 0.0]
            for sj in range(ss):
                for si in range(ss):
                    x = (i + (si + 0.5) / ss) * 48 / size
                    y = (j + (sj + 0.5) / ss) * 48 / size
                    r, g, b, a = sample(x, y)
                    acc[0] += r * a
                    acc[1] += g * a
                    acc[2] += b * a
                    acc[3] += a
            n = ss * ss
            a = acc[3] / n
            px = [int(round(255 * (acc[k] / acc[3] if acc[3] else 0))) for k in range(3)]
            row += bytes(px + [int(round(255 * a))])
        rows.append(bytes(row))
    raw = b"".join(rows)

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    pngs = [render(s) for s in SIZES]
    head = struct.pack("<HHH", 0, 1, len(SIZES))
    offset = 6 + 16 * len(SIZES)
    entries, blobs = b"", b""
    for s, png in zip(SIZES, pngs):
        entries += struct.pack("<BBBBHHII", s % 256, s % 256, 0, 0, 1, 32, len(png), offset)
        offset += len(png)
        blobs += png
    data = head + entries + blobs
    OUT.write_bytes(data)
    print("%s %d bytes sha256 %s" % (OUT, len(data), hashlib.sha256(data).hexdigest()))


if __name__ == "__main__":
    main()
