"""The real transport for an agent's fetch_public_url grant (D49). Wired ONLY by
production.public_fetch; tests inject fakes and never reach it (10_DOCS/OUTBOUND_INVENTORY.md).

One GET over https, inside the D31 outbound pool (outbound.bounded: at most 4 outbound workers for
everything, a 20 s whole-request deadline, a 5 s DNS deadline):
- the host is looked up once, and EVERY address it gives must be public (ipaddress.is_global; no
  loopback, private, link-local, shared, multicast or reserved address), checked after the lookup
  and before any connection, so a name that points inside this PC or the home network is refused;
- the connection goes to that checked address (no second lookup), with the host name for the
  certificate check (outbound.client_context: Windows' trusted roots, every check on);
- no proxy, no cookies, no redirects followed (a 3xx comes back with its Location for the agent to
  read), at most 2 MiB read (v1.1.20; was 512 KB).
"""
import http.client
import ipaddress
import socket
from urllib.parse import urlsplit

from . import outbound

DEADLINE_S, DNS_S, SOCKET_S = 20.0, 5.0, 10.0
MAX_BYTES = 2 * 1024 * 1024  # v1.1.20 (D99 row 18): was 512 KiB; a size cap only, every address check unchanged
USER_AGENT = "web-reader/1.0"


class NotPublic(OSError):
    why = "not_public_address"


def check_addresses(infos):
    """The addresses from a getaddrinfo answer, if every one is public; NotPublic otherwise."""
    addrs = []
    for family, _type, _proto, _name, sockaddr in infos:
        ip = ipaddress.ip_address(sockaddr[0].split("%")[0])
        if not ip.is_global or ip.is_multicast:
            raise NotPublic("%s is not a public address" % ip)
        addrs.append((family, sockaddr))
    if not addrs:
        raise NotPublic("no address")
    return addrs


def _get(url, host):
    parts = urlsplit(url)
    with outbound.resolving():
        infos = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    family, sockaddr = check_addresses(infos)[0]
    sock = socket.socket(family, socket.SOCK_STREAM)
    outbound.on_abort(lambda: outbound.shut(sock))
    sock.settimeout(SOCKET_S)
    sock.connect(sockaddr)
    tls = outbound.client_context().wrap_socket(sock, server_hostname=host)
    conn = http.client.HTTPConnection(host, 443, timeout=SOCKET_S)
    conn.sock = tls  # the checked address, the certificate checked for `host`
    try:
        path = (parts.path or "/") + ("?" + parts.query if parts.query else "")
        conn.request("GET", path, headers={"Host": host, "User-Agent": USER_AGENT, "Accept": "text/html, text/plain, "
                                           "application/json;q=0.9", "Accept-Encoding": "identity"})
        r = conn.getresponse()
        body = r.read(MAX_BYTES + 1)
        headers = {"content-type": r.getheader("Content-Type") or "", "location": r.getheader("Location") or ""}
        return r.status, headers, body[:MAX_BYTES], len(body) > MAX_BYTES
    finally:
        outbound.shut(tls)
        conn.close()


def transport(url, host):
    if urlsplit(url).scheme != "https":
        raise ValueError("https only")
    return outbound.bounded(_get, url, host, deadline_s=DEADLINE_S, dns_s=DNS_S)
