# HANDOFF 2026-11-21 — v1.1.25 INSTALLED, healthy, workflow ACCEPTED (D127); step 11 all rows pass; live checks 11/11

Installer: Claude Code (Opus 5.5) under **D127** (CJ via chat 2026-11-21 13:11 EST; recorded first, `9585129`).
Labels: CONFIRMED (run and seen), UNVERIFIED, HYPOTHESIS. Every commit after the audited `6fb4226` is docs/logs only
(`git diff --name-only 6fb4226 HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` empty).

## What changed and why
- D127 recorded (standing approval carried to v1.1.25; audit LOW deferred; default model stays qwen3:14b).
- v1.1.25 release docs written from the v1.1.24 set (`acf1140`, generator `70_LOGS/v1125_make_docs.py` + hand edits
  `v1125_runbook_edit.py`, `v1125_playbook_edit.py`): runbook, STEP10, preflight, AUTO test-restore + self-test, P-10,
  P-11. Unlike v1.1.24, the `20_SRC`/`30_SCRIPTS` trees changed (v1.1.25 code), so the preflight's two **tree pins**
  changed (`bfc1df48...`, `a9131079...`); the four recovery-tool blob pins and the psutil binary pin are unchanged
  (same blobs at `6fb4226` as at `2c2b4e0`). Rollback target v1.1.24 / `2c2b4e0`, schema 46 -> 46 (code-only expected).
- Tagged, qualified, installed ONCE, verified, live-checked, ACCEPTED.

## Checkout state (pre-existing items, untouched)
`70_LOGS/v1120_s3_perf.txt` (modified), `.aider.chat.history.md`, `.aider.input.history`, `.aider.tags.cache.v4/`,
`50_HANDOFF/HANDOFF_20261110_bcd_correction_pause.md`, `50_HANDOFF/HANDOFF_20261111_slices123_gmail_providers_calendar.md`,
`da` (a stray file holding old git CRLF warning text). None in `20_SRC`/`30_SCRIPTS`; ScanT found no import
candidates; they did not block tagging or qualification. Not stashed, reset or deleted. CONFIRMED.

## Release steps
| Step | Result | Log (70_LOGS) | Label |
|---|---|---|---|
| Ready gate | `audit_facts(AUDIT_20261121_v1125.md)` = READY / `6fb4226`; no code commit after it | this session | CONFIRMED |
| Tests N | 2435 = the real Full run at `6fb4226` (`v1125_full_clean.txt`, SHA-256 `7CECFD0C...4DA8`) | — | CONFIRMED |
| Tag | `v1.1.25` object `87c7e1f` on docs-only `acf1140` (descends from `6fb4226`, contains the audit); local qualify exit 0 BEFORE push; `[new tag]`; `--remote-check` exit 0. STEP10/AUTO re-pinned to `acf1140` (`c564c5b`) | `v1125_tag.txt`, `v1125_qualify_remote.txt` | CONFIRMED |
| 6 identity | STAGED, VERIFIED, manifest `32EF447B...55EE`, 524 files, registry.json `654EED11...854D` (re-pinned in v1.1.25), 0 reparse, 0 pyc | `v1125_identity.txt` | CONFIRMED |
| 7 / 8a | preflight blob `1659aa33`; Clone + Check exit 0; 0 caches; ScanT ok; dry run exit 0, `v1.1.25 qualifies (Tests: 2435; ...)`, found v1.1.24 | `v1125_tools_clone.txt`, `v1125_dry_run.txt` | CONFIRMED |
| 8b | v1.1.24 / `2c2b4e0` VERIFIED, manifest `F1964B66...20BE`, ok 46, healthz 200, private access off/8766; `releases\v1.1.25` absent; `.staging-v1.1.23` + u4 scratch present, untouched. Quadro RTX 5000, driver 621.24; NUM_PARALLEL 1, KEEP_ALIVE 24h (not changed) | `v1125_step8b_reads.txt`, `v1125_preinstall_state.txt`, `v1125_step8b_gpu.txt` | CONFIRMED |
| 8c | `backup-now` -> `jarvis-backup-20261121-132104.jvbk` (2362616 B, SHA-256 `6EC5A5D5...400E`); self-test 7/7; RESTORE TEST PASSED, ok 46, 80 hashes, .jvbk unchanged | `v1125_backup_*.txt` | CONFIRMED |
| 8d / 9 | doctor "nothing wrong", backup key stored; mutation gates never assigned in 20_SRC (OFF); request + P-10 + P-11 filled, "Approved under D127" with blobs + SHA-256 (`d3b6001`) | `v1125_step8d_doctor.txt`, `v1125_fill_step9.*` | CONFIRMED |
| 10a | FINAL CHECK PASSED (-SkipDoctor; doctor ran at 8d) | `v1125_step10a.txt` | CONFIRMED |
| 10b ONE Apply | 13:23:44-14:00:16 EST. `DEPLOYED v1.1.25 (previous: v1.1.24; database: BACKED UP ..._pre-v1.1.25.db)`, INSTALLED/STARTED/HEALTHY **YES**, exit 4 (acceptance pending, as designed). D4 **Ran 2435, OK (skipped=18)**, 2111 s | `v1125_apply.txt`, `v1125_d4_release_tests.txt` | CONFIRMED |
| Live dashboard during the Apply | healthz poll every 30 s: **75/75 200**, beat max 18.5 s | `v1125_d4_healthz_poll.txt` | CONFIRMED |
| 11 | current v1.1.25, manifest + registry = step 6, previous v1.1.24 VERIFIED; one matched `jarvis_20261121-132415_pre-v1.1.25.db` (ok 46) + manager.zip; live ok 46; 8c .jvbk unchanged; one switch entry; gates 0; 0 pyc; 256/256 files, 0 extra/missing/changed; healthz 200; failed_marks []; doctor nothing wrong | `v1125_postinstall_state.txt` | CONFIRMED |
| 11 again after live checks | same, all rows pass | `v1125_postlive_state.txt` | CONFIRMED |
| ACCEPTED | `jarvis_release.py acceptance` -> `WORKFLOW ACCEPTED v1.1.25` (history.json 14:34:09 EST) | `v1125_acceptance.txt` | CONFIRMED |

