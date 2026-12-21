"""A throwaway test PKI for the A107-01 trust tests (not a test module), stdlib only.

Builds ECDSA P-256 certificates in pure Python at run time (no key is ever committed) and runs a
loopback TLS server that presents them. The shape mirrors what hc-ping.com served on 2026-10-27:

  AAA      self-signed, held by NO store (the root this PC lacks: "AAA Certificate Services")
  U        self-signed root, in the fake ROOT store ("USERTrust ECC Certification Authority")
  U_CROSS  U's subject and key, issued by AAA, in the fake CA store (the cached cross-certificate)
  D        an intermediate issued by U, sent by the server
  LEAF     localhost / 127.0.0.1, issued by D, sent by the server

A client that holds both U and U_CROSS as trusted certificates may pick U_CROSS as D's issuer and
then fail on the missing AAA ("unable to get issuer certificate"), depending on their order.
The keys are generated with a non-cryptographic nonce source: test use only.
"""
import datetime as dt
import hashlib
import http.server
import os
import secrets
import socket
import ssl
import tempfile
import threading

# ---------------------------------------------------------------- P-256
P = 0xFFFFFFFF00000001000000000000000000000000FFFFFFFFFFFFFFFFFFFFFFFF
A = P - 3
N = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551
G = (0x6B17D1F2E12C4247F8BCE6E563A440F277037D812DEB33A0F4A13945D898C296,
     0x4FE342E2FE1A7F9B8EE7EB4A7C0F9E162BCE33576B315ECECBB6406837BF51F5)


def _add(p1, p2):
    if p1 is None:
        return p2
    if p2 is None:
        return p1
    (x1, y1), (x2, y2) = p1, p2
    if x1 == x2 and (y1 + y2) % P == 0:
        return None
    if p1 == p2:
        lam = (3 * x1 * x1 + A) * pow(2 * y1, -1, P) % P
    else:
        lam = (y2 - y1) * pow(x2 - x1, -1, P) % P
    x3 = (lam * lam - x1 - x2) % P
    return x3, (lam * (x1 - x3) - y1) % P


def _mul(k, pt=G):
    out = None
    while k:
        if k & 1:
            out = _add(out, pt)
        pt = _add(pt, pt)
        k >>= 1
    return out


class Key:
    def __init__(self):
        self.d = secrets.randbelow(N - 1) + 1
        self.pub = _mul(self.d)

    def point(self):
        return b"\x04" + self.pub[0].to_bytes(32, "big") + self.pub[1].to_bytes(32, "big")

    def sign(self, data):
        e = int.from_bytes(hashlib.sha256(data).digest(), "big")
        while True:
            k = secrets.randbelow(N - 1) + 1
            r = _mul(k)[0] % N
            s = pow(k, -1, N) * (e + r * self.d) % N
            if r and s:
                return seq(integer(r), integer(s))

    def pem(self):
        body = seq(integer(1), tlv(0x04, self.d.to_bytes(32, "big")), tlv(0xA0, oid(OID_P256)),
                   tlv(0xA1, bitstring(self.point())))
        return _pem("EC PRIVATE KEY", body)


