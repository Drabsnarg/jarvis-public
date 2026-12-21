# Private-access reliability, security and release report — 2026-11-01

## Final recovery and installation — 2026-11-01

The earlier clean-clone result (1,426 tests; 4 failures, 3 errors, 18 skips; exit 1) was caused by the suite runner placing its clone and `JARVIS_HOME` below `C:\Jarvis\scratch`, inside the protected install tree. The runner now refuses TEMP at or below `C:\Jarvis`; clone and data scratch stay inside the guarded `TEMP\jarvis-suite-copy` base and are removed only by `Remove-JarvisSuiteBase`. Existing production guards were not changed.

Confirmed final clean clone: **1,426 total, 1,408 passed, 18 skipped, zero failures/errors, exit 0**, guarded cleanup successful (`70_LOGS/activation_full_clean_fixed.txt`). Directly affected tests: **40/40 passed**, including dashboard child services; runner safety test: **23 checks passed under both Windows PowerShell 5.1 and PowerShell 7**. The earlier seven failures reproduce when TEMP/JARVIS_HOME is placed within the protected installation root; with ordinary user TEMP they pass. Voice code was unchanged; fake model fixtures work when their temp root is outside `C:\Jarvis`.

Staged D4 of the immutable v1.1.3 artifact: **1,426 total, 1,408 passed, 18 skipped, zero failures/errors, exit 0** (`70_LOGS/activation_staged_d4_fixed3.txt`). The installer then independently repeated D4 against its recreated exact tag staging tree (**1,426, 18 skipped, exit 0**, `C:\Jarvis\scratch\u4-v1.1.3-20261101-215456\release_tests.txt`). One preceding staged run had a single transient Edge `Failed to fetch`; its isolated browser recheck passed 1/1 and the complete subsequent D4 passed. Failed evidence is retained.

Installed release is **v1.1.3**, commit `3bec88ad9d28f22c0f3cf46c9a06e49d0d064bc9`; immutable tag unchanged. Installer log `C:\Jarvis\logs\install_20261101-221157.txt` records D7 backup `C:\Jarvis\backups\jarvis_20261101-215456_pre-v1.1.3.db`, deployed/started/healthy YES, exit 0. Independent postcheck `70_LOGS/activation_postinstall_final.txt`: manifest and all installed service hashes verified; DB integrity `ok`, schema 22; previous release v1.1.2 verifies and is selected rollback target; matched DB snapshot and manager ZIP CRC verified; local `/healthz`, `/`, `/api/runtime`, `/api/private-access` return 200 and the local administrative `/api/system-monitor` returns 403 as expected. No destructive rollback drill was run.

Tailscale Serve remains **not configured for JARVIS**. Existing mappings are preserved: HTTPS 443 → `127.0.0.1:8888`, 8443 → `127.0.0.1:3000`. JARVIS private listener is disabled and `password_configured=false`. CJ must configure a dedicated passphrase in the local JARVIS dashboard's **AI & model → Private access** panel, enable and save the dedicated listener, then report completion. No JARVIS Serve mapping was added because authentication is not configured and the intended 443 mapping conflicts with the existing unrelated mapping. Existing listener/auth/route tests are synthetic; real phone/Tailscale HTTPS acceptance remains unverified.

Runner correction is a maintenance-script change after the tag and does not alter the tagged executable source or staged release. Its dedicated commit/push evidence follows this report. The original attempted `git add` failure details could not be recovered; subsequent staging is explicit by file path.

## Verdict

**READY** for the unchanged gated local maintenance installer. Candidate qualification is complete; staged D4 and installation are running. Private activation remains incomplete pending healthy installed verification and CJ's local passphrase setup. No active Serve or phone success is claimed.

## A. Child-service failure resolution

**CONFIRMED, corrected fixture defect:** all four UnderTheCore failures reproduce with TEMP/TMP on T:. Parent FakeVolumes reports synthetic OS-volume identities, but native child correctly rejects AITOOLS runtime storage. The isolated native-child probe records category `aitools_volume`, exit 2, and captured `DataRootRefused` stderr. No production startup/data-root defect was established by those failures.

`40_TESTS/test_dashboard_service.py:236` now supplies matching synthetic volume answers only to its disposable child BOOT and captures stderr. Native path, reparse, identity, file and handle checks remain active. Production launcher/data-root source is untouched. All four independent child tests pass (18.771 s); broader 63-test run includes all 17 dashboard tests and passes. Startup, heartbeat, hung restart, forced kill/restart, optional port-busy warning, tray stop/resume and cleanup are exercised. Initial LIFO stderr-cleanup errors are retained in `activation_child_corrected.txt`; final focused/independent runs correct that error. Native production acceptance is separately determined by installed health below.

