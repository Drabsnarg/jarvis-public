# v1.1.3 private-access maintenance qualification

## Verdict

**READY** for the established gated installer under CJ's scoped release authorization and D67. Focused mandatory security, service, data-integrity, backup, installer and rollback fixtures passed. This admits an immutable candidate to the installer; unchanged staged D4, matched backup, installed health and authentication setup remain mandatory. This is not a claim of active Serve, phone success or comprehensive different-model review.

Audited HEAD: `0a7c8658a5f90456fbe486c86b6fc4b68a076092`

Production source/tests equal independently reviewed `4a95bc931d243c135bac143dd30157e1be0fc17b`; the additional four files are README/qualification/capability documentation. Candidate version v1.1.3 was unused locally and on origin when checked. Discovery counts 1,426 tests, including skips; the immutable tag must declare `Tests: 1426` and the existing installer must enforce that exact D4 total.

## Findings, highest severity first

### MEDIUM — CONFIRMED child fixture volume mismatch, corrected

`40_TESTS/test_dashboard_service.py:236`: parent FakeVolumes reports an OS volume while the isolated child originally uses native answers against T:-hosted TEMP/TMP. All four UnderTheCore cases failed in 101.881 s. A separate captured native-child probe exits 2 with `dashboard: cannot start: DataRootRefused`. Expected: consistent synthetic volume identities in this isolated fixture, with genuine production refusal retained.

Correction injects only synthetic volume answers into that test child's BOOT; native path/link/file/handle validation stays active. Production launcher and data-root guards are unchanged. Child stderr is captured and emitted for diagnostics. Independent four-case rerun passes in 18.771 s; parent full affected run includes all 17 dashboard tests. An initial corrected run had four cleanup errors because stderr was closed before the cleanup reader; LIFO cleanup order was corrected and subsequent focused/independent runs pass. No test was skipped or suppression substituted for the failure.

### MEDIUM — CONFIRMED workspace setup placement defect, corrected

`20_SRC/jarvis_gui/static/settings.js:237`: private setup previously appended to the global hidden drawer when connections was rendered in a workspace. Expected: setup appears and refreshes within the requested workspace. Parent propagation and scoped lookup/save refresh correct this. Actual independent Edge test verifies visible controls in central Jarvis → AI & model and preserves all 28 node/Monitor checks.

### Historical proxy finding — CONFIRMED, accepted residual risk

`20_SRC/jarvis_gui/private_access.py:151`: forwarding headers do not prove tailscaled provenance. A same-user local program with JARVIS credentials can reach the restricted private listener without traversing Serve. Forged headers alone do not sign in. CJ explicitly accepts trusted same-user localhost software inside his local execution boundary. This changes deployment impact; it does not eliminate the finding or protect a compromised CJ account. Authentication, session, CSRF, binding and endpoint authorization requirements remain mandatory. Other devices still require existing tailnet permission and JARVIS login. No ACL/Funnel/public mapping changes are authorized.

## What works

