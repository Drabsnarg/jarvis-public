"""Hard deadlines and a worker cap for outbound network operations (audits S4B-03, S4BR-01; D31).

A socket timeout is an INACTIVITY limit: a peer that keeps trickling a byte now and then holds a
request open for as long as it likes. Every real outbound transport (alert email and push, the
watchdog ping, the phone-acknowledgement poll, provider calls) therefore runs its whole operation
through bounded(fn, ..., deadline_s): fn runs on a bounded worker thread and the caller waits at
most deadline_s seconds of wall time. Past it the attempt is abandoned, every socket the work
registered with on_abort() is shut (so the trickle is cut off and the thread ends promptly), and
OperationTimeout (a TimeoutError) is raised, which the callers record as "timeout".

D31 (bounded outbound workers): Python cannot interrupt a blocked getaddrinfo or socket call, so an
abandoned worker may live on. A GLOBAL cap (configure(), default DEFAULT_MAX_WORKERS, for all
outbound work together) bounds how many workers exist at once, and an abandoned worker keeps its
place until its thread has really ended. With the cap full bounded() starts nothing and raises
OutboundBusy at once: the callers keep the send queued and try again later (nothing was sent).
Workers are daemon threads, so they never hold up a shutdown or a restart.

The DNS lookup is a phase of its own: a transport resolves the host inside resolving(), on the same
worker, and that phase has its own shorter deadline (dns_s). A stall there raises DnsTimeout
("dns_timeout"); a stall anywhere else raises OperationTimeout ("send_timeout"). A worker whose
lookup returns after it was abandoned stops there (it never opens a connection), and a socket a
transport registers before it connects is shut by the deadline too, so an abandoned connect or
TLS handshake is cut off wherever the platform allows it.

client_context() is the certificate-checking TLS client context the transports use; each socket
it wraps registers itself, so a deadline reached after the TLS handshake shuts it. Nothing here
opens a connection or sends.
"""
import contextlib
import socket
import ssl
import threading
import time

DEFAULT_MAX_WORKERS = 4  # D31: live outbound workers, abandoned ones included, for all outbound work
MAX_WORKERS_LIMIT = 16


class OperationTimeout(TimeoutError):
    """An outbound operation passed its overall deadline: abandoned, its socket shut."""
    why = "send_timeout"


class DnsTimeout(OperationTimeout):
    """The operation's DNS lookup passed its own deadline (D31): abandoned before any connection."""
    why = "dns_timeout"


class OutboundBusy(Exception):
    """D31: the cap on outbound workers is full; nothing was started and nothing was sent."""


class OutboundOffline(OutboundBusy):
    """The offline-only profile (D33 part 2): nothing but loopback may go out. A kind of
    OutboundBusy, so every caller keeps the send queued and tries later; nothing is dropped."""


_offline = False


def set_offline(flag):
    """Set by the core every tick from the active profile."""
    global _offline
    _offline = bool(flag)


def offline():
    return _offline


class _Worker:
    def __init__(self):
        self.thread = None
        self.done = threading.Event()   # fn returned or raised
        self.wake = threading.Event()   # done, or the DNS phase started or ended
        self.finished = False           # set with the bookkeeping, under _lock
        self.dns_since = None           # monotonic time the current lookup started, else None


_lock = threading.Lock()
_max_workers = DEFAULT_MAX_WORKERS
_live = {}         # worker thread id -> _Worker, until its thread has ended (D31: what the cap counts)
_aborters = {}     # bounded worker thread id -> functions that shut the sockets it opened
_abandoned = set()  # worker thread ids past their deadline: a socket they open later is shut at once


def configure(max_workers):
    """Set the cap (D31; the core does this at start from the config's outbound.max_workers)."""
    global _max_workers
    if not isinstance(max_workers, int) or isinstance(max_workers, bool) or not 1 <= max_workers <= MAX_WORKERS_LIMIT:
        raise ValueError("max_workers must be 1..%d" % MAX_WORKERS_LIMIT)
    with _lock:
        _max_workers = max_workers


def _prune():
    """Drop workers whose thread has ended (called under _lock). A worker that has finished its
    work is about to end: it is waited for briefly, so its place is free when it really is."""
    for ident, w in list(_live.items()):
        if w.finished:
            w.thread.join(0.5)
        if not w.thread.is_alive():
            del _live[ident]


def live_count():
    """How many outbound workers exist now, abandoned ones included."""
    with _lock:
        _prune()
        return len(_live)


def pressure():
    """(live workers, cap): the core watches for a cap that stays full (D31)."""
    with _lock:
        _prune()
        return len(_live), _max_workers


def on_abort(fn):
    """Called by a transport on its bounded worker thread: `fn` shuts a socket it opened."""
    me = threading.get_ident()
    with _lock:
        late = me in _abandoned
        if not late and me in _aborters:
            _aborters[me].append(fn)
    if late:
        fn()


