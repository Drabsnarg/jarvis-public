# Audit: A107 + installer

Date: 2026-10-28. Auditor: Codex. Builder: Claude Code.
Audited HEAD: 019bb292cedacf6971de6c75adebd2d3d577ddb5
Range reviewed: 4a6d4cf..019bb292cedacf6971de6c75adebd2d3d577ddb5
Scope: section 9 of 50_HANDOFF/HANDOFF_20261027_a107-installer.md; Part A TLS/wording and Part B installer/dashboard/tray. Audit only; no product fixes.

## 1. Verdict

**NEEDS CORRECTIONS.** Two MEDIUM findings remain: a self-issued intermediate can become a TLS anchor, contrary to the explicit audit requirement, and the tray CLI timeout does not bound its blocking output reads. The requested targeted tests pass and both builder full-suite logs are verified, but those tests do not cover these cases.

**CONFIRMED: the verified suite count is 987 per run** (1,974 reported test executions across the two builder logs, including skips). This verdict does not clear the release audit gate. No project tag was created or moved.

## 2. Findings

### A107-C01 - MEDIUM - Self-issued does not prove self-signed

**CONFIRMED.** File: `20_SRC/jarvis_engine/outbound.py:254-270`, `:283-289`, `:299-306`. The filter compares issuer and subject name bytes, labels that a root, and loads the certificate as trusted. A legitimate CA key-rollover intermediate can have identical issuer/subject names while being signed by its parent's different key. The current context accepts such an intermediate as the terminating anchor when it appears in ROOT, without requiring its issuer or checking its self-signature.

Independent evidence: `70_LOGS/codex_a107_trust_probe.py` and `.txt`, exit 0. A disposable PKI used parent key A, intermediate key B, identical CA names, and a localhost leaf signed by B. Only the leaf was served; only the intermediate was supplied in the fake ROOT store. `self_issued` returned True and the TLS handshake succeeded. The control with OpenSSL `X509_V_FLAG_CHECK_SS_SIGNATURE` (`0x4000`) refused the same chain with `certificate signature failure`. Empty ROOT, CA-only intermediate, and an ordinary cross-cert in ROOT all refused; CERT_REQUIRED, hostname checking and no partial chains were retained.

Expected: under the user's explicit requirement, a self-issued intermediate must not become an anchor. Recommended fix: enforce that accepted root anchors are genuinely self-signed, including signature validation, and add this different-key/same-name case to the loopback tests. Correct the root/signature claims in `10_DOCS/TLS_TRUST_NOTE.md` accordingly.

Scope/severity: this requires the certificate to be in ROOT already. It is **not** evidence that CA-cache certificates, environment bundles or certificates outside ROOT become newly trusted, nor evidence of a bypass against this PC's actual roots. The new Windows anchor set is a filtered subset of what the old ROOT+CA loader loaded. The defect is the stronger promised intermediate exclusion, not a demonstrated expansion beyond the old trust set.

### A107-C02 - MEDIUM - Tray subprocess timeout is reached only after blocking reads

**CONFIRMED.** File: `20_SRC/jarvis_tray/jarvis-tray-lib.ps1:38-41`; callers: `20_SRC/jarvis_tray/jarvis-tray.ps1:55-79`. `ReadToEnd()` on stdout and then stderr runs before `WaitForExit(30000)`. A child that keeps either pipe open can block indefinitely before the timeout is reached. Reading the streams sequentially can also deadlock if stderr fills while stdout remains open. These calls run synchronously during initial tray setup and GUI timer/menu callbacks, so a stuck CLI can freeze tray status and controls.

Independent evidence: `70_LOGS/codex_a107_tray_timeout_probe.py` and `.txt`, exit 0. The real library ran an owned fake Python entry point that slept 33 seconds with its pipes open, then printed `finished`. Windows PowerShell took 33.31 seconds and PowerShell 7 took 33.34 seconds; both returned `RESULT 0 finished`, rather than the timeout result. No tray was launched. The indefinite-block consequence follows directly from the exact read-before-wait path; an infinite child was unnecessary.

