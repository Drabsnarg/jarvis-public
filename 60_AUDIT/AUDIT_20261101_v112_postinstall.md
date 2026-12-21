# v1.1.2 security patch — complete post-install verification

## Verdict

**READY** for the authorized local development release. The unchanged mandatory staged D4 gate passed, installation completed with exit 0, and fresh installed identity, health, database, matched-backup, rollback-target and document hard-link refusal checks passed. No unresolved critical/high security, data-integrity or recovery blocker was found within this release scope. Different-model/Claude review remains deferred under D67; this is release qualification, not a comprehensive independent audit.

Audited HEAD: `6f2b31a70333f73043cd875003ad44c98f7a20ec`

Verification completed 2026-11-01, approximately 17:36 America/New_York. Release engineer: Codex, current session. No additional review agents were used in this release session.

## Release identity and exact scope

| Item | Verified value |
|---|---|
| Initial repository HEAD / GitHub main | `6f2b31a70333f73043cd875003ad44c98f7a20ec` |
| Immutable annotated tag | `v1.1.2` |
| Tag peeled commit / installed manifest commit | `64720e3f1b9292e8cd10e0ce1cdf9301cc59b340` |
| Tagged qualification report | `60_AUDIT/AUDIT_20261101_v112_qualification.md` |
| Tag / RELEASE.json test declaration | 1,390 total |
| Installed target | `C:\Jarvis\releases\v1.1.2` through `C:\Jarvis\current` |
| Immediate previous release | `v1.1.1`, commit `541d746fbad9eda721d25d8564832d980211337e` |
| Current and previous manifests | Both `VERIFIED`; history-based `previous` returns `v1.1.1` |
| Database schema | 22 before and after; no migration change |

Project/volume confirmed: `T:\010_AITOOLS\JARVIS-ENGINE`, label exactly `AITOOLS`. File access, command execution and GitHub connectivity verified. CJ's latest release-engineer request explicitly authorized installed-system access, immutable packaging, local deployment and evidence push, superseding earlier no-deployment/auditor-only scope where necessary. Only release evidence was authored in the checkout; application source, scripts, tests and RESUME were not edited. Existing untracked Aider artifacts/cache and `da` remain untouched. No archive contents, other-project changes, new features or unfinished integration activation.

The exact executable/test diff from v1.1.1 contains only `20_SRC/jarvis_engine/project_guard.py`, seven SHA256 values in `20_SRC/jarvis_engine/registry.json`, and new `40_TESTS/test_project_document_security.py`. Registry normalization proves no non-hash policy changes; every service pin recomputes as current before and after installation. Source/scripts/tests are identical to corrected `36ede4f` and audited `6f2b31a`. All other changes are factual audit/documentation/evidence, including previously authorized F2 README/About clarifications. No dependency, release-script, schema, dispatcher or integration change. Exact inventory and application diff: `70_LOGS/release_20261101_v112_diff_inventory.txt` and `release_20261101_v112_application_diff.txt`; the final release-evidence commit inventory additionally records this session's evidence files.

## Findings, highest severity first

### MEDIUM F1 — CONFIRMED closed in installed v1.1.2

- Files/lines: `20_SRC/jarvis_engine/project_guard.py:144`, `:163`, `:255`; Board consumer `20_SRC/jarvis_gui/server.py:355`; regression `40_TESTS/test_project_document_security.py:71`.
- Before: v1.1.1 could return synthetic private text through hard-linked Board documents. Expected: refuse multiply linked files and refuse detected identity/location/metadata changes before returning bytes.
- Installed behavior: single-link regular identifiable documents are required; opened descriptor/entry metadata and handle location are rechecked before and after reading. Fresh source, staged-artifact and installed-artifact probes each confirmed ordinary README/RESUME reads and HTTP 200, then hard-link guard refusal and HTTP 404 without fixture disclosure.
- Running production Board verification: a unique synthetic audit document inside this project's `60_AUDIT` returned HTTP 200; replacing only that synthetic entry with a hard link caused HTTP 404 with no synthetic private text. Existing project README still returned HTTP 200. The synthetic file and all fixture directories were removed. Existing README/RESUME files were never modified for this probe.
- Evidence: `release_20261101_v112_source_probe.txt`, `staged_probe.txt`, `installed_probe.txt`, the clean focused suite, and full exact-artifact D4 output, all under `70_LOGS` with the same release prefix.
- Recommended disposition: close F1 for installed v1.1.2. No atomic snapshot or hostile same-user sandbox claim. A rollback to v1.1.1 reintroduces the known document-reader defect and is a recovery measure, not a security-remediated steady state.

### LOW — CONFIRMED remaining coverage limits; no release blocker

