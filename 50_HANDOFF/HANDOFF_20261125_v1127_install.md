# HANDOFF 2026-11-25 — v1.1.27 INSTALLED, healthy, workflow ACCEPTED (D134, D135); v1.1.26 ACCEPTED by CJ's rule (D136); spam filter runs clean on live mail

Installer: Claude Code (Opus 5.5) under **D134** (CJ via chat 2026-11-25, received 13:00 EST; recorded first, `beb195b`).
Labels: CONFIRMED (run and seen), UNVERIFIED, HYPOTHESIS. Every commit after the audited `384cdd4` is docs/logs only
(`git diff --name-only 384cdd4 HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` empty, re-checked before each step).

## Result in one line
v1.1.27 is live and healthy. Every step 11 row passes, and they pass again after the live checks. All six live checks pass. Two scheduled
spam-filter runs on live mail (tasks 248 and 250) completed `done/ok`. Neither run had a message that could not be judged, a `tool_error` or an
`incomplete_spam_judgement`. ACCEPTED is recorded in `history.json` (20:33:32 UTC) and in RESUME and RELEASES.

## What changed and why
- D134 recorded first: the standing approval carries to the v1.1.27 install. The switch, the legacy-row scrub and the
  D133 routing stay CJ's.
- v1.1.27 release docs were written from the v1.1.26 set (`20124de`; generator `70_LOGS/v1127_make_docs.py`, hand edits
  `v1127_runbook_edit.py` and `v1127_playbook_edit.py`). They cover the runbook, STEP10, the preflight, the AUTO test-restore and its self-test, P-10 and P-11.
  `30_SCRIPTS` is unchanged since v1.1.25, so only the preflight's `20_SRC` tree pin changed (`1fdbc1ea...`).
- The release was tagged, qualified, installed ONCE, verified and live-checked, and then accepted.
- D135 records that v1.1.27 is ACCEPTED. D136 records that v1.1.26 is ACCEPTED: its only open item was the spam-filter run, and CJ's D134 rule
  says it is then accepted too. Note: the clean spam-filter runs ran on **v1.1.27 code**. `history.json` holds no
  v1.1.26 acceptance entry because the release tool records acceptance only for the installed current release. That refusal is by design and was not worked
  around. D136 lives in RESUME and RELEASES only.

