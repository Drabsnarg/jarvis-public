# v1.1.3 private-access release recovery — 2026-11-01

## Release and evidence

The immutable v1.1.3 tag remains at `3bec88ad9d28f22c0f3cf46c9a06e49d0d064bc9`. Installed release is v1.1.3. The maintenance fix is limited to `30_SCRIPTS/run-test-suite.ps1`, outside tagged executable source: `-CopyName` now refuses TEMP inside `C:\Jarvis`, while clone and `JARVIS_HOME` use the guarded base under validated ordinary TEMP. Cleanup still uses `Remove-JarvisSuiteBase`; no raw recursive delete was added.

- Focused affected tests: 40/40 pass, including grants, alerts, voice, and all four dashboard child-service cases.
- Runner safety: 23 checks pass under Windows PowerShell 5.1 and 23 under PowerShell 7.
- Full clean clone: 1,426 total; 1,408 passed; 18 skipped; 0 failures/errors; exit 0; guarded cleanup successful (`70_LOGS/activation_full_clean_fixed.txt`).
- Staged D4: 1,426 total; 1,408 passed; 18 skipped; 0 failures/errors; exit 0 (`70_LOGS/activation_staged_d4_fixed3.txt`). Installer's own repeat also passed (`C:\Jarvis\scratch\u4-v1.1.3-20261101-215456\release_tests.txt`).
- Installer: v1.1.3 installed, started, healthy, exit 0 (`C:\Jarvis\logs\install_20261101-221157.txt`).
- Independent check: installed manifest/tag/hash, service pins, DB integrity/schema 22, matched D7 DB and manager ZIP CRC, and v1.1.2 rollback target verified (`70_LOGS/activation_postinstall_final.txt`). Local health/dashboard/runtime routes returned 200; local administrative system-monitor route returned expected 403.

The historical clean clone failed because TEMP was rooted inside `C:\Jarvis`; path-sensitive tests correctly refused protected fixture paths or observed the path as allowed. The seven failures passed with corrected fixture placement. The voice tests pass with their fake local model; production voice source was not changed. One staged browser run transiently failed `Failed to fetch`; isolated recheck and subsequent full D4 passed. Original failure logs remain untouched.

## Tailscale / remaining action

JARVIS Serve is not active. The private listener remains disabled and no password is configured. Existing mappings 443 → `127.0.0.1:8888` and 8443 → `127.0.0.1:3000` were preserved. CJ must set a dedicated passphrase in the local dashboard at **AI & model → Private access**, enable/save the listener, and report completion. After that, select an unused supported Serve endpoint without altering those existing routes and verify actual HTTPS from an authorized tailnet device. Never use Funnel. Current intended host is `jarvis-host.example.ts.net`; no working JARVIS URL is claimed.

Different-model/Claude review remains deferred under D67. No destructive rollback drill or physical phone test occurred. The previous v1.1.2 is preserved as the immediate rollback target with matched backup.

The prior `git add` error details were unrecoverable; scoped files were staged explicitly. Commit/push identity is recorded after Git confirms it.
