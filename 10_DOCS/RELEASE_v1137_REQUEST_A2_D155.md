# CJ release approval request — v1.1.37, Apply attempt 2 (D155)

The request in `RELEASE_v1137_INSTALL_RUNBOOK.md` approved ONE Apply and was voided when attempt 1 started (2026-12-03 17:53,
DEPLOY FAILED at D4 on two page-speed medians just over 2000 ms; nothing installed). **D155** (CJ via chat 2026-12-06 14:26 EST)
approves finishing v1.1.37: the leftover staging folder moved (never deleted), a pre-Apply speed check, ONE more STEP10
`-Apply` of the same tag, then the D1 live proof; its D4 speed rule allows up to 3 retries only after an A/B shows the
previous release equally slow. This page is attempt 2's request, filled 2026-12-07 by the builder from real reads. The
runbook steps, `RELEASE_v1137_STEP10.ps1` (every check unchanged) and the two playbooks (P-10, P-11, unchanged; "the file from
runbook step 8c" = the backup below) apply as written. Release gates and the installer are not changed.

| Field | Value |
|---|---|
| Release class | Full (D92), qualified-tag path |
| Tag, commit, object | `v1.1.37`, `78c1806123d66feb9ae584829149f7165c533625`, `8950dd034be339012e2725bd71550424dcfb28b1` (unchanged since 2026-12-03; never moved) |
| Audit | `60_AUDIT/AUDIT_20261203_v1137_r1.md`, READY, Audited HEAD `ccca774445a4591f46c00e92cae2d3f86ddcdbcb`, 2 LOW (unchanged) |
| Suite / D4 total | `<TESTS_N>` = 2944 (unchanged) |
| Manifest / registry | `07E530C5DAF08F9E25E04C9719689C9D509BEC6E0642C596B9AE07C08F90000C`, 582 files / `86FA70606593EB8CD960830EAD9F027C7E989C400655CEA8749E134B08B6A7AD` (step 6, unchanged) |
| Staging moved (D155) | `.staging-v1.1.37` -> `C:\Jarvis\releases\_to_delete\.staging-v1.1.37-moved-20261207-100938`, 0 reparse points, 10,287 files, same file list before and after (`70_LOGS/v1137_move_staging.txt`) |
| Pre-Apply speed check (D155) | `test_v1132_page_speed_browser` on the v1.1.36 and v1.1.37 tag checkouts, Edge on the Quadro (D3D11): cold loaded mean 606 / 603 ms, worst page median 669 / 641 ms, both OK (12-03 evening: 1356-1461 ms) (`70_LOGS/v1137/v1137_prespeed.txt`) |
| Steps 7 / 8a (fresh) | tools clone `jx-recovery-tools-df4ca923d638` at `78c1806`, check exit 0; clear + scan exit 0; dry run exit 0, `v1.1.37 qualifies (Tests: 2944; 60_AUDIT/AUDIT_20261203_v1137_r1.md)`, `Found: current release v1.1.36`, nothing changed (`70_LOGS/v1137_a2_prep.txt`, `v1137_a2_dry_run.txt`) |
| Target / rollback target (fresh 8b) | current `v1.1.36` / `28ceec4a43db732640d10f0ddfc99dc290ccc27c` VERIFIED, previous v1.1.35, manifest `CCFCA952228626F23AC53EF3054A8CA0AE95B65A60E7DFFA987050C33DBA9B61`, schema ok 49, no `releases\v1.1.37`, no `.staging-v1.1.37`, 0 pyc, healthz 200; GPU Quadro RTX 5000, 14,315 / 15,360 MiB used, driver 621.24, gpt-oss:20b loaded 100% GPU; OLLAMA_NUM_PARALLEL 1, KEEP_ALIVE 24h (`v1137_a2_prep.txt`, `v1137_a2_preinstall_state.txt`) |
| State before (fresh) | spam-move switch ON (CJ's); schedules + grants fingerprint `a897e410...` (unchanged since v1.1.36); failed tasks 130; max task id 860; brain `claude_first`, Claude cap 100, Codex cap 0 (`v1137_a2_state_before.txt`, `v1137_a2_route_facts_before.txt`) |
| Mandatory backup (8c, fresh) | `C:\JarvisBackup\jarvis-backup-20261207-101511.jvbk`, 8,317,816 bytes, SHA-256 `FF2606428A286AD902BB8C221A5C1A818C1F51A84C01E5BA8E91D28DA9A01338`; AUTO self-test 7/7; **RESTORE TEST PASSED** (768 file hashes, ok 49, backup unchanged) (`v1137_a2_backup_now.txt`, `v1137_a2_backup_testrestore.txt`) |
| Key (8d) | `jarvis doctor`: the backup key is stored; nothing wrong; the 8c test-restore opened the new file with it |
| Schema change / rollback | 49 -> 50 (migration 50); a rollback after start restores the matched pre-install database (rows after the install lost, Jarvis paused) — accepted under D154 / D155 |
| Accepted defects | as the runbook request (audit LOWs, build limitations, carried LOWs) |
| Mutation gates / private access | OFF (never assigned in 20_SRC at the tag) / off, 8766 |
| Expiry | Single use: void on attempt 2's Apply start or any change to the tag, manifest, state above or backup. A further attempt needs its own request. |

Approved under D155 (CJ via chat 2026-12-06 14:26 EST: finish v1.1.37 with ONE more STEP10 -Apply after the staging move and a
pre-Apply speed check; D144-D154 terms carried; no manual signature). Date: 2026-12-07 (filled by the builder).
