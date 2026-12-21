"""A107-01: the engine's one TLS context (outbound.client_context, used by email, push, the watchdog
and the providers) trusts the Windows ROOT store's self-issued server-auth roots only, with
certificate and host-name checks on, and a chain ends only at a genuinely self-signed one (A107-C01).

The bug (CONFIRMED on DRABSNARGS-PC 2026-10-27, 10_DOCS/TLS_TRUST_NOTE.md): load_default_certs also
loads Windows' CA (intermediate) store. That store held a cross-certificate with the same name and
key as a trusted root but issued by a root this PC lacks; OpenSSL picked it as the anchor in some
store orders and every watchdog ping failed with "unable to get issuer certificate".

Everything here is loopback with a throwaway PKI built at run time (tls_support); the store is a
fake ssl.enum_certificates. Patching ssl.enum_certificates also feeds the OLD client_context (it
called load_default_certs, which reads the same function), so ReproducesTheBug fails on the old code.
"""
import os
import ssl
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine_support  # noqa: E402,F401 - puts 20_SRC on the path
import tls_support  # noqa: E402
from jarvis_engine import channels, outbound  # noqa: E402

SERVER_AUTH = "1.3.6.1.5.5.7.3.1"
CLIENT_AUTH = "1.3.6.1.5.5.7.3.2"


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pki = tls_support.Pki()
        cls.server = tls_support.TlsServer(cls.pki)

    @classmethod
    def tearDownClass(cls):
        cls.server.close()
        cls.pki.cleanup()

    def verifies(self, ctx, hostname="localhost"):
        try:
            return self.server.handshake(ctx, hostname)
        except ssl.SSLCertVerificationError as ex:
            self.last_error = ex
            return False


SEEDS = range(20)


class ReproducesTheBug(Base):
    def test_the_fixture_fails_the_old_way(self):
        """ROOT and CA loaded as trusted (load_default_certs): the result depends on the store's
        contents, and some layouts end the chain at the missing root, as hc-ping.com did."""
        layouts, failed = tls_support.Layouts(self.pki), []
        for seed in SEEDS:
            root, ca = layouts.stores(seed)
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            with mock.patch.object(ssl, "enum_certificates", tls_support.fake_stores(root, ca), create=True):
                ctx.load_default_certs(ssl.Purpose.SERVER_AUTH)
            if not self.verifies(ctx):
                self.assertEqual(self.last_error.verify_message, "unable to get issuer certificate")
                failed.append(seed)
        self.assertTrue(failed, "no layout reproduces the bug")
        self.assertLess(len(failed), len(SEEDS), "every layout fails: the fixture is not order-dependent")

    def test_engine_context_verifies_in_every_store_layout(self):
        layouts, failed, asked = tls_support.Layouts(self.pki), [], set()
        for seed in SEEDS:
            root, ca = layouts.stores(seed)
            enum = tls_support.fake_stores(root, ca)
            with mock.patch.object(ssl, "enum_certificates", enum, create=True):
                ctx = outbound.client_context()
            if not self.verifies(ctx):
                failed.append((seed, self.last_error.verify_message))
            asked.update(enum.asked)
        self.assertEqual(failed, [], "layouts that did not verify")
        self.assertEqual(asked, {"ROOT"}, "the CA (intermediate) store must never be loaded")

    def test_engine_context_verifies_with_the_cross_cert_in_the_ca_store(self):
        enum = tls_support.fake_stores(root=[self.pki.U], ca=[self.pki.U_CROSS])
        with mock.patch.object(ssl, "enum_certificates", enum, create=True):
            ctx = outbound.client_context()
        self.assertTrue(self.verifies(ctx), getattr(self, "last_error", None))
        self.assertNotIn("CA", enum.asked, "the CA (intermediate) store must never be loaded")

    def test_the_two_certificates_alone_fail_in_one_order(self):
        """The core of it: the same two trusted certificates, U loaded before U_CROSS, fail."""
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.load_verify_locations(cadata=self.pki.U + self.pki.U_CROSS)
        self.assertFalse(self.verifies(ctx))
        self.assertEqual(self.last_error.verify_message, "unable to get issuer certificate")

    def test_injected_enum_is_used(self):
        enum = tls_support.fake_stores(root=[self.pki.U], ca=[self.pki.U_CROSS])
        self.assertTrue(self.verifies(outbound.client_context(enum=enum)))
        self.assertEqual(enum.asked, ["ROOT"])