- **CONFIRMED:** separate PRIVATE_ACCESS capability, persistent off default, INTEGRATION_PREVIEWS=False, other deferred routes blocked. Local configuration retains Host/Origin/token checks. Private configuration and administrative POSTs remain refused after login.
- **CONFIRMED:** dashboard-owned listener startup, post-commit settings apply, conflict diagnostic and save retry, port rebind, disable and shutdown/late-save serialization. Binding remains exactly 127.0.0.1; no background settings polling or parallel configuration system. Saving revokes sessions; disabling also closes the listener. Already admitted actions are not undone.
- **CONFIRMED:** unchanged passphrase hashing, bounded login attempts/sessions/request slots, expiry, logout, revision/restart revocation, post-body authorization recheck, duplicate/security-header and ambiguous-framing refusal, remote route allowlist, local guard behavior and disabled integrations in exercised tests.
- Parent focused regression: 63 tests, all pass, 69.639 s (`70_LOGS/activation_focused.txt`). This predates four additional independent activation cases; counts overlap other suites.
- Independent candidate security/activation/registry: 40 pass, 48.418 s; child lifecycle: four pass; recovery: nine pass. Actual Edge workspace/Monitor: one pass, 9.364 s. Separate committed registry/deferred gate recheck: 13 pass.
- Independent mandatory release/recovery fixtures: 77 pass, no skips/failures/errors, 194.323 s. Windows PowerShell 5.1 and pwsh each pass deploy 40, recovery 26, installer 96, encrypted restore 42 checks. T:-TEMP run correctly refused real native guard cases (77 tests, 9 failures, 7 errors); unchanged tests pass in checked plain application scratch on C:. Neither production protection nor those tests was weakened.
- Synthetic paired profile: baseline/candidate each use 200 settings reads/100 requests. Median 14.3223→12.28645 ms, p95 29.6085→15.3527 ms. Single run, not a general performance guarantee; existing optimized lookup count retained. Lifecycle adds no polling.
- Installed baseline v1.1.2 and previous v1.1.1 manifests verified, current service hashes verified, DB integrity `ok`, schema 22, no interrupted restore marker. Core/dashboard healthy and green. Credential Manager recovery key is available and authenticates latest encrypted backup `jarvis-backup-20261101-020000.jvbk`, SHA256 `012864eaef208f5e856c436ba56213c87a0ea91378c51ee5f9cbecb78ce2a02a`. Retained pre-v1.1.2 database is integrity-ok and matched manager ZIP CRC passes. Fresh pre-v1.1.3 matched backup remains installer D7's responsibility before switching.

Evidence: named `70_LOGS/activation_*` logs; independent report `60_AUDIT/AUDIT_20261101_activation_independent.md`. Reviewer is separate Codex agent `/root/independent_review`, inherited model configuration; reviewer wrote four tests/browser assertion, no production code. Shared-checkout review is independent from coordinator implementation, not different-model or independently attested SKU review. Claude/different-model review remains deferred under D67.

## Scope and limits

Verified project root and exact AITOOLS volume label; main/origin identity Drabsnarg/Jarvis, starting ecde01b. CJ expressly supersedes auditor-only code/RESUME and deployment limits for this task. Existing Aider files/cache and da are preserved. No Protocol/Project Execution Engine changes, dependency/schema changes, host telemetry activation, unrelated file inspection, public listener, account/provider setup or autonomous permissions. All existing seven service hashes were refreshed because release_policy belongs to the shared engine tree; registry policy fields are unchanged.

Relative to installed v1.1.2, this candidate also retains previously committed baseline Holosphere/System Monitor work from b867798 and private corrections from ecde01b, including a disabled native telemetry adapter. These predate this task and are explicitly part of the requested lifecycle/Monitor qualification; they are not falsely described as an authentication-only binary delta. Exact source/test scope is saved before tagging.

Full immutable-clone regression is in progress when this qualification record is written. Unchanged installer D4 still must pass the full 1,426 tests before stopping/switching the current release. No exemption from D4 or recovery gates is claimed. After installation, reverify manifest/tag/hashes, database, health and local GUI, then configure the dedicated listener through the protected local pathway. Never map normal administrative port 8765.

At inspection, Tailscale 1.104.4 is connected, Serve status is {}, and HTTPS hostname/certificate domain is jarvis-host.example.ts.net. No configuration has been changed. Local passphrase entry may require CJ; no secret is generated for chat/logs/arguments. Genuine TLS/routing, denied tailnet identity, physical phone, live auth/session acceptance and public-exposure verification remain UNVERIFIED. See the final installation/activation report for actual outcomes; synthetic proxy traffic never proves tailnet routing.

Rollback readiness: retain verified v1.1.2 as immediate target after installation and its new D7 matched database/manager snapshot. Existing installer handles failed-start recovery. For later operator rollback, `30_SCRIPTS/rollback-jarvis.ps1` has no arguments or dry-run mode: it selects the previous verified deployed release. Check `jarvis_release.py previous --root C:\Jarvis` first and proceed only if it names the intended retained target. Never overwrite release folders or reuse tags. No destructive recovery drill was performed on live data. This corrects the initial qualification record's generic reference to a rollback dry run; the immutable tag is unchanged.
