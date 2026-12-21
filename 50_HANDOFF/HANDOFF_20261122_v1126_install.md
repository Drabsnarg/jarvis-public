# HANDOFF 2026-11-22 — v1.1.26 INSTALLED, healthy; step 11 all rows pass; workflow acceptance PENDING (live check 6 failed)

Installer: Claude Code (Opus 5.5) under **D130** (CJ via chat 2026-11-22, received 10:19 EST; recorded first, `8bc2428`).
Labels: CONFIRMED (run and seen), UNVERIFIED, HYPOTHESIS. Every commit after the audited `ba3a051` is docs/logs only
(`git diff --name-only ba3a051 HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` empty, re-checked before each step).

## Result in one line
v1.1.26 is live and healthy, and every step 11 row passes. **ACCEPTED was NOT recorded**: the no-action spam-judge
preview (live check 6) fails at the classify step with `Invalid unsubscribe metadata`. The 10:30 scheduled spam-filter run
failed the same way. Nothing in Gmail changed. Under the runbook and D130 this is not a rollback trigger (healthy install, step 11
passes): no rollback, no second Apply, acceptance pending, fix plan below.

## What changed and why
- D130 recorded (standing approval carried to the v1.1.26 install; scrub of the 4 legacy rows and the spam-move switch stay CJ's).
- v1.1.26 release docs written from the v1.1.25 set (`23b42dc`, generator `70_LOGS/v1126_make_docs.py` + hand edits
  `v1126_runbook_edit.py`, `v1126_playbook_edit.py`): runbook, STEP10, preflight, AUTO test-restore + self-test, P-10,
  P-11. `30_SCRIPTS` is unchanged since v1.1.25 (same tree `bfc1df48...`), so only the preflight's `20_SRC` tree pin
  changed (`7897b546...`); the four recovery-tool blob pins and the psutil binary pin are unchanged. Rollback target
  v1.1.25 / `acf1140`, schema 46 -> 46 (code-only expected).
- Tagged, qualified, installed ONCE, verified, live-checked. Not accepted.

## Checkout state (pre-existing items, untouched)
`70_LOGS/v1120_s3_perf.txt` (modified), `.aider.chat.history.md`, `.aider.input.history`, `.aider.tags.cache.v4/`,
`50_HANDOFF/HANDOFF_20261110_bcd_correction_pause.md`, `50_HANDOFF/HANDOFF_20261111_slices123_gmail_providers_calendar.md`,
`da`. Not staged, stashed, reset or deleted. ScanT: no import candidates. CONFIRMED.

## Release steps
| Step | Result | Log (70_LOGS) | Label |
|---|---|---|---|
| Ready gate | `audit_facts(AUDIT_20261122_v1126_r2.md)` at the tag commit = `('READY', 'ba3a051f...')`, last line `VERDICT: READY` | `v1126_tag.txt` | CONFIRMED |
| Tests N | 2495 = the real Full run 2 at `ba3a051` (`v1126r2_full_clean.txt`, SHA-256 `1BF381A3...B18F`) | — | CONFIRMED |
| Tag | `v1.1.26` object `619ba8e` on docs-only `23b42dc` (descends from `ba3a051`, contains the audit); local qualify exit 0 BEFORE push; `[new tag]`; `--remote-check` exit 0. STEP10/AUTO re-pinned to `23b42dc` (`ad5d415`) | `v1126_tag.txt` | CONFIRMED |
| 6 identity | STAGED, VERIFIED, manifest `200B2C7D...98CC`, 526 files, registry.json `A3D3E2C2...0C2C`, 0 reparse, 0 pyc | `v1126_identity.txt` | CONFIRMED |
| 7 / 8a | preflight blob `f389655e`; Clone + Check exit 0; 0 caches; ScanT ok; dry run exit 0, `v1.1.26 qualifies (Tests: 2495; 60_AUDIT/AUDIT_20261122_v1126_r2.md)`, found v1.1.25 | `v1126_tools_clone.txt`, `v1126_dry_run.txt` | CONFIRMED |
| 8b | v1.1.25 / `acf1140` VERIFIED, manifest `32EF447B...55EE`, ok 46, healthz 200, failed_marks [], private access off/8766; `releases\v1.1.26` absent; `.staging-v1.1.23` + u4 scratch present, untouched. Quadro RTX 5000, driver 621.24; NUM_PARALLEL 1, KEEP_ALIVE 24h (not changed) | `v1126_step8b_reads.txt`, `v1126_preinstall_state.txt`, `v1126_step8b_gpu.txt` | CONFIRMED |
| 8c | `backup-now` -> `jarvis-backup-20261122-102609.jvbk` (2609160 B, SHA-256 `EEE0C276...7D2C`); self-test 7/7; RESTORE TEST PASSED, ok 46, 105 hashes, .jvbk unchanged | `v1126_backup_*.txt` | CONFIRMED |
| 8d / 9 | doctor "nothing wrong", backup key stored; mutation gates never assigned in 20_SRC (OFF); request + P-10 + P-11 filled, "Approved under D130" with blobs + SHA-256 (`f5b120f`) | `v1126_step8d_doctor.txt`, `v1126_fill_step9.*` | CONFIRMED |
| 10a | FINAL CHECK PASSED (-SkipDoctor; doctor ran at 8d) | `v1126_step10a.txt` | CONFIRMED |
| 10b ONE Apply | 10:29:18-10:52:46 EST. `DEPLOYED v1.1.26 (previous: v1.1.25; database: BACKED UP C:\Jarvis\backups\jarvis_20261122-102946_pre-v1.1.26.db)`, INSTALLED/STARTED/HEALTHY **YES**, exit 4 (acceptance pending, as designed). D4 **Ran 2495, OK (skipped=18)**, 1338 s | `v1126_apply.txt`, `v1126_d4_release_tests.txt` (SHA-256 `8C14E380...5DF2`) | CONFIRMED |
| Live dashboard during the Apply | healthz poll every 30 s: **49/49 200**, beat max 15.9 s | `v1126_d4_healthz_poll.txt` | CONFIRMED |
| 11 | current v1.1.26, manifest + registry = step 6, previous v1.1.25 VERIFIED (manifest = 8b); one matched `..._pre-v1.1.26.db` (ok 46) + manager.zip; live ok 46; 8c .jvbk unchanged; one switch entry; gates 0; 0 pyc; 256/256 files in 20_SRC, 0 extra/missing/changed; healthz 200; failed_marks []; doctor nothing wrong | `v1126_postinstall_state.txt` | CONFIRMED |
| 11 again after live checks | same, all rows pass | `v1126_postlive_state.txt` | CONFIRMED |
| ACCEPTED | **not recorded** (live check 6 failed) | — | CONFIRMED |

## D4 CPU recorder (separate process beside the Apply; no installer change)
| | v1.1.26 D4 (10:29:52-10:52:09) | v1.1.25 D4 | Build run 2 at ba3a051 |
|---|---|---|---|
| Samples (10 s) | 121 (133 whole Apply) | 183 | 126 |
| Missed healthz | **0** of 121 (1 of 133 whole Apply: 10:52:16, after D4, during stop/switch/start) | 0 of 183 | 0 of 126 |
| Heartbeat max | **16.0 s** | 19.6 s | 16.2 s |
| Peak CPU | **51.5 %** at 10:31:24 (MsMpEng 8.3 %, python 4.5 %) | 33.5 % | 50.3 % |
Log: `v1126_d4_cpu.csv`, `v1126_d4_cpu_summary.txt` (`v1126_d4_cpu_window.py`). CONFIRMED.

## Live checks (D130 list)
| # | Check | Result | Log | Label |
|---|---|---|---|---|
| 1 | healthz | 200 (after each check and at the end) | `v1126_postlive_state.txt` | PASS, CONFIRMED |
| 2 | doctor | "nothing wrong"; "this code runs from release v1.1.26" | `v1126_postinstall_state.txt`, `v1126_live_3_gmail_auth.txt` | PASS, CONFIRMED |
| 3 | Gmail auth test | dashboard Gmail `test` action: http 200, ok, "Gmail connection test passed.", 3.7 s; doctor "Gmail authorization works" (its confirmed stamp still reads 2026-11-21 19:30 UTC: the test did not refresh it) | `v1126_live_3_gmail_auth.txt` | PASS, CONFIRMED |
| 4 | Spam-move switch | spam-filter gmail ops `classify, label, mark_spam, read, search, status`: no `move_spam` -> **OFF**; the served `agent-console.js` holds the switch label and "Gmail deletes mail left in Spam after 30 days". Not changed. On-screen look not checked (served code read) | `v1126_live_4_switch.txt` | PASS, CONFIRMED (API + served code) |
| 5 | Gmail Review loads | `/api/gmail/history` 200, 1 operation, **2.81 s** (sender/subject fetched live), 0 rows with stored snippet/body keys; `/api/gmail/proposals` 200, 0 waiting, 1.70 s | `v1126_live_5_review.txt` | PASS, CONFIRMED (API timing, not the page paint) |
| 6 | ONE no-action spam-judge preview | spam-filter "Test without acting" task **132**: **failed** after 12 s, `tool_error`; step 1 search pass, step 2 classify fail `Invalid unsubscribe metadata`. Judged rows 0 (spam 0 / not_spam 0 / unsure 0). Gmail journal kinds unchanged before/after (operation 1, proposal 2, scan 1) | `v1126_live_6_preview.txt` | **FAIL**, CONFIRMED |
| 7 | Send card renders | `/api/send` 200, connected, 1 card (state expired) with its preview; `approvals.js` served with the card renderer. Not sent; no click; no confirm call (the helper refuses one) | `v1126_live_7_sendcard.txt` | PASS at API level, CONFIRMED; on-screen render UNVERIFIED |
| 8 | Version | `current` v1.1.26; `/api/runtime` scripts folder `C:\Jarvis\releases\v1.1.26\30_SCRIPTS`; doctor release v1.1.26 | `v1126_live_8_version.txt` | PASS, CONFIRMED |

## Live check 6 failure: cause and fix plan (nothing changed)
- CONFIRMED: `gmail_triage.py:58-60` (`_message`, used by classify) raises `ValueError("Invalid unsubscribe metadata")`
  when a message's `unsubscribe` value is not a string or is longer than 2048 characters. One bad message aborts the whole
  classify, so the whole sweep. The check dates from `fe616cb` (2026-11-09); it is in v1.1.25 too (the 10:30 run on
  v1.1.25 code failed identically). Not a v1.1.26 regression.
- HYPOTHESIS (strong, code read): the value is a string (`gmail_oauth.py:405-415` copies Gmail header values, which are
  strings), so a message now in the inbox has a `List-Unsubscribe` header over 2048 characters. Not settled: I did not
  read the message (no mail text). Test that settles it: a read-only count of inbox messages whose List-Unsubscribe
  length is > 2048 (length only).
- Effect: every spam-filter run (scheduled and preview) fails while that message is in the inbox; inbox-watcher is
  unaffected (its runs since are done or `empty_thinking`, below).
- Fix plan (a code change: needs CJ's go, a build, the Full suite and a Codex audit; NOT done): test-first, an over-long
  or non-string unsubscribe value no longer refuses the message: keep the message, store the value cut to 2048 (or mark it
  `unsubscribe_present` without the value), and keep every other validation. Red test: classify with one message whose
  List-Unsubscribe is 2049+ characters currently fails the run; after the fix the run judges every message.

## Step 5: failed agent tasks 64 -> 65 (read-only; nothing changed)
63 failed at the v1.1.25 install (all through task 90). Since then (`v1126_failed_tasks.txt`, total now 67):
| Task | Agent | Source | Time | Error class |
|---|---|---|---|---|
| 114 | inbox-watcher | schedule | 2026-11-21 20:30 EST | `empty_thinking` (planner model answered with thinking only) — this was the 64th |
| 116 | inbox-watcher | schedule | 2026-11-21 21:30 EST | `empty_thinking` — **the 64 -> 65 step** |
| 131 | spam-filter | schedule | 2026-11-22 10:30 EST (during the Apply's D4; v1.1.25 code) | `tool_error`, classify `Invalid unsubscribe metadata` |
| 132 | spam-filter | cj_gui (my live check 6 preview) | 2026-11-22 10:56 EST | same |
Tasks after 90: 33 done, 4 failed, 5 refused. CONFIRMED. Why qwen3:14b returned thinking only twice: UNVERIFIED (other
inbox-watcher runs since are done).

## Settings changed on the live install
None. One spam-filter preview task (132) ran (preview mode; no Gmail change, journal counts equal). No grant, switch,
schedule, cap or model change. No send. No rows rewritten; the 4 legacy rows are untouched (CJ's).

## Files touched
RESUME.md; 10_DOCS: `*v1126*` (runbook, STEP10, preflight, AUTO + self-test, P-10, P-11), RELEASES.md; 50_HANDOFF this
file; 70_LOGS `v1126_*` logs/scripts and `v1126_live/` (`lc126.py`, `lc126_why.py`, `lc126_failed.py`, copies of
`jv.py`, `lc_gmail_auth.py`). Live: new .jvbk, the install's pre-v1.1.26 backup, `C:\Jarvis\releases\v1.1.26`, task 132.
`.staging-v1.1.23` and `u4-v1.1.23-20261120-081116` untouched. Three tools clones remain in `%TEMP%`
(`jx-recovery-tools-8f782918a13f`, `-5f0f75bb446f`, `-1d4926992d2e`); not deleted.

## How to check
`python -I -B 30_SCRIPTS\jarvis_release.py current --root C:\Jarvis` (v1.1.26); `jarvis doctor`;
`powershell -File 70_LOGS\v1126_step11.ps1 -Out <log>`; `cd 70_LOGS\v1126_live; python -B lc126.py switch|review|sendcard`;
`python -B lc126_failed.py 90`.

## Known issues
- **Live check 6 FAIL** (above): spam-filter cannot run while the inbox holds a message with an over-long unsubscribe header.
- UNVERIFIED (as the audit lists): real Gmail SPAM+INBOX move/undo, a real 404 after purge, the judge on real mail (blocked by
  the failure above), a real 401, send-card on screen and CJ's real send click.
- Audit r2 LOWs: header retention in `task_step.evidence`/run report (CJ decides); the 4 legacy rows (scrub is CJ's);
  the run-1 timing failure (watch).
- Carried: v1.1.23 audit LOW 1; gpt-oss errors; `lc_sched.py` notification key; WATCH LIST; HYPOTHESIS until
  2026-11-28: the Google token survives past 7 days.
