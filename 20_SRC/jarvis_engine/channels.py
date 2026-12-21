"""Alert channels (STEP4_DESIGN section 3; D13, D21 grant b): email (Gmail SMTP) and push (ntfy).

Every channel takes an INJECTED transport and has no default: a caller that forgets it gets
InjectionRequired, never the network. The real transports below are wired only in production.py
(no test imports it). Tests pass fakes.

Own channels only: the email channel sends only to CJ's configured address (it is From and To);
a send naming any other recipient is refused ("refused_recipient") before the transport is
called. The push channel publishes only to CJ's configured ntfy topic (a long random name kept in
Credential Manager) on the configured server, and reads only "<topic>-ack" for his
acknowledgements. The secrets (keystore.AlertSecrets) are read here, per send, and never returned,
logged or put in an exception: every failure is reduced to a fixed category.

Deadlines (audit S4B-03): SEND_TIMEOUT_S is the WHOLE outbound operation's wall-clock deadline (a
send, a ping, an acknowledgement poll), not a socket inactivity limit. The real transports run
their work through outbound.bounded(); past the deadline the attempt is abandoned, its socket is
shut, and OperationTimeout is raised, which every channel records as "timeout". Inside it the
socket's own inactivity limit is at most SOCKET_TIMEOUT_S.

Bounded outbound workers (audit S4BR-01, D31): the transports resolve the host ONCE, inside the
bounded worker, with its own DNS_TIMEOUT_S deadline (outbound.resolving), then connect to the
addresses found with a socket registered for the deadline before it connects. A timeout answer is
"timeout" with .why "dns_timeout" (the lookup stalled) or "send_timeout" (anything later). With
every outbound worker place taken, a channel answers "busy": nothing was started or sent, and the
callers keep the send queued for a later try.
"""
import email.message
import http.client
import json
from dataclasses import dataclass
import re
import smtplib
import socket
import urllib.error
import urllib.parse
import urllib.request

from . import outbound
from .keystore import KeyStoreUnavailable
from .openai_compat import InjectionRequired
from .outbound import (CertificateError, DnsTimeout, OperationTimeout, OutboundBusy, bounded,  # noqa: F401
                       client_context, on_abort, response_socket, shut)

_TOPIC = re.compile(r"^[A-Za-z0-9_-]{16,64}$")
_MSG_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_ADDRESS = re.compile(r"^[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9.-]{1,190}\.[A-Za-z]{2,24}$")
SEND_TIMEOUT_S = 30    # S4B-03: the overall deadline of one outbound operation, wall clock
SOCKET_TIMEOUT_S = 20  # the socket inactivity limit inside that deadline (never the deadline itself)
DNS_TIMEOUT_S = 10     # S4BR-01 (D31): the DNS lookup's own deadline inside SEND_TIMEOUT_S
BUSY = "busy"          # D31: every outbound worker place is taken; nothing was sent
EHLO_NAME = "jarvis.local"  # A1-05: the fixed, non-identifying name every SMTP session gives in EHLO/HELO


class Outcome(str):
    """A channel's answer. A timeout equals "timeout"; .why says "dns_timeout" or "send_timeout"."""
    why = ""


def _timeout(why):
    out = Outcome("timeout")
    out.why = why
    return out


@dataclass
class Channels:
    """What the core's alert jobs use: .email, .push, .heartbeat (any may be None)."""
    email: object = None
    push: object = None
    heartbeat: object = None


def _one_line(text, limit=200):
    return re.sub(r"[\r\n\t]+", " ", str(text))[:limit]


CERTIFICATE_ERROR = "certificate_error"  # A107-02b: the server's certificate did not verify; nothing was sent

# A107-02: one plain-English line per failure word, for test-alert, the doctor and the dashboard.
PLAIN = {
    "auth_error": "the server refused the login (for email: check the Gmail app password; set-alert-secrets.ps1 "
                  "stores it again)",
    CERTIFICATE_ERROR: "the server's certificate could not be checked against this PC's trusted roots, so nothing "
                       "was sent; run check-tls.ps1 to see which server",
    "network_error": "the server could not be reached (no connection)",
    "timeout": "the server did not answer in time",
    "http_error": "the server answered with an error",
    "no_secret": "its secret is not stored (set-alert-secrets.ps1)",
    "no_channel": "this channel is not set up",
    "refused_recipient": "Jarvis refused to send to anyone but you",
    BUSY: "every connection out was busy; it is tried again later",
    "failed": "the send failed for another reason",
}


