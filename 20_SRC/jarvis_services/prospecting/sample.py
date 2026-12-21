"""The sample-maker's work (STEP5_DESIGN section 3): for one flagged business, a better one-page
sample site, 0-3 screenshots and the outreach draft, all put in the approval queue.

- The page is template-first: static HTML built only from the business's public facts, every piece
  of text escaped, with NO script, NO event attribute and NO outside resource (fonts, images and
  styles are inline or absent). It is mobile-ready and says in its footer that it is a concept, not
  affiliated with the business. Before it is written it is parsed again (active_content, D33 part 1):
  only the template's own tags, attributes and CSS may appear, else the build is refused.
- The optional AI step asks the existing provider wrapper for a two-sentence introduction (lane
  "prospecting", purpose "sample_copy"), after the node's own AI budget allows it
  (jarvis_engine.team.ai_reserve). The reply is untrusted: reduced to plain text, length-capped,
  escaped, and refused if it looks like markup or a link. Refused or failed -> the item waits for AI.
- Screenshots come from an injected renderer: render(html bytes, width, height) -> PNG bytes.
  PlaceholderRenderer draws a plain image (tests and demos; it is not a screenshot); NoRenderer (the
  shipped choice) makes none. No browser is ever launched here.
- Every file goes only into <data root>\\prospecting, through the data-root guard (SampleFiles).
"""
import hashlib
import html
import json
import os
import re
import struct
import zlib
from html.parser import HTMLParser

from jarvis_engine import approval_queue as aq, dataroot, team, worker_config
from jarvis_engine.lanes import Tagged

from . import finder, pitch, scoring

LANE, PURPOSE = "prospecting", "sample_copy"
SHOTS = (("desktop", 1280, 800), ("mobile", 390, 844))
MAX_INTRO = 400
_BAD_REPLY = re.compile(r"(<|>|https?:|www\.|\{|\}|javascript:|\[|\])", re.I)