# ---------------------------------------------------------------- DER
def tlv(tag, content):
    n = len(content)
    if n < 0x80:
        head = bytes([n])
    else:
        raw = n.to_bytes((n.bit_length() + 7) // 8, "big")
        head = bytes([0x80 | len(raw)]) + raw
    return bytes([tag]) + head + content


def seq(*parts):
    return tlv(0x30, b"".join(parts))


def integer(n):
    return tlv(0x02, n.to_bytes(n.bit_length() // 8 + 1, "big"))


def oid(dotted):
    nums = [int(x) for x in dotted.split(".")]
    out = bytes([40 * nums[0] + nums[1]])
    for n in nums[2:]:
        chunk = [n & 0x7F]
        n >>= 7
        while n:
            chunk.append(0x80 | (n & 0x7F))
            n >>= 7
        out += bytes(reversed(chunk))
    return tlv(0x06, out)


def bitstring(data):
    return tlv(0x03, b"\x00" + data)


def _pem(label, der):
    import base64
    b = base64.encodebytes(der).decode("ascii").replace("\n", "")
    lines = [b[i:i + 64] for i in range(0, len(b), 64)]
    return "-----BEGIN %s-----\n%s\n-----END %s-----\n" % (label, "\n".join(lines), label)


OID_P256 = "1.2.840.10045.3.1.7"
ECDSA_SHA256 = seq(oid("1.2.840.10045.4.3.2"))


def name(cn):
    return seq(tlv(0x31, seq(oid("2.5.4.10"), tlv(0x0C, b"Jarvis Test PKI"))),
               tlv(0x31, seq(oid("2.5.4.3"), tlv(0x0C, cn.encode("utf-8")))))


def _time(t):
    return tlv(0x17, t.strftime("%y%m%d%H%M%SZ").encode("ascii"))


def _ext(dotted, value, critical=False):
    return seq(oid(dotted), *([tlv(0x01, b"\xff")] if critical else []), tlv(0x04, value))


def key_id(key):
    """A subject key identifier for `key` (SHA-1 of the public point, RFC 5280 method 1)."""
    return hashlib.sha1(key.point()).digest()


def cert(subject, key, issuer, issuer_key, ca, dns=None, key_ids=False):
    """One X.509 v3 certificate (DER): `subject` with `key`, signed by `issuer_key`. With `key_ids`,
    it carries subject and authority key identifiers (of `key` and `issuer_key`)."""
    now = dt.datetime.now(dt.timezone.utc)
    exts = [_ext("2.5.29.19", seq(tlv(0x01, b"\xff")) if ca else seq(), critical=True),
            _ext("2.5.29.15", bytes([0x03, 0x02, 0x01, 0x06]) if ca else bytes([0x03, 0x02, 0x07, 0x80]), critical=True)]
    if key_ids:
        exts.append(_ext("2.5.29.14", tlv(0x04, key_id(key))))
        exts.append(_ext("2.5.29.35", seq(tlv(0x80, key_id(issuer_key)))))
    if dns:
        exts.append(_ext("2.5.29.17", seq(tlv(0x82, dns.encode("ascii")), tlv(0x87, bytes([127, 0, 0, 1])))))
    spki = seq(seq(oid("1.2.840.10045.2.1"), oid(OID_P256)), bitstring(key.point()))
    tbs = seq(tlv(0xA0, integer(2)), integer(secrets.randbits(64) | 1), ECDSA_SHA256, name(issuer),
              seq(_time(now - dt.timedelta(days=1)), _time(now + dt.timedelta(days=30))), name(subject), spki,
              tlv(0xA3, seq(*exts)))
    return seq(tbs, ECDSA_SHA256, bitstring(issuer_key.sign(tbs)))


class Pki:
    """The certificates above (DER) and a folder with the server's chain and key files."""

    def __init__(self):
        k_aaa, k_u, k_d, k_leaf = Key(), Key(), Key(), Key()
        self.AAA = cert("Test AAA Certificate Services", k_aaa, "Test AAA Certificate Services", k_aaa, True)
        self.U = cert("Test USERTrust ECC", k_u, "Test USERTrust ECC", k_u, True)
        self.U_CROSS = cert("Test USERTrust ECC", k_u, "Test AAA Certificate Services", k_aaa, True)
        self.D = cert("Test DV E36", k_d, "Test USERTrust ECC", k_u, True)
        self.LEAF = cert("localhost", k_leaf, "Test DV E36", k_d, False, dns="localhost")
        self.dir = tempfile.mkdtemp(prefix="jarvis-tls-")
        self.chain = os.path.join(self.dir, "chain.pem")
        self.key = os.path.join(self.dir, "key.pem")
        with open(self.chain, "w") as f:
            f.write(ssl.DER_cert_to_PEM_cert(self.LEAF) + ssl.DER_cert_to_PEM_cert(self.D))
        with open(self.key, "w") as f:
            f.write(k_leaf.pem())

    def cleanup(self):
        for p in (self.chain, self.key):
            try:
                os.remove(p)
            except OSError:
                pass
        try:
            os.rmdir(self.dir)
        except OSError:
            pass


class Rollover:
    """A107-C01 (Codex's probe, 70_LOGS/codex_a107_trust_probe.py): a CA key rollover.

      PARENT      "Test Rollover CA", key A, self-signed
      INTER       "Test Rollover CA", key B, issued by key A: self-issued (same name) but NOT self-signed
      INTER_IDS   the same, with key identifiers (SKID of B, AKID of A)
      SELF        "Test Rollover CA", key B, self-signed: a genuine root for the same leaf
      LEAF        localhost, issued by key B; the server sends the leaf only

    With INTER (or INTER_IDS) alone in ROOT, nothing in ROOT is a genuine root for the leaf, so the
    check must fail. With SELF in ROOT it must pass."""

    def __init__(self):
        k_a, k_b, k_leaf = Key(), Key(), Key()
        cn = "Test Rollover CA"
        self.PARENT = cert(cn, k_a, cn, k_a, True)
        self.INTER = cert(cn, k_b, cn, k_a, True)
        self.INTER_IDS = cert(cn, k_b, cn, k_a, True, key_ids=True)
        self.SELF = cert(cn, k_b, cn, k_b, True)
        self.LEAF = cert("localhost", k_leaf, cn, k_b, False, dns="localhost")
        self.dir = tempfile.mkdtemp(prefix="jarvis-tls-")
        self.chain = os.path.join(self.dir, "chain.pem")
        self.key = os.path.join(self.dir, "key.pem")
        with open(self.chain, "w") as f:
            f.write(ssl.DER_cert_to_PEM_cert(self.LEAF))
        with open(self.key, "w") as f:
            f.write(k_leaf.pem())

    cleanup = Pki.cleanup


class Layouts:
    """Store contents like a real PC's: U in ROOT and U_CROSS in CA among self-signed fillers whose
    names and positions come from a seed. Which of U and U_CROSS OpenSSL picks depends on how its
    store orders certificates of the same name, so some layouts fail the old ROOT+CA load (found
    2026-10-27: about 4 seeds in 10). Deterministic per seed: the names and the order are fixed."""

    def __init__(self, pki):
        import random
        import string
        self.pki, self.random, self.letters, self.key, self.cache = pki, random.Random, string.ascii_letters, Key(), {}

    def _filler(self, cn):
        if cn not in self.cache:
            self.cache[cn] = cert(cn, self.key, cn, self.key, True)
        return self.cache[cn]

    def stores(self, seed):
        """(root list, ca list) for this seed."""
        rng = self.random(seed)
        names = ["Test %s" % "".join(rng.choice(self.letters) for _ in range(rng.randint(3, 20)))
                 for _ in range(rng.randint(10, 60))]
        split = rng.randint(0, len(names))
        root = [self._filler(n) for n in names[:split]]
        ca = [self._filler(n) for n in names[split:]]
        root.insert(rng.randint(0, len(root)), self.pki.U)
        ca.insert(rng.randint(0, len(ca)), self.pki.U_CROSS)
        return root, ca


def fake_stores(root=(), ca=(), trust=True):
    """An ssl.enum_certificates stand-in: store name -> [(der, "x509_asn", trust)]. Records each call."""
    stores = {"ROOT": [(d, "x509_asn", trust) for d in root], "CA": [(d, "x509_asn", trust) for d in ca]}

    def enum(store):
        enum.asked.append(store)
        return list(stores.get(store, []))
    enum.asked = []
    return enum


class TlsServer:
    """A loopback HTTPS server presenting the Pki chain. Answers every GET/POST with 200 "ok"."""

    def __init__(self, pki):
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(pki.chain, pki.key)
        self.hits = 0
        outer = self

        class H(http.server.BaseHTTPRequestHandler):
            def _ok(self):
                outer.hits += 1
                n = int(self.headers.get("Content-Length") or 0)
                self.rfile.read(n)
                self.send_response(200)
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"ok")

            do_GET = do_POST = _ok

            def log_message(self, *a):
                pass

        class S(http.server.ThreadingHTTPServer):
            daemon_threads = True

            def get_request(self):
                sock, addr = self.socket.accept()
                return ctx.wrap_socket(sock, server_side=True, do_handshake_on_connect=False), addr

            def handle_error(self, request, client_address):
                pass  # a client that refused the certificate

        class Handler(H):
            def setup(self):
                try:
                    self.request.do_handshake()
                except (ssl.SSLError, OSError):
                    self.request.close()
                    raise
                super().setup()

        self.server = S(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def handshake(self, ctx, hostname="localhost"):
        """One client handshake with `ctx`; raises what wrap_socket raises."""
        with socket.create_connection(("127.0.0.1", self.port), timeout=5) as raw:
            with ctx.wrap_socket(raw, server_hostname=hostname):
                return True

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(5)