Expected: enforce an overall child deadline and recover the tray to an unreadable/grey state on expiry. Recommended fix: drain both redirected streams concurrently, apply the deadline before waiting on their completion, terminate/reap an overdue child, and dispose process resources. Keep the UI responsive while polling. Add a stalled-child regression in both shells.

## 3. Verified tests and what works

### Builder full-suite evidence (not rerun)

**CONFIRMED.** `70_LOGS/codex_a107_verify_logs.py` / `.txt` verifies summaries, RUN lines, exit codes, wrapper results, logged commit identity and code equivalence. Logged HEAD resolves to `8a490a0d26d72357b8c4b33ff2d2d002999c6feb`. Its only changes through the audited HEAD are `RESUME.md` and the handoff; no source, scripts or tests changed. The source/script/test working tree also matches audited HEAD.

| Builder log under 70_LOGS | Verified result |
|---|---|
| `a107_nonlive.txt` | RUN: non-live disposable clone `.staging-v1.0.3`, HEAD 8a490a0; `Ran 987 tests in 431.374s`; `OK (skipped=16)`; `EXIT CODE: 0`; `CLEANUP: ...\jarvis-suite-copy removed` |
| `a107_live.txt` | RUN: JARVIS_GUI_LIVE=1, project checkout, HEAD 8a490a0; `Ran 987 tests in 437.867s`; `OK (skipped=7)`; `EXIT CODE: 0` |

The staging clone is absent now. The live run has no suite-clone cleanup line because that mode creates no clone (`30_SCRIPTS/run-test-suite.ps1`); this is expected. The builder's post-run proof records identical task definitions and installation files, but is historical builder evidence, not a fresh audit snapshot of production. Log SHA-256 values are saved in `codex_a107_verify_logs.txt`. No full suite or soak was run by this auditor.

### Auditor's targeted executions

**CONFIRMED.** Every row below ends OK and EXIT=0. The wrappers actually found and executed both powershell.exe and pwsh.exe, with no shell skipped.

| Module | Tests | Evidence under 70_LOGS |
|---|---:|---|
| `test_tls_trust` | 19 | `codex_a107_tls_tests.txt` |
| `test_a107_wording` | 14 | `codex_a107_wording_tests.txt` |
| `test_dashboard_service` | 17 | `codex_a107_dashboard_tests.txt` |
| `test_tray_ps` | 2 | `codex_a107_tray_tests.txt`: 42 PowerShell checks per shell |
| `test_install_ps` | 2 | `codex_a107_install_tests.txt`: 48 PowerShell checks per shell |

Total: 54 Python test cases, including 180 nested PowerShell checks across both shells. These verify the seeded TLS failure/fix, hostname rejection, ROOT-only selection, single-method SMTP authentication, certificate-error categorization/plain text, migration 12 row/id preservation and append-only triggers, dashboard supervision, and tray/installer fixture behavior. Passing tests do not settle C01 or C02.

### Independent installer and dashboard probes

**CONFIRMED: installer gates remain mandatory.** `jarvis_release.py`, `jarvis-deploy-lib.ps1` and `deploy-jarvis.ps1` are byte-for-byte unchanged since 96ec8b1 (git blob identities saved in `codex_a107_verify_logs.txt`). Full source tracing of installer parameter sets and branches found no skip-qualification or skip-tests option: install/upgrade enters preflight qualify and then the unchanged Invoke-JarvisDeploy, which qualifies again and executes D4 before promotion or stopping the engine. HealthTimeout affects health waiting, not D4. Repair does not deploy or select a new release; uninstall does not deploy. Mutually exclusive main-script parameter sets prevent combining Tag with Repair/Uninstall.

Independent evidence: `70_LOGS/codex_a107_install_probe.ps1`, `.py`, `.txt`, exit 0 in both shells. An unqualified fixture tag stopped before effects, with RemoteCheck both false and true. A qualified fixture release with a failing test stopped at `DEPLOY FAILED (D4 tests)` before engine/task/tray/shortcut effects. All fixture tags belonged to disposable repositories; no project tag was made.

