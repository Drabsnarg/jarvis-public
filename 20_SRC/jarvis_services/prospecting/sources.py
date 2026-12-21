"""Where the site-finder looks (STEP5_DESIGN section 3). Injected transports only (the audit S2-5
rule): a source has search(area, category) -> [{"name", "url"}] and fetch(url) -> Page.

Built here, and neither touches the network:
- NoSource: the shipped choice (`--source none`). Real web search is not chosen yet (Needs CJ
  decision), so nothing is searched; every call answers SourceError("no_search_source").
- FixtureSource: a JSON file of search results and pages with fake timings (`--source
  fixture:<file>`), for tests and demos.
A real search source and a real page fetch would be wired only in jarvis_engine/production.py,
which raises NotEnabled for both in this round.
"""
import json
import re
from dataclasses import dataclass

MAX_FIXTURE_BYTES = 4 * 1024 * 1024
MAX_HTML_CHARS = 512 * 1024
_TEXT = re.compile(r"^[A-Za-z0-9 ,.'&()/-]{1,60}$")


class SourceError(Exception):
    """A search or fetch that gave nothing. `code` is a fixed label."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class Page:
    status: int
    final_url: str
    html: str
    elapsed_ms: int


def plain_text(value):
    """True for the short plain words an area or a category may be."""
    return isinstance(value, str) and bool(_TEXT.match(value))


class NoSource:
    name = "none"
    enabled = False

    def search(self, area, category):
        raise SourceError("no_search_source")

    def fetch(self, url):
        raise SourceError("no_search_source")


class FixtureSource:
    """Answers from one JSON file: {"search": {"<area>|<category>": [{"name", "url"}, ...]},
    "sites": {"<url>": {"status", "final_url", "html", "elapsed_ms"} | {"error": "<label>"}}}."""
    name = "fixture"
    enabled = True

    def __init__(self, path=None, data=None):
        if data is None:
            try:
                with open(path, "rb") as f:
                    raw = f.read(MAX_FIXTURE_BYTES + 1)
            except OSError:
                raise SourceError("fixture_unreadable")
            if len(raw) > MAX_FIXTURE_BYTES:
                raise SourceError("fixture_too_big")
            try:
                data = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, ValueError):
                raise SourceError("fixture_not_json")
        if not (isinstance(data, dict) and isinstance(data.get("search", {}), dict)
                and isinstance(data.get("sites", {}), dict)):
            raise SourceError("fixture_bad_shape")
        self.data = data
        self.fetched = []  # every URL asked for, in order (tests check what was looked at)

    def search(self, area, category):
        rows = self.data.get("search", {}).get("%s|%s" % (area, category), [])
        out = []
        for r in rows if isinstance(rows, list) else []:
            if isinstance(r, dict) and isinstance(r.get("name"), str) and isinstance(r.get("url"), str):
                out.append({"name": r["name"][:120], "url": r["url"][:300]})
        return out

    def fetch(self, url):
        self.fetched.append(url)
        site = self.data.get("sites", {}).get(url)
        if not isinstance(site, dict):
            raise SourceError("unreachable")
        if "error" in site:
            raise SourceError(site["error"] if isinstance(site["error"], str) and _TEXT.match(site["error"])
                              else "unreachable")
        try:
            return Page(status=int(site.get("status", 200)), final_url=str(site.get("final_url", url))[:300],
                        html=str(site.get("html", ""))[:MAX_HTML_CHARS], elapsed_ms=int(site.get("elapsed_ms", 500)))
        except (TypeError, ValueError):
            raise SourceError("fixture_bad_site")


def from_arg(text):
    """The source a service argument names: "none" or "fixture:<file>". Anything else is refused."""
    if text == "none":
        return NoSource()
    if isinstance(text, str) and text.startswith("fixture:") and len(text) > len("fixture:"):
        return FixtureSource(text[len("fixture:"):])
    raise SourceError("bad_source")
