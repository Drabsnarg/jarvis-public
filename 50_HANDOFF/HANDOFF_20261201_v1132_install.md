# HANDOFF 2026-12-01 — v1.1.32 INSTALLED and ACCEPTED (D146, Phases E-F)

Builder: Claude Code (Opus 5.5), unattended under **D146** (resumed after the usage-limit stop,
`HANDOFF_20261201_v1132_stop_before_install.md`). Build: `HANDOFF_20261201_v1132_build.md`; audit
`60_AUDIT/AUDIT_20261201_v1132_r1.md` READY at `8b5da3c`. Labels: CONFIRMED (run and seen), UNVERIFIED, HYPOTHESIS.

## Result in one line
v1.1.32 (the dashboard speed fix) is live, healthy and **WORKFLOW ACCEPTED**. Pages that took 20-55 s now show in
0.1-1 s and load in about 2 s cold, tens to hundreds of ms warm.

## Install steps (all CONFIRMED; logs in 70_LOGS)
| Step | Result | Evidence |
|---|---|---|
| 3 closing commit | `151812b` docs only: release docs from the v1.1.31 set (`v1132_make_docs.py`: rollback target v1.1.31 / `f224209` / manifest `AAE32A5A...9592`; both preflight tree pins; no migration), prose rewritten (`v1132_runbook_edit.py`, `v1132_playbook_edit.py`, `..._edit2.py`) | git |
| 4-5 tag | `v1.1.32` object `960ed6d` on `151812b`; local qualify before push, remote-check exit 0 | `v1132_tag.txt` |
| 6 identity | manifest `A2395D6A...44FB`, 565 files, registry `40DC2394...2C6E`, 0 reparse, 0 pyc | `v1132_identity.txt` |
| re-pin | STEP10 / AUTO `$pin` -> `151812b` (`e8143de`) | git |
| 7 / 8a | preflight exit 0; caches cleared; scan exit 0; dry run exit 0: `v1.1.32 qualifies (Tests: 2722)`, `Found: current release v1.1.31` | `v1132_step7_8a.txt`, `v1132_dry_run.txt` |
| 8b | current v1.1.31 / `f224209` VERIFIED, manifest `AAE32A5A`, schema ok 47, healthz 200, 0 pyc; GPU / Ollama / route facts / state recorded (fingerprint `a897e410...`: CJ's morning settings) | `v1132_step8b_reads.txt`, `..._gpu.txt`, `v1132_route_facts_before.txt`, `v1132_state_before.txt` |
| 8c | `jarvis-backup-20261201-131656.jvbk` **RESTORE TEST PASSED** (472 hashes, ok 47); self-test 7/7 | `v1132_backup_*.txt` |
| 8d / 9 / 10a | doctor nothing wrong; request + P-10 + P-11 filled (0 placeholders), "Approved under D146"; **FINAL CHECK PASSED** | `v1132_step8d_doctor.txt`, `v1132_fill_step9_run.txt`, `v1132_step10a.txt` |
| 10b | ONE Apply 13:20-13:53 EST: **DEPLOYED v1.1.32** (previous v1.1.31; DB backed up `jarvis_20261201-132057_pre-v1.1.32.db`); D4 **Ran 2722, OK (skipped=18)** (Quadro D3D11, 0 fallback); INSTALLED / STARTED / HEALTHY YES; exit 4 = acceptance pending; healthz **69/69 = 200**, worst beat 26.3 s | `v1132_apply.txt`, `v1132_d4_release_tests.txt`, `v1132_d4_healthz_poll.txt`, `v1132_d4_cpu.csv` |
| 11 | all rows pass (current v1.1.32, previous v1.1.31 VERIFIED, manifest / registry = step 6, 1 matched backup ok 47, live ok 47, 8c backup unchanged, 1 switch entry, 0 mutation-gate assignments, 0 pyc, 269/269); again after the live checks | `v1132_postinstall_state.txt`, `..._after_live.txt` |
| acceptance | `WORKFLOW ACCEPTED v1.1.32` (record 462 chars) | `v1132_acceptance.txt` |

## Step 11b live checks / Phase F speed (CONFIRMED)
| # | Check | Result |
|---|---|---|
| 1-3 | version, healthz, doctor | v1.1.32, 200, nothing wrong |
| 4 | settings unchanged | route facts identical; schedules+grants fingerprint `a897e410...` before = after; spam-move switch ON |
| 5 | pages (`v1132_speed_before_after_pages.md`, 3 runs each, Edge on the Quadro) | see the table below |
| 6 | chat (`v1132_chat_after*.json`) | POST 0.02-0.06 s (was 1.4), "working on it" 0.03-0.12 s (was 2.8), replies 3.9-7.6 s (was 9-12); Claude `bad_response` ~0.6 s then local; during an inbox-watcher run the local-model wait was 6.2 s (was 16 ms; HYPOTHESIS: the agent's local call was in progress, NUM_PARALLEL 1; no queueing code changed) |
| 7 | runs on v1.1.32 | spam-filter 566 (schedule) and inbox-watcher 567 done/ok; attempts since the switch: claude bad_response 6, ollama ok 31, 0 on any other provider; 0 gmail op-null / bad_op |
| 8 | send cards, switch, failed tasks | nothing sent; switch ON; failed total 129 (unchanged) |
| 9 | health at the end | healthz 200, failed_marks [], tree VERIFIED, 0 pyc |

## Findings (not fixed; for v1.1.33 under D147 where small and safe)
1. **Claude lane `bad_response`** (unchanged from before; root cause CONFIRMED in Phase B).
2. **Cold `#drawer=<name>` links race the page scripts** (pre-existing): in 14 of 18 cold runs of automation, backup, gmail,
   search, files (and 1 of 3 situation) the side tab never requested its own data (0 own requests, CONFIRMED from the
   request logs); shell.js opens the linked tab on a 0 ms timer before the tab's script has attached its listener.
   Clicking a tab works (warm 25-300 ms). Fix plan: open the linked tab after DOMContentLoaded.
3. Cold agent page first view 0.83-1.62 s (median ~0.9-0.97 s; target 1 s) and cold "loaded" ~1.9 s (target 2 s) on live:
   within target by medians, with little margin. Settings / Gmail tabs wait on live Gmail history (3.2-5.7 s).

## Phase F feature scorecard AFTER (`70_LOGS/v1132_scorecard_after.md`, helper run, report-only)
- **Regressions (WORKS before -> worse after): none.** One row improved: #30 agent console PARTLY -> WORKS; #110 (the
  speed fix) NOT BUILT -> PARTLY (built; cold-link race and thin margins above).
- Counts: WORKS 85 (84 before), PARTLY 4 (4), BROKEN 6 (6, same rows), CJ CHECK 8 (8), unused by policy 1, NOT BUILT 11 (12).
- Numbers worse inside unchanged rows (CONFIRMED unless marked): cold `#drawer=` links fail more often (finding 2;
  HYPOTHESIS: faster answers expose the old race more); Deep research 43 % claims kept (54 % before) and stopped at the
  research-helper's daily AI cap 60/day (both Deep runs today used it); chat during an agent run waited 6.2 s once (p90
  still 16 ms); SearXNG brave "suspended: too many requests" (external; default search 27 results vs 53); chat first
  visible text p50 2.70 -> 3.72 s while whole replies got faster (3.9-9.6 s vs 9.0-12.1 s).
- Live budget: Research Desk Quick 568 (15 s, was 34 s; 2/2 claims), Deep 569 (89 s, was 227 s); research-helper task
  SKIPPED (its hourly and daily AI caps were used up: it would have been refused); no chat, no inbox-watcher task (567 and
  scheduled 566 / 570 / 571 done/ok; 571 moved 1 message to Spam by its own schedule). Focused tests on a tag clone:
  697 tests, 0 failures. Health before = after (healthz 200, failed_marks [], 129 failed, 0 alerts).
- Note for CJ: the research-helper's daily AI cap (60) is used up for today.

## Next single action
Builder starts v1.1.33 under D147 (Claude-lane fix test-first, plus small safe BROKEN items). Owner: builder.