@contextlib.contextmanager
def resolving():
    """A transport's DNS lookup, on its bounded worker (D31): the caller applies the lookup's own
    deadline meanwhile. A worker abandoned while it looked up stops here and never connects."""
    me = threading.get_ident()
    with _lock:
        w = _live.get(me)
    if w is None:  # not on a bounded worker: a plain lookup
        yield
        return
    w.dns_since = time.monotonic()
    w.wake.set()
    try:
        yield
    finally:
        w.dns_since = None
        w.wake.set()
    with _lock:
        late = me in _abandoned
    if late:
        raise OperationTimeout("abandoned during its DNS lookup")


def shut(sock):
    """Shut a socket down both ways and close it; never raises."""
    for step in (lambda: sock.shutdown(socket.SHUT_RDWR), sock.close):
        try:
            step()
        except (OSError, ValueError, AttributeError):
            pass


CANCEL_POLL_S = 0.2  # v1.1.33 (D147): how often bounded() asks the caller's cancel check, on the caller's thread


def _overdue(w, end, dns_s, watch=None):
    """Wait for the work; None when it finished, else "dns" or "send": which deadline passed.
    v1.1.33 (D147): `watch()`, if given, runs on this (the caller's) thread at least every CANCEL_POLL_S."""
    while True:
        w.wake.clear()  # cleared before the state is read, so a later change always wakes the wait
        if w.done.is_set():
            return None
        if watch is not None:
            watch()
        dns = w.dns_since
        limit = end if dns is None else min(end, dns + dns_s)
        left = limit - time.monotonic()
        if left <= 0:
            return "send" if dns is None else "dns"
        w.wake.wait(left if watch is None else min(left, CANCEL_POLL_S))


def _cancel_watch(cancelled, on_cancel):
    """v1.1.33 (D147): a watch for _overdue: asks `cancelled()` on the caller's thread (where a caller's SQLite
    connection lives) and calls `on_cancel()` once on the first True. An exception in `cancelled()` counts as not
    cancelled: a broken check must never end an answer."""
    if not callable(cancelled):
        return None
    state = {"fired": False}

    def watch():
        if state["fired"]:
            return
        try:
            hit = bool(cancelled())
        except Exception:
            hit = False
        if hit:
            state["fired"] = True
            if callable(on_cancel):
                on_cancel()
    return watch


def bounded(fn, *args, deadline_s, dns_s=None, loopback=False, cancelled=None, on_cancel=None):
    """fn(*args) on a bounded worker thread, waited for at most `deadline_s` seconds of wall time
    (a DNS lookup inside it, see resolving(), at most `dns_s` of them). Inside the deadline its
    result or exception passes through unchanged. Past it, every socket the work registered is
    shut, the thread is abandoned (a daemon; it keeps its place under the cap until it ends) and
    DnsTimeout or OperationTimeout is raised. With the cap full: OutboundBusy, nothing started.
    While the offline-only profile is on (D33 part 2), anything but a loopback operation (a caller
    that checked its address is 127.0.0.1 passes loopback=True) is refused with OutboundOffline.
    v1.1.33 (D147): `cancelled`, if given, is asked on THIS (the caller's) thread every CANCEL_POLL_S while the work
    runs, never on the worker; its first True calls `on_cancel()` once (the work reads a thread-safe flag it sets)."""
    if _offline and not loopback:
        raise OutboundOffline("the offline-only profile is on")
    box, w = {}, _Worker()
    dns_s = deadline_s if dns_s is None else min(dns_s, deadline_s)

    def work():
        try:
            box["value"] = fn(*args)
        except BaseException as ex:  # handed to the caller unchanged
            box["error"] = ex
        finally:
            with _lock:
                _aborters.pop(threading.get_ident(), None)
                _abandoned.discard(threading.get_ident())
                w.finished = True
            w.done.set()
            w.wake.set()
    w.thread = threading.Thread(target=work, name="jarvis-outbound", daemon=True)
    with _lock:  # the records exist before the work can register anything
        _prune()
        if len(_live) >= _max_workers:
            raise OutboundBusy("%d outbound workers are still running" % len(_live))
        w.thread.start()
        _live[w.thread.ident] = w
        _aborters[w.thread.ident] = []
        _abandoned.discard(w.thread.ident)
    late = _overdue(w, time.monotonic() + deadline_s, dns_s, _cancel_watch(cancelled, on_cancel))
    if late:
        with _lock:
            closers = _aborters.pop(w.thread.ident, [])
            if not w.finished:
                _abandoned.add(w.thread.ident)
        for close in closers:
            close()
        if late == "dns":
            raise DnsTimeout("the DNS lookup passed its %s s deadline" % dns_s)
        raise OperationTimeout("the operation passed its %s s deadline" % deadline_s)
    w.thread.join(1.0)  # only its last bookkeeping is left: its place under the cap is free on return
    if "error" in box:
        raise box["error"]
    return box.get("value")


