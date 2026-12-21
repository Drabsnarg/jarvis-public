# Handoff to the auditor: P-03 rollback playbook, different-model review — 2026-11-04

Builder: Claude Code (Opus). Addressed to: Codex, or any non-Claude reviewer (rule A8, D69).

**What is asked:** an independent, read-only review of recovery playbook P-03, draft 3. The playbook was written and drilled by Claude, so a Claude review would be same-model and supplemental only. CJ signs only after this review.

The ready-to-paste prompt is at the end of this file.

## What P-03 is

P-03 is the first entry in the recovery playbook register (roadmap 1-1, Session B section 10.3). It says exactly how to roll an installed v1.1.7 back to v1.1.6: the trigger, preconditions, bounded steps, state checks, stop conditions, forbidden actions and expiry. It recovers a known version. It can never ship one.

v1.1.7 is not tagged or installed, so P-03 has never run for real.

| Item | Value |
|---|---|
| File | `10_DOCS/RECOVERY_PLAYBOOK_P03_ROLLBACK_v116.md`, draft 3, status DRAFT |
| File SHA-256 (LF, as committed) | `efef459b59dcc24dd04766acb8664665febcaba23b50ed3acc288dbfbadb5437` |
| Git blob | `cecd0fdb49842c1db86610f48f273be120d80a4f` |
| Commit | `fac162f9dd3208f4a554ce6841857eb000cb560a` |
| New helper | `10_DOCS/P03_POST_CHECKS.py`, blob `628c35c6d5b84a4a64dde8aae23d35f2c1c1d273`, SHA-256 `a5702d7c3207f5248391ee66b4063f399434542a075d24a63a10d0099ef43de9` |

`core.autocrlf` is true on this PC, so a later checkout may turn the working file into CRLF and change its SHA-256. The git blob is the stable identity. Check it with `git rev-parse <commit>:<path>`.

## The drill and its evidence

Full record: `50_HANDOFF/HANDOFF_20261104_p03_rollback_drill.md`.

| Item | Value |
|---|---|
| Result | Scenarios A (normal rollback), B (second-run hazard), C (fall-through hazard) and D (data restore) all PASS on the final run: 45 of 45 checks, root `jx-p03-e01f15ff` |
| Runs | Three. Runs 1 and 2 stopped on harness faults, which that handoff discloses. Run 3 was unedited. |
| `70_LOGS/p03_drill.ps1` SHA-256 | `f2089d5d2e1a3968eb2b41e7b015c811462b895d4e95377a60c1476a2e483f81` |
| `70_LOGS/p03_drill.py` SHA-256 | `ebddbb3db0c8a66ba8bb6f8b2e92dc796249453fc71a0024d7edc1699647cd53` |
| Production fingerprint | `d47a8d95d887229a971e72ab5d925d75215c4349445dd4a6f14056b145ddf64f`, identical before, after and after cleanup |

The harness and logs are gitignored, so they exist only on this PC in `70_LOGS`. A reviewer on another machine cannot check them and should say so.

## CJ's recorded answers

| P-03 section | Point | CJ's answer, 2026-11-04 |
|---|---|---|
| 1, point 1 | Data restore is conditional | YES. Code-only rollback is acceptable with no schema change. No forced restore in P-03. |
| 1, point 2 | v1.1.6 had no different-model audit | YES. Accepted as the recovery target only. K9 stays open. |
| 1, point 3 | Rollback was never run | Drill before signing, on a disposable copy only. Done. |
| 1, point 4 and 12 | Expiry | As proposed: the earliest of next release installed, v1.1.6 no longer the retained previous release, any pinned file changing, or 2027-02-04. |
| 1, point 5 | Does the drill close 1-2 and its D80 gate? | **Open.** The builder's recommendation is written there. CJ decides. |
| 14 | Approval record | Different-model review and CJ signature are blank |

CJ then said "apply the P-03 changes", which draft 3 does.

## The four changes in draft 3

1. **Data-restored branch (sections 7, 7.2, 7.3, 8).** After a restore, Jarvis comes back paused, so a missing dashboard is expected. Section 7 now has separate "after" columns. Section 7.2 has eight checks that separate paused-after-restore from a real failure. Section 7.3 has CJ's single resume step and the health check after it.
2. **Which path ran (sections 6 and 7.1).** The success line is the same on both paths, so P-03 never reads the path from it. The `Database` value is not printed by the wrapper, so section 7.1 reads what it leaves on disk: three new folders that must all agree.
3. **Side effects of a restore (section 7.4).** Nine effects with `backup_state.py` line references, a post-check and a CJ action for each. CJ's brief named four. Reading the code found five more: project waivers, team work, dispatch jobs, Google sign-ins, and the pause itself listed as one row.
4. **Files left behind (section 7.5).** Listed, with the rule that P-03 never deletes them.

Also added: section 14.1 (drill evidence), section 1 point 5 (the 1-2/D80 question), preconditions 8 and 9, `$t0` and the exit code in step 3, and `P03_POST_CHECKS.py`.

