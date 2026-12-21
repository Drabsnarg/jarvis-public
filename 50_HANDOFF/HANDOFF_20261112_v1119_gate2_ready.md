# HANDOFF 2026-11-12 — v1.1.19 preflight swapped, dry run clean, recovery playbooks fixed; at Gate 2

Builder: Claude Code (Opus 5.5). Auditor: Codex. No subagents were used; every check ran in the lead session.

## Outcome

v1.1.19 (tag 4c95682c on 1ada998) is ready for CJ's step 10. It is **NOT installed**. `C:\Jarvis` was read
but not written. The runbook says CJ runs Apply ("Agents never ... run Apply"), so this session stops here.

## What changed and why

| Commit | Change |
|---|---|
| 35e876a | `10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v1119.ps1` replaced with the Codex-reviewed content (blob d3acd65a; CJ approved). `_PROPOSED` file kept: no archive convention exists. |
| 84ead4b | P-10 and P-11: the final Check ran `$clone\10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1119.ps1`, which is not in the 1ada998 tree (exit -196608, so both guarded blocks would have refused). Now `$repo\...`. Stale NOT FOUND rows replaced; pins, rollback target v1.1.18 and manifest filled. Runbook step 7 prerequisite and the approval request filled. CJ chose "fix playbooks first" at Gate 2. |
| 6230f3c | `10_DOCS/RELEASE_v1119_STEP10.ps1`: the v1.1.7 10a/10b block adapted to v1.1.19 (the runbook told CJ to adapt it by hand). |

No change to 20_SRC, 30_SCRIPTS or 40_TESTS (`git diff 1ada998 HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` empty). The tag did not move.

## Evidence (CONFIRMED unless marked; logs in 70_LOGS, gitignored)

- Codex really ran the extra negative cases. In its session file
  `~/.codex/sessions/2026/11/12/rollout-2026-11-12T17-15-55-01a1d1d4-...jsonl` (line 85 call, line 88 output),
  each case was reported as a candidate: untracked .pyd, identical bytes at `20_SRC\other_native\`, .pyc,
  `__pycache__\probe.pyc`, .pyo and .pth; then `RESTORED=0`.
- Step 7: Clone exit 0 and Check exit 0 at 1ada998, PS 5.1, label AITOOLS, blob d3acd65a.
  `v1119_step7_preflight.txt` SHA-256 01DF29B5...0A5607.
- Clear and scan: 146 .pyc in 6 `__pycache__` cleared (script blob 65507dc3 = pin); ScanT OK, exit 0.
  `v1119_clear_scan_pre_dryrun.txt` SHA-256 D52153E4...AA03CA.
- Dry run: exit 0, `v1.1.19 qualifies (Tests: 1767; ...)`, `Found: current release v1.1.18`,
  `DRY RUN: nothing was changed`. `v1119_dry_run.txt` SHA-256 B5C12A2E...90E05E5.
- 8b/8c (read-only): current v1.1.18 VERIFIED, previous v1.1.17, v1.1.18 manifest A48F1332...55660D,
  schema `ok 41`, integrity ok, healthz 200, no failed marks, pause running, private access false/8766, no
  pre-v1.1.19 backup, `releases\v1.1.19` absent, latest `.jvbk` 2026-11-12 02:00.
  `v1119_preinstall_state.txt` SHA-256 11A340B8...FEB6E.
- Gmail and Calendar mutation gates: no source outside 40_TESTS assigns `_gmail_mutations_enabled` or
  `_calendar_mutations_enabled`. They read through `getattr(..., False)`, so they are OFF by construction.
- Fixed P-10 and P-11 Check line, run verbatim: exit 0 (`v1119_playbook_check_line.txt`).
- Step 10a script builder test with `-SkipDoctor`: `FINAL CHECK PASSED`, exit 0
  (`v1119_step10a_builder_test2.txt` SHA-256 D5B1C05C...DDDB5).
- v1.1.17 and v1.1.18 did NOT run the recovery-tools preflight. Both trees carry the same .pyd blob 6c73e366.
  The only preflights ever committed are the original, v118 and v1119, and none pins their trees. No
  30_SCRIPTS file calls the preflight. No 2026-11-10 or 2026-11-11 log mentions it. Any existing preflight
  would have stopped on the pins or the .pyd. This was HYPOTHESIS and is now CONFIRMED.
- Schema-42 fit of the state scripts: neither hard-codes a version; both read `MAX(version)` (read only).

## Rule broken this session

The first 10a test was meant to skip `jarvis doctor` (step 8d is CJ's). My edit adding `-SkipDoctor`
failed (a Python escape error), so doctor ran under the agent. It prints presence and status only (e.g.
"the backup key is stored"), not secret values (`v1119_step10a_builder_test.txt`). Fixed and re-tested.

## UNVERIFIED

- `RELEASE_v1119_STEP10.ps1 -Apply` path (gate shared with 10a; never run). The script itself is not
  independently reviewed.
- Install, D4 inside Apply, every step 11 check.
- `INSTALLED_STATE_CHECK_1-6.py` / `P03_POST_CHECKS.py` on a schema-42 database (test: run them after install).
- Test-restore of a `.jvbk` to scratch with the recovery key. Settling test: after install, restore the newest
  `.jvbk` into a scratch folder with the project's restore tooling and open the result's `schema`. This needs
  the key, and agents never read credentials, so it needs CJ's participation or a tool that uses the key
  without revealing it.

## Known issues (carry-forward)

- Intermittent `test_private_access_browser` (UNRESOLVED).
- Audit LOW 1 (backlog test temp dir) and LOW 2 (chat.send wording).
- `pilot.py:80,104,126` upward import.
- v1.1.20 = chat grounding / claims gate (not started).
- Leftover TEMP clones (harmless, mine): `jx-recovery-tools-afe8a62b506e`, `-afe30f76d38e`, plus the second
  10a test clone, and the two from the previous session.

## Next

CJ runs `RELEASE_v1119_STEP10.ps1` (step 10a, with doctor), confirms the password-manager key entry, signs
the request and P-10/P-11, then runs the same script with `-Apply` once. A builder session then runs step 11
and the post-install items (schema-42 state scripts, backup test-restore).
