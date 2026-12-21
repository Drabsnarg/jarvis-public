# HANDOFF 2026-12-01 — v1.1.33 INSTALLED and healthy (D147); Claude answers live; ACCEPTANCE PENDING the Deep-research proof

Builder: Claude Code (Opus 5.5), under **D147**. Build: `HANDOFF_20261201_v1133_build.md`; audit
`60_AUDIT/AUDIT_20261201_v1133_r1.md` READY at `9da10df` (2 LOW). Labels: CONFIRMED (run and seen), UNVERIFIED, HYPOTHESIS.

## Result in one line
v1.1.33 is live and healthy, and **Claude now answers**: chat, the inbox-watcher's planner calls and an inbox-watcher run
were answered by the `claude -p` subscription lane with no fallback. **Workflow acceptance waits for the fourth D147 proof**
(one Deep research question answered by Claude): the research-helper's own AI cap (60 calls per rolling 24 h, CJ-only) was
used up by today's two scorecard runs; it has room for a full Deep run after about 14:30 EST on 2026-12-02.

## Install steps (all CONFIRMED; logs in 70_LOGS)
| Step | Result | Evidence |
|---|---|---|
| 3 closing commit | `cc6aff0` docs only (`v1133_make_docs.py`: rollback target v1.1.32 / `151812b` / manifest `A2395D6A...44FB`; preflight 20_SRC tree pin only; no migration; prose `v1133_runbook_edit.py`, `v1133_playbook_edit*.py`) | git |
| 4-5 tag | `v1.1.33` object `cb1a5f7` on `cc6aff0`; local qualify before push, remote-check exit 0 | `v1133_tag.txt` |
| 6 identity | manifest `4CEF0E73...9759`, 566 files, registry `91CC0CC4...B4CC`, 0 reparse, 0 pyc | `v1133_identity.txt` |
| re-pin | STEP10 / AUTO `$pin` -> `cc6aff0` (`efb3fdf`) | git |
| 7 / 8a | preflight exit 0; caches cleared; scan exit 0; dry run exit 0: `v1.1.33 qualifies (Tests: 2725)`, `Found: current release v1.1.32` | `v1133_step7_8a.txt`, `v1133_dry_run.txt` |
| 8b | current v1.1.32 / `151812b` VERIFIED, manifest `A2395D6A`, schema ok 47, healthz 200, 0 pyc; GPU / route facts / state recorded | `v1133_step8b_reads.txt`, `..._gpu.txt`, `v1133_route_facts_before.txt`, `v1133_state_before.txt` |
| 8c | `jarvis-backup-20261201-152714.jvbk` **RESTORE TEST PASSED** (481 hashes, ok 47); self-test 7/7 | `v1133_backup_*.txt` |
| 8d / 9 / 10a | doctor nothing wrong; request + P-10 + P-11 filled (0 placeholders), "Approved under D147"; **FINAL CHECK PASSED** | `v1133_step8d_doctor.txt`, `v1133_fill_step9_run.txt`, `v1133_step10a.txt` |
| 10b | ONE Apply 15:30-16:02 EST: **DEPLOYED v1.1.33** (previous v1.1.32; DB backed up `jarvis_20261201-153008_pre-v1.1.33.db`); D4 **Ran 2725, OK (skipped=18)**; INSTALLED / STARTED / HEALTHY YES; exit 4 = acceptance pending; healthz 68/69 = 200, the one "no answer" at 16:02:32 during the switch's dashboard restart (next poll 200); worst beat 14.7 s | `v1133_apply.txt`, `v1133_d4_release_tests.txt`, `v1133_d4_healthz_poll.txt`, `v1133_d4_cpu.csv` |
| 11 | all rows pass (current v1.1.33, previous v1.1.32 VERIFIED, manifest / registry = step 6, 1 matched backup ok 47, live ok 47, 8c backup unchanged, 1 switch entry, 0 mutation-gate assignments, 0 pyc, 269/269) | `v1133_postinstall_state.txt` |

## Step 11b: D147 live proof (CONFIRMED unless marked)
| # | Check | Result |
|---|---|---|
| 4 | settings unchanged | route facts identical (claude_first, Claude cap 100, Codex 0); schedules+grants fingerprint `a897e410...` unchanged |
| 5 | Claude answers a chat question | answered by `claude` (claude-cli-subscription), no fallback; POST 0.04 s, "working on it" 0.09 s, reply 3.85 s; model 2,280 ms, queue wait 0 (`v1133_live_5_chat.json`, `v1133_live_calls_1.txt`) |
| 6 | Claude answers a planner run | inbox-watcher task 576's planner calls `jarvis_engine.planner.ask_model` answered by `claude`: 3,906 ms and 6,202 ms (`v1133_live_calls_1.txt`); scheduled inbox-watcher run 577 (16:30 EST) done/ok, both planner calls answered by `claude`: 4,265 ms (queue wait 16 ms) and 4,842 ms (`v1133_live_calls_2.txt`) |
| 7 | Claude answers an inbox-watcher run | task 576 (dashboard path) done/ok in 21 s, plan ok first try (gmail search -> notify_cj), every model call answered by `claude` (`v1133_live_7_inbox_watcher.txt`) |
| 8 | Claude answers a Deep research question | **PENDING**: the research-helper's `ai_calls_per_day` cap (60 per rolling 24 h, `cited_research.py:607`; CJ-only) held 65 calls at 16:10 EST (today's Phase B / F scorecard runs). Run after about 14:30 EST 2026-12-02. UNVERIFIED |
| 9 | providers since the install | 3 attempts, all `claude` ok; 0 `bad_response`; nothing sent |
| 10 | health | healthz 200, doctor nothing wrong (step 11) |

## Resume point (exactly)
After about 14:30 EST 2026-12-02 (check first: `agent_tool_use` rows for research-helper `use_ai` in the last 24 h must be
at most about 20): run ONE Research Desk Deep public question through the dashboard path (as the scorecard runs did,
`70_LOGS/v1132_scratch/scorecard_after/` scripts), confirm with `70_LOGS/v1133_live_calls.py <start UTC>` that its plan /
answer calls were answered by `claude` (support checks stay local), run `70_LOGS/v1133_step11.ps1 -Out
...v1133_postinstall_state_after_live.txt`, then record acceptance with a `v1133_acceptance.ps1` made from
`v1132_acceptance.ps1` (tag v1.1.33, the step 10a tools clone), update RESUME / RELEASES, push, ntfy.