**One change corrected an error in draft 2.** Section 7 said private access and Serve were "Unchanged". On the data-restored path that is false: `backup_state.py:124-127` turns private access off.

**Builder additions CJ did not specifically ask for, so please judge them:**

- Precondition 8: stop before rollback if the engine is already paused, because the code-only path would then come back paused too.
- Keeping the post-check script in `10_DOCS`, because `30_SCRIPTS` must not change while the candidate is open.

## CONFIRMED vs UNVERIFIED

**CONFIRMED by the drill, on synthetic data:**

- `Invoke-JarvisRollback`, the release tool and `manager-recovery.py` against real v1.1.5, v1.1.6 and v1.1.7 trees: both paths, both hazards.
- After a restore: `pause` is `paused`, `core_start` code is `paused`, `Started` is true.
- `Database` was `''` on the code-only path and `'restored'` on the restore path, matching the folder evidence.
- The `rolled-back`, `deploy-restore` and `restore-kept` folders exist after a restore and the failed set is byte-identical.

**CONFIRMED by reading the code only:**

- `supervisor.py:73` refuses starts while paused. `core.py:241-248` sends the dashboard through it at startup.
- `core.py:355-363` starts paused nodes after resume.
- Eight of the nine `safe_database` effects. Only the pause was exercised.
- The core ticks while paused (`core.py:251-279`).

**CONFIRMED by a small test:** `P03_POST_CHECKS.py` ran on a throwaway synthetic DB in the builder's scratch folder. It printed the expected keys, handled a missing table, gave `core_start_after_t0` true and false correctly, and did not print a planted password-hash sentinel. It has never read a real Jarvis database.

**UNVERIFIED:**

- `rollback-jarvis.ps1` itself and real `Stop/Start-JarvisEngineTask`.
- Real file locks, real services, ports and health.
- That a real dashboard is refused while paused and comes back after `jarvis resume`.
- Real data, accounts, credentials, Serve and private access. Whether private access is enabled today: the 1-6 read did not cover it, so 8766 in section 7's code-only row rests on older records.
- `C:\Jarvis\bin\jarvis.cmd resume` on a real install.
- The migration trigger, and the encrypted-backup restore (future P-04).
- A real v1.1.7 install, tag or D4.

## Questions for an independent reviewer

Please try to break these rather than confirm them.

**The paused branch**

1. Can a real failure pass all eight rows of section 7.2? Think of a core that is alive but broken, a `failed:dashboard` mark carried back in the restored DB, or a worker that died while the tick continues.
2. Can a good restore fail a row? A tick that stalls past 10 seconds would be a false stop. Is that the right direction?
3. Row 8 demands no listener on 8765 while paused. Is there any way a healthy paused system has one, such as a dashboard that outlives the stopped task?
4. After `jarvis resume`, does everything the code says should start actually start? Check `core.py:355-363` against `sup.start`'s refusal at `core.py:241-248`, including `node.state` after a refused start.
5. Is the side-effect list in section 7.4 complete? Check `restore_files`, the restored DB's older `local:switch` and `brain:*` values, schedules and alerts. Is anything else silently put back to its pre-install value that CJ should be told about?

**The second-run and fall-through stops**

6. Section 8 forbids a second run. What happens after an `R3` or `R4` stop, when `current` may already be v1.1.6? Would section 4 row 3 catch a retry in every case?
7. `previous` is read in step 1 and again inside the script (`jarvis-deploy-lib.ps1:284`). The script has no target parameter. What can change between the two reads, and would section 7 catch a fall-through to v1.1.5 before harm is done?
8. `Sort-Object Name | Select-Object -Last 1` picks the backup (`jarvis-deploy-lib.ps1:291-292`). Can more than one `jarvis_*_pre-v1.1.7.db` exist, and does row 6's "exactly the expected" actually stop that?

**The pinned tools**

9. The pins check `HEAD:` trees, `git status` and `git hash-object`. The tools then import `20_SRC` from the T: working tree (`manager-recovery.py:13`, `jarvis_release.py:65-71`). Could ignored or untracked files change what runs? `30_SCRIPTS\__pycache__` exists, though the commands use `-I -B`.
10. `git status` in step 1 covers `20_SRC` and `30_SCRIPTS` only, while `P03_POST_CHECKS.py` is in `10_DOCS` and is pinned by blob only. Is that enough?
11. `git hash-object` with `core.autocrlf=true`: does it match the pinned blob for every file on a CRLF working tree? Could it match for a file that differs in a way that matters?

**What a stale or partial run could hide**

12. `wait-start` takes `--after` one second before start (`jarvis-deploy-lib.ps1:196`). Could an older `core_start` from a dying v1.1.7 process satisfy it? The tag filter should stop that, but check.
13. Could a leftover folder from an earlier failed run fool section 7.1, given that it compares against step 1's listing by hand? What if a second restore lands in the same second, giving the `-2` suffix at `jarvis_release.py:596-599`?
14. What does `restore_files` leave on a crash mid-swap, and does each P-03 path report it, or could the marker alone leave P-03 looking only like a failed start?
15. The drill harness is the builder's own code. Did it check what it claims? Read `p03_drill.py` and look for a check that could not fail. Runs 1 and 2 changed the harness: was any change a weakening?
16. The fingerprint covers named items, not all of `C:\Jarvis`. Was that adequate to CJ's condition 1, and does the handoff state the limit honestly?

