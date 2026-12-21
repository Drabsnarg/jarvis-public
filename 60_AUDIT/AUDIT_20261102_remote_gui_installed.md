# Independent installed v1.1.6 verification — 2026-11-02

## Verdict

**READY** for the narrowly scoped installed v1.1.6 repair/optimization release. Independent read-only checks confirm exact installed identity, seven service pins, health, database integrity, matched recovery material, private authentication refusals and preserved production Serve routes. No unresolved critical/high deployment defect found. CJ's existing authenticated installed session, physical-phone acceptance and the parent's still-running stability soak are not claimed by this checkpoint.

Installed annotated tag: **v1.1.6**, commit `4e1a2d78e8c6036f81fb8ac24373e1ca76f34cf5`. Audited source: `f7c96bd8a555ead28238f2b2aa0e7fe6aef01325`. Tag versus audited source has no `20_SRC` or `40_TESTS` difference. Source audit: `60_AUDIT/AUDIT_20261101_remote_gui_independent.md`.

## Findings

No new unresolved implementation/deployment finding established. The corrected HIGH HTTP/2 critical-script admission failure and MEDIUM authenticated slow-Board read cutoff retain the source audit's evidence and disposition. Sustained overload may still refuse requests after bounded admission; authenticated project collection exceeding thirty seconds may still fail, and socket closure does not cancel arbitrary Python collection. These are explicit operating bounds, not claims of unlimited concurrency or cancellation.

**CONFIRMED qualification limits:** the installed-source HTTPS fixture uses a separate synthetic passphrase/session and temporary diagnostic endpoint. Its success must not be described as logging into CJ's real installed session or testing a physical phone. The one recorded `net::ERR_INTERNET_DISCONNECTED` is the deliberately injected offline recovery probe, not an unexplained startup asset failure. Similarly, pre-authentication/favicon or expiry 401s and restricted-operation 403s are expected.

## What works — independently executed

- **CONFIRMED:** project is `T:\010_AITOOLS\JARVIS-ENGINE`; T: volume label exactly AITOOLS. File and command access available; same-PC verified-certificate HTTPS network access succeeds. RESUME and newest handoff were read; they remain older historical records rather than proof of current installed identity.
- **CONFIRMED:** `C:\Jarvis\current\RELEASE.json`, annotated Git tag identity, audited source ID and discovery count 1,443 agree. Release manifest verifies against installed files. Installed registry loads successfully and **all seven service programs' pins verify**. Immutable v1.1.3 still resolves to `3bec88ad9d28f22c0f3cf46c9a06e49d0d064bc9`.
- **CONFIRMED:** live database opened read-only has integrity `ok`, schema 22, latest `core_start` identifies v1.1.6, and no incomplete `home/manager-restore.json` exists. No credential values or database settings were queried directly.
- **CONFIRMED:** previous rollback target is **v1.1.5** and its retained release manifest verifies. Fresh `jarvis_20261101-234433_pre-v1.1.6.db` opened read-only/immutable has integrity `ok`, schema 22. Companion manager ZIP passes CRC; all four metadata SHA-256 entries match; the standalone database hash equals the ZIP metadata's database entry. No destructive rollback or restore was performed.
- **CONFIRMED:** local `/healthz`, `/` and connected `/api/runtime` return 200; tokenless local `/api/system-monitor` returns intended 403. Sanitized private configuration reports enabled, password configured, exact `https://jarvis-host.example.ts.net:9443`, port 8766, revision 2, running listener and no listener error. This reads password presence only.
- **CONFIRMED:** listener snapshot shows only `127.0.0.1:8765` and `127.0.0.1:8766` for these JARVIS ports, owned by PID 2988 at inspection. The public/local administrative service was not newly exposed.
- **CONFIRMED:** actual production HTTPS URL is `https://jarvis-host.example.ts.net:9443/`. Standard HTTPS certificate verification succeeds; unauthenticated root redirects 303, sign-in returns 200 with same-origin referrer policy and same-origin form CSP, and unauthenticated runtime/script requests return 401. Direct private backend access missing required proxy metadata returns 403. No production sign-in bypass or live credential was used.
- **CONFIRMED:** production Serve mappings still match the pre-release configuration: 443 → `127.0.0.1:8888`, 8443 → `127.0.0.1:3000`, 9443 → `127.0.0.1:8766`; no AllowFunnel. Temporary diagnostic 10443 was absent when this independent probe sampled configuration. Parent may subsequently use the separately authorized temporary endpoint during the remaining soak and must record its final removal.

