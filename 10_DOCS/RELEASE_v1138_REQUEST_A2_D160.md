# CJ release approval request — v1.1.38, Apply attempt 2 (D160)

The request in `RELEASE_v1138_INSTALL_RUNBOOK.md` approved ONE Apply and was voided when attempt 1 started (2026-12-08 22:26 EST,
`DEPLOY FAILED (D4 tests)`: 12 cold page-speed medians at about 2000 ms + 1 timing test, `Ran 3133, FAILED (failures=13,
skipped=18)`; INSTALLED / STARTED / HEALTHY NO; live v1.1.37 untouched, healthz 89/89 = 200) (`70_LOGS/v1138_apply.txt`,
`v1138_a1_d4_failures.txt`, `50_HANDOFF/HANDOFF_20261208_v1138_install_a1_stop.md`). That filled request stays as it is.
**D160** (CJ via project chat 2026-12-08 20:05 EST) approves installing v1.1.38 once audit READY even though unrelated GUI /
browser tests are intermittent on this PC: if the installer's D4 suite trips, it refuses safely and the builder retries the
Apply ONCE. This page is attempt 2's request, filled 2026-12-09 by the builder from real reads (the v1.1.37 attempt-2 pattern,
`RELEASE_v1137_REQUEST_A2_D155.md`). The runbook steps, `RELEASE_v1138_STEP10.ps1` (every check unchanged) and the two
playbooks (P-10, P-11, unchanged; "the file from runbook step 8c" = the attempt-2 backup below, not the attempt-1 file) apply
as written. Release gates and the installer are not changed.