def explain(outcome):
    """The plain-English line for a channel's failure word (or "" for "sent" and the unknown)."""
    return PLAIN.get(str(outcome), "")


def _category(ex):
    """A transport exception reduced to a fixed word (no message, no address, no URL)."""
    if isinstance(ex, smtplib.SMTPAuthenticationError):
        return "auth_error"
    if isinstance(ex, CertificateError) or (isinstance(ex, urllib.error.URLError)
                                            and isinstance(getattr(ex, "reason", None), CertificateError)):
        return CERTIFICATE_ERROR
    if isinstance(ex, OutboundBusy):
        return BUSY
    if isinstance(ex, DnsTimeout):
        return _timeout("dns_timeout")
    if isinstance(ex, (socket.timeout, TimeoutError)):
        return _timeout("send_timeout")
    if isinstance(ex, smtplib.SMTPException):
        return "failed"
    if isinstance(ex, urllib.error.URLError) and isinstance(getattr(ex, "reason", None), (socket.timeout, TimeoutError)):
        return _timeout("send_timeout")
    if isinstance(ex, OSError):
        return "network_error"
    return "failed"


class EmailChannel:
    """Gmail SMTP over TLS. transport(host, port, user, password, to, message_bytes, timeout)."""

    def __init__(self, secrets, cfg, transport=None):
        if transport is None:
            raise InjectionRequired("EmailChannel needs an injected transport (the real one is wired in production.py)")
        self.secrets, self.cfg, self.transport = secrets, cfg, transport

    def __repr__(self):
        return "EmailChannel(%s)" % self.cfg.smtp_host

    def ready(self):
        try:
            return self.secrets.present("email") and self.secrets.present("gmail_app_password")
        except KeyStoreUnavailable:
            return False

    def send(self, subject, body, to=None):
        """'sent' or a failure category. `to` may only be CJ's own configured address."""
        try:
            own = self.secrets.read("email")
            password = self.secrets.read("gmail_app_password")
        except KeyStoreUnavailable:
            return "no_secret"
        if not own or not password or not _ADDRESS.match(own):
            return "no_secret"
        if to is not None and str(to).strip().lower() != own.lower():
            return "refused_recipient"
        msg = email.message.EmailMessage()
        msg["From"] = own
        msg["To"] = own
        msg["Subject"] = _one_line(subject)
        msg.set_content(str(body))
        try:
            self.transport(self.cfg.smtp_host, self.cfg.smtp_port, own, password, own, msg.as_bytes(), SEND_TIMEOUT_S)
        except Exception as ex:  # never re-raised: its text could hold the address
            return _category(ex)
        finally:
            password = None  # noqa: F841 - a str cannot be wiped; drop the reference at once
        return "sent"


def _status(code):
    if 200 <= code < 300:
        return "sent"
    if code in (401, 403):
        return "auth_error"
    return "http_error"


class PushChannel:
    """ntfy. transport(method, url, headers, body_bytes, timeout) -> (status, body_bytes)."""

    def __init__(self, secrets, cfg, transport=None):
        if transport is None:
            raise InjectionRequired("PushChannel needs an injected transport (the real one is wired in production.py)")
        self.secrets, self.cfg, self.transport = secrets, cfg, transport

    def __repr__(self):
        return "PushChannel(%s)" % self.cfg.ntfy_server

    def ready(self):
        try:
            return self.secrets.present("ntfy_topic")
        except KeyStoreUnavailable:
            return False

    def _topic(self):
        try:
            topic = self.secrets.read("ntfy_topic")
        except KeyStoreUnavailable:
            return None
        return topic if topic and _TOPIC.match(topic) else None

    def send(self, title, body, priority, tags, ack=None, topic=None):
        """'sent' or a failure category. `topic` may only be CJ's own configured topic. `ack`
        ({"id", "token"}) adds the Acknowledge button that posts to "<topic>-ack"."""
        own = self._topic()
        if own is None:
            return "no_secret"
        if topic is not None and topic != own:
            return "refused_recipient"
        doc = {"topic": own, "title": _one_line(title, 250), "message": str(body)[:3000],
               "priority": int(priority) if priority in (1, 2, 3, 4, 5) else 3,
               "tags": [t for t in str(tags).split(",") if re.fullmatch(r"[a-z_]{1,32}", t)]}
        if ack:
            doc["actions"] = [{"action": "http", "label": "Acknowledge", "clear": True, "method": "POST",
                               "url": "%s/%s-ack" % (self.cfg.ntfy_server, own),
                               "body": "ack %d %s" % (int(ack["id"]), ack["token"])}]
        try:
            status, _ = self.transport("POST", self.cfg.ntfy_server + "/", {"Content-Type": "application/json"},
                                       json.dumps(doc).encode("utf-8"), SEND_TIMEOUT_S)
        except Exception as ex:  # never re-raised: its text could hold the topic
            return _category(ex)
        return _status(status)

    def poll_acks(self, since):
        """([{"id", "message"}], newest id) from "<topic>-ack" since the last seen message id."""
        own = self._topic()
        if own is None:
            return [], since
        start = since if since and _MSG_ID.match(str(since)) else "10m"
        url = "%s/%s-ack/json?%s" % (self.cfg.ntfy_server, own, urllib.parse.urlencode({"poll": "1", "since": start}))
        try:
            status, raw = self.transport("GET", url, {}, None, SEND_TIMEOUT_S)
        except Exception:
            return [], since
        if status != 200:
            return [], since
        out = []
        for line in raw.decode("utf-8", "replace").splitlines()[:200]:
            try:
                m = json.loads(line)
            except ValueError:
                continue
            if isinstance(m, dict) and m.get("event") == "message" and _MSG_ID.match(str(m.get("id", ""))):
                out.append({"id": str(m["id"]), "message": str(m.get("message", ""))[:200]})
        return out, (out[-1]["id"] if out else since)