Independent execution evidence: `70_LOGS/independent_v116_installed_probe.py` and `70_LOGS/independent_v116_installed_probe.txt` (exit 0). This reviewer did not restart services, mutate live settings, alter Serve, read credential values or change the model/integration/permission policy.

## Release/browser evidence independently inspected

- **CONFIRMED log contents:** immutable source clean-copy regression ran **1,443 total; 1,425 passed; 18 skipped; zero failures/errors**, 875.902 seconds, exit 0 and guarded cleanup successful (`70_LOGS/remote_repair_full_clean.txt`). Installer staged D4 independently records the same counts, 856.197 seconds (`C:\Jarvis\scratch\u4-v1.1.6-20261101-234433\release_tests.txt`). These runs were executed by the release owner, not rerun in this postdeployment check. The eighteen skips comprise optional legacy network/audio/spreadsheet dependencies, unavailable symlink privilege, explicitly opt-in live-root/watcher checks and the host installer dry-run case unavailable inside a disposable clone; they do not mean those cases passed.
- **CONFIRMED log contents:** actual installer records deployed v1.1.6, previous v1.1.5, fresh matched pre-deploy backup, installed/started/healthy YES (`C:\Jarvis\logs\install_20261101-235857.txt`). Independent health/identity/recovery probes above recheck the relevant outcome rather than trusting that log alone.
- **CONFIRMED retained browser evidence:** `70_LOGS/remote_serve-fixture-installed-qualify.json` identifies the actual installed `private_access.py` as source. An isolated Edge browser traverses real Serve HTTPS/HTTP2 to a separate authenticated disposable backend. Canvas and connected six-node fixture sphere render; Monitor returns 200 and fits a 390 CSS-pixel viewport; permitted synthetic Chat send returns 200; restricted local mutation returns 403. Offline request fails as intended, reconnection succeeds, forced fixture expiry redirects to sign-in, and logout redirects to sign-in. Recorded JavaScript exceptions and console warnings/errors are empty. No 5xx startup burst recorded. This verifies installed source through genuine Serve with synthetic state, not production-session credentials.

## What could not be checked

### Additional actual-data rendering observation

**CONFIRMED:** six read-only local `/api/runtime` samples over **60.328 seconds**, twelve seconds apart, all returned connected graphs with thirty-eight total display-model nodes. Both original property-order and canonical serialized sphere hashes were identical in every sample; no node fields or top-level sphere fields changed. Requests took approximately 250–328 ms. This checks actual application API data without directly reading another project or logging document/chat content. Renderer-visible-node count can be fourteen while the complete model contains thirty-eight nodes; these are different measures.

**CONFIRMED:** metadata-only action-log inspection (`id`, `ts`, `kind`, `node`, `code`; no `detail`) found exactly two new rows in that interval, both `job_run`, node `alert-dispatch`, code `ok`, **30.034 seconds apart**. The existing event route assigns registered-job parent/child edges; frontend `lightEvent()` calls `kick(true)`, which preserves six seconds of active animation for a real event.

**STRONGLY INDICATED:** thirty-second browser soak samples can phase-align with the thirty-second real job cycle, explaining repeated `smooth` samples despite stable visual-model hashes. A later shared soak progress sample at elapsed 360 seconds explicitly reported `low` mode (frame statistic 0.45 ms), disproving a claim that the actual browser never becomes calm. No new source defect or additional deployment is established by these sparse samples. Do not extrapolate the event-free fixture's low frame rate into a constant actual-production idle/GPU/battery guarantee. A 400-ms browser mode sample over 45–60 seconds would settle the actual duty cycle; it was not executed by this reviewer.

Evidence: `70_LOGS/independent_runtime_visual_activity.py`, `.json`, `.txt`, plus the parent's then-current `remote_soak_progress.json`. This additional observation makes no final soak-completion claim.

- CJ's existing authenticated production session and physical phone, denied-device/tailnet ACL enforcement, physical touch ergonomics and device-specific WebGL/GPU behavior were not tested.
- The currently authorized longer stability soak has not completed at this independent checkpoint. Its eventual outcome and final temporary Serve restoration belong in the release owner's final report.
- No destructive rollback drill, restart during the independent probe or different-model/Claude postdeployment audit was performed. This is a separate-agent same-model independent review.
- Full regression was inspected from retained source/staged logs; this reviewer independently executed the scoped source audit's 134 tests and the installed probe above, not another full postdeployment suite.

Only this audit report and project `70_LOGS` probe/evidence were written by this reviewer. Unrelated Aider artifacts, `da`, RESUME and archives remain untouched. Parent owns final audit commit/push and soak completion.
