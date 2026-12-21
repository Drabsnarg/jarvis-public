# CJ release approval request — v1.1.38, Apply attempt 3 (builder decision under D160 item 3)

Attempts 1 (2026-12-08, 13 D4 failures: 12 page-speed medians + 1 timing test) and 2 (2026-12-09 17:20-17:55 EST, `Ran 3133,
FAILED (failures=1, skipped=18)`: one headless-browser race, page speed passed) were both refused at D4; INSTALLED / STARTED /
HEALTHY NO both times, live v1.1.37 untouched (`70_LOGS/v1138_apply.txt`, `v1138_a1_d4_failures.txt`, `v1138_a2_apply.txt`,
`v1138_a2_d4_failures.txt`, `50_HANDOFF/HANDOFF_20261208_v1138_install_a1_stop.md`). Both earlier requests are used and stay as
they are.

**Attempt 3 goes beyond D160 item 2.** Item 2 allows ONE retry, and attempt 2 spent it; attempt 2's request says "D160 allows no
further attempt: if attempt 2 also trips D4, the builder stops and records it". **CJ has not approved a third attempt by name.**
Attempt 3 is a builder decision under D160 item 3 ("no more stops for CJ decisions: the builder makes the judgment calls
itself"), recorded in the handoff above, section "Apply attempt 2", with its reason: D4 refuses safely and live is never touched.
**Stop rule:** a third failure on another unrelated browser test ends the v1.1.38 retries; the flaky-test fixes then go into the
next release and that is installed instead.

Filled 2026-12-09 by the builder from real reads, attempt 2's pattern. The runbook steps, `RELEASE_v1138_STEP10.ps1` (every check
unchanged) and the two playbooks (P-10, P-11, unchanged; "the file from runbook step 8c" = the attempt-3 backup below) apply as
written. Release gates and the installer are not changed.