class _AbortableContext(ssl.SSLContext):
    """A client TLS context that registers each socket it wraps, so a deadline can shut it."""

    def wrap_socket(self, *args, **kwargs):
        s = super().wrap_socket(*args, **kwargs)
        on_abort(lambda: shut(s))
        return s


SERVER_AUTH_OID = "1.3.6.1.5.5.7.3.1"
CertificateError = ssl.SSLCertVerificationError  # A107-02b: the channels' "certificate_error"
# A107-C01: OpenSSL's X509_V_FLAG_CHECK_SS_SIGNATURE (the same value in OpenSSL 1.0.2 to 3.x; the
# ssl module has no name for it). By default OpenSSL does not check the signature of the
# self-signed certificate that ends a chain; with this flag it does, so a self-issued certificate
# signed by some other key (a CA key-rollover intermediate) cannot end one.
VERIFY_CHECK_SS_SIGNATURE = 0x4000


def _tlv(der, i):
    """(tag, content start, content end) of the DER element at i."""
    tag, n, i = der[i], der[i + 1], i + 2
    if n & 0x80:
        k = n & 0x7F
        if not 1 <= k <= 4:
            raise ValueError("bad DER length")
        n, i = int.from_bytes(der[i:i + k], "big"), i + k
    if i + n > len(der):
        raise ValueError("DER element runs past the end")
    return tag, i, i + n


def self_issued(der):
    """True when the certificate's issuer and subject names are the same bytes. Anything that does
    not parse is False, so it is never used as a trust anchor. Same names alone do not make a root
    (A107-C01): the signature is checked by OpenSSL (VERIFY_CHECK_SS_SIGNATURE, client_context)."""
    try:
        tag, start, _ = _tlv(der, 0)
        tbs_tag, i, _ = _tlv(der, start)
        if tag != 0x30 or tbs_tag != 0x30:
            return False
        fields = []
        while len(fields) < 6:
            t, s, e = _tlv(der, i)
            fields.append((t, s, e))
            i = e
        if fields[0][0] == 0xA0:  # the optional [0] version
            fields = fields[1:]
        (it, i_s, i_e), (st, s_s, s_e) = fields[2], fields[4]
        return it == st == 0x30 and der[i_s:i_e] == der[s_s:s_e]
    except (IndexError, ValueError, TypeError):
        return False


def trust_anchors(enum):
    """A107-01: the DER certificates the engine loads as anchors: Windows' ROOT store only, each one
    marked for server authentication and self-issued (each must also be self-signed to end a chain:
    client_context, A107-C01). The CA (intermediate) store is never loaded: it is
    a cache Windows fills as it builds chains, and OpenSSL treats every loaded certificate as a
    trusted one, so a cached cross-certificate there (USERTrust ECC issued by AAA Certificate
    Services) could be picked as the anchor and end the chain at a root this PC does not hold
    (10_DOCS/TLS_TRUST_NOTE.md). Servers send their own intermediates."""
    out, seen = [], set()
    for der, encoding, trust in enum("ROOT"):
        if encoding != "x509_asn" or not (trust is True or SERVER_AUTH_OID in trust):
            continue
        if der in seen or not self_issued(der):
            continue
        seen.add(der)
        out.append(der)
    return out


def client_context(enum=None):
    """Certificate and host-name checks on (CERT_REQUIRED, check_hostname), with sockets a deadline
    can shut. The trust is trust_anchors(): the Windows ROOT store's self-issued server-auth roots
    only (A107-01), read each time so Windows' own root updates count, and a chain ends only at one
    whose own signature verifies (VERIFY_CHECK_SS_SIGNATURE, A107-C01); if this OpenSSL does not
    keep that flag, no root is loaded. No partial chains, no environment (SSL_CERT_FILE) and no
    file bundle. `enum` (ssl.enum_certificates) is injected by the tests; off Windows the
    platform's default trust is used (the engine runs on Windows)."""
    ctx = _AbortableContext(ssl.PROTOCOL_TLS_CLIENT)  # CERT_REQUIRED and check_hostname by default
    ctx.verify_flags |= VERIFY_CHECK_SS_SIGNATURE
    enum = enum or getattr(ssl, "enum_certificates", None)
    if enum is None:
        ctx.load_default_certs(ssl.Purpose.SERVER_AUTH)
        return ctx
    if not ctx.verify_flags & VERIFY_CHECK_SS_SIGNATURE:
        return ctx  # no anchors: every check fails (certificate_error) rather than trust a self-issued one
    roots = trust_anchors(enum)
    if roots:  # none: every certificate check fails (certificate_error), never an unchecked connection
        ctx.load_verify_locations(cadata=b"".join(roots))
    return ctx


def response_socket(r):
    """The socket under an http.client response (for a deadline to shut), or None."""
    return getattr(getattr(getattr(r, "fp", None), "raw", None), "_sock", None)