class Refused(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


# ---------------------------------------------------------------- the page
CSS = ("*{box-sizing:border-box}body{margin:0;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;"
       "color:#1f2933;background:#f7f8fa;line-height:1.55}header{background:%s;color:#fff;padding:28px 20px}"
       "header h1{margin:0 0 6px;font-size:1.9rem}header p{margin:0;opacity:.92}"
       ".bar{display:flex;flex-wrap:wrap;gap:10px;margin-top:16px}.bar span{background:rgba(255,255,255,.18);"
       "padding:8px 14px;border-radius:999px;font-weight:600}main{max-width:880px;margin:0 auto;padding:24px 20px}"
       "section{background:#fff;border-radius:12px;padding:20px;margin:0 0 18px;box-shadow:0 1px 3px rgba(0,0,0,.08)}"
       "h2{margin-top:0;font-size:1.25rem}ul{padding-left:20px}footer{text-align:center;font-size:.85rem;"
       "color:#52606d;padding:24px 20px}@media (max-width:600px){header h1{font-size:1.5rem}}")


def _colour(name):
    h = hashlib.sha256(name.encode("utf-8")).digest()
    return "#%02x%02x%02x" % (40 + h[0] % 80, 60 + h[1] % 80, 90 + h[2] % 90)


def template_intro(p):
    facts = p["facts"]
    what = p["category"] or "local business"
    first = "%s is a %s in %s." % (p["name"], what, p["area"]) if p["area"] else "%s is a %s." % (p["name"], what)
    return first.strip()[:MAX_INTRO]


def page_html(p, intro):
    """The sample page (bytes). Text only from the business's public facts and the checked intro;
    everything escaped; no script, no outside resource."""
    e = lambda s: html.escape(s or "", quote=True)  # noqa: E731
    facts = p["facts"]
    contact = []
    if facts.get("phone"):
        contact.append("<span>Call %s</span>" % e(facts["phone"]))
    if facts.get("email"):
        contact.append("<span>%s</span>" % e(facts["email"]))
    offer = "<li>%s</li>" % e(p["category"] or "Services to confirm with the business")
    parts = ['<!doctype html><html lang="en"><head><meta charset="utf-8">',
             '<meta name="viewport" content="width=device-width, initial-scale=1">',
             "<title>%s - concept</title>" % e(p["name"]),
             "<style>%s</style></head><body>" % (CSS % _colour(p["name"])),
             "<header><h1>%s</h1><p>%s</p>" % (e(p["name"]), e(intro)),
             '<div class="bar">%s</div></header>' % "".join(contact) if contact else "</header>",
             "<main><section><h2>What we offer</h2><ul>%s</ul></section>" % offer,
             "<section><h2>Visit or get in touch</h2><p>%s</p>%s</section></main>" % (
                 e(p["area"]) or "Find us in town.",
                 "<p>%s</p>" % " &middot; ".join(e(x) for x in (facts.get("phone"), facts.get("email")) if x)
                 if facts.get("phone") or facts.get("email") else ""),
             "<footer>A concept built only from public information on %s. "
             "Not affiliated with %s.</footer></body></html>" % (e(p["url"]), e(p["name"]))]
    return "".join(parts).encode("utf-8")


class _Features(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.viewport, self.css, self.bar, self._tag, self._in_bar = "", "", [], None, False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta" and a.get("name") == "viewport":
            self.viewport = a.get("content") or ""
        if tag == "div" and a.get("class") == "bar":
            self._in_bar = True
        self._tag = tag

    def handle_endtag(self, tag):
        if tag == "div":
            self._in_bar = False
        self._tag = None

    def handle_data(self, data):
        if self._tag == "style":
            self.css += data
        elif self._in_bar and self._tag == "span":
            self.bar.append(data)


def features(page):
    """What the BUILT page really has (audit A1-02), read back from its bytes, so the draft can
    only describe what is there: {"phone", "email"} (shown in the header bar, else ""), "mobile"
    (a device-width viewport and the template's @media rule), "static" (no script, nothing loaded
    from elsewhere: active_content() is empty) and "kb" (its size, rounded, at least 1)."""
    f = _Features()
    try:
        f.feed(page.decode("utf-8"))
        f.close()
    except Exception:
        return {"phone": "", "email": "", "mobile": False, "static": False, "kb": 0}
    phone = next((s[len("Call "):] for s in f.bar if s.startswith("Call ")), "")
    email = next((s for s in f.bar if not s.startswith("Call ") and "@" in s), "")
    return {"phone": phone, "email": email,
            "mobile": "width=device-width" in f.viewport and "@media" in f.css,
            "static": active_content(page) == [], "kb": max(1, round(len(page) / 1024))}


ALLOWED_TAGS = frozenset({"html", "head", "meta", "title", "style", "body", "header", "h1", "p", "div", "span", "main",
                          "section", "h2", "ul", "li", "footer"})
ALLOWED_ATTRS = frozenset({("html", "lang"), ("meta", "charset"), ("meta", "name"), ("meta", "content"), ("div", "class")})


class _Structure(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.problems, self._style, self._in_style = [], [], False

    def handle_starttag(self, tag, attrs):
        if tag not in ALLOWED_TAGS:
            self.problems.append("tag:" + tag)
        for k, v in attrs:
            if (tag, k) not in ALLOWED_ATTRS:
                self.problems.append("attr:%s.%s" % (tag, k))
            elif tag == "meta" and k == "name" and v != "viewport":
                self.problems.append("meta_name")
        self._in_style = tag == "style"

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self._in_style = False

    def handle_endtag(self, tag):
        self._in_style = False

    def handle_data(self, data):
        if self._in_style:
            self._style.append(data)

    def handle_pi(self, data):
        self.problems.append("processing_instruction")

    def unknown_decl(self, data):
        self.problems.append("declaration")


def active_content(page):
    """What in the page could run or load anything (D33 part 1): it is parsed, and only the template's
    own tags and attributes may appear (no script, no event handler, no link, no image, no frame, no
    form, no meta refresh), and the only style is the template's own CSS (no url(), no @import).
    Escaped text is just text. An empty list = a static page."""
    c = _Structure()
    try:
        c.feed(page.decode("utf-8"))
        c.close()
    except Exception:
        return ["unreadable"]
    css = "".join(c._style)
    if css and not _own_css(css):
        c.problems.append("css")
    return c.problems


def _own_css(css):
    """The template's CSS with only its header colour filled in."""
    return re.fullmatch(re.escape(CSS).replace(re.escape("%s"), "#[0-9a-f]{6}"), css) is not None


# ---------------------------------------------------------------- screenshots
def _png(width, height, rows):
    raw = b"".join(b"\x00" + rows(y) for y in range(height))
    chunk = lambda kind, data: (struct.pack(">I", len(data)) + kind + data  # noqa: E731
                                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


class PlaceholderRenderer:
    """Draws a plain image (a coloured band over white) of the asked size. Not a screenshot: it
    exists so tests and demos have real PNG files. Launches nothing."""
    name, enabled = "placeholder", True

    def render(self, page, width, height):
        h = hashlib.sha256(page).digest()
        band, white = bytes((h[0], h[1], h[2])) * width, b"\xff" * (3 * width)
        top = max(1, height // 8)
        return _png(width, height, lambda y: band if y < top else white)


class NoRenderer:
    """The shipped choice: no screenshots (the card shows the sandboxed page itself)."""
    name, enabled = "none", False

    def render(self, page, width, height):
        raise Refused("no_renderer")


def renderer_from_arg(text):
    if text == "none":
        return NoRenderer()
    if text == "placeholder":
        return PlaceholderRenderer()
    raise Refused("bad_renderer")


# ---------------------------------------------------------------- files
class SampleFiles:
    """Writes the team's files, only into <data root>\\prospecting, only if that folder is in the
    node's EFFECTIVE fs_write (the launcher's --fs-write), through the data-root guard. Returns each
    file's SHA-256."""

    def __init__(self, home, allowed_base, resolver=None, fs_write=(aq.FOLDER,), on_denied=None):
        self.home, self.allowed_base, self.resolver = home, allowed_base, resolver
        self.fs_write, self.on_denied = frozenset(fs_write), on_denied

    def write(self, name, data):
        if aq.FOLDER not in self.fs_write:
            if self.on_denied:
                self.on_denied()
            raise Refused("fs_write")
        if not aq.FILE_NAME.match(name):
            raise Refused("bad_name")
        folder = dataroot.ensure_dir(self.home, aq.FOLDER, self.allowed_base, self.resolver)
        tmp = name + ".tmp"
        dataroot.check_entries(folder, [name, tmp], self.allowed_base, self.resolver)
        path, tmp_path = os.path.join(folder, name), os.path.join(folder, tmp)
        if os.path.lexists(tmp_path):
            os.remove(tmp_path)  # a plain leftover (checked above) from an interrupted run
        with open(tmp_path, "xb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, path)
        return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------- the AI step
def clean_reply(text):
    """The model's reply as plain text fit for the page, or None if it is unusable."""
    if not isinstance(text, str):
        return None
    t = scoring.clean(text, 2000)
    if not t or _BAD_REPLY.search(t) or len(t) > MAX_INTRO:
        return None
    return t


def prompt_for(p):
    f = p["facts"]
    return ("Write two short, friendly sentences introducing this local business on the front page of its website. "
            "Use only these facts. Do not invent prices, awards, dates or claims. No links, no markup.\n"
            "Business: %s\nKind of business: %s\nArea: %s\nUse original wording; no existing marketing copy, design, photos or logos."
            % (p["name"], p["category"], p["area"]))


def ai_intro(conn, log, node, p, engine, reserve, node_class):
    """(intro or None, outcome label). reserve() takes one slot of the node's own AI budget first."""
    from jarvis_engine import wrapper
    if engine is None:
        return None, "ai_not_wired"
    ok, why = reserve()
    if not ok:
        log("refuse", node, "service", code="ai_cap", detail=why)
        return None, "ai_cap"
    guidance = worker_config.current(conn, team.MAKER, engine.cfg.prospecting)
    system = (worker_config.AI_RULES + "\nCJ's style guidance (does not grant tools or authority):\n" +
              guidance["values"]["instructions"] + "\nExamples of style, not business facts:\n" +
              json.dumps(guidance["values"]["examples"], ensure_ascii=False))
    log("run", node, "service", code="worker_instructions", detail="version=%d" % guidance["version"])
    context = [Tagged("public business facts", node_class)]
    if guidance["version"]:
        context.append(Tagged("CJ worker guidance", "sensitive"))  # editing text is not consent to free-cloud sharing
    res = wrapper.call(LANE, prompt_for(p), agent=engine.cfg.root_agent, purpose=PURPOSE, engine=engine,
                       context=context, max_tokens=200, system=system)
    if not res.ok:
        return None, "ai_" + res.reason
    intro = clean_reply(res.text)
    return (intro, "ai_ok") if intro else (None, "ai_bad_reply")


# ---------------------------------------------------------------- one build
def build(conn, log, node, prospect_id, files, renderer, settings, ai=None, now=None):
    """Build (or rebuild, for an item waiting for AI) one business's sample and queue item.
    ai(prospect) -> (intro or None, outcome) is called only when settings.ai_step is on.
    Returns {"item", "state", "ai", "shots"}; raises Refused for a business that cannot be built."""
    settings = worker_config.effective_settings(conn, team.MAKER, settings)
    p = finder.prospect(conn, prospect_id)
    if p is None or p["state"] != "flagged":
        raise Refused("not_flagged")
    existing = conn.execute("SELECT id, state FROM approval_item WHERE prospect_id = ?", (prospect_id,)).fetchone()
    if existing and existing[1] != "waiting_for_ai":
        raise Refused("already_queued")
    intro, ai_outcome, ready = template_intro(p), "ai_off", True
    if settings.ai_step:
        got, ai_outcome = ai(p) if ai is not None else (None, "ai_not_wired")
        if got:
            intro = got
        else:
            ready = False
    page = page_html(p, intro)
    if active_content(page):
        raise Refused("unsafe_page")
    listed = [{"name": "sample-%d.html" % prospect_id, "sha256": files.write("sample-%d.html" % prospect_id, page),
               "kind": "page"}]
    if renderer.enabled:
        for label, w, h in SHOTS:
            name = "sample-%d-%s.png" % (prospect_id, label)
            listed.append({"name": name, "sha256": files.write(name, renderer.render(page, w, h)), "kind": "screenshot",
                           "width": w, "height": h})
    shots = len(listed) - 1
    payload = {"business": {"name": p["name"], "website": p["url"], "area": p["area"], "category": p["category"]},
               "flagged_because": [r["text"] for r in p["reasons"]], "score": p["score"],
               "sample": {"files": listed, "renderer": renderer.name, "intro_from": "ai" if ai_outcome == "ai_ok"
                          else "template"},
               "draft": pitch.draft(p, shots, features(page))}
    if existing:
        state = aq.resubmit(conn, log, existing[0], payload, ready, now=now, review_days=settings.review_days)
        item = existing[0]
    else:
        item, state = aq.submit(conn, log, node, prospect_id, p["url"], payload, ready, now=now,
                                review_days=settings.review_days)
    return {"item": item, "state": state, "ai": ai_outcome, "shots": shots}
