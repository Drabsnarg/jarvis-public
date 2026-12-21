"""Why a website is weak (STEP5_DESIGN section 3): deterministic and explainable. The same page
and the same year always give the same score, and every point comes with a plain sentence CJ sees
on the approval card. No AI is used here.

Points: no secure connection (https) 2; no mobile layout (viewport tag) 2; a copyright year at
least `old_years` old 1 (2 when twice that); slower than `slow_ms` in the check 1; no phone, email
or contact link 1. Weak = score >= weak_score. Only public facts the business shows on its own page
are kept: its title, description, a few headings, and a phone number or email address it shows.
"""
import html as htmllib
import re
from html.parser import HTMLParser
from urllib.parse import urlsplit

MAX_HEADINGS = 6
_PHONE = re.compile(r"(?<!\d)(?:\+?1[ .-]?)?\(?\d{3}\)?[ .-]?\d{3}[ .-]\d{4}(?!\d)")
_EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9.-]{1,120}\.[A-Za-z]{2,24}\b")
_COPY = re.compile(r"(?:©|\(c\)|copyright)\s*(?:\d{4}\s*[-–]\s*)?((?:19|20)\d{2})", re.I)
_CTRL = re.compile(r"[\x00-\x1f\x7f]+")


def clean(text, limit=200):
    """Plain one-line text: control characters dropped, spaces squeezed, cut to `limit`."""
    text = _CTRL.sub(" ", htmllib.unescape(text or ""))
    return re.sub(r"\s+", " ", text).strip()[:limit]


class _Reader(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title, self.description, self.viewport = "", "", False
        self.headings, self.tel, self.mailto, self.contact_link = [], [], [], False
        self.text = []
        self._in, self._buf, self._skip = None, [], 0

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag in ("script", "style"):
            self._skip += 1
        elif tag == "meta":
            name = a.get("name", "").lower()
            if name == "viewport" and "width" in a.get("content", "").lower():
                self.viewport = True
            elif name == "description" and not self.description:
                self.description = clean(a.get("content"), 300)
        elif tag == "a":
            href = a.get("href", "").strip()
            low = href.lower()
            if low.startswith("tel:"):
                self.tel.append(clean(href[4:], 40))
            elif low.startswith("mailto:"):
                self.mailto.append(clean(href[7:].split("?")[0], 120))
            elif "contact" in low:
                self.contact_link = True
        if tag in ("title", "h1", "h2"):
            self._in, self._buf = tag, []

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self._skip:
            self._skip -= 1
        if tag == self._in:
            text = clean("".join(self._buf), 120)
            if tag == "title":
                self.title = self.title or text
            elif text and len(self.headings) < MAX_HEADINGS:
                self.headings.append(text)
            self._in = None

    def handle_data(self, data):
        if self._skip:
            return
        if self._in:
            self._buf.append(data)
        self.text.append(data)


def read_page(html):
    r = _Reader()
    try:
        r.feed(html or "")
        r.close()
    except Exception:  # a broken page is read as far as it goes
        pass
    return r


def analyze(page, year, slow_ms=3000, old_years=3):
    """{"score", "reasons": [{"code", "points", "text"}], "facts": {...}} for one fetched page."""
    r = read_page(page.html)
    text = " ".join(r.text)
    reasons = []

    def add(code, points, sentence):
        reasons.append({"code": code, "points": points, "text": sentence})

    if urlsplit(page.final_url).scheme.lower() != "https":
        add("no_https", 2, 'The site does not use a secure (https) connection, so browsers mark it "Not secure".')
    if not r.viewport:
        add("no_viewport", 2, "No device-width viewport metadata was found. Mobile usability needs visual review.")
    years = [int(y) for y in _COPY.findall(text) if int(y) <= year]
    if years:
        latest = max(years)
        age = year - latest
        if age >= old_years:
            add("old_copyright", 0,
                "Copyright notice says %d. This does not establish a practical website problem." % latest)
    if page.elapsed_ms > slow_ms:
        add("slow", 1, "The page took %.1f seconds to load in Jarvis's check." % (page.elapsed_ms / 1000.0))
    phones = r.tel or _PHONE.findall(text)
    emails = r.mailto or _EMAIL.findall(text)
    if not (phones or emails or r.contact_link):
        add("no_contact", 1, "There is no phone number, email address or contact link on the page.")
    facts = {"title": r.title, "description": r.description, "headings": r.headings,
             "phone": clean(phones[0], 40) if phones else "", "email": clean(emails[0], 120) if emails else ""}
    facts['evidence_url']=page.final_url
    facts['uncertainty']='HTML checks only. Visual mobile usability, booking flow, service clarity and readability require human review; one fetch is not a speed benchmark.'
    return {"score": sum(x["points"] for x in reasons), "reasons": reasons, "facts": facts}
