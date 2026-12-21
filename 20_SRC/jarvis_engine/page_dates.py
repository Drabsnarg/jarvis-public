"""D159: a web page's own publish / updated date, and warnings about out-of-date sources. Code only: no model, no request.

A date is taken only where the page states it as its own: meta tags, JSON-LD, <time itemprop>, or a labelled line of its
text ("Last updated on ...", "Release date: ..."). Anything else, unreadable or in the future is no date. A warning never
removes a claim."""
import datetime as dt
import json
import re

STALE_DAYS = 180
_PUB = frozenset("article:published_time datepublished date dc.date dc.date.issued dcterms.issued dcterms.created pubdate "
                 "publish-date publication_date citation_publication_date og:published_time parsely-pub-date".split())
_UPD = frozenset("article:modified_time datemodified og:updated_time last-modified lastmod dcterms.modified "
                 "dc.date.modified revised".split())
_NOT_PAGE = frozenset("Comment Review Person Organization VideoObject ImageObject Event Product Offer".split())
_MONTHS = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
_MON = (r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|"
        r"nov(?:ember)?|dec(?:ember)?)")
_DATE = r"(\d{4}[-/]\d{1,2}[-/]\d{1,2}|%s\.?\s+\d{1,2}(?:st|nd|rd|th)?,?\s+\d{4}|\d{1,2}(?:st|nd|rd|th)?\s+%s\.?,?\s+\d{4})" % (_MON, _MON)
_TEXT_UPD = re.compile(r"\b(?:last\s+(?:updated|modified|reviewed)|(?:date\s+)?(?:updated|modified)(?=\s*:|\s+on\b))"
                       r"\s*:?\s*(?:on\s+)?:?\s*" + _DATE, re.I)
_TEXT_PUB = re.compile(r"\b(?:release\s+date\s*:|(?:date\s+)?(?:published|posted)\s*(?::|on\b)\s*:?|publication\s+date\s*:)\s*" + _DATE, re.I)


def parse(value, today=None):
    """"YYYY-MM-DD" from one date string, or None."""
    s = str(value or "").strip().lower()[:60]
    m = re.match(r"(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?!\d)", s)
    if m:
        y, mo, d = map(int, m.groups())
    else:
        m = re.match(r"(%s)\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})" % _MON, s)
        n = None if m else re.match(r"(\d{1,2})(?:st|nd|rd|th)?\s+(%s)\.?,?\s+(\d{4})" % _MON, s)
        if m:
            mo, d, y = _MONTHS[m.group(1)[:3]], int(m.group(2)), int(m.group(3))
        elif n:
            d, mo, y = int(n.group(1)), _MONTHS[n.group(2)[:3]], int(n.group(3))
        else:
            return None
    try:
        day = dt.date(y, mo, d)
    except ValueError:
        return None
    return day.isoformat() if dt.date(1990, 1, 1) <= day <= (today or dt.date.today()) + dt.timedelta(days=1) else None


def note_tag(tag, attrs, found):
    """One start tag: the dates it declares go into found["published"] / found["updated"] (the first one wins)."""
    a = {k: v or "" for k, v in attrs}
    if tag == "meta":
        names, value = [a.get(k, "").strip().lower() for k in ("property", "name", "itemprop")], a.get("content")
    elif tag == "time" and a.get("itemprop"):
        names, value = [a["itemprop"].strip().lower()], a.get("datetime")
    else:
        return
    for key, known in (("published", _PUB), ("updated", _UPD)):
        if found.get(key) is None and any(n in known for n in names):
            found[key] = parse(value)


def note_json_ld(text, found):
    try:
        data = json.loads(text)
    except (ValueError, RecursionError):
        return
    items = data if isinstance(data, list) else [data]
    for x in list(items)[:50]:
        if isinstance(x, dict) and isinstance(x.get("@graph"), list):
            items = items + x["@graph"][:50]
    for x in items[:100]:
        if not isinstance(x, dict):
            continue
        types = x.get("@type")
        if any(str(t) in _NOT_PAGE for t in (types if isinstance(types, list) else [types])):
            continue
        for key, name in (("published", "datePublished"), ("updated", "dateModified")):
            if found.get(key) is None:
                found[key] = parse(x.get(name))


def note_text(text, found):
    part = text if len(text) <= 8000 else text[:5000] + " \n " + text[-3000:]
    for key, rx in (("published", _TEXT_PUB), ("updated", _TEXT_UPD)):
        if found.get(key) is None:
            m = rx.search(part)
            found[key] = parse(m.group(1)) if m else None


def label(src):
    """The date shown beside a citation; "" for a report saved before dates were kept."""
    if "published" not in src and "updated" not in src:
        return ""
    parts = [w + " " + src[w] for w in ("published", "updated") if src.get(w)]
    return ", ".join(parts) or "no date given"


# ---------------------------------------------------------------- warnings
_PRESENT = re.compile(r"\b(newest|latest|current|currently|most\s+recent|up[- ]to[- ]date|right\s+now|now|today|nowadays|as\s+of|"
                      r"this\s+(?:year|month|week))\b", re.I)
_STOP = frozenset("the a an is are was were be been on in at of to for it its and as by this that has have".split())
_VALUE = re.compile(r"\d[\d.,:/-]*|\b%s\b" % _MON, re.I)


def about_the_present(question):
    return bool(_PRESENT.search(question or ""))


def _split(text):
    values = {v.lower().rstrip(".,:/-") for v in _VALUE.findall(text)}
    values = {v[:3] if v[:1].isalpha() else v for v in values}
    words = {w for w in re.findall(r"[a-z]{2,}", _VALUE.sub(" ", text).lower()) if w not in _STOP}
    return values, words


def differ(a, b):
    """Two claims that say the same thing with different numbers or dates (a date that only adds detail is no difference)."""
    (va, wa), (vb, wb) = _split(a), _split(b)
    if not va or not vb or va <= vb or vb <= va or not (wa | wb):
        return False
    return len(wa & wb) / len(wa | wb) >= 0.6


def warnings(question, sources, claims, today):
    """[{"kind", "text"}] for a question about the present; claims are {"text", "source", "conflict"?}. Nothing is dropped."""
    if not about_the_present(question):
        return []
    by_n, out = {s["n"]: s for s in sources}, []
    for n in dict.fromkeys(c["source"] for c in claims):
        src = by_n.get(n)
        if src is None:
            continue
        date = max((d for d in (src.get("published"), src.get("updated")) if d), default=None)
        if date is None:
            out.append({"kind": "undated", "source": n, "text": "This page gives no date, so the answer may be out of date: "
                        + src["title"] + "."})
        elif (today - dt.date.fromisoformat(date)).days > STALE_DAYS:
            out.append({"kind": "old", "source": n, "text": "This page is dated %s, so a newer answer may exist: %s." % (date, src["title"])})
    for i, a in enumerate(claims):
        hit = next((b for b in claims[i + 1:] if b["source"] != a["source"]
                    and (a.get("conflict") or b.get("conflict") or differ(a["text"], b["text"]))), None)
        if hit:
            out.append({"kind": "disagree", "text": "Two sources may disagree. Compare them before relying on this: %s / %s." % (
                by_n[a["source"]]["title"], by_n[hit["source"]]["title"])})
            break
    return out
