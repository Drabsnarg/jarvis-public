# HANDOFF 2026-11-16 — v1.1.20 Apply STOPPED at D4 (release tests); v1.1.19 still live and healthy

Builder: Claude Code (Opus 5.5), under D115. Docs-only. No code changed; code diff 6556551..HEAD empty.

## What ran (all CONFIRMED, logs in 70_LOGS)

| Stage | Result | Evidence |
|---|---|---|
| LOOP A | audit_facts = READY / 4ff1391; diffs 6556551..4ff1391 and ..origin/main empty | this session |
| Step 1 | Ran 2210, OK (skipped=18), exit 0 on 6556551 | `v1120_r7_full3.txt` SHA-256 679972EB...46F6 |
| Step 3 | closing commit 103d5e8 | git |
| Step 4a/4b | proof empty; annotated tag v1.1.20 (object b860d2e) on 103d5e8; qualify OK BEFORE push; pushed | `v1120_tag.txt` |
| STEP10 re-pin | `$pin` -> 103d5e8 only (d6b6063); `$preBlob` unchanged (5a4a8ed) | git |
| Step 5 | qualify --remote-check exit 0 | `v1120_qualify_remote.txt` |
| Step 6 | STAGED, VERIFIED, manifest D6B0100C...05D9, 501 files, registry FC3913E8...030A, no reparse | `v1120_identity.txt` |
| Step 7 | tools clone + Check exit 0 | `v1120_tools_clone.txt` |
| Step 8a | dry run exit 0, qualifies, current v1.1.19, DRY RUN | `v1120_dry_run.txt` |
| (step 7 rule) | pinned clear script cleared 146 .pyc caches on T:, ScanT OK | `v1120_clear_scan.txt` |
| Step 8b | v1.1.19 / 1ada998, VERIFIED, manifest C2682A36...B4D8, ok 42, healthz 200 | `v1120_step8b_reads.txt`, `v1120_preinstall_state.txt` |
| Step 8c | backup-now `jarvis-backup-20261116-160708.jvbk`; new `10_DOCS/BACKUP_TESTRESTORE_v1120_AUTO.ps1` (key via keystore.BackupKey over a pipe, never shown) self-test 7/7, real run RESTORE TEST PASSED, ok 42 | `v1120_backup_now.txt`, `v1120_testrestore_selftest.txt`, `v1120_backup_testrestore.txt` |
| Step 8d | doctor: key stored, last good backup = the 8c file, nothing wrong | `v1120_step8d_doctor.txt` |
| Request + P-10/P-11 | every placeholder filled; signature lines = "Approved under D115 ..." with text blobs/SHA-256s; SIGN_v1120.ps1 not run | 5e018c3 |
| Step 10a | STEP10 (no -Apply): FINAL CHECK PASSED with the tag on the earlier commit (as v1.1.19) | `v1120_step10a.txt` |
| **Step 10b** | **STEP10 -Apply, run ONCE: `DEPLOY FAILED (D4 tests)`, INSTALLED NO, STARTED NO, HEALTHY NO** | `v1120_apply.txt`; `C:\Jarvis\logs\install_20261116-170301.txt` |

## The D4 failure
`C:\Jarvis\scratch\u4-v1.1.20-20261116-161500\release_tests.txt`: `Ran 2210 tests in 2873.993s`,
`FAILED (failures=2, skipped=18)`. Both are headless-Edge browser tests:
1. `test_private_access_browser.PrivateBrowser.test_navigation_monitor_chat_logout_and_narrow_view`:
   page result `'error': 'TypeError: Failed to fetch'`. This is the known intermittent defect,
   UNRESOLVED since v1.1.19 (listed in the accepted defects).
2. `test_system_monitor_browser.Browser.test_every_node_double_click_and_shared_monitor`: Edge timed
   out after 182 s with an empty DOM (`MARKER MISSING: monitor-test`); 99 requests answered, all 200.

D4 took 2874 s, versus 1351 s for the same 2210 tests in the gate run (live Jarvis was running beside
it during D4, as it always is). That load caused it is a HYPOTHESIS; CJ's standing rule says browser
failures are not proven to be load. Developer Mode: AllowDevelopmentWithoutDevLicense = 0 (18 skips,
as expected). Re-runs of each test alone x3 on a clean clone of 103d5e8: `70_LOGS/v1120_d4_failed_tests_alone.txt`.

### Re-runs alone (standing rule), clean clone of 103d5e8, ProgramFiles set — CONFIRMED
`70_LOGS/v1120_d4_failed_tests_alone.txt`:
- private_access navigation: run 1 FAILED (154 s), runs 2-3 OK (19 s, 18 s). Intermittent, as known.
- **system_monitor every_node: FAILED 3 of 3 (552-555 s each)**. Reproducible alone, so NOT load.
The same test passed in the gate run today (`v1120_r7_full3.txt`, 12:46 EST) on identical code
(6556551..103d5e8 code diff empty). Edge is unchanged since 2026-11-14 (157.0.4341.60). No leftover
headless msedge processes after the runs. So something in the machine's state changed between 12:46
and 16:15 EST; what it is, is UNKNOWN (HYPOTHESIS candidates, none checked: an Edge background
policy/profile state, a Windows update, the live Jarvis's state differing from the test fixture's).
The check that would settle it: run the test alone with Edge's stderr captured verbose and compare
with the 12:46 run; then one full suite alone. If the full run fails it again, it is a finding for a
fix round (code or test change -> new Codex audit).

## Live state after the failure (read-only, CONFIRMED, `70_LOGS/v1120_after_failed_apply.txt`)
current v1.1.19 VERIFIED, schema ok 42, integrity ok, healthz 200, task Running, failed marks none,
doctor "nothing wrong". No `releases\v1.1.20` folder; `releases\.staging-v1.1.20` remains (D4 stops
before promote). No `pre-v1.1.20` DB backup, no new history entry. Nothing in live data changed.

## Why the builder stopped
- The brief: Apply runs ONCE; D6/D7/D8 -> P-11; installed-but-unhealthy -> P-10; anything else STOP.
  D4 is none of those, and nothing was installed, so neither playbook applies and no rollback is needed.
- No code change is indicated by the evidence so far, so no re-audit prompt was written.
- Part D (schedules, live checks, acceptance) did not start. Nothing was sent, scheduled or granted.

## Decision for CJ
Whether to authorize ONE more `RELEASE_v1120_STEP10.ps1 -Apply` (same tag; D115 covered one). Builder
recommendation: first the standing-rule full-suite re-run alone, then decide. If a full run fails the
same test again, that is a finding and goes to a fix + re-audit instead.
A second Apply is blocked until `C:\Jarvis\releases\.staging-v1.1.20` is removed: `jarvis_release.py`
stage refuses with "a staging folder for v1.1.20 is left over; remove it by hand after a look" (code
read, `30_SCRIPTS/jarvis_release.py:433-434`; not run). The builder did not delete it (a delete in
C:\Jarvis needs CJ). Other leftovers (disposable): tools clones `jx-recovery-tools-*` and the re-run
clone `jx-v1120-d4rerun-*` in TEMP.