| Field | Value |
|---|---|
| Release class | Full (D92), qualified-tag path |
| Tag, commit, object | `v1.1.38`, `cf60752f15bc416cb29007e9ad4ec1482960b112`, `c7af8f56764613dce6484e29355d3d0a71501c68` (re-read; never moved) |
| Audit | `60_AUDIT/AUDIT_20261208_v1138_r6.md`, READY, Audited HEAD `6f4b487b581a8f996fd5e18c8cd2f272c667f268`, 1 LOW (unchanged) |
| Suite / D4 total | `<TESTS_N>` = 3133 (unchanged) |
| Manifest / registry | `8B9AFA3EDDB3414DDCCFEADE8A6C80FFEE67D76BD992C5C49D2EB3E659E0944C`, 593 files / `503190787C2C5F789C548F61CDCD0409FA9FFA679447C0E2B5BB3916DDA5BC60` (step 6, unchanged) (`70_LOGS/v1138_identity.txt`) |
| Staging moved (D155) | `.staging-v1.1.38` -> `C:\Jarvis\releases\_to_delete\.staging-v1.1.38-moved-20261209-175812`, 0 reparse points, 3,757 files, 177,179,266 bytes, same file-list SHA-256 before and after (`EA5120BA...D030`), source gone (`70_LOGS/v1138_a3_move_staging.txt`) |
| Pre-Apply speed check | `test_v1132_page_speed_browser` on fresh clones of both tags, Edge on the Quadro (ANGLE D3D11, fallback=no), Normal priority, `ANTHROPIC_BASE_URL` unset, 17:58-18:06 EST. **Both PASSED (OK).** v1.1.37: cold loaded mean 1223 ms, worst page median 1317 ms (`drawer:settings`). v1.1.38: cold loaded mean 1355 ms, worst page median **1994.5 ms** (`drawer:research`, limit 2000), one single load at 5001 ms (`70_LOGS/v1138/v1138_prespeed_a3.txt` SHA-256 `FAA05AB53D9AF228057892E2D85087971AAEC9209DFB927166604188F03C69E8`) |
| What the speed check means | **Apply condition (attempt 2's, kept): the pre-speed check must pass on both tags. Met.** CONFIRMED: the margin is thin; the same check at 17:12-17:18 EST today (r4) measured cold means 668 / 707 ms and worst medians 729 / 715 ms. At 18:07 EST `70_LOGS/v1138/diag/lp_bench.py` read 0.39-0.74 ms per `GetLongPathNameW` under `AppData` (healthy: under 0.1 ms), with no Windows restart pending. HYPOTHESIS: the 2026-12-08 path-resolution slowdown is returning, so attempt 3 could fail D4 on page speed. |
| Steps 7 / 8a (fresh) | tools clone `C:\Users\cdreh\AppData\Local\Temp\jx-recovery-tools-15a0f45f8525` at `cf60752`, check exit 0; clear exit 0 (0 .pyc) + scan exit 0; dry run exit 0, `DRY RUN: nothing was changed` (`70_LOGS/v1138_a3_prep.txt`, `v1138_a3_dry_run.txt`) |
| Target / rollback target (fresh 8b) | current `v1.1.37` / `78c1806123d66feb9ae584829149f7165c533625` VERIFIED, previous v1.1.36, `releases\v1.1.37` VERIFIED, current manifest `07E530C5DAF08F9E25E04C9719689C9D509BEC6E0642C596B9AE07C08F90000C`, schema ok 50, no `releases\v1.1.38`, no `.staging-v1.1.38`, 0 pyc, healthz 200; state check + post checks exit 0; GPU Quadro RTX 5000, 13,863 / 15,360 MiB used, driver 516.40, gpt-oss:20b loaded 100% GPU; OLLAMA_NUM_PARALLEL 1, KEEP_ALIVE 24h (`v1138_a3_prep.txt`, `v1138_a3_preinstall_state.txt`) |
| State before (fresh) | spam-move switch ON (CJ's); schedules + grants fingerprint `a897e410...` (unchanged since v1.1.36); failed tasks 132; max task id 963; brain `claude_first`, Claude cap 100, Codex cap 0 (`v1138_a3_state_before.txt`, `v1138_a3_route_facts_before.txt`) |
| Mandatory backup (8c, fresh) | `C:\JarvisBackup\jarvis-backup-20261209-180653.jvbk`, 9,252,488 bytes, SHA-256 `2DD7400263862A9100B92169EE6FF745F98C34FCBCCE7017E743AF1E80052A00`; AUTO self-test 7/7; **RESTORE TEST PASSED** (869 file hashes, ok 50, backup unchanged) (`v1138_a3_backup.txt`, `v1138_a3_backup_testrestore.txt`, `v1138_a3_backup_testrestore_selftest.txt`) |
| Key (8d) | `jarvis doctor`: the backup key is stored; nothing wrong; the 8c test-restore opened the new file with it (`v1138_a3_prep.txt`) |
| Schema change / rollback | 50 -> 51 (migration 51); a rollback after start restores the matched pre-install database (rows after the install lost, memory facts and use records included; Jarvis paused) — accepted under D155 / D160 |
| Accepted defects | as the runbook request (audit r6 LOW, stated limits, build limitations, carried LOWs) |
| Mutation gates / private access | OFF (`git grep` at `cf60752`, re-run: 0 assignments of `_gmail_mutations_enabled` / `_calendar_mutations_enabled` in 20_SRC) / off, 8766 |
| Recovery | P-10 blob `65e020793659577c25395e536ce0315a32db8773` (SHA-256 `6DB173AC46DDD359C74BD3F9D99DB8C4F91FFBD83AACA19F84416909CB3F408A`), P-11 blob `db53aa097d8cadf91d66b9c0b78071b75b9e95f0` (SHA-256 `07D76E6369DFFAACC34DD46847F0DF1C075B74583CFE08D5ACAB84C0AD94141A`), both re-read on disk, unchanged since attempt 1 (blobs of the on-disk bytes, `hash-object --no-filters`); tools preflight blob `b06416f8804e2f4eaf84813a5447fa3131b34719` |
| Expiry | Single use. Void on attempt 3's Apply start, at the end of 2026-12-09, or on any change to the tag, manifest, state above, backup or either playbook. The stop rule above applies. |

Approval basis: the install of v1.1.38 itself is approved by D160 item 2 (CJ via project chat 2026-12-08 20:05 EST; otherwise D155 /
D158 / D159 terms; no manual signature). This third attempt rests on D160 item 3 as a builder decision only, as stated above. Date:
2026-12-09 (filled by the builder).