## B. Security disposition and actual changes

**CONFIRMED source/fixture behavior:** `release_policy.PRIVATE_ACCESS=True` permits only this production capability; persistent enabled=False remains default. INTEGRATION_PREVIEWS stays False. Google, voice, pilot, project dispatch and other deferred integrations remain disabled. `/api/private-access` is configurable only through the existing local Host/Origin/token pathway; private POST refuses it even with a successful login.

`private_access.ListenerOwner` uses existing persisted settings, with no poller or second store. The supervised dashboard owns startup, post-commit enable/disable, port rebind, conflict diagnostic/save retry and shutdown. It serializes shutdown/saves and cannot resurrect after close. Existing listener binds only 127.0.0.1; normal local administrative port 8765 is separate. Settings saves revoke sessions; disable also closes the private listener. Already admitted safe actions are not retrospectively undone. `settings.js` now renders/reloads private setup within the actual workspace target; Edge verified its visibility.

Remote scope remains explicit:

| Permitted with JARVIS authentication | Refused remotely |
|---|---|
| Holosphere/Board/project documents/agent and dashboard/status views through existing read guards | PowerShell, arbitrary filesystem paths and project dispatch |
| Chat send/cancel under existing AI/data/provider policy | Chat confirmations that create agents/tasks |
| Sphere layout and Monitor display preferences | Approvals, grants, credentials, worker lifecycle, local settings and administration |
| Sign-in/sign-out | Private configuration, deferred integrations and all other nonallowlisted POSTs |

Salted scrypt, constant-time digest compare, secure host-only HttpOnly SameSite Strict cookies, one-hour sessions, rate/session/request caps, logout, expiry/revision/restart revocation, POST Origin/token checks and post-body admission rechecks remain. Critical duplicate headers, transfer encoding and ambiguous lengths remain rejected. Session lookup optimization remains. No genuine remote auth bypass or remote administrative privilege escalation was confirmed by independent review.

**Accepted residual risk — CONFIRMED:** any trusted same-user localhost program can forge forwarding metadata and, with JARVIS credentials, reach restricted private functions without traversing Serve. Headers do not prove tailscaled provenance. CJ explicitly accepts that local execution boundary. This does not protect a compromised CJ account or eliminate the historical finding. Other tailnet devices still need existing network permissions plus JARVIS authentication. There are no separate remote-user roles; permitted views may contain project/chat information. No ACL/firewall/account change, public listener or Funnel use is authorized or performed.

## C. Performance

Paired synthetic baseline ecde01b/candidate: 100 requests each, 200 settings reads each; median 14.3223→12.28645 ms, p95 29.6085→15.3527 ms. Existing optimized DB lookup count is preserved; no measured regression in this run and no background settings poll added. This is one local synthetic profile, not a host CPU/memory/load or general speed claim. Long-run host memory, representative tailnet latency, HTTP/2 bursts and physical browser responsiveness remain UNVERIFIED.

## D. Tailscale configuration and operator procedure

- **Serve active for JARVIS:** no; initial inspected config `{}` remains unchanged.
- **Exact intended private URL:** `https://jarvis-host.example.ts.net/`. It is not yet a working JARVIS access URL.
- **Backend:** dedicated `http://127.0.0.1:8766`; never administrative 8765. Listener remains disabled pending local passphrase configuration.
- **Installed CLI:** 1.104.4; connected; node HTTPS/certificate domain available. Installed `serve --help` checked before any proposed execution.
- **Authentication:** required independently by JARVIS; no bypass or secret argument/logging. CJ must enter his dedicated strong passphrase using the local application UI.
- **Tested devices:** local headless Edge against synthetic disposable HTTP proxy and actual workspace fixtures. These do not prove TLS, tailnet routing or physical touch.
- **Untested:** actual authorized phone/laptop tailnet browser, denied device/user/ACL behavior, genuine Serve TLS/routing and live session workflows.
- **Disable/revoke:** local private settings → uncheck Enable → Save closes listener/revokes admission. Every save/password change revokes sessions. Lost-device policy changes belong to CJ; this task changes no ACLs.
- **Restore network config:** initial Serve config is empty. After any future activation, remove only the dedicated HTTPS mapping using the installed CLI's documented off form after rechecking that it remains dedicated. Never reset unrelated mappings.

