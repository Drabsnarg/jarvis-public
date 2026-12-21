# Independent audit: explicit private HTTPS port

Date: 2026-11-01. Reviewed final source commit `5b63f19` (preceded by `3a74bf6`). Reviewer is a separate Codex agent, same model family; no different-model review claimed. No production code was edited by this reviewer. File/command access worked; project location and volume label AITOOLS verified. No installed credentials were accessed.

## Verdict

**READY** for the scoped source change and subsequent release gates. Exact configured HTTPS port matching, authentication, session revocation and remote authorization remain enforced. This verdict does not qualify deployment or claim actual tailnet/login acceptance; those are separate release-owner checks.

## Findings

No unresolved CRITICAL, HIGH or MEDIUM finding established in the reviewed scope.

**LOW, CONFIRMED, corrected before qualification:** `20_SRC/jarvis_gui/private_access.py:40` originally admitted port zero and URL spellings normalized by `urlsplit` (leading space, embedded newline, empty query/fragment delimiters). Such settings could prevent browser Origin matching and violate canonical validation. The independent probe reproduced these at `3a74bf6`; no authorization bypass was demonstrated. Recommended full reconstructed URL equality plus nonzero port validation is implemented at `5b63f19`, lines 52-56. Final probes reject every reproduced bad input and accept the requested :9443 origin. Evidence: `70_LOGS/https_port_independent_origins.txt`, `70_LOGS/https_port_independent_final_origins.txt`; committed regression `40_TESTS/test_private_access.py:126` passes. Status: closed.

## What works

- **CONFIRMED:** Final committed private-access suite: 23 tests, 38.193 seconds, all pass, no skips (`70_LOGS/https_port_independent_final_tests.txt`). Initial suite also passed 22/22 before the added canonical regression.
- **CONFIRMED:** Real loopback HTTP fixtures accept the target HTTPS authority, reject absent/wrong ports in Host and Origin, require password/session for data and preserve strict hostname labels and canonical syntax (`private_access.py:40-56,163-182`). This uses a simulated HTTPS proxy, with real HTTP requests to the loopback listener.
- **CONFIRMED:** Independent extra fixture passes: changing origin preserves the existing password hash, revokes the old session, accepts a fresh login, enforces exact X-Forwarded-Host and POST Origin including port, refuses remote private settings/dispatch/terminal/approvals/chat confirmation, rejects Funnel metadata, requires logout token and revokes logout session. Evidence: `70_LOGS/https_port_independent_extra.txt`, one test, 1.173 seconds. This extra ran before the final canonical-only correction; relevant authorization paths did not change.
- **CONFIRMED:** Committed tests cover rate/session/request limits, duplicate/framing refusal, all protected static/data families, explicit remote POST allowlist, post-body revocation, timeout/capacity recovery, disabled integrations and loopback binding. Code paths read: `private_access.py:78-115,135-224,262-270`.
- **CONFIRMED:** Re-pin verification reports every service pin current at final source. Configuration uses blank password input to retain the stored hash and increases revision for session invalidation; no need to read or replace a configured passphrase.

## What could not be checked

This independent review did not install, inspect live settings/secrets, modify Tailscale, or test actual certificates/tailnet HTTPS/browser login. The release owner must run installer integrity/backup/recovery gates, preserve v1.1.3, inspect Serve before/after adding only 9443, then demonstrate HTTPS authentication at the exact requested origin. No actual phone acceptance is claimed.

Forwarding headers can be forged by local programs; they do not attest traversal through Serve. Password/session and remote restrictions remain required. This is the previously accepted local trust boundary, not fixed by this port patch. Browser cookies are hostname scoped, not port scoped; the existing same-host HTTPS services must remain trusted. Exact Host/Origin checks still gate JARVIS requests.

No full regression, release-tool fixture rerun, destructive recovery drill, or different-model review was performed by this reviewer. Same-agent source verification is distinct from this separate-agent review, and neither substitutes for deployment acceptance.

Audited HEAD: 5b63f19438a3338a40a1797ca23b4c7113d70445
