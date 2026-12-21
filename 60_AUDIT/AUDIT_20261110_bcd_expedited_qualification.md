# B+C+D expedited local release qualification

## Verdict

**READY** for the authorized expedited local release v1.1.17, now installed and verified. Candidate `45eeaf5` passed the uninterrupted complete clean-clone suite; the installer's staged D4 suite also passed; the install, restart, database migration, manifest, rollback target, doctor, tray, dashboard, and browser checks succeeded. This is a scoped local release qualification under D67, not a comprehensive or different-model audit.

Audited HEAD: `45eeaf5984d871caa2e47f8738edb602544cdb57` (tree `d11de62b962902b1f4449c65aa30fd9cc4030e26`).

## Findings

### LOW — Situation summary endpoint responds slowly

**File/lines:** installed `20_SRC/jarvis_gui/server.py:420-421` (audited source `45eeaf5`).

**What happens:** two read-only GETs to the installed `/api/situation` returned HTTP 200 with state `empty` after 6.525 and 6.761 seconds. An earlier 5-second diagnostic request timed out before a later retry succeeded. This is observed latency; no persistent failure was reproduced.

**Evidence:** direct loopback requests after installation, retained in `70_LOGS/postinstall_v117_20261110.txt`.

**Confidence:** **CONFIRMED** for these timings; the cause and impact on ordinary browser use are **UNVERIFIED**.

**Recommended follow-up:** measure after normal use if the Situation view feels slow; no release fix was made for this latency.

### LOW — Caller-owned read-first SQLite transactions cannot guarantee a later write

**File/lines:** `20_SRC/jarvis_engine/availability.py:30-41`.

**What happens:** a nested call uses a savepoint. If its caller already read inside a deferred transaction and another writer commits, SQLite can reject a later write with `SQLITE_BUSY_SNAPSHOT`. The inspected current call paths do not use this read-first nesting pattern; standalone mutations reserve the writer before reading.

**Evidence:** exact path and call-site inspection in `AUDIT_20261110_availability_atomic_review.md` and `AUDIT_20261110_private_activation_lock_correction.md`; the final full suite passed, including the Private Activation contention and transaction cleanup regressions. No active production occurrence is established.

**Confidence:** **CONFIRMED** as a SQLite limitation; **UNVERIFIED** as an active production failure.

**Recommended fix:** document the caller transaction contract or add a dedicated supported-use test if read-first nesting is introduced.

## Qualification evidence

- Corrected candidate `45eeaf5` is unchanged: exact commit and tree recorded above; it is included in the completed runner clone and remains the code/test tree in release commit `c6114b7`. `git diff 45eeaf5 HEAD -- 20_SRC 40_TESTS` is empty. Existing untracked `.aider*`, `da`, and handoff files were left untouched.
- The interrupted prior log, `70_LOGS/d91_combined_full_9a3118f.txt`, remains preserved and is not counted.
- Candidate `9a3118f` passed the initial full clean-clone run, but its installer D4 later failed one packaging hash assertion. Error-detective identified the missing `.gitattributes` coverage for the sibling psutil dist-info directory. The corrected commit preserves the documented upstream CRLF license bytes; the focused packaging assertion passed 1/1. The earlier attempt and result are retained in `AUDIT_20261110_v116_staged_d4_failure.md` and `70_LOGS/d91_staged_d4_v116_20261110.txt`. No v1.1.16 code was promoted or installed; current remains v1.1.15.
- Fresh corrected-candidate full run: `70_LOGS/d91_combined_full_45eeaf5_requal_20261110.txt`; normal `30_SCRIPTS/run-test-suite.ps1 -CopyName` clean-clone runner; uninterrupted from discovery start through cleanup; HEAD `45eeaf5`; **1,653 total, 1,635 passed, 18 skipped, 0 failures, 0 errors; 1,065.129 seconds; exit 0**. The disposable clone was removed successfully. The tag-time report snapshot had mistakenly counted only explicit `... ok` output lines (1,445) as passes; this report corrects that undercount using the complete unittest summary `Ran 1653` / `OK (skipped=18)`. The immutable tag was not moved.
- Private Activation lifecycle-race coverage remained in the standard discovery run: `test_notification_sync_write_cannot_interrupt_private_save_and_shutdown` passed in `test_private_activation`.
- Installer D4 from the staged v1.1.17 release also passed: `70_LOGS/d91_staged_d4_v117_20261110.txt`; **1,653 total, 1,635 passed, 18 skipped, 0 failures, 0 errors; 1,047.240 seconds**. The installer exited 0. This includes the psutil license packaging assertion that blocked the earlier v1.1.16 attempt.
- The 18 skips are exactly: legacy `test_download_piper_voice`, `test_make_test_tracker`, `test_stt`, `test_tts`, and `test_real_xlsx_in_temp`; privilege-dependent `test_final_file_symlink`, `test_resume_symlink_refused_by_collection_and_serving`, and `test_file_symlink_refused_where_supported`; live-root GUI `test_1_workspaces_json`, `test_2_index_html`, `test_3_allowed_doc`, `test_4_disallowed_paths_404`, `test_5_plain_text_has_no_banned_words`, `test_6_inbox_and_d20_text`, `D26 / D25 #11 live: About, stage, timeline, feed and document topics across every repo`, and `test_9_read_only_proof`; live-root watcher `test_live_watcher_never_writes_to_t`; and `test_real_dry_runs_change_nothing` (the disposable clone is not on the AITOOLS drive). The raw log records each reason. No tests were sharded, skipped by command, reordered, or run in parallel.

