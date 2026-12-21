# HANDOFF 2026-11-18 — v1.1.22 INSTALLED, healthy, workflow ACCEPTED; spam-filter + inbox-watcher hourly

Installer: Claude Code (Opus 5.5), under D117/D119 (the install prompt carries D117 terms). The repo got docs and
logs only after the audited commit: `git diff 3092b0e HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` is empty. Live changes are
listed below. Labels: CONFIRMED (run and seen), UNVERIFIED, HYPOTHESIS.

## What changed and why
- Step 0 (audit LOWs 2, 3): RESUME D118/D119 entry; D118 evidence logs force-added (`d094e46`).
- Release v1.1.22 tagged, qualified, installed once, step 11 verified, live checks run, ACCEPTED recorded (CJ's choice),
  then CJ's post-acceptance limits and schedules applied.

## Release steps (CONFIRMED)
| Step | Result | Log (70_LOGS) |
|---|---|---|
| Audit gate | `audit_facts()` = READY / `b43643b`; code diff 3092b0e..HEAD empty | `d094e46` |
| Closing commit, tag | `e3ca75b` (runbook facts); tag `v1.1.22` object `a1ecdd1f`; local qualify before push; `[new tag]`; `--remote-check` exit 0 | `v1122_tag.txt`, `v1122_qualify_remote.txt` |
| Re-pin | STEP10 + AUTO test-restore `$pin` -> `e3ca75b` (`c96f948`); STEP10 10a passed with the tag on that earlier commit | `v1122_step10a.txt` |
| 6 identity | STAGED, VERIFIED; manifest `5B8C637E...4E2D`, 514 files; registry `E8F12DFC...92B0`; 0 reparse; stage removed | `v1122_identity.txt` |
| 7 / 8a | preflight blob `5cbcb14e`, Clone + Check exit 0; clear + ScanT ok; dry run exit 0, qualifies (Tests 2329), found v1.1.21 | `v1122_tools_clone.txt`, `v1122_dry_run.txt` |
| 8b | v1.1.21 / 391e931 VERIFIED, manifest `093318BF...`, ok 46, healthz 200, no failed marks, v1.1.22 folder absent | `v1122_step8b_reads.txt`, `v1122_preinstall_state.txt` |
| 8c | `backup-now` -> `jarvis-backup-20261118-132857.jvbk` (2034872 B); AUTO self-test 7/7; RESTORE TEST PASSED, ok 46, .jvbk unchanged | `v1122_backup_*.txt` |
| 8d / 9 | doctor: key stored, nothing wrong. Request, P-10, P-11 filled; "Approved under D117/D119" with blobs + SHA-256 | `v1122_step8d_doctor.txt`, `v1122_fill_step9.*`, `4013f5c` |
| 10a | FINAL CHECK PASSED | `v1122_step10a.txt` |
| 10b ONE Apply | `DEPLOYED v1.1.22`, INSTALLED/STARTED/HEALTHY YES, exit 4 (acceptance pending). D4 Ran 2329, OK (skipped=18). Poll 52/52 healthz 200, beat age max 15.9 s | `v1122_apply.txt`, `v1122_d4_release_tests.txt`, `v1122_d4_healthz_poll.txt` |
| 11 | every row passes: current v1.1.22 / e3ca75b / audited b43643b / tests 2329; manifest + registry = step 6; previous v1.1.21 VERIFIED; live + matched backup ok 46 (+ manager.zip); 8c .jvbk unchanged; one new `switch`; 0 gate assignments; 0 `.pyc`; 20_SRC 252/252; private access off/8766; no failed marks | `v1122_postinstall_state.txt` |
| Tree re-verify after live checks | VERIFIED, 252/252, 0 `.pyc`, ok 46, healthz 200, doctor nothing wrong | `v1122_final_health.txt` |

## Live checks (real account)
| Check | Result | Evidence | Label |
|---|---|---|---|
| Label-only prep | live grant still had `archive` (carried from v1.1.21): removed via the card's grant action before any run. use_ai was 30/hour, so the scan was set to 12 for the two test runs (24 AI calls) | `v1122_live_1_labelonly.txt` | CONFIRMED |
| Spam dry run ("Test without acting") | task 22 done, 12 judged, "Would label no messages.", 0 Gmail ops, no pause, no notice | `v1122_live_2_spam_dryrun.txt` | CONFIRMED |
| Spam label-only (real) | task 23 done, 12 judged, 0 flagged, breaker not tripped, 0 Gmail ops; report = journal (both empty); 0 `Not done` | `v1122_live_3_spam_labelonly.txt` | CONFIRMED |
| Undo ONE label | NOT EXERCISED: nothing was flagged. Inbox (read-only look) holds only promotions, job alerts, notices and newsletters, which the judge keeps | - | UNVERIFIED |
| Send card | task 24 done 15 s: draft `a88ed443...` then propose_send with that id; card `8e57fb53` draft_id = that draft; expired 14:14:26 with decided_by none; Gmail Sent `newer_than:2d` same 4 threads before/after, no send-card-check mail anywhere; agent paused, gmail revoked | `v1122_live_4_sendcard.txt`, `v1122_live_9_card_expiry.txt` | CONFIRMED |
| inbox-watcher | rules mode `live`; task 25 first-try plan, 21 s, 3 new notices, 0 `Not done` | `v1122_live_5_inboxwatcher.txt` | CONFIRMED |
| research-helper | task 26 FAILED: SearXNG returned off-topic results (news front pages); planned fetch of a python.org URL not in results refused `site_not_allowed` (fail safe). Retry task 27 PASS: search -> fetch python.org/downloads -> answer, 2 citations | `v1122_live_6*.txt` | CONFIRMED |
| Claims gate (4 questions) | true claim no note; false send, wrong archive, combined A/B each `Not done` | `v1122_live_7_claims.txt` | CONFIRMED |
| Latency stopwatch | chat first token p50 2000 / p90 2140 ms (n 4); chat queue p50 15 ms; model busy p50 1297 / p90 3141 ms (n 36); agent queue 0 | `v1122_live_8_perf.txt` | CONFIRMED |
| Health after each load | healthz 200 after every run; no failed marks at the end | each log, `v1122_final_health.txt` | CONFIRMED |
| ACCEPTED | CJ asked (both gaps shown) and chose "Accept now"; `acceptance` exit 0, history entry 2026-11-18 17:12 EST | `v1122_accepted.txt` | CONFIRMED |
| Limits + schedules | spam-filter v5: use_ai 120/h 1500/d, ai_calls_per_day 1500, scan 25, ops without archive, interval 60 min; inbox-watcher v2: interval 60 min, rules `live` | `v1122_live_10_limits_schedules.txt` | CONFIRMED (first scheduled runs UNVERIFIED) |

## Live changes made (all reversible)
spam-filter: resumed; gmail grant archive removed (label-only), scan 12 then 25; use_ai 120/1500; caps ai_calls 1500;
hourly schedule. inbox-watcher: hourly schedule. send-card-check: resumed, granted draft+propose_send, one task, paused,
gmail revoked. One local draft in Jarvis's draft store (never sent). One expired send card. 3 inbox-watcher notices.
4 chat questions. Nothing sent, nothing deleted, no Gmail change.

## How to check
`python -I -B 30_SCRIPTS\jarvis_release.py current --root C:\Jarvis` (v1.1.22); `70_LOGS\v1122_step11.ps1 -Out <log>`;
the live scripts in `70_LOGS\v1122_live\` (python -B, run from that folder).

## UNVERIFIED and the test that settles each
- Spam label + Undo on real mail: the first hourly sweep that flags a message; check its report, then Undo one label in Gmail Review.
- Scheduled runs firing hourly within limits: read both agents' tasks after two hours (source schedule, state done).

## Known issues
- Audit LOW 1 is mitigated by limits only (25 judgements a run; 120/h fits 4 sweeps an hour); the card text still says 96 runs / 600 calls. v1.1.23.
- Audit LOW 4 (planned draft delete retargeted) and the chat keep_alive 30 min override: v1.1.23.
- research-helper search quality (SearXNG returning news front pages for a technical query): new v1.1.23 item, HYPOTHESIS that the engine set or query routing is the cause.
- inbox-watcher caps are 24 runs a day; with an hourly schedule plus today's manual run, one scheduled run today may be refused (`cap`).
- A cpython-310 `.pyc` appeared under `30_SCRIPTS` at 13:21 (writer unknown, no 3.10 process found); cleared by the pinned script. WATCH LIST 8 stays open (no hang seen).
