# HANDOFF 2026-11-21 — v1.1.24 INSTALLED, healthy; step 11 all rows pass; live checks 8 of 10 pass; acceptance PENDING (Gmail authorization, pre-existing since 11-18)

Installer: Claude Code (Opus 5.5) under **D125** (CJ via chat 2026-11-20 23:12 EST; recorded first, `28011b1` + `2214baa`).
Labels: CONFIRMED (run and seen), UNVERIFIED, HYPOTHESIS. Every commit after the audited `de321a7` is docs/logs only
(`git diff de321a7 HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` empty). Fix plan: `10_DOCS/FIX_PLAN_v1124_GMAIL_AUTH.md`.

## What changed and why
- D125 recorded. v1.1.24 release docs written from the v1.1.23 set (`2c2b4e0`): runbook, STEP10, preflight (comment-only
  copy, same pinned trees: `20_SRC`/`30_SCRIPTS` equal v1.1.23's), AUTO test-restore + self-test, P-10, P-11.
- Tagged, qualified, installed ONCE, verified; default local model switched to qwen3:14b; live checks run.

## Release steps
| Step | Result | Log (70_LOGS) | Label |
|---|---|---|---|
| Ready gate | `audit_facts(AUDIT_20261120_v1124_r2.md)` = READY / `de321a7`; no code commit after it | this session | CONFIRMED |
| Test count | 2402 by unittest discovery on a clean clone of `de321a7` (D4's `-s/-t`); same method on `adc54f9` = 2401 = its real run | `v1124_test_count.txt` | CONFIRMED |
| Tag | `v1.1.24` object `54d6490` on docs-only closing commit `2c2b4e0` (descends from `de321a7`, contains the r2 audit); local qualify exit 0 BEFORE push; `[new tag]`; `--remote-check` exit 0. STEP10/AUTO re-pinned to `2c2b4e0` (`79c0d2d`) | `v1124_tag.txt`, `v1124_qualify_remote.txt` | CONFIRMED |
| 6 identity | STAGED, VERIFIED, manifest `F1964B66...20BE`, 521 files, registry.json `777F8B2A...7655` (= v1.1.23), 0 reparse, 0 pyc | `v1124_identity.txt` | CONFIRMED |
| 7 / 8a | preflight blob `0f21dbe7`; Clone + Check exit 0; 0 caches; ScanT ok; dry run exit 0, `v1.1.24 qualifies (Tests: 2402; ...r2.md)`, found v1.1.22 | `v1124_tools_clone.txt`, `v1124_dry_run.txt` | CONFIRMED |
| 8b | v1.1.22 / `e3ca75b` VERIFIED, manifest `5B8C637E...4E2D`, ok 46, healthz 200, private access off/8766; `releases\v1.1.24` absent; `.staging-v1.1.23` + u4 scratch present, untouched. GPU Quadro RTX 5000 15360 MiB, driver 621.24; NUM_PARALLEL 1, KEEP_ALIVE 24h (not changed) | `v1124_step8b_reads.txt`, `v1124_preinstall_state.txt`, `v1124_step8b_gpu.txt` | CONFIRMED |
| 8c | `backup-now` -> `jarvis-backup-20261120-232341.jvbk` (2249480 B, SHA-256 `2F0F24BD...23B8`); self-test 7/7; RESTORE TEST PASSED, ok 46, 65 hashes, .jvbk unchanged | `v1124_backup_*.txt` | CONFIRMED |
| 8d / 9 | doctor "nothing wrong", backup key stored; mutation gates never assigned in 20_SRC (OFF); request + P-10 + P-11 filled, "Approved under D125" with blobs + SHA-256 | `v1124_step8d_doctor.txt`, `v1124_fill_step9.*`, `2d3da7d` | CONFIRMED |
| 10a | FINAL CHECK PASSED (doctor ran at 8d; 10a with -SkipDoctor) | `v1124_step10a.txt` | CONFIRMED |
| 10b ONE Apply | `DEPLOYED v1.1.24 (previous v1.1.22; database BACKED UP ..._pre-v1.1.24.db)`, INSTALLED/STARTED/HEALTHY **YES**, exit 4 (acceptance pending). D4 **Ran 2402, OK (skipped=18)**, 1305 s (18th skip = the known staging-on-C: skip) | `v1124_apply.txt`, `v1124_d4_release_tests.txt` | CONFIRMED |
| Live dashboard during the Apply | healthz poll every 30 s: **48/48 200**, beat max 15.8 s | `v1124_d4_healthz_poll.txt` | CONFIRMED |
| 11 | current v1.1.24, manifest = step 6, previous v1.1.22 VERIFIED; one matched `jarvis_20261120-232649_pre-v1.1.24.db` (ok 46) + manager.zip; live ok 46; 8c .jvbk unchanged; one switch entry; gates 0; 0 pyc; 255/255 files, 0 extra/missing/changed; healthz 200; failed_marks []; doctor nothing wrong | `v1124_postinstall_state.txt` | CONFIRMED |
| 11 again after live checks | same, all rows pass | `v1124_postlive_state.txt` | CONFIRMED |

## D4 CPU recorder (separate process beside the Apply; no installer change)
| | v1.1.24 D4 (this run, 23:26:49-23:48:39) | Build full suite (adc54f9) | v1.1.23 D4 (11-20) |
|---|---|---|---|
| Samples | 121 (10 s) | 124 | 75 (healthz poll) |
| Missed healthz | **0** (1 of 133 over the whole Apply: the restart after D4) | 0 | 5 |
| Heartbeat max | **15.8 s** | 15.8 s | 135 s |
| Peak CPU | 54.1 % at 23:28:17 (MsMpEng 8.3 %, suite python 5.6 %) | 50.9 % (MsMpEng 8.2 %, python 5.6 %) | — |
| Culprits (top-1 rows) | python 78, MsMpEng (Defender) 25, LightingService 8, pythonw 7 | similar set | — |
Log: `v1124_d4_cpu.csv`, `v1124_d4_cpu_summary.txt` (`v1124_d4_cpu_window.py`). CONFIRMED.

## After step 11 (D125)
| # | Result | Log | Label |
|---|---|---|---|
| GPU / Ollama | Quadro RTX 5000; NUM_PARALLEL 1, KEEP_ALIVE 24h unchanged | `v1124_live_1.txt` | CONFIRMED |
| Re-check fit (`jarvis brain model-fit`, cj_cli) | qwen3:14b 24576, gpt-oss:20b 32768, qwen3:8b 32768 (same as the 11-20 bench) | `v1124_live_2_fit.txt` | CONFIRMED |
| Default switch | `jarvis brain model-switch qwen3:14b` -> `Local calls use: qwen3:14b`; `model-test`: answers, **PLAN valid, 100% GPU**, ctx 24576; `ollama ps` 100% GPU | `v1124_live_2_switch.txt` | CONFIRMED |

## Live checks (D125)
| # | Check | Result | Log | Label |
|---|---|---|---|---|
| 3 | Chat on qwen3:14b, keep_alive not 30m | answered by ollama/qwen3:14b; after a fresh load the expiry is **24.00 h** ahead (Jarvis sends none). The first chat showed 0.50 h: left by the manager's Test load (`keep_alive="30m"`), kept by Ollama on the same loaded model (HYPOTHESIS) -> fix-plan LOW | `v1124_live_3_*.txt` | PASS, CONFIRMED |
| 4 | Chat priority with an agent run queued/running | chat answered in 9.6 s while research-helper task 78 ran; chat queue wait 3.45 s (limit 15 s); task 78 done, cites its page | `v1124_live_4_prio.txt` | PASS, CONFIRMED |
| 5 | Spam sweep on schedule, label-only | **FAIL**: every run since 11-18 stops at `gmail search` "Google authorization could not be completed (HTTPError)"; same on v1.1.24 (task 79); no Gmail change. No scheduled run 23:30/00:30 = default quiet hours 23:00-05:30 (by design) | `v1124_live_5_*.txt` | CONFIRMED (pre-existing, not caused by the install) |
| 6 | inbox-watcher posts notices | **FAIL**, same Gmail error (task 80) | same | CONFIRMED |
| 7 | Research Desk 4/4 | Jarvis's engine set (`google cse,yahoo,brave,duckduckgo,wikipedia`) on-topic 4/4 | `v1124_live_7_search.txt` | PASS, CONFIRMED |
| 8 | Model switch refuses non-CJ | 80/80 refused (8 actors x 10 writers), no-token route 403, selection unchanged | `v1124_live_8_noncj.txt` | PASS, CONFIRMED |
| 9 | Subscription lanes, ONE real call each | through the installed `wrapper.call` (chat lane chain narrowed in memory; cap, permission, admit, job runner live): cap 1 -> claude **ok** (1 attempt; no command ran, no file read) -> cap 0; cap 1 -> codex **ok** -> cap 0; call_log `cost_usd 0.0`. `claude auth status`: authMethod claude.ai, subscriptionType pro; codex "Logged in using ChatGPT"; no ANTHROPIC_API_KEY / OPENAI_API_KEY / CODEX_API_KEY in User, Machine or process. Two earlier attempts were refused before any start (cap 0 control; then a caller-label refusal from my script's top-level call, fixed by calling from a named function) | `v1124_live_9_*.txt` | PASS, CONFIRMED; subscription billing UNVERIFIED (cannot be proven locally) |
| 10 | Health after each load | healthz 200 throughout, doctor nothing wrong, 0 pyc, tree VERIFIED | `v1124_live_10_health_a.txt`, `v1124_postlive_state.txt` | CONFIRMED |

**ACCEPTED not recorded** (checks 5-6 fail). No rollback (healthy, step 11 passed), no second Apply. v1.1.22 schedules
unchanged (spam-filter label-only hourly, inbox-watcher deliver hourly).

## Settings changed on the live install (all CJ-path commands, actor cj_cli, D125)
- Local model: qwen3:8b -> **qwen3:14b** (`model-switch`); per-model contexts stored by `model-fit` (24576/32768/32768).
- Lane program paths set (`lane-exe claude|codex --path ...`), needed for the authorized calls; both caps back to **0**
  (lanes off). One research-helper task (78), two manual agent runs (79, 80), four chat questions (public questions).

## Files touched
RESUME.md; 10_DOCS: `*v1124*` (runbook, STEP10, preflight, AUTO + self-test, P-10, P-11), FIX_PLAN_v1124_GMAIL_AUTH.md,
RELEASES.md; 50_HANDOFF this file; 70_LOGS `v1124_*` logs/scripts and `v1124_live/`. Live: new .jvbk, the install's
pre-v1.1.24 backup, `C:\Jarvis\releases\v1.1.24`. `.staging-v1.1.23` and `u4-v1.1.23-20261120-081116` untouched.

## How to check
`python -I -B 30_SCRIPTS\jarvis_release.py current --root C:\Jarvis` (v1.1.24); `jarvis brain show` (qwen3:14b, caps 0);
`powershell -File 70_LOGS\v1124_step11.ps1 -Out <log>`; `python -B 70_LOGS\v1124_live\lc_sched.py <ISO time>`.

## Known issues
- Gmail authorization (fix plan): CJ must reconnect; the failure was silent for two days and the account still shows
  "connected" (gaps 1-2 in the fix plan). Model-manager Test leaves a 30 min keep-alive until reload (LOW, gap 3).
- Open from before: v1.1.23 audit LOW 1 (digest snapshot interval), gpt-oss:20b fails the PLAN check, renderer fallback
  on a no-GPU machine unit-tested only, screenshot helpers still SwiftShader, WATCH LIST items.
- `C:\Jarvis\releases\.staging-v1.1.23` and the u4 scratch folder remain for CJ.