class HeartbeatChannel:
    """The dead-man's switch ping (D14, D21 grant a): POST <configured https URL> with body "OK" or
    "PAUSED". Only the URL from Credential Manager is ever pinged."""

    def __init__(self, secrets, transport=None):
        if transport is None:
            raise InjectionRequired("HeartbeatChannel needs an injected transport (the real one is wired in production.py)")
        self.secrets, self.transport = secrets, transport

    def __repr__(self):
        return "HeartbeatChannel()"

    def ready(self):
        try:
            return self.secrets.present("healthchecks_url")
        except KeyStoreUnavailable:
            return False

    def ping(self, status):
        if status not in ("OK", "PAUSED", "TEST"):
            return "failed"
        try:
            url = self.secrets.read("healthchecks_url")
        except KeyStoreUnavailable:
            return "no_secret"
        parts = urllib.parse.urlsplit(url or "")
        if parts.scheme != "https" or not parts.hostname or parts.username or parts.password or parts.fragment:
            return "no_secret"
        try:
            code, _ = self.transport("POST", url, {"Content-Type": "text/plain"}, status.encode("ascii"), SEND_TIMEOUT_S)
        except Exception as ex:  # never re-raised: its text could hold the URL
            return _category(ex)
        return _status(code)


def _connect(address, timeout=socket._GLOBAL_DEFAULT_TIMEOUT, source_address=None, **_kw):
    """socket.create_connection for the real transports (S4BR-01, D31): the host is looked up once,
    as the bounded operation's DNS phase (its own deadline), then each address found is tried with
    a socket that is registered for the deadline BEFORE it connects, so an abandoned connect is shut
    too."""
    host, port = address
    with outbound.resolving():
        found = socket.getaddrinfo(host, port, 0, socket.SOCK_STREAM)
    err = None
    for family, kind, proto, _name, addr in found:
        sock = socket.socket(family, kind, proto)
        on_abort(lambda sock=sock: shut(sock))
        try:
            if timeout is not socket._GLOBAL_DEFAULT_TIMEOUT:
                sock.settimeout(timeout)
            if source_address:
                sock.bind(source_address)
            sock.connect(addr)
            return sock
        except OSError as ex:
            err = ex
            sock.close()
    raise err if err is not None else OSError("the name has no address")


class _ResolvedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._create_connection = _connect


class _ResolvedHTTPConnection(http.client.HTTPConnection):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._create_connection = _connect


