# HANDOFF 2026-11-20 — v1.1.23 install: tagged, backed up, ONE Apply STOPPED at D4 (one browser test); v1.1.22 stays live and healthy; acceptance pending

Installer: Claude Code (Opus 5.5) under D123 (D121/D117 terms; recorded first, `3b1cda6`). Labels: CONFIRMED (run and
seen), UNVERIFIED, HYPOTHESIS. Repo commits after the audited `1aac7f5` are docs/logs only
(`git diff 1aac7f5 HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` empty). Fix plan: `10_DOCS/FIX_PLAN_v1123_D4_PRIVATE_BROWSER.md`.

## What changed and why
- D123 recorded (approval carries; Quadro RTX 5000 facts; CJ's qwen3:14b choice under conditions).
- v1.1.23 tagged and qualified, release steps 6-10a passed, ONE Apply ran and stopped at D4 (the release's own suite:
  1 failure). Nothing switched. No second Apply (hard line). Diagnosis, GPU record and bench, fix plan.

## Release steps
| Step | Result | Log (70_LOGS) | Label |
|---|---|---|---|
| Ready gate | `audit_facts()` = READY / `1aac7f5`; no code commit after it | this session | CONFIRMED |
| Tag | on the docs-only closing commit `e893129` (descends from `1aac7f5`): qualify requires the audit file inside the tagged commit and `1aac7f5` does not contain it, so a tag on `1aac7f5` would be refused; object `e71c96e`; local qualify before push; `[new tag]`; `--remote-check` exit 0 | `v1123_tag.txt`, `v1123_qualify_remote.txt` | CONFIRMED |
| Re-pin | STEP10 + AUTO test-restore `$pin` -> `e893129` (`da6bb49`) | | CONFIRMED |
| 6 identity | STAGED, VERIFIED; manifest `5EE7042D...40DF`, 518 files; registry `777F8B2A...7655`; 0 reparse, 0 pyc; stage removed | `v1123_identity.txt` | CONFIRMED |
| 7 / 8a | preflight blob `59bf8b19`, Clone + Check exit 0; 0 caches; ScanT ok; dry run exit 0, qualifies (Tests 2375), found v1.1.22 | `v1123_tools_clone.txt`, `v1123_dry_run.txt` | CONFIRMED |
| 8b | v1.1.22 / e3ca75b VERIFIED, manifest `5B8C637E...4E2D`, ok 46, healthz 200, no failed marks, v1.1.23 absent, 0 pyc | `v1123_step8b_reads.txt`, `v1123_preinstall_state.txt` | CONFIRMED |
| 8b GPU | Quadro RTX 5000, 15360 MiB, driver 621.24; qwen3:8b loaded 100% GPU; free VRAM 9095 MiB with it loaded (14546 MiB with nothing loaded); **OLLAMA_NUM_PARALLEL = 1** (User env and server.log; the v1.1.22 plan's "2" is NOT live), **OLLAMA_KEEP_ALIVE = 24h**; neither changed; server.log: CUDA0 Quadro RTX 5000, 37/37 layers offloaded | `v1123_step8b_gpu.txt` | CONFIRMED |
| 8c | `backup-now` -> `jarvis-backup-20261120-080806.jvbk` (2169304 B, SHA-256 E56624AE...95FD); AUTO self-test 7/7; RESTORE TEST PASSED, ok 46, 50 hashes, .jvbk unchanged | `v1123_backup_*.txt` | CONFIRMED |
| 8d / 9 | doctor nothing wrong, key stored; request + P-10 + P-11 filled, "Approved under D123", blobs + SHA-256 | `v1123_step8d_doctor.txt`, `v1123_fill_step9.*`, `069f198` | CONFIRMED |
| 10a | FINAL CHECK PASSED | `v1123_step10a.txt` | CONFIRMED |
| 10b ONE Apply | **DEPLOY FAILED (D4 tests)**, INSTALLED NO, STARTED NO, HEALTHY NO, exit 1. D4: Ran 2375, FAILED (failures=1, skipped=18): `test_private_access_browser...test_navigation_monitor_chat_logout_and_narrow_view` ("Failed to fetch") | `v1123_apply.txt`, `v1123_d4_release_tests.txt` | CONFIRMED |
| Health during D4 (live v1.1.22) | 70/75 healthz 200, **5 no answer**, heartbeat age max **135 s** (v1.1.22's D4: 52/52, 15.9 s): WATCH LIST 8 recurrence | `v1123_d4_healthz_poll.txt` | CONFIRMED |
| After | live v1.1.22 VERIFIED, same manifest, ok 46, healthz 200, doctor nothing wrong, 0 pyc, no pre-v1.1.23 backup (D7 not reached). No rollback (not installed, healthy) | `v1123_after_failed_apply.txt` | CONFIRMED |

## Failure diagnosis (details in the fix plan)
- Failed test alone on fresh clones of `e893129`: 2/3, then 0/3 on an idle machine (129-141 s each). CONFIRMED.
- Fixture backend without Edge: every probe route 0.04-0.16 s. CONFIRMED.
- Other Edge tests alone pass but slowly: every_node 185 s (was 10-12 s on 2026-11-16), sphere 7 tests 256 s. CONFIRMED.
- Edge unchanged since 2026-11-14; CPU idle; the only change since the clean 2026-11-18 full run is the GPU + driver.
  Cause: HYPOTHESIS (headless Edge on the dashboard page much slower since the GPU/driver change).

## GPU steps
| # | Result | Label |
|---|---|---|
| 1 | Recorded (step 8b GPU row); NUM_PARALLEL 1 and KEEP_ALIVE 24h unchanged | CONFIRMED |
| 2 | "Re-check fit" rule (largest of 2048-32768 at 100% GPU), run with the release's `local_models.CTX_STEPS` from the tag clone, not the manager button (v1.1.23 not installed): qwen3:14b 24576 (32768 = 92%), gpt-oss:20b 32768, qwen3:8b 32768 | CONFIRMED (numbers); the stored per-model context NOT written (no manager) |
| 3 | qwen3:14b: load 4.1-5.0 s, 31.2-31.8 tok/s steady (first call 3.8, outlier), 100% GPU, 13.2 GB VRAM at 24576, plan valid first try, chat reply ok. gpt-oss:20b: load 5.7 s, 66.5 tok/s, 100% GPU, 13.7 GB at 32768, chat reply ok, **plan NOT valid** (`no_plan`, native tool call). qwen3:8b: 2.9 s, 54.0 tok/s, 10.3 GB, plan valid. No mail text used | CONFIRMED (`v1123_gpu_bench.json/.txt`, `v1123_gpu_bench_rerun14b.txt`) |
| 4 | **Default NOT changed.** qwen3:14b meets CJ's condition (100% GPU at NUM_PARALLEL 1, valid plan first try), but the documented path is v1.1.23's model manager, which is not installed. Live stays qwen3:8b. Bench models unloaded at the end | CONFIRMED (not done, reason) |

## Live checks (D123 list)
NOT RUN: every item needs the v1.1.23 install (new default chat and keep_alive host, chat-priority with a queued run
on the new code, model-manager non-CJ refusal, Research Desk engines routing, subscription lanes with cap 1 then 0).
The lane caps were never raised (nothing to raise on v1.1.22). Scripts ready: `70_LOGS/v1123_live/` (lc_chat, lc_prio,
lc_noncj, lc_sched + the v1.1.22 helpers). UNVERIFIED.
ACCEPTED: **not recorded**; acceptance pending. v1.1.22 schedules unchanged.

## Files touched
RESUME.md; 10_DOCS: RELEASE_v1123_INSTALL_RUNBOOK.md, RELEASE_v1123_STEP10.ps1, BACKUP_TESTRESTORE_v1123_AUTO.ps1,
RECOVERY_PLAYBOOK_P10/P11_v1123.md, FIX_PLAN_v1123_D4_PRIVATE_BROWSER.md, RELEASES.md; 50_HANDOFF this file; 70_LOGS
v1123_* logs and scripts. Live: one new `.jvbk` in C:\JarvisBackup; `C:\Jarvis\releases\.staging-v1.1.23` and
`C:\Jarvis\scratch\u4-v1.1.23-20261120-081116` left by the installer (kept); Ollama models loaded and unloaded.

## How to check
`python -I -B 30_SCRIPTS\jarvis_release.py current --root C:\Jarvis` (v1.1.22); `70_LOGS\v1123_gate_g.ps1` (the
failed test alone x3 on a fresh tag clone); `python -B 70_LOGS\v1123_gpu_bench.py <clone 20_SRC> <out> name=fit ...`.

## Known issues
- The failing browser test (UNRESOLVED intermittent since v1.1.8, now failing 0/3 alone); the D4 live dashboard stalls
  (WATCH LIST 8). The staging folder blocks a re-run of v1.1.23 until CJ authorizes its removal.
- Audit LOW 1 and gpt-oss:20b planning stay on the v1.1.24 list.
- Several PS 5.1 logs were written as UTF-16 by `*>`; NUL bytes were stripped after writing so they read as text.

## Addendum: D123-A1 step 1 (2026-11-20 11:00-11:20 EST)
Read-only machine and Edge diagnosis; no Windows/driver setting changed. Results table: `10_DOCS/FIX_PLAN_v1123_D4_PRIVATE_BROWSER.md` "Step 1 results". CPU not throttling; HVCI unchanged since 2025; Vulkan layers ruled out; time is SwiftShader in Edge's GPU process; RAM 2666 vs rated 4000 (XMP off, before-state unknown); CPU core temperature UNVERIFIED. Gate G not re-run (nothing changed); staging removal and the second Apply held. Logs: `70_LOGS/v1123_machine_*.txt`, `v1123_edge_*.txt`, `v1123_vulkan_layers.txt`, `v1123_ab_vulkan_layers.txt`.