| Field | Value |
|---|---|
| Release class | Full (D92), qualified-tag path |
| Tag, commit, object | `v1.1.38`, `cf60752f15bc416cb29007e9ad4ec1482960b112`, `c7af8f56764613dce6484e29355d3d0a71501c68` (unchanged since 2026-12-08; never moved) (`70_LOGS/v1138_tag.txt`) |
| Audit | `60_AUDIT/AUDIT_20261208_v1138_r6.md`, READY, Audited HEAD `6f4b487b581a8f996fd5e18c8cd2f272c667f268`, 1 LOW (unchanged) |
| Suite / D4 total | `<TESTS_N>` = 3133 (unchanged) |
| Manifest / registry | `8B9AFA3EDDB3414DDCCFEADE8A6C80FFEE67D76BD992C5C49D2EB3E659E0944C`, 593 files / `503190787C2C5F789C548F61CDCD0409FA9FFA679447C0E2B5BB3916DDA5BC60` (step 6, unchanged) (`70_LOGS/v1138_identity.txt`) |
| Staging moved (D155) | `.staging-v1.1.38` -> `C:\Jarvis\releases\_to_delete\.staging-v1.1.38-moved-20261208-231603`, 0 reparse points, 3,590 files, 175,835,416 bytes, same file-list SHA-256 before and after (`2AA71587...F520`), source gone (`70_LOGS/v1138_a2_move_staging.txt`) |
| Pre-Apply speed check | `test_v1132_page_speed_browser` on fresh clones of the v1.1.37 (`78c1806`) and v1.1.38 (`cf60752`) tags, Edge on the Quadro (ANGLE D3D11, fallback=no), Normal priority, `ANTHROPIC_BASE_URL` unset. **Both FAILED, equally slow:** run 1 (23:16-23:26 EST) cold loaded mean 2052 / 2127 ms, 9 / 9 of 20 page medians over 2000 ms; run 2 (23:26-23:36 EST) 2049 / 2050 ms, 8 / 7 over. Reference: the r6 Full run at about 22:00 the same evening measured 688 ms on the same pages, and v1.1.37's attempt-2 check (2026-12-07) 603 ms. The PC was idle during both runs (CPU 0-3 %, GPU 4 %, gpt-oss:20b loaded, `MsMpEng` absent from every 5 s CPU delta) (`70_LOGS/v1138/v1138_prespeed.txt` SHA-256 `5C3555C5...CAFE`, `v1138_prespeed_r2.txt` SHA-256 `E1A6EB3C...3945`) |
| What the speed check means | CONFIRMED: the previous release's code (v1.1.37) is as slow as v1.1.38 on this PC tonight, so attempt 1's page-speed failures are environmental, not caused by v1.1.38 (the runbook's condition for a retry). UNVERIFIED: the cause (it began between 22:03 and 22:26 EST 2026-12-08; shell and single-request times are about 3x slower too). **Apply condition:** step 10b runs only after a fresh speed check, written to a NEW `-Out` file, passes on BOTH tags; until then this request is filled but not used. |
| Steps 7 / 8a (fresh) | tools clone `C:\Users\cdreh\AppData\Local\Temp\jx-recovery-tools-f6e612a42257` at `cf60752`, check exit 0; clear exit 0 (0 .pyc) + scan exit 0; dry run exit 0, `DRY RUN: nothing was changed` (`70_LOGS/v1138_a2_prep.txt`, `v1138_a2_dry_run.txt`) |
| Target / rollback target (fresh 8b) | current `v1.1.37` / `78c1806123d66feb9ae584829149f7165c533625` VERIFIED, previous v1.1.36, `releases\v1.1.37` VERIFIED, current manifest `07E530C5DAF08F9E25E04C9719689C9D509BEC6E0642C596B9AE07C08F90000C`, schema ok 50, no `releases\v1.1.38`, no `.staging-v1.1.38`, 0 pyc, healthz 200; state check + post checks exit 0; GPU Quadro RTX 5000, 13,539 / 15,360 MiB used, driver 516.40, gpt-oss:20b loaded 100% GPU; OLLAMA_NUM_PARALLEL 1, KEEP_ALIVE 24h (`v1138_a2_prep.txt`, `v1138_a2_preinstall_state.txt`) |
| State before (fresh) | spam-move switch ON (CJ's); schedules + grants fingerprint `a897e410...` (unchanged since v1.1.36); failed tasks 132; max task id 928; brain `claude_first`, Claude cap 100, Codex cap 0 (`v1138_a2_state_before.txt`, `v1138_a2_route_facts_before.txt`) |
| Mandatory backup (8c, fresh) | `C:\JarvisBackup\jarvis-backup-20261208-234126.jvbk`, 8,936,872 bytes, SHA-256 `E1BF7D58B2FFBA932C59B341F362545661EC4A04D6142A496FA1B911EF579275`; AUTO self-test 7/7; **RESTORE TEST PASSED** (834 file hashes, ok 50, backup unchanged) (`v1138_a2_backup.txt`, `v1138_a2_backup_testrestore.txt`, `v1138_a2_backup_testrestore_selftest.txt`) |
| Key (8d) | `jarvis doctor`: the backup key is stored; nothing wrong; the 8c test-restore opened the new file with it (`v1138_a2_prep.txt`) |
| Schema change / rollback | 50 -> 51 (migration 51); a rollback after start restores the matched pre-install database (rows after the install lost, memory facts and use records included; Jarvis paused) — accepted under D155 / D160 |
| Accepted defects | as the runbook request (audit r6 LOW, stated limits, build limitations, carried LOWs) |
| Mutation gates / private access | OFF (`git grep` at `cf60752`: 0 assignments of `_gmail_mutations_enabled` / `_calendar_mutations_enabled` in 20_SRC) / off, 8766 |
| Recovery | P-10 blob `65e020793659577c25395e536ce0315a32db8773` (SHA-256 `6DB173AC46DDD359C74BD3F9D99DB8C4F91FFBD83AACA19F84416909CB3F408A`), P-11 blob `db53aa097d8cadf91d66b9c0b78071b75b9e95f0` (SHA-256 `07D76E6369DFFAACC34DD46847F0DF1C075B74583CFE08D5ACAB84C0AD94141A`), both unchanged since attempt 1; tools preflight blob `b06416f8804e2f4eaf84813a5447fa3131b34719` |
| Expiry | Single use. Void on attempt 2's Apply start, at the end of 2026-12-09, or on any change to the tag, manifest, state above, backup or either playbook. D160 allows no further attempt: if attempt 2 also trips D4, the builder stops and records it. |

Approved under D160 (CJ via project chat 2026-12-08 20:05 EST; RESUME D160 row, item 2: install v1.1.38 once audit READY even
though unrelated GUI / browser tests are intermittent on this PC; if the installer's D4 suite trips on one, it refuses safely
(live untouched) and the builder retries the Apply once; otherwise D155 / D158 / D159 terms; no manual signature). Date: 2026-12-09 (filled by the builder).
