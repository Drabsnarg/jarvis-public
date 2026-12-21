# TLS trust note (A107-01, 2026-10-27)

The engine has one TLS client context, `jarvis_engine.outbound.client_context()` (channels re-exports it). Alert email (smtp.gmail.com:465), phone push (ntfy.sh), the watchdog ping (hc-ping.com) and the provider calls (`openai_compat`) all use it.

## The bug

On v1.0.2 every watchdog heartbeat failed with `network_error`. Under that word was an `ssl.SSLCertVerificationError`: "unable to get issuer certificate". Gmail and ntfy were fine.

## Root cause (CONFIRMED on DRABSNARGS-PC, 2026-10-27, logs in `70_LOGS/a107_tls/`)

1. **What hc-ping.com serves**, the same on all four A records (`openssl s_client -showcerts`):
   leaf `CN=hc-ping.com` ← `Sectigo Public Server Authentication CA DV E36` ← `Sectigo Public Server Authentication Root E46`. That last cert is the **cross-signed** one, issued by `USERTrust ECC Certification Authority`.
2. **The Windows stores** (`ssl.enum_certificates`, `stores_before.txt`):
   - ROOT holds the self-signed `USERTrust ECC Certification Authority`, trusted for server auth.
   - ROOT does **not** hold `AAA Certificate Services`.
   - CA (the intermediate store) holds a **cross-certificate**: the same name and key `USERTrust ECC Certification Authority`, but issued by `AAA Certificate Services`, with trust ALL (sha256 `a6cf64db…def3ea`).
3. **What Windows builds** with downloads disabled (`windows_chain.txt`): leaf → DV E36 → Root E46 (cross) → USERTrust ECC (self-signed root). It succeeds.
4. **What OpenSSL does.** Python's `load_default_certs()` loads the CA store **and** the ROOT store as *trusted* certificates. OpenSSL does not treat the CA store as a cache: every loaded cert is trusted. To find the issuer of Root E46 it looks up `USERTrust ECC Certification Authority` and finds two trusted certs with that name. It takes one of them:
   - If it takes the self-signed root, the chain ends there: OK.
   - If it takes the AAA cross-cert, it next needs `AAA Certificate Services`. That is nowhere, so it fails with "unable to get issuer certificate" (code 2). The chain was built from trusted certs only, so OpenSSL tries no other path.
5. **Which one wins depends on the store's contents and order**, not on the server:
   - `prove_order.txt`: the two certs alone fail in one load order and pass in the other.
   - 15 of 20 random subsets of the real CA store fail.
   - `prove_cause.txt`: the full ROOT+CA set fails on all 4 addresses; the same set without that one cross-cert passes on all 4.
   - So any change to the stores can flip the result. That fits CJ's observation: OK first, then FAILED right after an SChannel fetch (`Invoke-WebRequest`). SChannel/CAPI2 caches the certificates it fetches into the CA store.
   - HYPOTHESIS (not proven, because it would mean changing a store): that fetch added a certificate to the CA store and reordered it. The internal order rule of OpenSSL 3.0's store lookup was not traced. The result is order-dependent either way, and that is CONFIRMED.

## The fix

`client_context()` trusts **only the Windows ROOT store's self-issued certificates marked for server authentication** (`outbound.trust_anchors`). It reads them at each call, so Windows' own root updates count. It never loads the CA store.