**CONFIRMED: dry-run preservation.** In each shell, 24 combinations (three modes x RemoteCheck false/true x HealthTimeout -1/0/1/420) preserved owned-root and shortcut-fixture names, file hashes, sizes and mtimes, made no log, and called no recorded mutator. Some combinations intentionally stopped at preflight or missing-current checks. Full scheduled-task definitions, obtained read-only through Get-ScheduledTask/Export-ScheduledTask, matched before/after. No real installer main was run.

**CONFIRMED: repair/uninstall preservation.** On owned throwaway roots, library repair and uninstall preserved `home`, release files/history stand-ins, backup files and an external JarvisBackup stand-in byte-for-byte with matching names/mtimes. Task/engine/tray effects were recorders; shortcut removal was restricted to the owned work folder. The production main's only Remove-Item callback deletes its shortcut path without recursion; neither mode invokes a data deletion or Credential Manager API. Logging can add/update installer logs; this is not a claim of an entirely unchanged root on apply. Real scheduled-task definitions remained identical after all probes. Owned fixtures were cleaned.

**CONFIRMED: dashboard failure isolation in the exercised cases.** `70_LOGS/codex_a107_dashboard_probe.py` / `.txt`, exit 0, adds heartbeat and dispatch assertions after a real disposable dashboard crash/restart, hang/restart, and busy-port restart exhaustion. Each produced WARN-only alerts, sent `OK` through the fake heartbeat channel, made zero fake phone pushes and left the core alive. Source tracing confirms optional failure -> WARN, WARN routes only to email, and the normal self-check/heartbeat has no dashboard-health prerequisite. No production dashboard port was used.

Probe limitations: these are controlled failure cases, not proof against arbitrary OS/DB failures shared by the engine and dashboard. Fake channels succeeding does not prove a working real alert path. Existing general watchdog policy still withholds heartbeats when the core/database/alert path itself fails.

### Repo TLS handshakes

**CONFIRMED.** `30_SCRIPTS/check-tls.ps1 -CodeRoot T:\010_AITOOLS\JARVIS-ENGINE\20_SRC` ran with repo code explicitly, not the deployed default. Evidence: `70_LOGS/codex_a107_check_tls.txt`, exit 0. Nothing was sent after TLS handshakes.

| Host | Address(es) | Result / leaf issuer |
|---|---|---|
| smtp.gmail.com:465 | 142.251.16.109 | OK / WE2 |
| ntfy.sh:443 | 159.203.148.75 | OK / YE1 |
| hc-ping.com:443 | 159.69.66.229, 176.9.71.146, 178.63.26.145, 188.40.122.95 | All OK / Sectigo Public Server Authentication CA DV E36 |

## 4. What could not be checked and session boundaries

**UNVERIFIED by design:** actual installation/upgrade/repair/uninstall, live task registration or start/stop, tray UI/Edge launch, real Credential Manager operations, real Gmail authentication, live message delivery and rollback. The user prohibited these while v1.0.2 runs. After corrections and a new READY audit, the handoff section 8 installation/visual checks settle the installer/tray integration; a deliberately refused Gmail login in a separately authorized test settles real auth_error wording. No release clearance is granted here.

CONFIRMED: git pull --ff-only ran first and returned already up to date. RESUME and the newest handoff were read; working directory was T:\010_AITOOLS\JARVIS-ENGINE on volume AITOOLS. File reads and command execution worked through approved host execution after sandbox process setup failed. Git networking and the authorized TLS handshakes worked. Only this audit is a tracked edit; scratch/probes are in 70_LOGS and owned disposable fixtures were removed. No live C:\Jarvis/C:\JarvisBackup access, task mutation, tray launch, store mutation, credential access, real deploy or project tag operation was performed.

Audit-probe setup failures are retained separately: `codex_a107_dashboard_probe_setup_failure.txt` (the service-only fixture omitted the self-check node from its logger), and `codex_a107_install_probe_setup_failure.txt`, `_syntax_failure.txt`, `_d4_setup_failure.txt` (nested-shell module discovery, a launcher parenthesis, and native-error preference respectively). Corrected probes passed; those failures are not product findings. The D4 fixture tests run only against owned roots, as do the mandated installer wrapper tests.

No code was fixed. Next owner action: Claude Code addresses A107-C01 and A107-C02, then supplies a scoped re-audit handoff with failing-before/passing-after evidence.