class TrustStaysStrict(Base):
    def test_a_cross_cert_planted_in_root_is_not_an_anchor(self):
        enum = tls_support.fake_stores(root=[self.pki.U, self.pki.U_CROSS])
        self.assertEqual(outbound.trust_anchors(enum), [self.pki.U])
        self.assertTrue(self.verifies(outbound.client_context(enum=enum)))

    def test_an_intermediate_alone_is_not_an_anchor(self):
        """No partial chains: D in ROOT is not self-issued, so nothing is trusted and the check fails."""
        enum = tls_support.fake_stores(root=[self.pki.D])
        self.assertEqual(outbound.trust_anchors(enum), [])
        self.assertFalse(self.verifies(outbound.client_context(enum=enum)))

    def test_an_unrelated_root_is_refused(self):
        enum = tls_support.fake_stores(root=[self.pki.AAA])
        self.assertFalse(self.verifies(outbound.client_context(enum=enum)))
        self.assertEqual(self.last_error.verify_message, "unable to get local issuer certificate")

    def test_an_empty_store_refuses_every_server(self):
        self.assertFalse(self.verifies(outbound.client_context(enum=tls_support.fake_stores())))

    def test_the_host_name_is_still_checked(self):
        enum = tls_support.fake_stores(root=[self.pki.U])
        self.assertFalse(self.verifies(outbound.client_context(enum=enum), hostname="other.example"))
        self.assertIn("Hostname mismatch", self.last_error.verify_message)

    def test_a_root_not_marked_for_server_auth_is_skipped(self):
        enum = tls_support.fake_stores(root=[self.pki.U], trust={CLIENT_AUTH})
        self.assertEqual(outbound.trust_anchors(enum), [])
        enum = tls_support.fake_stores(root=[self.pki.U], trust={SERVER_AUTH, CLIENT_AUTH})
        self.assertEqual(outbound.trust_anchors(enum), [self.pki.U])

    def test_other_encodings_and_duplicates(self):
        def enum(store):
            return [(self.pki.U, "pkcs_7_asn", True), (self.pki.U, "x509_asn", True), (self.pki.U, "x509_asn", True)]
        self.assertEqual(outbound.trust_anchors(enum), [self.pki.U])

    def test_checks_stay_on(self):
        ctx = outbound.client_context(enum=tls_support.fake_stores(root=[self.pki.U]))
        self.assertEqual(ctx.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(ctx.check_hostname)
        self.assertFalse(ctx.verify_flags & ssl.VERIFY_X509_PARTIAL_CHAIN)
        self.assertIsInstance(ctx, outbound._AbortableContext)

    def test_no_default_paths_or_environment_bundle(self):
        """SSL_CERT_FILE naming a bundle that would trust the server is not read."""
        bundle = os.path.join(self.pki.dir, "bundle.pem")
        with open(bundle, "w") as f:
            f.write(ssl.DER_cert_to_PEM_cert(self.pki.U))
        self.addCleanup(os.remove, bundle)
        with mock.patch.dict(os.environ, {"SSL_CERT_FILE": bundle}), \
                mock.patch.object(ssl.SSLContext, "load_default_certs", side_effect=AssertionError("not used")), \
                mock.patch.object(ssl.SSLContext, "set_default_verify_paths", side_effect=AssertionError("not used")):
            ctx = outbound.client_context(enum=tls_support.fake_stores())
        self.assertFalse(self.verifies(ctx))

    def test_self_issued_parser_fails_closed(self):
        self.assertTrue(outbound.self_issued(self.pki.U))
        self.assertTrue(outbound.self_issued(self.pki.AAA))
        for der in (self.pki.U_CROSS, self.pki.D, self.pki.LEAF, b"", b"\x30", b"\x30\x84\xff\xff\xff\xff",
                    self.pki.U[:40], b"\x04\x02ab"):
            self.assertFalse(outbound.self_issued(der), der[:8])


class SelfSignedAnchorsOnly(unittest.TestCase):
    """A107-C01: a ROOT certificate is an anchor only when it is genuinely self-signed. A key-rollover
    intermediate has the same issuer and subject name (self-issued) but is signed by its parent's
    other key; in ROOT it must not end the chain (Codex's probe, 70_LOGS/codex_a107_trust_probe.py)."""

    @classmethod
    def setUpClass(cls):
        cls.pki = tls_support.Rollover()
        cls.server = tls_support.TlsServer(cls.pki)

    @classmethod
    def tearDownClass(cls):
        cls.server.close()
        cls.pki.cleanup()

    def refused(self, roots):
        enum = tls_support.fake_stores(root=roots)
        ctx = outbound.client_context(enum=enum)
        self.assertEqual(enum.asked, ["ROOT"])
        try:
            self.server.handshake(ctx)
        except ssl.SSLCertVerificationError as ex:
            return ex.verify_message
        return None

    def test_the_fixture_is_self_issued_but_not_self_signed(self):
        self.assertTrue(outbound.self_issued(self.pki.INTER))
        self.assertTrue(outbound.self_issued(self.pki.INTER_IDS))
        self.assertNotEqual(self.pki.INTER, self.pki.SELF)

    def test_a_same_name_intermediate_in_root_is_refused(self):
        self.assertIsNotNone(self.refused([self.pki.INTER]), "a self-issued intermediate ended the chain")

    def test_a_same_name_intermediate_with_key_ids_in_root_is_refused(self):
        self.assertIsNotNone(self.refused([self.pki.INTER_IDS]))

    def test_its_parent_alone_is_not_the_leafs_root(self):
        self.assertIsNotNone(self.refused([self.pki.PARENT]))

    def test_the_genuine_self_signed_root_still_verifies(self):
        self.assertIsNone(self.refused([self.pki.SELF]))

    def test_beside_the_genuine_root_it_fails_closed_or_verifies(self):
        """Known limit (10_DOCS/TLS_TRUST_NOTE.md): with both in ROOT, OpenSSL takes one of the two
        same-name, same-key certificates as the leaf's issuer by load order and tries no other.
        Taking the rollover certificate is refused; nothing is ever accepted through it."""
        for roots in ([self.pki.INTER, self.pki.SELF], [self.pki.SELF, self.pki.INTER]):
            self.assertIn(self.refused(roots), (None, "certificate signature failure"))

    def test_the_self_signature_check_is_on(self):
        ctx = outbound.client_context(enum=tls_support.fake_stores(root=[self.pki.SELF]))
        self.assertTrue(ctx.verify_flags & outbound.VERIFY_CHECK_SS_SIGNATURE)
        self.assertEqual(outbound.VERIFY_CHECK_SS_SIGNATURE, 0x4000)

    def test_no_anchors_when_the_check_cannot_be_set(self):
        """If this OpenSSL drops the flag, no root is loaded: every check fails, none is weakened."""
        ignored = property(lambda self: ssl.VerifyFlags(ssl.VERIFY_X509_TRUSTED_FIRST), lambda self, v: None)
        enum = tls_support.fake_stores(root=[self.pki.SELF])
        with mock.patch.object(outbound._AbortableContext, "verify_flags", ignored):
            ctx = outbound.client_context(enum=enum)
        self.assertEqual(ctx.get_ca_certs(), [])
        self.assertEqual(enum.asked, [], "no root is read")
        with self.assertRaises(ssl.SSLCertVerificationError):
            self.server.handshake(ctx)


class ThroughTheRealTransport(Base):
    """The watchdog's real HTTPS transport (channels.http_transport) against the loopback server."""

    def test_the_heartbeat_transport_verifies_after_the_fix(self):
        enum = tls_support.fake_stores(root=[self.pki.U], ca=[self.pki.U_CROSS])
        with mock.patch.object(ssl, "enum_certificates", enum, create=True):
            status, body = channels.http_transport("POST", "https://localhost:%d/ping" % self.server.port,
                                                   {"Content-Type": "text/plain"}, b"TEST", 10)
        self.assertEqual((status, body), (200, b"ok"))


class CheckTlsScript(Base):
    """30_SCRIPTS/check_tls.py, the read-only check behind check-tls.ps1, against the loopback server."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "30_SCRIPTS"))
        import check_tls
        cls.check_tls = check_tls

    def run_check(self, enum, host="localhost"):
        lines = []
        resolve = lambda h, p, *a: [(None, None, None, "", ("127.0.0.1", p))]  # noqa: E731
        code = self.check_tls.run([(host, self.server.port, "test")], lambda: outbound.client_context(enum=enum),
                                  out=lines.append, resolve=resolve)
        return code, lines

    def test_ok_per_address(self):
        code, lines = self.run_check(tls_support.fake_stores(root=[self.pki.U], ca=[self.pki.U_CROSS]))
        self.assertEqual(code, 0, lines)
        self.assertTrue(lines[0].startswith("OK") and "issuer Test DV E36" in lines[0], lines)
        self.assertEqual(lines[-1], "Result: every address verified")

    def test_reason_per_address(self):
        code, lines = self.run_check(tls_support.fake_stores(root=[self.pki.AAA]))
        self.assertEqual(code, 1)
        self.assertIn("FAILED", lines[0])
        self.assertIn("certificate_error: unable to get local issuer certificate", lines[0])
        code, lines = self.run_check(tls_support.fake_stores(root=[self.pki.U]), host="other.example")
        self.assertIn("certificate_error: Hostname mismatch", lines[0])

    def test_the_hosts_are_the_three_alert_servers(self):
        self.assertEqual([(h, p) for h, p, _ in self.check_tls.HOSTS],
                         [("smtp.gmail.com", 465), ("ntfy.sh", 443), ("hc-ping.com", 443)])


if __name__ == "__main__":
    unittest.main()