**A chain may end only at a genuinely self-signed certificate (A107-C01, 2026-10-28).** "Self-issued" (the same issuer and subject name) does not prove "self-signed": a CA key-rollover certificate has its CA's name as both issuer and subject but is signed by the CA's *other* key. By default OpenSSL does **not** check the signature of the self-signed-looking certificate that ends a chain, so such a certificate in ROOT used to be accepted as an anchor (Codex's probe, `70_LOGS/codex_a107_trust_probe.txt`). `client_context()` now sets OpenSSL's `X509_V_FLAG_CHECK_SS_SIGNATURE` (`0x4000`, `outbound.VERIFY_CHECK_SS_SIGNATURE`; the `ssl` module has no name for it) on the context's `verify_flags`. With it, OpenSSL verifies the ending certificate's signature with its own key, so that certificate is refused ("certificate signature failure"). If the flag does not stick on some OpenSSL build, no root is loaded at all and every check fails (`certificate_error`).

Why the OpenSSL flag and not a check of our own: stdlib-only, a check at load time would need RSA and ECDSA (P-256/P-384) signature verification written by hand in Python, on the trust path. The flag uses OpenSSL's own verification code at the moment the chain is built, which is the decision that matters. It is one line and it can only refuse more.

What stays on:
- `CERT_REQUIRED` and `check_hostname`.
- No `VERIFY_X509_PARTIAL_CHAIN`, so a ROOT certificate that OpenSSL does not consider self-signed (for example a rollover certificate whose key identifiers name another key) can never end a chain.
- `X509_V_FLAG_CHECK_SS_SIGNATURE`: the certificate that does end it must verify with its own key (A107-C01).
- No `set_default_verify_paths` (so `SSL_CERT_FILE` is ignored).
- No file bundle. Stdlib only.
- An empty or unreadable ROOT store means every check fails (`certificate_error`). It never means an unchecked connection.

Live result with the fixed context (`probe_after_fix.txt`, `check_tls_repo_ps51.txt`, `check_tls_repo_ps7.txt`): all 4 hc-ping.com addresses, smtp.gmail.com and ntfy.sh are OK. These were handshakes only. With v1.0.2's code (`check_tls_deployed_v102.txt`), hc-ping.com still fails on all 4 addresses.

## Options weighed

| Option | Verdict | Why |
|---|---|---|
| **ROOT store only, self-issued, server-auth** | **Chosen** | Trust anchors come from the one list Windows trusts as roots, kept up to date by Windows. Intermediates come from the server, as TLS intends. Gmail, ntfy and hc-ping all send their full chains (checked). A cached intermediate can never act as an anchor, so this whole class of order-dependent failure is gone. |
| Keep ROOT+CA, add `VERIFY_X509_PARTIAL_CHAIN` | Rejected | It would make every cert in the CA cache a trust anchor, including intermediates any program added and ones Windows would no longer chain. That widens trust. |
| Ship a small pinned root set in the release | Rejected | It goes stale (roots rotate, servers change CAs). A root change would need a new release, and it ignores Windows' own root removals. Kept as a fallback idea only. |
| `CERT_NONE` / `check_hostname=False` / a downloaded bundle | Forbidden | Out of bounds by CJ's rules. |

## Trade-offs and limits

- **A server that does not send its intermediates** now fails as `certificate_error`, where an intermediate cached in the CA store used to rescue it. That is fail-closed. None of the engine's servers does this today. Python never fetched missing intermediates (AIA) either.
- **Windows fills ROOT lazily.** A root that Microsoft trusts but that has not been fetched to this PC yet is missing until Windows fetches it. That happens whenever Windows itself verifies a site under that root, for example Edge or `Invoke-WebRequest`. Until then that host fails with `certificate_error`. `check-tls.ps1` shows it per host.
- **Same-name certificates inside ROOT.** Two genuinely self-signed roots with the same name and different keys are told apart by OpenSSL's key-identifier and signature checks. Correction (A107-C01): the earlier wording here said OpenSSL "still checks the signature" of the anchor. It did not: OpenSSL skips the signature of a self-signed-looking anchor unless `X509_V_FLAG_CHECK_SS_SIGNATURE` is set, which it now is.
- **Known limit (A107-C01): a rollover certificate beside its genuine root.** If ROOT held both a genuine self-signed root and a self-issued certificate with the same name and the same key but signed by another key, OpenSSL picks one of the two by load order as the leaf's issuer and tries no other. Picking the rollover certificate is refused ("certificate signature failure"). So that host can fail closed (`certificate_error`) depending on order. It is never accepted through the rollover certificate (`test_beside_the_genuine_root_it_fails_closed_or_verifies`). Windows' root program ships self-signed roots, and none of the engine's three servers is affected (`70_LOGS/a107_c01_check_tls.txt`). Removing the order dependence would need our own signature check at load time (see above); it is not built.
- **Self-issued test** (`outbound.self_issued`): the issuer and subject name bytes must be identical. This is only a first filter. Real roots encode them identically. A cert that does not parse is never an anchor. Being self-issued alone never makes a certificate an anchor.
- HYPOTHESIS, not tested: a ROOT certificate whose own signature uses a digest OpenSSL 3 rejects (an old MD5-signed root) now fails as an anchor, where before its signature was never checked. None of the engine's servers chains to such a root.
- **The Disallowed store** is not consulted. That was already true of Python's `load_default_certs`, so nothing changes here.
- Off Windows (never the engine's platform), the platform's default trust is used.

## Tests

`40_TESTS/test_tls_trust.py`:
- A throwaway P-256 PKI built at run time (`tls_support.py`: no key is committed) and a loopback TLS server, mirroring hc-ping's shape.
- Seeded store layouts reproduce the order-dependent failure through the old `load_default_certs`. The new context verifies all 20 layouts. The test failed first on the old code (`70_LOGS/a107_01_before.txt`).
- A107-C01 (`SelfSignedAnchorsOnly`, a throwaway key-rollover PKI, `tls_support.Rollover`): Codex's case, a same-name intermediate signed by another key alone in ROOT, is refused. It failed first on the old code (`70_LOGS/a107_c01_before.txt`). So is the same certificate with key identifiers, and its parent alone. The genuine self-signed root verifies. The flag is on. If the flag does not stick, no root is read and the check fails.
- Also covered: host-name mismatch refused; an intermediate alone, an unrelated root, an empty store and a non-server-auth root all refused; `SSL_CERT_FILE` ignored; the self-issued parser fails closed; the real watchdog transport works over loopback; `check_tls.py` prints OK or the reason per address.

## Tools

- `30_SCRIPTS/check-tls.ps1` (CJ-run, read-only): one handshake per address of smtp.gmail.com:465, ntfy.sh and hc-ping.com with the engine's own context, OK or the reason per address.
- It uses `C:\Jarvis\current\20_SRC` when present, else the repo. `-CodeRoot` picks another.
