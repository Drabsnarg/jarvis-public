"""v1.1.28 (D137) Part A item 9: 70_LOGS/v1128_ui/compare.html, before and after side by side.

  python -B 30_SCRIPTS/v1128_compare.py

Pairs 70_LOGS/v1128_ui/before/<name>.jpg with after/<name>.jpg (same shot spec, 30_SCRIPTS/v1128_ui_shots.json), lists
after-only shots (the centerpiece in both modes and both themes) on their own, and shows each after-shot's layout
probe (after/<name>.json from 30_SCRIPTS/v1128_layout_probe.js). A static page: relative image paths, no scripts, no
network. Open it from the folder.
"""
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "70_LOGS" / "v1128_ui"
SPEC = json.loads((ROOT / "30_SCRIPTS" / "v1128_ui_shots.json").read_text(encoding="utf-8"))["shots"]

CSS = """
:root { --bg: #0B1A18; --surface: #163B35; --text: #ECE5D2; --muted: #A8D8C0; --accent: #3DF0A0; --warn: #F5B040; --bad: #FF7A62; }
@media (prefers-color-scheme: light) { :root { --bg: #ECE5D2; --surface: #F7F3E8; --text: #0B1A18; --muted: #2F5F52;
  --accent: #0A6E44; --warn: #8A5A00; --bad: #B8321C; } }
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--text); font: 15px/1.5 "Segoe UI", system-ui, sans-serif; }
header { padding: 20px 24px 8px; } h1 { margin: 0 0 4px; font-size: 26px; } h2 { margin: 28px 24px 8px; font-size: 20px; }
p { margin: 4px 24px; color: var(--muted); max-width: 70rem; }
nav { padding: 8px 24px 0; display: flex; flex-wrap: wrap; gap: 6px 12px; }
nav a { color: var(--accent); font-size: 14px; }
section.shot { margin: 18px 16px; padding: 14px 16px; background: var(--surface); border-radius: 12px; }
section.shot h3 { margin: 0 0 6px; font: 600 16px/1.3 Consolas, monospace; }
.meta { color: var(--muted); font-size: 13px; margin: 0 0 10px; }
.pair { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.pair.one { grid-template-columns: 1fr; max-width: 1100px; }
figure { margin: 0; } figcaption { font-weight: 600; margin-bottom: 4px; }
img { width: 100%; height: auto; display: block; border-radius: 8px; border: 1px solid rgba(168, 216, 192, .25); }
.ok { color: var(--accent); } .warn { color: var(--warn); } .bad { color: var(--bad); }
@media (max-width: 900px) { .pair { grid-template-columns: 1fr; } }
"""


def probe_line(name):
    p = UI / "after" / (name + ".json")
    if not p.exists():
        return '<span class="warn">no layout probe</span>'
    d = json.loads(p.read_text(encoding="utf-8")) or {}
    bits = []
    bits.append('<span class="%s">sideways scroll: %s</span>' % ("bad" if d.get("sideways") else "ok", "yes" if d.get("sideways") else "no"))
    clipped = d.get("clipped") or []
    bits.append('<span class="%s">cut-off text: %d</span>%s' % ("bad" if clipped else "ok", len(clipped),
                (" (" + html.escape("; ".join(clipped[:4])) + ")") if clipped else ""))
    over = [o for o in (d.get("overlaps") or []) if "#drawer" not in o]
    under = [o for o in (d.get("overlaps") or []) if "#drawer" in o]
    bits.append('<span class="%s">chrome overlaps: %d</span>%s' % ("bad" if over else "ok", len(over),
                (" (" + html.escape("; ".join(over)) + ")") if over else ""))
    if under:
        bits.append('<span class="muted">under the open drawer (expected): %s</span>' % html.escape("; ".join(under)))
    return " &middot; ".join(bits)


def main():
    before = {p.stem for p in (UI / "before").glob("*.jpg")}
    after = {p.stem for p in (UI / "after").glob("*.jpg")}
    order = [s["name"] for s in SPEC]
    paired = [n for n in order if n in before and n in after]
    only = [n for n in order if n in after and n not in before]
    rend = {k: (UI / k / "_renderer.txt").read_text(encoding="utf-8").strip() if (UI / k / "_renderer.txt").exists() else "?"
            for k in ("before", "after")}
    spec = {s["name"]: s for s in SPEC}
    out = ["<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width, initial-scale=1'>",
           "<title>v1.1.28 UI compare</title><style>%s</style></head><body>" % CSS,
           "<header><h1>Jarvis v1.1.28: before and after</h1></header>",
           "<p>Before: an exact copy of <code>6f3c60f</code> (the v1.1.27 UI). After: the v1.1.28 build. Same throwaway demo data "
           "(<code>40_TESTS/demo_fullrun.py</code>), same shot list (<code>30_SCRIPTS/v1128_ui_shots.json</code>), headless Edge.</p>",
           "<p>Renderer, before: %s<br>Renderer, after: %s</p>" % (html.escape(rend["before"]), html.escape(rend["after"])),
           "<p>%d paired shots, %d after-only (the centerpiece switch and its modes).</p>" % (len(paired), len(only)),
           "<nav>" + "".join("<a href='#%s'>%s</a>" % (n, n) for n in paired + only) + "</nav>"]
    out.append("<h2>Before and after</h2>")
    for n in paired:
        s = spec[n]
        out.append("<section class='shot' id='%s'><h3>%s</h3><p class='meta'>%dx%d &middot; %s theme &middot; #%s &middot; %s</p>"
                   "<div class='pair'><figure><figcaption>Before</figcaption><img src='before/%s.jpg' alt='%s, before' loading='lazy'></figure>"
                   "<figure><figcaption>After</figcaption><img src='after/%s.jpg' alt='%s, after' loading='lazy'></figure></div></section>"
                   % (n, n, s["size"][0], s["size"][1], s.get("theme", "dark"), html.escape(s.get("hash", "")), probe_line(n), n, n, n, n))
    out.append("<h2>After only: the centerpiece (Settings &rarr; Appearance &rarr; Centerpiece)</h2>")
    for n in only:
        s = spec[n]
        out.append("<section class='shot' id='%s'><h3>%s</h3><p class='meta'>%dx%d &middot; %s theme &middot; #%s &middot; %s</p>"
                   "<div class='pair one'><figure><img src='after/%s.jpg' alt='%s' loading='lazy'></figure></div></section>"
                   % (n, n, s["size"][0], s["size"][1], s.get("theme", "dark"), html.escape(s.get("hash", "")), probe_line(n), n, n))
    out.append("</body></html>")
    (UI / "compare.html").write_text("\n".join(out), encoding="utf-8", newline="\n")
    print("written", UI / "compare.html", "paired", len(paired), "after-only", len(only))


if __name__ == "__main__":
    main()