## What works

- Startup checks confirmed `T:\010_AITOOLS\JARVIS-ENGINE` is on the `AITOOLS` volume. Candidate and worktree stayed unchanged through qualification.
- The host restart was orderly: Windows Update (`MoNotificationUx`) requested it, the Event Log stopped/started normally, and no unexpected-shutdown event 41 or 6008 appeared. Jarvis listeners and processes recovered. Several unrelated Windows services logged transient startup errors; Jarvis doctor and status were green afterward.
- v1.1.17 installer dry run passed all preflights (`70_LOGS/install_v117_dryrun_20261110.txt`). Apply completed exit 0 with `INSTALLED`, `STARTED`, and `HEALTHY` all YES; native log `C:\Jarvis\logs\install_20261110-222902.txt`, transcript `70_LOGS/install_v117_apply_20261110.txt`.
- Installed `RELEASE.json` identifies tag `v1.1.17`, release commit `c6114b71269486f60ae93b4e93be423f7dbda8b3`, audited source `45eeaf5984d871caa2e47f8738edb602544cdb57`, audit path, and 1,653 tests. Installed manifest SHA-256 is `E0FC97CAF690ADFF0627F6EC37054807AEBBE466E028B170251A493CEB159535`; v1.1.17 and rollback v1.1.15 both return `VERIFIED`.
- The installer-created matched rollback backup is `C:\Jarvis\backups\jarvis_20261110-221124_pre-v1.1.17.db`, SHA-256 `6C4B388BFA15A11A6586551BF811272BEB9EE0D648D1B81ECB000C50F59D4158`, integrity/schema `ok 26`. Its manager snapshot is `C:\Jarvis\backups\jarvis_20261110-221124_pre-v1.1.17.db.manager.zip`, SHA-256 `1E0FDD3E65AE4D2CA2AB2C5BBE6428C92A84E254D3BBB80A826B77512ACC8EEC`; ZIP integrity test passed. The installed DB passes integrity at schema 40. Current is v1.1.17; immediate rollback target is v1.1.15.
- Post-install doctor returned `Result: nothing wrong` (exit 0); all seven service code pins matched the installed registry. Core, dashboard, watcher, command palette and tray were active; status and tray-status exited 0 and reported green. Install log shows `core_start release=v1.1.17` and dashboard/watcher restart.
- The installed dashboard root returned HTTP 200; headless Edge rendered a 108,639-character DOM with all seven rail entries present: Situation, Gmail Review, Calendar, Search, File Inbox, Recipes, and Backup. Read-only installed GETs returned 200 for runtime, Situation, Gmail, Calendar, Library, File Inbox, Automations, Backup Center, and Drive. Fixture workflow coverage for these local flows passed in both full runs.
- Setup states: Gmail and Calendar connectors are **Setup Required** (connector status is off; no sign-in is set up); Calendar and Drive APIs report `consent_required`; Local Context/Knowledge Library and File Inbox have no roots configured (**Setup Required**). Nine automation recipes are visible and disabled by default. Voice and camera fixture flows are implemented, but no microphone/camera hardware was accessed; real hardware permission and acceptance remain **Awaiting Acceptance**.
- v1.1.16's tag remains uninstalled: its staged D4 failed the license-byte assertion before promotion. The correction is in v1.1.17; the earlier v1.1.16 failure report/log remain preserved. `.staging-v1.1.13` was not modified or reused; failed `.staging-v1.1.16` remains as diagnostic evidence.

## What could not be checked

- Separate-model review is deferred under D67. OAuth/provider consent, live Gmail mutations, external Calendar/Drive access, physical phone, microphone, camera, and hardware acceptance are not claimed. These remain **Setup Required** or **Awaiting Acceptance**.
- The full-suite skips above are not executed coverage; especially, real AITOOLS-root live smoke and privilege-dependent symlink checks remain unverified.
