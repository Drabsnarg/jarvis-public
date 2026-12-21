# Independent audit: native private login repair

Audited HEAD: 24cbbc1d0d1b747e0720baf1f2e82ff0bd920294

Date: 2026-11-01. Separate Codex reviewer agent, same model family; different-model review is not claimed. Read-only source review; reviewer wrote only audit/log evidence and made no git operations. Project location and AITOOLS volume label verified. No live password, hash, cookie, installed data or Tailscale configuration was read or changed.

## Verdict

**READY** for this narrow native-login source repair, subject to the existing installation/recovery gates and actual installed HTTPS login acceptance. Native Edge form submission now succeeds while Origin:null and mismatched origins remain refused.

## Findings

No unresolved CRITICAL, HIGH or MEDIUM issue established in this patch.

**HIGH, CONFIRMED corrected code path:** `20_SRC/jarvis_gui/server.py:192` previously emitted Referrer-Policy:no-referrer on private login HTML. The release owner's original native-form reproduction (`70_LOGS/native_form_before.txt`) records HTTP403 Exact private HTTPS Origin required. The earlier browser test used fetch rather than the rendered form and missed the real submission behavior. The repair lets the private handler select same-origin policy (`20_SRC/jarvis_gui/private_access.py:123`) while keeping the local handler default no-referrer. Native Edge requestSubmit now successfully signs in, reaches authenticated pages, expires/re-authenticates, and signs out. This closes the demonstrated native-login failure; no weakening of null-Origin rejection was introduced. Recommended fix is implemented and verified.

## What works

- **CONFIRMED:** Independent run of test_private_access plus test_private_access_browser: 24 tests, 42.333 seconds, all pass, no skips. Evidence: `70_LOGS/native_login_independent_tests.txt`. The run used final production code; two additional test assertions were committed during the run and rechecked separately afterward.
- **CONFIRMED:** Exact committed tests rerun at audited HEAD: native policy/null-Origin/authentication checks pass (`70_LOGS/native_login_independent_final_policy.txt`, one test); configured :9443 Host/Origin/session behavior passes (`70_LOGS/native_login_independent_final_exact.txt`, one test).
- **CONFIRMED:** Independent extra test sees Referrer-Policy:same-origin on private login and HTTP403 for Origin:null, unrelated HTTPS origin, wrong scheme and wrong port; direct base Handler._send invocation still produces no-referrer. Evidence: `70_LOGS/native_login_independent_extra.txt`, one passing test.
- **CONFIRMED:** Real Edge test submits the actual form with requestSubmit instead of fetch; browser evidence confirms sphere, authenticated session, Monitor, narrow viewport, Chat, remote local-operation refusal, navigation, reload, expiry redirect and logout. It also verifies exactly one fixture chat record and no remaining session token.
- **CONFIRMED:** Review of diff shows only the per-handler response policy, native-form regression, direct policy/null-Origin assertions and regenerated service pins. Exact Origin enforcement in PrivateHandler._origin_ok remains unchanged; POST authentication, application-token requirement, remote allowlist and canonical port validation remain unchanged. Re-pin checker reports every service pin current.

## What could not be checked

The browser fixture uses an HTTP loopback proxy, translates only its exact origin to the configured synthetic HTTPS origin, and never translates null to a trusted origin. It does not prove actual Tailscale TLS, proxy headers, remote-device access or installed login. Those require release-owner/user acceptance at the actual :9443 URL after installation. No actual passphrase was requested or printed.

No full regression, installer/rollback fixture suite, deployed manifest, backup/restore state or different-model review was rerun by this independent reviewer. User's expedited test scope does not remove mandatory release integrity and recovery gates. Existing 443/8443 preservation, unchanged Tailscale identity and Funnel-disabled state remain release-owner checks, not conclusions of this source audit.