## Stages
| Stage | What happened | Evidence (70_LOGS) | Label |
|---|---|---|---|
| READY gate | `audit_facts` = (`READY`, `384cdd45...`), the last line reads VERDICT: READY, and the code diff after `384cdd4` is empty | `v1127_tag.txt` | CONFIRMED |
| Tag | `v1.1.27` object `8b5e87d` on docs-only `20124de`. Local qualify exit 0 **before** the push; pushed `[new tag]`; `--remote-check` exit 0 | `v1127_tag.txt`, `v1127_qualify_remote.txt` | CONFIRMED |
| Identity | manifest `48F57ECC...6511`, 527 files, registry `72E2D5F4...1738`, 0 reparse points, 0 pyc. STEP10 and AUTO `$pin` were re-pinned to `20124de` | `v1127_identity.txt` | CONFIRMED |
| 7/8a | The tools clone passed its checks. Dry run exit 0, `v1.1.27 qualifies (Tests: 2522)`, current v1.1.26 | `v1127_tools_clone.txt`, `v1127_dry_run.txt` | CONFIRMED |
| 8b | current v1.1.26 VERIFIED (manifest `200B2C7D...`), schema ok 46, healthz 200, failed_marks [], private access off. GPU: Quadro RTX 5000, gpt-oss:20b at 100 % GPU | `v1127_step8b_reads.txt`, `v1127_step8b_gpu.txt` | CONFIRMED |
| 8c | Backup `jarvis-backup-20261125-131149.jvbk` (SHA-256 `6FE3F091...B8C7`): self-test 7/7, **RESTORE TEST PASSED** (ok 46, 170 hashes) | `v1127_backup_now.txt`, `v1127_backup_testrestore*.txt` | CONFIRMED |
| 8d | doctor reports nothing wrong; 0 gate assignments | `v1127_step8d_doctor.txt` | CONFIRMED |
| 9 | Request, P-10 and P-11 filled "Approved under D134"; 0 placeholders left | `v1127_fill_step9.txt` | CONFIRMED |
| 10a | FINAL CHECK PASSED | `v1127_step10a.txt` | CONFIRMED |
| 10b ONE Apply | 13:14:01-13:52:51 EST: `DEPLOYED v1.1.27 (previous: v1.1.26; database: BACKED UP ..._pre-v1.1.27.db)`, INSTALLED/STARTED/HEALTHY **YES**, exit 4 (acceptance pending, as designed). D4 **Ran 2522, OK (skipped=18)**, 2236 s | `v1127_apply.txt`, `v1127_d4_release_tests.txt` | CONFIRMED |
| D4 watch | healthz polled every 30 s: 80/80 returned 200. CPU recorder: 0/188 missed, worst heartbeat 35.6 s, peak CPU 38.4 % | `v1127_d4_healthz_poll.txt`, `v1127_d4_cpu_summary.txt` | CONFIRMED |
| Step 11 | current v1.1.27 and previous v1.1.26 both VERIFIED; manifest and registry equal step 6; 256/256 files with 0 extra, missing or changed; 0 pyc; 0 gates; one `switch` entry; schema ok 46; healthz 200; doctor reports nothing wrong | `v1127_postinstall_state.txt` | CONFIRMED |
| Live 1 version | The runtime runs from `releases\v1.1.27` | `v1127_live_1_version.txt` | CONFIRMED |
| Live 2/3 | healthz 200; doctor reports nothing wrong ("this code runs from release v1.1.27") | `v1127_postinstall_state.txt`, `v1127_postlive_state.txt` | CONFIRMED |
| Live 4 Gmail | The Gmail connection test passed (http 200, 4.3 s) | `v1127_live_4_gmail_auth.txt` | CONFIRMED |
| Live 5 switch | The spam-move switch is OFF and the 30-day text is shown; it was not changed | `v1127_live_5_switch.txt` | CONFIRMED |
| Live 6 send card | `/api/send` 200, 1 (expired) card with a preview; approvals.js renders it; **nothing sent** | `v1127_live_6_sendcard.txt` | CONFIRMED (API and asset; card not seen on screen) |
| Live 7 spam run 1 | Task 248 (scheduled 14:30 EST) `done/ok`. Steps: search 25, classify 25, label 2. Report: label JARVIS/Spam on 2 messages, **0 could not be judged**, no "Not done", no breaker | `v1127_live_7_spamrun1.txt` | CONFIRMED |
| Live 8 spam run 2 | Task 250 (scheduled 15:30 EST) `done/ok`. Steps: search 25, classify 25, label 1. Report: label JARVIS/Spam on 1 message, **0 could not be judged**, no "Not done", no breaker | `v1127_live_8_spamrun2.txt` | CONFIRMED |
| Lane | Run 1: 25 judge calls; Groq `openai/gpt-oss-120b` answered `refused_cap` 25 times, and local `gpt-oss:20b` gave the final answer 25/25. Run 2: 23 calls, the same pattern, 23/23 local | same | CONFIRMED |
| Blank / retry | 0 empty answers and 0 retries in both runs. Answer length (tokens_out) min/median/max: run 1 median 38, max 180; run 2 26/37/63. Task 246 on v1.1.26 had median 135 and max 474 | same | CONFIRMED |
| Failed tasks | 124 before the install and 124 after the live checks: no new failure. Tasks 232-244 (every hour on 11-25) failed on v1.1.26 code: `Invalid unsubscribe metadata` | `v1127_failed_tasks.txt`, `v1127_postlive_state.txt` | CONFIRMED |
| Re-verify | Step 11 re-run after the live checks: all rows pass again | `v1127_postlive_state.txt` | CONFIRMED |
| ACCEPTED | `jarvis_release.py acceptance` printed `WORKFLOW ACCEPTED v1.1.27`, exit 0; `history.json` has one `switch` and one `workflow_acceptance` entry for v1.1.27; healthz 200 afterwards | `v1127_acceptance.txt` | CONFIRMED |