**The rest of the document**

17. Does P-03 meet every item of Session B section 10.3?
18. Is precondition 8's stop right, given that CJ may pause a broken v1.1.7 on purpose? Should that case have its own branch?
19. Is anything in sections 10 and 7.3 in conflict? For example `jarvis resume` against "no change to switches".
20. Is the section 1 point 5 recommendation sound?
21. Section 12 says P-03 expires when "the next release is installed". v1.1.7 is itself the next release today, so read literally the playbook expires the moment it is needed. The builder reads it as "the release after v1.1.7" and did not change CJ's wording. Is that reading right, and should CJ reword it before signing?

## Known limits of this handoff

- No test suite, drill, installer or rollback was run in the session that wrote it.
- `C:\Jarvis` was not read in that session. Its facts come from the 1-6 read and the drill fingerprint, both dated 2026-11-04.

## Ready-to-paste Codex prompt

CJ: paste everything between the two lines into Codex.

---

TOOL: Codex   MODEL: Codex's current default GPT model (any non-Claude model; record the exact model name in the report)   EFFORT: high   MODE: AUDITOR, read-only

ROLE: Different-model review of recovery playbook P-03 under rule A8 and D69. Claude wrote and drilled it, so you must not be a Claude model. If you are, stop and say so.

START: Read `AGENTS.md` and `RESUME.md`. Confirm you are in `T:\010_AITOOLS\JARVIS-ENGINE` on the volume labeled exactly `AITOOLS`. Run `git pull --ff-only` and report HEAD.

IDENTITY CHECK, before anything else:
- `git rev-parse fac162f9dd3208f4a554ce6841857eb000cb560a:10_DOCS/RECOVERY_PLAYBOOK_P03_ROLLBACK_v116.md` must print `cecd0fdb49842c1db86610f48f273be120d80a4f`.
- `git rev-parse HEAD:10_DOCS/RECOVERY_PLAYBOOK_P03_ROLLBACK_v116.md` must print the same. If it differs, the playbook changed after this prompt: review HEAD's text and say so in the report.
- `git diff 2b4f0a8 HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` must be empty. If it is not, stop and report.

READ: `50_HANDOFF/HANDOFF_20261104_p03_for_review.md` first, then `10_DOCS/RECOVERY_PLAYBOOK_P03_ROLLBACK_v116.md`, `10_DOCS/P03_POST_CHECKS.py`, `50_HANDOFF/HANDOFF_20261104_p03_rollback_drill.md`, `50_HANDOFF/HANDOFF_20261104_installed_state_1-6.md`, and sections 10.2 and 10.3 of `10_DOCS/ARCHITECTURE_20261103/SESSION_B_PLAN_20261103.md`. Then check P-03's claims against the code it cites: `30_SCRIPTS/rollback-jarvis.ps1`, `jarvis-deploy-lib.ps1`, `jarvis_release.py`, `manager-recovery.py`, and in `20_SRC/jarvis_engine/` `backup_state.py`, `core.py`, `control.py`, `supervisor.py`, `cli.py`. If `70_LOGS/p03_drill.py`, `p03_drill.ps1` and the logs exist on this machine, check their SHA-256 against the drill handoff and read them. If they do not, say so.

TASK: Answer all 21 questions in the handoff, with file:line evidence. Look for anything else that could make P-03 unsafe, misleading or impossible to follow. Label every claim CONFIRMED, UNVERIFIED or HYPOTHESIS.

HARD LIMITS:
- Read-only. The one file you may write is `60_AUDIT/AUDIT_20261104_p03_review.md`.
- No access to `C:\Jarvis` of any kind, including reads.
- Do not run the installer, rollback scripts, the drill or the test suite.
- Do not create, move or delete any tag. Do not change `20_SRC`, `30_SCRIPTS`, `40_TESTS`, config or P-03 itself.
- No credentials, Credential Manager, DPAPI or secrets.
- Do not sign P-03 and do not decide roadmap 1-2 or D80: those are CJ's.

REPORT: `60_AUDIT/AUDIT_20261104_p03_review.md`, with these parts:
- `## 1. Verdict`, then one bold line: **READY**, **READY WITH MINOR FIXES** or **NEEDS CORRECTIONS**.
- `Audited HEAD:` with the full SHA, and the playbook blob you reviewed.
- The reviewer's tool and exact model name.
- Findings by severity (CRITICAL, HIGH, MEDIUM, LOW), each with location, what happens, what should happen, evidence, confidence and the smallest fix.
- Answers to the 21 questions, by number.
- What you could not check, and the exact test that would settle each item.

FINISH: Commit that one file with a clear message, push with a normal `git push`, and confirm the push. Touch nothing else. Then stop.

---