## D4 CPU recorder (separate process beside the Apply; no installer change)
| | v1.1.25 D4 (13:24:15-13:59:33) | v1.1.24 D4 (11-20) | Build full suite at 6fb4226 |
|---|---|---|---|
| Samples (10 s) | 183 (195 over the whole Apply) | 121 | 120 |
| Missed healthz | **0** of 183 (0 of 195 whole Apply) | 0 of 121 | 0 of 120 |
| Heartbeat max | **19.6 s** (13:52:27) | 15.8 s | 15.8 s |
| Peak CPU | **33.5 %** at 13:26:40 (Jarvis pythonw 6.8 %, MsMpEng 6.1 %) | 54.1 % | 48.6 % |
| Top-1 rows | pythonw 144, python 35, MsMpEng 3 | python 78, MsMpEng 25 | similar |
D4 took 2111 s here vs 1305 s for v1.1.24 (33 more tests; machine in normal use by CJ). Heartbeat 19.6 s is 3.8 s
above v1.1.24's, far under the v1.1.23 D4's 135 s; no healthz missed. Log: `v1125_d4_cpu.csv`, `v1125_d4_cpu_summary.txt`.
CONFIRMED (numbers); why D4 was slower is HYPOTHESIS (CJ's normal use of the PC, Defender).

## Live checks (D127; runbook step 11b)
| # | Check | Result | Log | Label |
|---|---|---|---|---|
| 1 | GPU / Ollama / brain | Quadro RTX 5000, qwen3:14b 100% GPU; NUM_PARALLEL 1, KEEP_ALIVE 24h unchanged; local model qwen3:14b; caps 0 | `v1125_live_1.txt` | PASS, CONFIRMED |
| 2 | Chat on qwen3:14b | answered by ollama/qwen3:14b in 10.3 s; expiry 24.00 h ahead | `v1125_live_2_chat.txt` | PASS, CONFIRMED |
| 3 | Chat priority with an agent run | chat answered in 9.3 s while research-helper task 101 was running; chat queue wait 0 ms; task 101 done in 27 s | `v1125_live_3_prio.txt` | PASS, CONFIRMED |
| 4 | Spam sweep on schedule | 14:30 scheduled task 103 done/ok, fixed sweep, label-only (live grant has no `archive` op), 0 Gmail changes ("No changes recorded"), report from the (empty) journal | `v1125_live_4_5_sched.txt` | PASS, CONFIRMED (label + undo not exercised: nothing flagged) |
| 5 | inbox-watcher | 14:30 scheduled task 102 done/ok: 25 messages read, 2 notices posted (2 `notify_cj` steps pass), no cap refusal | `v1125_live_4_5_sched.txt` | PASS, CONFIRMED |
| 6 | Gmail auth status (item 1), no simulated failure | `/api/gmail` (the card's source): status connected, auth `ok`, last 19:30:11 UTC, failures 0; no open "Reconnect Gmail" notice; doctor "Gmail authorization works (confirmed 2026-11-21 19:30:11 UTC)" | `v1125_live_6_gmail_auth.txt` | PASS, CONFIRMED (card read through its API, not a screenshot) |
| 7 | Model manager Test load (item 3) | `ollama stop qwen3:14b`, then `jarvis brain model-test qwen3:14b` (answers, PLAN valid, 100% GPU, ctx 24576) loaded it: expiry **24.00 h** ahead | `v1125_live_7_testload.txt` | PASS, CONFIRMED |
| 8 | Research Desk search | 4/4 on topic with SearXNG default and 4/4 with Jarvis's installed set `google cse,yahoo,brave,duckduckgo,wikipedia` (brave/duckduckgo sometimes unresponsive upstream) | `v1125_live_8_search.txt` | PASS, CONFIRMED |
| 9 | Non-CJ switch refused | 80/80 refused (8 actors x 10 writers), no-token route 403, selection unchanged | `v1125_live_9_noncj.txt` | PASS, CONFIRMED |
| 10 | Subscription lanes | cap 1 -> ONE real claude call through the installed wrapper **ok** (1 attempt; no command ran, no file read) -> cap 0; same for codex **ok** -> 0. `claude auth status`: claude.ai / pro; codex "Logged in using ChatGPT"; no ANTHROPIC_API_KEY / ANTHROPIC_AUTH_TOKEN / OPENAI_API_KEY / CODEX_API_KEY in User, Machine or process | `v1125_live_10_lanes.txt` | PASS, CONFIRMED; subscription billing UNVERIFIED (not provable locally) |
| 11 | Health after each load | healthz 200, doctor nothing wrong, failed_marks [] after checks 3/7/10 and after the scheduled runs; step 11 re-verify all pass | `v1125_live_11_health_a.txt`, `v1125_postlive_state.txt` | CONFIRMED |

Failed-task count 53 -> 63 since the v1.1.24 install: the 10 new failures are tasks 81-90, the scheduled spam-filter
(tool_error) and inbox-watcher (step_check_failed) runs 05:30-09:30 on 11-21, before CJ reconnected Gmail at 10:09
(D126). Every run since task 91 is done (`v1125_live_failed_tasks.txt`). CONFIRMED.

## Settings changed on the live install
None lasting. Caps raised to 1 and back to 0 for the two lane calls (CJ path). qwen3:14b was unloaded once and reloaded
by the Test load. One research-helper task (101) and four chat questions (public questions). Schedules unchanged.

## Files touched
RESUME.md; 10_DOCS: `*v1125*` (runbook, STEP10, preflight, AUTO + self-test, P-10, P-11), RELEASES.md; 50_HANDOFF
this file; 70_LOGS `v1125_*` logs/scripts and `v1125_live/` (new helpers `lc_gmail_card.py`, `lc_failed_recent.py`,
`lc_taskstates.py`, `lc_iw_report.py`, `lc_archive.py`, `lc_grant.py`, `lc_wait_sched.py`; v1.1.24 helpers copied
without overwriting the existing ones). Live: new .jvbk, the install's pre-v1.1.25 backup, `C:\Jarvis\releases\v1.1.25`,
the acceptance row. `.staging-v1.1.23` and `u4-v1.1.23-20261120-081116` untouched.

## How to check
`python -I -B 30_SCRIPTS\jarvis_release.py current --root C:\Jarvis` (v1.1.25); `jarvis doctor` (Gmail authorization
works); `powershell -File 70_LOGS\v1125_step11.ps1 -Out <log>`; `python -B 70_LOGS\v1125_live\lc_gmail_card.py`.

## Known issues
- Audit LOW (deferred, D127): a Gmail API 401 does not suppress the next scheduled attempt.
- UNVERIFIED: item 1 against a real Google refusal (fake 400/401 only) and the toast on screen; gpt-oss:20b in a whole
  live run (not the default). HYPOTHESIS until 2026-11-28: the Google token survives past 7 days.
- Open from before: v1.1.23 audit LOW 1; gpt-oss reasons inside the 1024-token budget; renderer fallback on a no-GPU
  machine unit-tested only; screenshot helpers SwiftShader; WATCH LIST items.
- `lc_sched.py` filters notifications on `ts`, but the API key is `timestamp` (helper-only bug; it printed 0 while 2
  notices were posted; read from the task record instead). Fix in the helper next time.
- `C:\Jarvis\releases\.staging-v1.1.23` and the u4 scratch folder remain for CJ.
