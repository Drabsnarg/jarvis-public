# Independent Google checkpoint audit — 2026-10-31

Candidate reviewed: `6912fdd7ed683e2bd1fbfbbfad349d89c33de5cb`. Reviewer configured as `gpt-6.1-terra`; runtime identity beyond that configuration was not exposed. Builder identified itself as Codex based on GPT-6; exact SKU not exposed. This is a focused independent review, not a full release certification.

## Verdict: NEEDS CORRECTIONS

The expected outbound-capacity failure escapes the Google HTTP boundary, leaving the user without a controlled error. Real provider and Windows protection acceptance remain unverified, and full release validation is outside this focused audit.

## Finding

### MEDIUM — Outbound capacity/offline refusal escapes Google request handling

**Confidence: CONFIRMED by exact code path.** `20_SRC/jarvis_engine/google_transport.py:29` invokes `outbound.bounded`, which raises `OutboundBusy` when its worker cap is full; `OutboundOffline` inherits from it (`outbound.py:49`). Neither exception derives from the classes caught by `20_SRC/jarvis_gui/runtime.py:890` or `:924`. Thus a Google callback or manual read hitting this expected condition escapes the route's controlled error response. In the callback, `accounts.py:75` consumes the OAuth state before the exchange at line 93, so the user must start sign-in again. Expected behavior is a clear, bounded refusal with a restart instruction when applicable. Catch and translate these expected errors at the Google boundary, preserving the one-use state and refresh semantics; add fake transport tests for callback and manual read under both capacity and offline refusal. This finding is based on source tracing; a live HTTP saturation reproduction was not performed.

## What works

- Independently ran `python -m unittest test_google_accounts test_google_mail` with `PYTHONDONTWRITEBYTECODE=1` and project test/source paths. **41 tests passed** in 7.946 seconds. These include fake Google/protection, scoped accounts, replay and send behavior, and local browser workflows. They do not establish real Google, Windows DPAPI, network or provider acceptance.
- Source inspection found account revision invalidation on sign-in, protected account-bound references, exact selected scope comparison, one-use approval and account-level durable send reservation. Native sign-in is refused from the private listener.
- Confirmed project drive `T:` is labeled `AITOOLS` and candidate HEAD matched the SHA above. Existing unrelated untracked files were left untouched.

## What could not be checked

Real Google OAuth, Gmail, Calendar and revocation, native Windows DPAPI and actual credentials/certificate stores were explicitly outside this review. Live Tailscale/phone, full candidate suite, release installer and backup/rollback acceptance were not checked here. A separate release investigation is necessary for these. No provider network request was made.

## Recheck — correction at `58f0ed0ae7d06484269c1efcfe18514e097bc4f5`

**CONFIRMED corrected for the reported code path.** `GoogleHTTPS` now converts `OutboundBusy`, including `OutboundOffline`, to `ValueError`, which both Google runtime entry points already translate to a controlled 409. The new fake-outbound callback test checks both exceptions, consumed state, replay refusal and no provider invocation. I independently reran the Google suites at the corrected commit: **42 tests passed in 9.863 seconds**, using fake providers and protection. Manual-read error translation follows the same transport and runtime catch path by inspection; a separate HTTP manual-read saturation test was not run. The original finding is closed for this focused review. This does not establish release readiness or resolve the separate backup/recovery review.
