# HANDOFF 2026-11-30 — v1.1.31 INSTALLED and ACCEPTED (D145, Phase F); the D145 run is complete

Builder: Claude Code (Opus 5.5), unattended under **D145**. Build: `HANDOFF_20261130_v1131_build.md`; audit
`60_AUDIT/AUDIT_20261130_v1131.md` READY at `ef428db`. Labels: CONFIRMED (run and seen), UNVERIFIED, HYPOTHESIS.

## Result in one line
v1.1.31 (the Claude-first brain) is live, healthy and **WORKFLOW ACCEPTED**. The Claude lane cap is still **0** (a
CJ-only setting), so live work stays on the local model until CJ makes the Settings clicks in the build handoff; the
fallback chain was proved instead (D145 phase F, cap-0 branch).

## Steps (all CONFIRMED; logs in 70_LOGS)
| Step | Result | Evidence |
|---|---|---|
| 3 closing commit | `f224209` docs only: release docs from the v1.1.30 set; **rollback target moves to v1.1.30** (`7fe9369`, manifest `C66A1A6C...`); prose rewritten (incl. the rollback note: v1.1.30 reads a stored `claude_first` mode as Off, `brain.stored_mode`) | `v1131_make_docs.py`, `v1131_runbook_edit.py`, `v1131_playbook_edit.py` |
| 4-5 tag | `v1.1.31` object `c24191d` on `f224209`; qualified before push; remote-check exit 0 | `v1131_tag.txt` |
| 6 identity | manifest `AAE32A5A...9592`, 559 files, registry `B207269A...3C15`, 0 reparse, 0 pyc | `v1131_identity.txt` |
| re-pin | STEP10 / AUTO `$pin` -> `f224209` (`ba025ee`) | git |
| 7 / 8a | preflight exit 0; caches cleared; dry run exit 0: `v1.1.31 qualifies (Tests: 2697)`, `Found: current release v1.1.30` | `v1131_step7_8a.txt`, `v1131_dry_run.txt` |
| 8b | current v1.1.30 / `7fe9369` VERIFIED, manifest `C66A1A6C`, schema ok 47, healthz 200 | `v1131_step8b_reads.txt` |
| 8c | `jarvis-backup-20261130-175459.jvbk` **RESTORE TEST PASSED** (427 hashes, ok 47); self-test 7/7 | `v1131_backup_*.txt` |
| 8d / 9 / 10a | doctor nothing wrong; request + playbooks filled (0 placeholders); **FINAL CHECK PASSED** | `v1131_step8d_doctor.txt`, `v1131_fill_step9_run.txt`, `v1131_step10a.txt` |
| 10b | ONE Apply 17:58:20-18:27:35 EST: **DEPLOYED v1.1.31** (previous v1.1.30; DB backed up `jarvis_20261130-175857_pre-v1.1.31.db`); D4 **Ran 2697, OK (skipped=18)**; INSTALLED / STARTED / HEALTHY YES; exit 4 = acceptance pending; healthz **61/61 = 200**, worst beat 15.8 s | `v1131_apply.txt`, `v1131_d4_release_tests.txt`, `v1131_d4_healthz_poll.txt` |
| 11 | all rows pass (current v1.1.31, previous v1.1.30 VERIFIED, manifest / registry = step 6, 1 matched backup ok 47, live ok 47, 8c backup unchanged, 1 switch entry, 0 mutation-gate assignments, 0 pyc, 269/269); again after the live checks | `v1131_postinstall_state.txt`, `..._after_live.txt` |
| acceptance | `WORKFLOW ACCEPTED v1.1.31` (record 445 chars) | `v1131_acceptance.txt` |

## Phase F live proof (read-only, no sends; Claude cap 0 -> the cap-0 branch)
| # | Check | Result | Label |
|---|---|---|---|
| 1-3 | version, healthz, doctor | v1.1.31, 200, nothing wrong | CONFIRMED |
| 4 | settings unchanged | route facts before = after (Claude 0, Codex 0, modes: global auto, chat / general / prospecting / research local, agents auto; private access off / 8766) | CONFIRMED |
| 5 | effective chain per job | live `/api/brain/status` offers `claude_first` and lists every job; all `ollama` today (CJ's local settings), with the note "Claude's daily limit is 0" | CONFIRMED |
| 6' | **Claude cap 0: the fallback chain** | the release code on a scratch root (claude_first set in the SCRATCH DB only) with the live local model: sensitive clean call: Claude refused (off) -> local answered (wait 15 ms, model 1077 ms); **mail** call: Codex refused by the mail rule, Claude off, only local in line -> local answered; public call: Claude off, Groq off (no key), Cerebras / OpenRouter / Codex left out -> local answered. Chains: research `claude -> groq -> ollama`, inbox-watcher / private+mail `claude -> ollama`, spam judge and support check `ollama` | CONFIRMED (`v1131f_fallback_proof.txt`) |
| 6 | through Claude (cap > 0) | NOT RUN: the cap is 0 and only CJ may set it; the Deep-research comparison with v1.1.29 waits for it | UNVERIFIED |
| 7 | scheduled runs on v1.1.31 (core_start 18:27:04) | inbox-watcher **522** done/ok (planner local 3/3, 0 blank); spam-filter **523** done/ok (25 judged, 0 unjudged; CJ's runtime Groq refused by the new mail rule `refused_class`, judge local 25/25); 0 gmail op-null / bad_op; **no attempt on any provider but local / Claude since the switch** | CONFIRMED |
| 8 | send cards, switch, failed tasks | nothing sent, switch ON, fingerprint `5da86aaa...` unchanged, failed total 128 (unchanged) | CONFIRMED |
| 9 | health at the end | healthz 200, dashboard 200, failed_marks [], 0 open alerts; tree VERIFIED, 0 pyc | CONFIRMED |

## UNVERIFIED / known issues
- A real `claude -p` call (mail or not) on CJ's subscription: waits for CJ's cap (Settings clicks in the build handoff).
- Audit LOWs (not fixed): v1.1.31 timing row blank when every provider fails; v1.1.30 mixed invalid-op/unreadable reply reason.
- Rollback to v1.1.30 after CJ chooses `claude_first`: those lanes would read as Off until reset (P-10 note; HYPOTHESIS
  from the code, not run).

## Next single action
CJ makes the Settings clicks listed in `HANDOFF_20261130_v1131_build.md` (start with the Claude daily limit 100). Owner: CJ.
