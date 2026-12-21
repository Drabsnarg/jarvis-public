"""D95 (v1.1.20, guardrail row 22): the transport for CJ's own SearXNG on this PC, search only.

Research Desk's search provider may be a loopback address CJ configured himself
(http://127.0.0.1:<port>/search). This module is the ONLY way that address is reached, and it is
used only by research_desk.web_search. Page fetches never come here: they keep public_fetch's
transport, which still refuses every loopback, private or non-HTTPS address (D99 rows 1-2,
ESSENTIAL, unchanged).

One GET per call:
- the host is the literal 127.0.0.1 (no name lookup at all), the port is CJ's (never one of
  Jarvis's own ports or Ollama's), the path is exactly /search, and the query is the search
  request research_desk builds (q, format=json, safesearch); no user name, password or fragment;
- no proxy (http.client never uses one), no redirect followed, no cookies or credentials sent;
- a socket timeout per operation and a wall-clock deadline for the whole request; at most
  public_fetch.MAX_BYTES read.
Tests inject a fake transport and never reach this one.
"""
import http.client
import time
from urllib.parse import parse_qsl, urlsplit

from . import public_fetch

LOOPBACK = "127.0.0.1"
RESERVED_PORTS = {8765, 8766, 11434}  # Jarvis's dashboard and private access, and Ollama
DEADLINE_S, SOCKET_S = 20.0, 10.0
QUERY_KEYS = {"q", "format", "safesearch", "engines"}  # engines: v1.1.23 item 2e (Research Desk's own routing)
USER_AGENT = "search-client/1.0"


def is_local(url):
    """True when `url` names the loopback search provider form (checked fully by check())."""
    return isinstance(url, str) and url.startswith("http://")


def check(url, with_query=False):
    """The (host, port, path+query) to request, or ValueError with a plain reason."""
    if not isinstance(url, str) or len(url) > 2500 or any(ord(c) < 32 for c in url):
        raise ValueError("Use the local SearXNG address like http://127.0.0.1:8888/search")
    try:
        p = urlsplit(url)
        port = p.port
    except ValueError:
        raise ValueError("Use the local SearXNG address like http://127.0.0.1:8888/search") from None
    if p.scheme != "http" or p.hostname != LOOPBACK or p.username or p.password or p.fragment:
        raise ValueError("A plain-HTTP search address must be exactly http://127.0.0.1:<port>/search on this PC")
    if port is None or not 1024 <= port <= 65535 or port in RESERVED_PORTS:
        raise ValueError("Pick SearXNG's own port (1024-65535), not one Jarvis or Ollama uses")
    if p.path != "/search":
        raise ValueError("The address must end in /search")
    if with_query:
        pairs = parse_qsl(p.query, keep_blank_values=True)
        if not pairs or {k for k, _ in pairs} - QUERY_KEYS or len(pairs) != len({k for k, _ in pairs}):
            raise ValueError("Only Research Desk's own search request may be sent")
    elif p.query:
        raise ValueError("Enter the address without a query")
    return LOOPBACK, port, p.path + ("?" + p.query if p.query else "")


def transport(url):
    """(status, headers, body, cut) for one GET to the checked loopback address."""
    host, port, target = check(url, with_query=True)
    deadline = time.monotonic() + DEADLINE_S
    conn = http.client.HTTPConnection(host, port, timeout=SOCKET_S)
    try:
        conn.request("GET", target, headers={"Host": "%s:%d" % (host, port), "User-Agent": USER_AGENT,
                                             "Accept": "application/json", "Accept-Encoding": "identity"})
        r = conn.getresponse()
        chunks, size = [], 0
        while size <= public_fetch.MAX_BYTES:
            if time.monotonic() > deadline:
                raise TimeoutError("local search deadline")
            part = r.read(min(64 * 1024, public_fetch.MAX_BYTES + 1 - size))
            if not part:
                break
            chunks.append(part)
            size += len(part)
        body = b"".join(chunks)
        headers = {"content-type": r.getheader("Content-Type") or "", "location": r.getheader("Location") or ""}
        return r.status, headers, body[:public_fetch.MAX_BYTES], len(body) > public_fetch.MAX_BYTES
    finally:
        conn.close()