- Files: `40_TESTS/test_project_document_security.py:101`, `40_TESTS/test_gui_guard.py` (`ResumeSymlink`), `40_TESTS/test_engine_db.py` (`FinalFile`). Three file-symlink cases skip because this account lacks Windows symlink privilege (1314). Real junction/hard-link and other path-boundary fixtures pass.
- Recommended check: rerun these exact test classes under an authorized symlink-capable account. Do not infer their results from the current skips.

## Exact qualification results

| Check | Exact result / evidence under `70_LOGS` |
|---|---|
| Clean focused document/Board/content/API/release/runtime suite | 164 total, 162 passed, 2 privilege skips; 38.711s; exit 0. `release_20261101_v112_focused_final.txt` |
| Additional backup failures, snapshot guards and restore fixtures | 25 passed, no skips; 19.609s; exit 0. `release_20261101_v112_recovery_fixtures.txt` |
| PowerShell 5.1 and 7 fixtures | Each shell: deploy 40, recovery 26, installer 96, encrypted backup/restore 42 checks, all PASS. Recorded in initial targeted log and repeated by full D4 |
| Mandatory exact-tag staged D4 | **1,390 total: 1,372 passed, 18 skipped, zero failures/errors; 1,063.292s; gate passed**. `release_20261101_v112_staged_full_tests.txt` |
| Local/remote qualifier | Same tag commit, audited ancestor and 1,390 count; `release_20261101_v112_qualified_remote.txt`, `health.txt` |
| No-Apply host installer preflight | Exit 0, every preflight check OK; v1.1.1 → v1.1.2 upgrade plan, no changes. `release_20261101_v112_preflight.txt` |
| Installer Apply | Exit 0; DEPLOYED v1.1.2, previous v1.1.1; INSTALLED/STARTED/HEALTHY all YES. `release_20261101_v112_install_console.txt`, `install_log.txt` |
| Installed manifest / DB / snapshot / previous / core start / healthz | All passed; `release_20261101_v112_postcheck.txt` |
| Installed artifact and running Board security probes | All passed, fixtures cleaned; `release_20261101_v112_installed_probe.txt` |

D4 ran the unchanged installer function `Invoke-JarvisReleaseTests` from the exact staged tag checkout at `C:\Jarvis\releases\.staging-v1.1.2`, with live mode removed and disposable JARVIS_HOME/cwd `C:\Jarvis\scratch\u4-v1.1.2-20261101-171747`. It enforced exit 0, one `Ran 1390 tests` line and `OK (skipped=18)` before promotion or stopping v1.1.1. Security, database, backup, encrypted recovery, installer, rollback and disposable browser cases remained included. The full log is copied from that scratch directory unchanged. No gate was bypassed or weakened.

All 18 skips are recorded by name/reason in the full log and extracted skip list: five optional legacy network/dependency/audio/device cases; three Windows file-symlink privilege cases; nine opt-in real AITOOLS-root cases (eight GUI, one watcher); one actual-host installer test skipped from the C: staging checkout by design. This session separately ran the real host preflight and a targeted running-Board check. It did not run the nine broad live-root tests or claim those checks equivalent to them.

The initial combined test invocation was **failed evidence**, not a passing qualifier: 221 total, 217 passed, 3 skipped, one loader error for my nonexistent module name `test_manager_recovery`, 226.571s, exit 1. Actual manager recovery cases live in `test_manager_release` and passed in the clean focused run and D4. Evidence helpers also initially selected the first migration row rather than MAX(version), used an overlong scratch name, and held a read connection open during scratch cleanup. These operator/helper defects were corrected without any product/test/gate edits; failed and final outputs are retained. The remaining plaintext scratch file was removed by its exact guarded path and empty-directory deletion; final archive verification and cleanup passed.

## Database, backup and recovery verification

- Baseline installed v1.1.1 and retained v1.1.0 manifests verified; baseline core/dashboard green, unpaused; DB integrity `ok`, schema 22. Fresh recovery key availability and format validated without printing or saving the key.
- Real nightly archive `C:\JarvisBackup\jarvis-backup-20261101-020000.jvbk`: 416,424 bytes; SHA256 `012864eaef208f5e856c436ba56213c87a0ea91378c51ee5f9cbecb78ce2a02a`. Authenticated and decrypted through the registered pinned tool, key on stdin only. Guarded format2 unpack, payload hashes, manager/database validation and integrity/schema `ok 22` passed. Only a unique guarded scratch workspace was used, then removed; no restore, home mutation or engine stop. `release_20261101_v112_archive_check_verified.txt` and `archive_cleanup.txt`.
- Installer's fresh stopped-engine predeploy database: `C:\Jarvis\backups\jarvis_20261101-171747_pre-v1.1.2.db`; integrity `ok`, schema 22; SHA256 `4c3811c36beda001f534630260ddd37a05c806db8447ec2e263c5d528b6f9814`.
- Matched companion: the same path plus `.manager.zip`; ZIP CRC, all four manifest SHA256 entries, format2/schema 22 and embedded-database equality with the predeploy DB verified. ZIP SHA256 `db614bc6da54ea33f70fc5542dfdc45f7bde57f40422b8baea5cb1c156eeac4f`.
- Live DB integrity `ok`, schema 22. Every non-action-log table row count matched the predeploy DB. Action log increased from 21,075 to 21,082 during install/startup; full per-table counts retained. Counts establish this stated check, not full field-by-field equivalence. Latest core_start records `release=v1.1.2` at `2026-11-01T22:35:38.730+00:00`.
- No incomplete `home\manager-restore.json` marker. Current and previous manifests verify; previous is exactly v1.1.1. Earlier releases remain preserved. No destructive recovery drill against installed data was performed.