class _ResolvedHTTPSHandler(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return self.do_open(_ResolvedHTTPSConnection, req, context=self._context)


class _ResolvedHTTPHandler(urllib.request.HTTPHandler):
    """Plain HTTP reached only by a redirect (http_transport refuses an http URL) and the loopback tests."""

    def http_open(self, req):
        return self.do_open(_ResolvedHTTPConnection, req)


def _open(req, sock_timeout):
    """urlopen with the certificate-checking context, every connection made by _connect."""
    opener = urllib.request.build_opener(_ResolvedHTTPSHandler(context=client_context()), _ResolvedHTTPHandler())
    return opener.open(req, timeout=sock_timeout)


def _http_once(method, url, headers, body, sock_timeout):
    req = urllib.request.Request(url, data=body, headers=dict(headers, **{"User-Agent": "jarvis-engine"}), method=method)
    try:
        r = _open(req, sock_timeout)
    except urllib.error.HTTPError as ex:
        ex.close()
        return ex.code, b""
    with r:
        sock = response_socket(r)
        if sock is not None:
            on_abort(lambda: shut(sock))
        return r.status, r.read(256 * 1024)


def http_transport(method, url, headers, body, timeout):
    """The real HTTPS transport for ntfy and the watchdog: https only, certificate checks on.
    `timeout` is the whole request's wall-clock deadline (S4B-03): the request runs in a bounded
    worker and raises OperationTimeout past it, with its connection shut. A DNS stall: DnsTimeout,
    after DNS_TIMEOUT_S. Every outbound worker place taken: OutboundBusy, nothing started (D31)."""
    if urllib.parse.urlsplit(url).scheme != "https":
        raise ValueError("https only")
    return bounded(_http_once, method, url, headers, body, min(timeout, SOCKET_TIMEOUT_S), deadline_s=timeout,
                   dns_s=DNS_TIMEOUT_S)


class _NamedSMTP:
    """A1-05: without local_hostname smtplib names itself with socket.getfqdn() (a reverse lookup of
    this PC, and for a dotless answer gethostbyname(gethostname())), which no deadline here covers
    and which tells the server this PC's name. Every session gives EHLO_NAME instead."""

    def __init__(self, host="", port=0, local_hostname=None, **kwargs):
        super().__init__(host, port, EHLO_NAME if local_hostname is None else local_hostname, **kwargs)


class _OneLogin:
    """A107-02a: log in with ONE method (PLAIN, else LOGIN). smtplib's own login() tries the next
    advertised method after a refusal, and Gmail hangs up on that second try, so a wrong app
    password (535) surfaced as SMTPServerDisconnected ("failed"). Here the 535 is the answer:
    SMTPAuthenticationError, "auth_error"."""

    def login(self, user, password, *, initial_response_ok=True):
        self.ehlo_or_helo_if_needed()
        if not self.has_extn("auth"):
            raise smtplib.SMTPNotSupportedError("SMTP AUTH extension not supported by server.")
        advertised = self.esmtp_features["auth"].upper().split()
        method = next((m for m in ("PLAIN", "LOGIN") if m in advertised), None)
        if method is None:
            raise smtplib.SMTPException("No suitable authentication method found.")
        self.user, self.password = user, password
        try:
            return self.auth(method, getattr(self, "auth_" + method.lower()), initial_response_ok=initial_response_ok)
        finally:
            self.password = None


class _AbortableSMTP:
    """Registers the session's socket (once connected; for SMTP_SSL once TLS is up) for the deadline."""

    def _get_socket(self, host, port, timeout):
        s = super()._get_socket(host, port, timeout)
        on_abort(lambda: shut(s))
        return s


class _ResolvedSMTP(smtplib.SMTP):
    """smtplib's connect step made by _connect (S4BR-01). It sits after SMTP_SSL in the classes
    below, so SMTP_SSL wraps the socket _connect made in TLS."""

    def _get_socket(self, host, port, timeout):
        if timeout is not None and not timeout:
            raise ValueError("Non-blocking socket (timeout=0) is not supported")
        return _connect((host, port), timeout, self.source_address)


class GuardedSMTPSSL(_OneLogin, _NamedSMTP, _AbortableSMTP, smtplib.SMTP_SSL, _ResolvedSMTP):
    """The real one: implicit TLS (Gmail, port 465)."""


class GuardedSMTP(_OneLogin, _NamedSMTP, _AbortableSMTP, _ResolvedSMTP):
    """Plain SMTP: only for the loopback deadline tests (the real transport is GuardedSMTPSSL)."""


def smtp_transport(host, port, user, password, to, message_bytes, timeout, smtp_factory=None):
    """The real Gmail transport: implicit TLS with certificate checks, one message to `to`.
    `timeout` is the whole session's wall-clock deadline (S4B-03): connect, greeting, login and
    the message run in a bounded worker; past it the session's socket is shut and OperationTimeout
    is raised. `smtp_factory(host, port, socket_timeout)` exists for the loopback tests only."""
    factory = smtp_factory or (lambda h, p, t: GuardedSMTPSSL(h, p, local_hostname=EHLO_NAME,
                                                              context=client_context(), timeout=t))

    def session():
        with factory(host, port, min(timeout, SOCKET_TIMEOUT_S)) as s:
            s.login(user, password)
            s.sendmail(user, [to], message_bytes)
    bounded(session, deadline_s=timeout, dns_s=DNS_TIMEOUT_S)