After healthy installation and local setup, recheck backend binding, health and current Serve status. If still nonconflicting, authorized command is `tailscale serve --bg --https=443 http://127.0.0.1:8766`; then inspect actual mapping and absence of AllowFunnel/public configuration. Do not execute against a different backend or conflicting mapping. Never run Funnel or change router/firewall policy. [Official Serve documentation](https://tailscale.com/docs/features/tailscale-serve) and [CLI reference](https://tailscale.com/docs/reference/tailscale-cli/serve) were read; installed help is the syntax evidence for this host.

Physical phone acceptance remains **UNVERIFIED**: connect the authorized phone to Tailscale; open exact URL; verify sign-in required; sign in; check sphere/Board/agent/Monitor/Chat, remote administrative refusal and logout; refresh must require sign-in. Independently test disabled/revoked/expired sessions and denied-device routing. No synthetic request is counted as remote-device success.

## E. Release and qualification

- **Version/tag:** v1.1.3, immutable tag commit `3bec88ad9d28f22c0f3cf46c9a06e49d0d064bc9`; source/test commit `4a95bc931d243c135bac143dd30157e1be0fc17b`; audited docs-inclusive HEAD `0a7c8658a5f90456fbe486c86b6fc4b68a076092`.
- **Scope:** this task changes private gates/lifecycle/setup UI, four-child fixture consistency/diagnostics, tests and docs. Relative to installed v1.1.2, release also retains already committed b867798 Holosphere/System Monitor and ecde01b security corrections. Disabled native telemetry is retained, never activated. No release scripts, dependencies, schema, Protocol or execution-engine changes. Seven shared-tree service hashes refreshed; policy unchanged.
- **Independent review:** separate Codex agent `/root/independent_review`, inherited model configuration; no different-model or SKU attestation. Reviewer wrote four tests/browser assertion, no production code. Same-model review passes; Claude/different-model review remains deferred under D67. Report `AUDIT_20261101_activation_independent.md`.
- **Focused tests:** parent 63/63; independent candidate 40/40, children 4/4, recovery 9/9, workspace/Monitor Edge 1/1, committed registry/deferred recheck 13/13. Counts overlap; do not add them as unique coverage.
- **Mandatory native release/recovery fixtures:** 77/77, no skips; both PowerShell versions deploy40/recovery26/installer96/encrypted restore42 pass. Initial T:-TEMP native cases correctly refused; unchanged C:-scratch rerun passes.
- **Full immutable-clone regression:** running; final count/results pending.
- **Staged D4:** running; unchanged installer enforces exact discovery total 1,426 before stopping current v1.1.2. Skips/failures pending final log.
- **Preflight:** installer no-Apply passed all checks and complete expected upgrade plan; staged v1.1.3 manifest VERIFIED and source/tag identity exact before switch.
- **Installed state:** current v1.1.2 was healthy/manifest-verified before Apply; final v1.1.3 state pending.
- **Data/backup:** pre-install DB integrity ok/schema22; current/previous manifests and seven hashes verified; stored key authenticates latest encrypted backup, SHA256 `012864eaef208f5e856c436ba56213c87a0ea91378c51ee5f9cbecb78ce2a02a`. Existing matched pre-v1.1.2 DB/manager CRC passes. Fresh pre-v1.1.3 matched snapshot and post-install DB checks pending installer completion.
- **Rollback:** installer automatically handles failed startup through its checked recovery. After success, retain v1.1.2 and its fresh pre-v1.1.3 matched backup. `python -I -B 30_SCRIPTS/jarvis_release.py previous --root C:\Jarvis` must name v1.1.2 before a later manual `powershell.exe -NoProfile -ExecutionPolicy Bypass -File 30_SCRIPTS/rollback-jarvis.ps1`. The rollback script has no dry-run/target arguments; it selects the verified previous deployment. No live destructive rollback drill was performed. If schema downgrade is needed, use the established matched database/manager restoration and retain failed/newer files.

## F. Evidence, limits and next action

Raw `70_LOGS/activation_*` evidence retains failed intermediate runs as well as passing final results. A combined early browser run has one pre-existing native-fixture error because seed() used real resolution against T:; its private/Monitor checks passed, but the combined run is not declared passing. The clean clone and staged D4 run all unchanged native cases on checked C: fixtures. Earlier host preflight had an operator omission of job_functions when loading the registry; final host preflight corrects it and verifies all hashes.

Only JARVIS-owned deployment/configuration/recovery state and minimum authorized Tailscale status were inspected. Ordinary development scratch is in project 70_LOGS; mandatory native qualification uses checked disposable application scratch C:\Jarvis\scratch. Existing Aider files/cache and da remain untouched. No personal processes/files/browser data, archive, unrelated Tailscale mappings, native host telemetry or external account content was inspected.

Next blocking input after installation is local passphrase entry; do not send it in chat. All other routine implementation/release/network steps remain authorized. Actual activation and physical-device success must be recorded only after verification.