## Installed health and excluded integrations

Tray status reports core running, dashboard running/unpaused/not failed, green, `Jarvis is healthy.` Running `/healthz` returns HTTP 200. Installed RELEASE.json and MANIFEST.json match the published tag commit; all installed service hashes are current.

Fresh running HTTP GET checks confirm `release_disabled:true` for `/api/connections`, `/api/private-access`, `/api/voice`, `/api/pilot` and `/api/projects/dispatch`. The installed `INTEGRATION_PREVIEWS` is false. No Google, voice, project dispatch, remote access, outbound send/upload, account setup or other unfinished integration was enabled. Existing F3 draft process-exit semantics remain gated and unchanged; no execution-engine development occurred.

## Concrete installation and rollback instructions

Executed from the project root, first without Apply, then with Apply:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File 30_SCRIPTS/install-jarvis.ps1 -Tag v1.1.2
powershell.exe -NoProfile -ExecutionPolicy Bypass -File 30_SCRIPTS/install-jarvis.ps1 -Tag v1.1.2 -Apply
```

Original install log: `C:\Jarvis\logs\install_20261101-173540.txt`; committed exact copy: `70_LOGS/release_20261101_v112_install_log.txt`. Full test log: `C:\Jarvis\scratch\u4-v1.1.2-20261101-171747\release_tests.txt`; committed copy named above. Exact qualification commands, including the failed initial invocation, are in `release_20261101_v112_commands.txt`.

If recovery is required, the existing checked rollback command selects the verified immediate previous release v1.1.1 from history:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\rollback-jarvis.ps1
```

The procedure stops the task, verifies/selects previous, checks database integrity/schema against the matched pre-v1.1.2 backup, restores the matching DB/file snapshot if needed, switches and verifies startup. With both releases at intact schema 22 it retains current data rather than rewinding the database. Failed/newer state and release folders are retained. Do not manually replace current or restore the DB alone. The rollback/recovery branches passed disposable fixtures; this command was not executed on live data during the successful deployment. After rollback verify current/previous manifests, `schema --file C:\Jarvis\home\data\jarvis.db`, and tray-status; remember that v1.1.1 retains the known F1 defect.

Executed post-install acceptance commands:

```powershell
python -B 70_LOGS/release_20261101_v112_postcheck.py
python -B 70_LOGS/release_20261101_v112_document_probe.py --artifact C:\Jarvis\releases\v1.1.2 --live
python -B C:\Jarvis\current\20_SRC\jarvis_engine\run_jarvis.py --home C:\Jarvis\home tray-status
python -I -B C:\Jarvis\current\30_SCRIPTS\repin_services.py
python -I -B 30_SCRIPTS/jarvis_release.py qualify --repo . --tag v1.1.2 --remote-check
```

## What could not be checked / deferred independent review

Different-model/Claude cross-audit remains deferred under CJ's standing D67 authorization. Earlier same-model separate-agent F1 review is preserved historical evidence, not a fresh independent review of this release. Follow-up reviewer should inspect exact tag commit `64720e3f1b9292e8cd10e0ce1cdf9301cc59b340`, recheck F1 races/identity/refusal and seven pins, rerun skipped symlink cases under suitable privilege, and reconcile the broader v1.1.1 independent-review backlog with `AUDIT_20261101_v111_full_system.md` and its correction reports. A full staged regression pass is not a comprehensive security audit.

Unverified: the nine opt-in broad live-root cases; optional legacy dependencies/devices/network download; real integration/provider acceptance; physical/offline custody of an independently saved recovery key; a destructive installed-data restore or live rollback rehearsal. Credential Manager key usability and real archive decrypt/validation are verified. No blocker in the authorized local recovery path remains. No formal proof of every adversarial race schedule is claimed.

## Evidence publication

The immutable v1.1.2 tag and qualification commit were pushed and remote peeled identity verified before installation. This report and remaining raw release evidence are committed separately after successful acceptance; they do not move the tag or alter installed code. Final commit/push and remote main identity are checked in the completion step and reported to CJ. RESUME remains for the builder to update from these findings.