## Counts CJ asked for (no mail text)
| | Run 1 (task 248) | Run 2 (task 250) |
|---|---|---|
| status | done / ok | done / ok |
| messages searched / classified | 25 / 25 | 25 / 25 |
| flagged spam (labelled JARVIS/Spam, nothing moved) | 2 | 1 |
| unjudged ("could not be judged") | 0 | 0 |
| not_spam / unsure split | **not stored** | **not stored** |
| judge lane | local gpt-oss:20b 25/25 (Groq capped) | local gpt-oss:20b 23/23 (Groq capped) |
| blank-then-retry | 0 | 0 |

UNVERIFIED: the spam / not_spam / unsure split per message. The code keeps no per-message verdict: `task_step` evidence
holds ids and headers only, and the report holds the change ops and the unjudged count. The test that would settle it is a no-action
spam-judge preview that prints its verdict counts (a builder change, not done here).
UNVERIFIED: why run 2 made 23 judge calls for 25 classified messages. HYPOTHESIS: two messages were decided without
the AI (for example by the allow/blocklist path). The unjudged count is 0 either way. The settling test is to read `gmail_triage`'s classify path for
non-AI decisions and compare it with the step-2 evidence ids (ids only).

## Files touched (all docs/logs)
- `RESUME.md` (D134, D135, D136 rows; new top section), `10_DOCS/RELEASES.md` (v1.1.27 entry; v1.1.26 accepted).
- `10_DOCS/RELEASE_v1127_INSTALL_RUNBOOK.md`, `RELEASE_v1127_STEP10.ps1`, `RECOVERY_TOOLS_PREFLIGHT_v1127.ps1`,
  `BACKUP_TESTRESTORE_v1127_AUTO.ps1`, `BACKUP_TESTRESTORE_v1127_AUTO_SELFTEST.ps1`,
  `RECOVERY_PLAYBOOK_P10_ROLLBACK_v1127.md`, `RECOVERY_PLAYBOOK_P11_FAILED_APPLY_v1127.md`.
- `70_LOGS/v1127_*` (step scripts and outputs) and `70_LOGS/v1127_live/` (read-only check scripts; `lc127_run.py` is new).
- Live `C:\Jarvis`: only through the installer (ONE Apply) and the release tool's `acceptance` command. The database was read only (`mode=ro`).

## How to check
- `python -I -B C:\Jarvis\current\30_SCRIPTS\jarvis_release.py current --root C:\Jarvis` should print `v1.1.27`.
- `70_LOGS\v1127_step11.ps1 -Out <file>` re-runs every step 11 row.
- From `70_LOGS\v1127_live`: `python -B lc127_run.py tasks 250`, then `python -B lc127_run.py run <id>` for later spam-filter runs.

## Known issues and limitations
- Groq's judge lane answered `refused_cap` on every call today, so all judging ran on the local gpt-oss:20b. With Groq not capped, the
  pre-existing hosted disclosure applies: sender, subject and a 200-character snippet go to Groq (audit LOW; D133 proposal; CJ decides).
- The planner's gpt-oss calls keep default reasoning: inbox-watcher `empty_thinking` (tasks 221, 223, 229, 231 before
  the install). Not changed here; CJ decides.
- inbox-watcher `step_check_failed` field=subject (task 227, before the install): not investigated.
- CJ still holds the spam-move switch (OFF), the 4 legacy live rows and the D133 routing. None of them was touched.
- 62 `jx-recovery-tools-*` clones sit in `%TEMP%`, including this install's `4eb06d695c47` and `2acbbef80531`. They were not deleted.
- `C:\Jarvis\releases\.staging-v1.1.23`, the u4-v1.1.23 scratch folder and the pre-existing uncommitted checkout files
  are untouched. The `u4-v1.1.27-20261125-131437` scratch folder made by the installer stays.
- Live check 6 was checked through the API and the asset only; nobody looked at the card on screen, and CJ's send click is untested.

## Next single action
CJ reads this handoff and decides the next build's scope (the open items above). Owner: CJ.
