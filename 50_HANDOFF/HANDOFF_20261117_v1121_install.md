# HANDOFF 2026-11-17 — v1.1.21 INSTALLED and healthy; workflow acceptance PENDING (send card, spam-filter)

Builder: Claude Code (Opus 5.5), under D116, D116-A1 and D116-A2 (RESUME). Docs only in the repo after the
tag; no code changed (`git diff 982e6f9 HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` empty). Live changes are listed below.

## Audit, tag, qualification (CONFIRMED)
- `60_AUDIT/AUDIT_20261117_v1121_fixround.md` (Codex, CJ's Codex app; D116-A1): Audited HEAD `2284f08`, READY,
  two LOW non-blocking (non-string PLAN `tool` -> TypeError; Fix 3 harness scratch outside 70_LOGS) -> v1.1.22 list.
  `jarvis_release.audit_facts()` on origin/main: `('READY', '2284f08...')`.
- Closing docs commit `391e931` (RESUME D116-A1; runbook step 8b `ok 46`, step 11 backup filter `pre-v1.1.21`).
- Tag `v1.1.21` (object `83af87b9`, commit `391e931`); `qualify` passed before push; pushed `[new tag]`;
  `qualify --remote-check` exit 0 (`70_LOGS/v1121_tag.txt`, `v1121_qualify_remote.txt`).
- Docs-only re-pin of STEP10 and the AUTO test-restore `$pin` to `391e931` (`3eff9cd`).

## Steps 6-10 (CONFIRMED)
| Step | Result | Log |
|---|---|---|
| 6 identity | STAGED, VERIFIED; manifest `093318BF...3B38`, 502 files; registry `58E531A3...587C72`; reparse 0; temp stage removed | `v1121_identity.txt` |
| 7 tools clone | preflight blob `229897e4`, Clone + Check exit 0 | `v1121_tools_clone.txt` |
| 8a dry run | exit 0; qualifies (Tests 2244); found v1.1.20; DRY RUN | `v1121_dry_run.txt` |
| 8b live reads | current v1.1.20 / 103d5e8, VERIFIED, manifest `D6B0100C...05D9`, schema ok 46, 0 `.pyc`, v1.1.21 folder absent | `v1121_step8b_reads.txt`, `v1121_preinstall_state.txt` |
| 8c backup | `backup-now` -> `jarvis-backup-20261117-101838.jvbk` (1900968 B); AUTO self-test 7/7; AUTO test-restore PASSED, ok 46, .jvbk unchanged | `v1121_backup_now.txt`, `v1121_backup_testrestore*.txt` |
| 8d doctor | key stored; nothing wrong | `v1121_step8d_doctor.txt` |
| 9 | request, P-10, P-11 filled; "Approved under D116" | `10_DOCS/*v1121*` |
| 10a | first run STOP: one stray `30_SCRIPTS/__pycache__/jarvis_release.cpython-310.pyc` on T: (created 10:14:21, 1.5 min after the audit commit; builder Python is 3.12 with -B; writer UNVERIFIED, HYPOTHESIS: the Codex app session). Cleared with the pinned `RECOVERY_CLEAR_T_CACHES.ps1` under the RESUME standing rule (runbook step), scan OK; second 10a FINAL CHECK PASSED | `v1121_step10a.txt`, `v1121_clear_t_caches.txt`, `v1121_step10a2.txt` |
| 10b Apply (ONCE) | `DEPLOYED v1.1.21`, INSTALLED/STARTED/HEALTHY YES, exit 4 (acceptance pending). D4: Ran 2244 in 1510 s, OK (skipped=18). Live poll every 30 s: 53/54 = 200, the miss is the planned switch; beat age max 15 s: no hang | `v1121_apply.txt`, `v1121_d4_healthz_poll.txt` |
| 11 | every row passes: current v1.1.21 / 391e931 / audited 2284f08 / tests 2244; manifest + registry equal step 6; previous v1.1.20 VERIFIED; live ok 46; one matched backup ok 46 + `.db.manager.zip`; 8c .jvbk unchanged; history one new `switch`; mutation gates 0 assignments (grep re-check; the first Select-String form errored and was not counted); private access off/8766; 0 `.pyc`; no failed marks | `v1121_postinstall_state.txt` |

## Live checks
| Check | Result | Evidence | Label |
|---|---|---|---|
| inbox-watcher | PASS: task 13 first attempt `ok`, 3 steps, 24 s (v1.1.20: 4-5 refusals, ~26 min); 1 new notice; 0 `Not done` | `v1121_live_2_inboxwatcher.txt` | CONFIRMED |
| research-helper | PASS: task 14 first attempt, web_search (5) -> web_fetch python.org -> answer; state done (citations pass) | `v1121_live_3_research.txt` | CONFIRMED |
| Claims gate, 4 questions | PASS: true action no note; false send, wrong archive, combined A/B each `Not done` | `v1121_live_4_claims.txt` | CONFIRMED |
| Send card | **FAIL.** Task 15: step 1 draft created (local draft `d4c0524b79f6882502d43f16`); step 2 `propose_send` planned with `"draft_id": ""` -> `bad_args`. Empty string is not deferred by Fix 1 (`task_record.py:78-91`, `136-140`); reproduced on dev code. No card; Gmail Sent `in:sent subject:"send-card check" newer_than:2d` -> 0. Agent paused, gmail grant revoked; draft kept | `v1121_live_5_sendcard.txt` | CONFIRMED |
| spam-filter (1st) | refused `cap`: runs_today 4/4, all from v1.1.20 task 5 (01:38-01:59 UTC, the Fix 2 bug) | `v1121_live_1_spamfilter.txt` | CONFIRMED |
| Caps (D116-A2) | spec v3 -> v4 via console `edit` (partial spec): runs_per_day 4 -> 50, ai_calls_per_day 60 -> 200; runs_today untouched (4). Two earlier edit calls were refused `bad_fields` (full spec sent) and changed nothing | `v1121_live_6_spam_caps.txt` | CONFIRMED |
| spam-filter (2nd) | **FAIL.** Task 16: plan accepted first try (search -> label -> archive -> propose). Step 2 label: the step-time model put all 25 ids read into `ids`; refused `change_cap_reached` (20) before any effect. No Gmail operation; nothing to undo; no answer (claims gate not reached). Agent paused again | `v1121_live_7_spamfilter.txt` | CONFIRMED |
| Undo one move | NOT RUN (no move exists) | - | - |
| Health after each load + tree re-verify | healthz 200 after every run; final: VERIFIED, 249/249 `20_SRC` files match the manifest, 0 `.pyc`, no failed marks, ok 46, doctor nothing wrong | `v1121_final_health.txt` | CONFIRMED |
| Schedules | NOT turned on (D116-A2 condition not met). spam-filter paused, on_demand; inbox-watcher on_demand, deliver (live) mode unchanged | - | CONFIRMED |
| Workflow acceptance | **PENDING** (not recorded) | - | - |
| v1.1.20 acceptance | superseded by v1.1.21 (never recorded ACCEPTED) | `10_DOCS/RELEASES.md` | - |

## What the builder changed live (all reversible)
spam-filter: resumed, caps edited (v4, CJ D116-A2), paused again. send-card-check: resumed, gmail
draft+propose_send granted, one task, paused, gmail revoked. One local draft in Jarvis's draft store (not sent,
not in Gmail). Chat: 4 claims questions. One inbox-watcher notice. Nothing sent, nothing deleted, no Gmail change.

## Fix plan (v1.1.22)
`10_DOCS/FIX_PLAN_v1122_SENDCARD_EMPTY_ARG.md`: (1) empty-string / draft-consumer deferral; (2) spam-filter ids
must come from classify-flagged messages, mixed-inbox E2E; (3) caps ceiling runs_per_day 200, ai_calls 200,
editable from the agent card (D116-A2); plus the audit LOWs, stale held row, WATCH LIST 8, F2.

## Known issues
WATCH LIST 8 open (no hang seen this session); the stale "Waiting for your OK" held row (display); the stray
T: `.pyc` writer unknown; Groq key absent; tray toast unverified.
