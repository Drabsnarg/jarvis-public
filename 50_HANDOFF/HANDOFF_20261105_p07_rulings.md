# Handoff: CJ's rulings applied, P-03 draft 5, P-07 draft 2 — 2026-11-05

**Pin and blobs superseded on 2026-11-05 by `50_HANDOFF/HANDOFF_20261105_n1-n8_fixes.md`: tool pin `b11a4a75` became `8daf384`. The values below stay as the record of what was reviewed then. Its Codex prompt is superseded too.**

Builder: Claude Code (Opus 5.5), docs-only, from CJ's four rulings of 2026-11-05, given after `50_HANDOFF/HANDOFF_20261105_p03_p05_revision.md`. That handoff stays the record of the audit findings and how they were resolved. **Its Codex prompt is superseded by the one below.**

No installer, rollback, drill or suite ran. `C:\Jarvis` was not accessed. No tag was made. Codex was not invoked. **No real T: cache was cleared:** T: still holds all 104 `.pyc` files. `git diff 2b4f0a8 HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` was empty after every commit.

## Each ruling and what was done

| # | CJ's ruling | Done | Where |
|---|---|---|---|
| 1 | Clear `__pycache__` under `20_SRC` and `30_SCRIPTS` only, then scan, right before steps 3a, 6 and 10, as a runbook step. Keep 3a under the same gate. | New clear-and-scan step. Step 10 has it inside the gated block, so Apply cannot run if clearing fails. | Runbook "Clear and scan", steps 2d, 3a, 6, 10; `10_DOCS/RECOVERY_CLEAR_T_CACHES.ps1` |
| 2 | Rename to P-06, keep Session B's numbering | **Now P-07: see below.** File renamed. Session B unchanged. | `10_DOCS/RECOVERY_PLAYBOOK_P07_FAILED_APPLY.md` |
| 3 | Expiry | CJ's terms, in section 12 | P-07 section 12 |
| 4 | Uncovered case means stop, take no pre-approved action, and report. Ask Codex about widening P-03's trigger. | Stated in both playbooks and the runbook. Codex task 8 below. | P-07 sections 1, 3, 3.1, 8; P-03 section 3; runbook step 10 |

## Why P-07, not P-06

Both parts of ruling 2 could not hold: Session B line 806 gives P-06 to "revoke all agent grants". I asked before changing anything, and CJ chose P-07, the next free number. Session B stays as it is.

## Decisions I made

| Item | Choice | Why |
|---|---|---|
| Clearing as a new script, not pasted text | `RECOVERY_CLEAR_T_CACHES.ps1`, gated by its blob | It runs in three places, one inside the Apply gate, so one tested copy is safer. |
| A new file, not a new preflight mode | The preflight is unchanged | Changing it would move pin `b11a4a7` and every blob that depends on it. The T: clearing script is not part of that pin, and no clone step uses it. |
| What it refuses | Anything but plain `.pyc` in a `__pycache__`, any reparse point in the trees, any tracked file in a cache, any drive but AITOOLS | CJ's authorization covers rebuilt caches only. |
| Loose candidates (`.pyc` outside a cache, `.pyd`, `.pth`, stray `.py`) | Left for the scan to stop on | Outside the ruling. They still need a separate CJ authorization. |
| Draft numbers | P-03 draft 5, P-07 draft 2 | Their blobs changed, and one draft number should mean one blob. P-03's only changes are the P-07 name and the uncovered-case rule. |
| Comments in pinned files | Left saying P-05 | The preflight's header and `P03_POST_CHECKS.py:4` name the old ID, and the second names the old file. Comments only. Fixing them would move the pin. Disclosed in P-07 section 2. |
| The scan's stop message | Left saying clearing needs a separate authorization | It is pinned text. After clear and scan it is still true of whatever remains. The runbook says so. |
| "Installed and verified", "abandoned" in the expiry | Read as "runbook step 11 passed" and "CJ said so, recorded in a handoff" | CJ gave the terms, not the tests. Marked in P-07 section 12 for CJ to correct. |

## Worth knowing

- **All 109 candidates fall inside CJ's scope.** They are the 104 `.pyc` and 5 folders under `20_SRC` and `30_SCRIPTS`. No `.pyc` sits outside a cache in those trees (CONFIRMED by `find`).
- **Other caches exist and stay.** `40_TESTS` holds 153 entries and `70_LOGS` 63, including an old `audit_phase0_pycache` folder. The scan does not cover either, and the ruling does not clear them.
- **If clearing fails part-way** (a locked file), some caches are gone. That is harmless, but the runbook says stop and report.

## Files and SHA-256

Measured on the committed LF content with `git show`.

| File | Git blob | SHA-256 |
|---|---|---|
| `10_DOCS/RECOVERY_PLAYBOOK_P03_ROLLBACK_v116.md` (draft 5) | `c58af5923f0fd282cf86f75de5c297ae46a3e865` | `3c2428e0fc969facc268fbbed85205902790fcb3fd8fc2089c9b69d73713a2b4` |
| `10_DOCS/RECOVERY_PLAYBOOK_P07_FAILED_APPLY.md` (draft 2) | `bdd30e3865e18cddb8caadd7b83255b5453c9b50` | `ea38732f75ea26fc21e4afcb18d749913541dbff41b0c748edf1785b822c7444` |
| `10_DOCS/RELEASE_v117_INSTALL_RUNBOOK.md` | `d7a761907222579c6324286fecce921355cfa5a2` | `cb8a094d204c4052e7aa73e5e77992f27f6608e196be44811ad00166d97823e0` |
| `10_DOCS/RECOVERY_CLEAR_T_CACHES.ps1` | `1d4d00d21a11b9bd0a462c502689c91b7d6ddee5` | `ddb92e86b160e17c25ae4a245981a128e820b49647c6d3b3ed19efc456883fc3` |

The four helpers at pin `b11a4a75c6d78205323ac3266cee905781aeea16` are unchanged, with the blobs in the earlier handoff.

Test harness, gitignored, in `70_LOGS/p03d4_test`: `test_clear.ps1` SHA-256 `7dc9f29ff9b4f95b8a38ca6ebd84e87aeaf9067856efb548c23f90f31185def0`, and its output `clear_test.txt` SHA-256 `da578f13f7592d9dc1c4bc22c2de568b53e671ec32850aa0ffc1f66f7534a55f`. P-05 draft 1 is in git history at `0649b62`, with a working copy at `P05_draft1_superseded.md`.

## Commits

| Commit | What |
|---|---|
| `5066c6c` | Clearing script |
| `f924cd7` | P-03 draft 5 |
| `6520481` | P-07 draft 2, and removal of the P-05 file |
| `e554fed` | Runbook |
| The commit holding this file | This handoff, the banner on the earlier one, and `RESUME.md` |

## How to test

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File 10_DOCS\RECOVERY_CLEAR_T_CACHES.ps1 -ListOnly
powershell -NoProfile -ExecutionPolicy Bypass -File 70_LOGS\p03d4_test\test_clear.ps1
```

The first changes nothing. The second writes only under `70_LOGS\p03d4_test`.

## CONFIRMED vs UNVERIFIED

**CONFIRMED:**

- `test_clear.ps1`: **31 of 31** on scratch repos under `70_LOGS`. It clears only the two trees, leaves `40_TESTS` and the sources alone, and leaves `git status` clean. It stops with nothing deleted on a foreign file, a nested folder, a tracked cache or a junction, including one named `__pycache__`, and a junction's target stays intact. It stops on the wrong drive, a non-top-level path and a non-checkout.
- On a clone of the pinned commit: the real `-Mode ScanT` stops, the script clears, the scan passes. A planted `.pth` is left in place and the scan stops on it.
- `-ListOnly` on the real T:: 104 files in 5 folders, nothing changed. A find afterwards still shows 104.
- All 25 PowerShell blocks in the three documents parse, 0 errors. `collect.parse_resume` still reads every `RESUME.md` field.

**UNVERIFIED, and the check that settles each:**

| Item | Settled by |
|---|---|
| A real clearing of T: | Step 3a, the first time it runs |
| The step 10 block with the clearing in it | It parses. Its logic has not run. A disposable drill settles it. |
| All UNVERIFIED items in the earlier handoff | As listed there |

## Known limits

- The race between the scan and the installer's imports remains. Only the exclusive window covers it.
- The clearing script is pinned by blob in the runbook. If it changes, the runbook's three references must change too.

## CJ's next actions, one at a time

1. **Paste the Codex prompt below into Codex.** Expected: `60_AUDIT/AUDIT_20261105_p03_p07_recheck.md` is pushed with a verdict. Send back the verdict.
2. After that, rule on P-03's trigger for the D8 case, then sign P-03 and P-07 once the re-check allows it.

## Ready-to-paste Codex prompt

CJ: paste everything between the two lines into Codex.

---

TOOL: Codex   MODEL: Codex's current default GPT model (any non-Claude model; record the exact model name in the report)   EFFORT: high   MODE: AUDITOR, read-only

ROLE: Different-model re-check of recovery playbook P-03 draft 5, and first review of P-07 draft 2 (named P-05 in draft 1), under rule A8 and D69. Claude wrote both, so you must not be a Claude model. If you are, stop and say so.

START: Read `AGENTS.md` and `RESUME.md`. Confirm you are in `T:\010_AITOOLS\JARVIS-ENGINE` on the volume labeled exactly `AITOOLS`. Run `git pull --ff-only` and report HEAD.

IDENTITY CHECK, before anything else:
- `git rev-parse HEAD:10_DOCS/RECOVERY_PLAYBOOK_P03_ROLLBACK_v116.md` must print `c58af5923f0fd282cf86f75de5c297ae46a3e865`.
- `git rev-parse HEAD:10_DOCS/RECOVERY_PLAYBOOK_P07_FAILED_APPLY.md` must print `bdd30e3865e18cddb8caadd7b83255b5453c9b50`.
- `git rev-parse HEAD:10_DOCS/RELEASE_v117_INSTALL_RUNBOOK.md` must print `d7a761907222579c6324286fecce921355cfa5a2`.
- `git rev-parse HEAD:10_DOCS/RECOVERY_CLEAR_T_CACHES.ps1` must print `1d4d00d21a11b9bd0a462c502689c91b7d6ddee5`.
- `git rev-parse b11a4a75c6d78205323ac3266cee905781aeea16:10_DOCS/RECOVERY_TOOLS_PREFLIGHT.ps1` must print `0bf835bc377b26d27637deb4669f580901111c27`, and `git diff b11a4a75c6d78205323ac3266cee905781aeea16 HEAD -- 10_DOCS/P03_POST_CHECKS.py 10_DOCS/P03_RESTORED_STATE_REPORT.py 10_DOCS/INSTALLED_STATE_CHECK_1-6.py 10_DOCS/RECOVERY_TOOLS_PREFLIGHT.ps1` must be empty.
- `git diff 2b4f0a8 HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` must be empty. If it is not, stop and report.
If a blob differs, review HEAD's text and say so in the report.

READ: `50_HANDOFF/HANDOFF_20261105_p07_rulings.md` first, then `50_HANDOFF/HANDOFF_20261105_p03_p05_revision.md` (ignore its superseded prompt), `60_AUDIT/AUDIT_20261104_p03_review.md`, both playbooks, `10_DOCS/RELEASE_v117_INSTALL_RUNBOOK.md`, the four helpers above and `10_DOCS/RECOVERY_CLEAR_T_CACHES.ps1`. Check their claims against the code they cite, in `30_SCRIPTS/` and `20_SRC/jarvis_engine/`. If `70_LOGS/p03d4_test/` exists, read `test_preflight.ps1`, `mk_synth.py`, `preflight_test.txt`, `test_clear.ps1` and `clear_test.txt`, and check the SHA-256 values in the two handoffs. If it does not, say so.

TASK:
1. For each of H1, H2, M1, M2, M3, M4, M5 and M6, say RESOLVED, PARTLY RESOLVED or NOT RESOLVED, with file:line evidence. Also check the answers to Q8, Q18 and Q19, and the earlier handoff's four refinements.
2. H2: is the reading correct that `rollback-jarvis.ps1`, `jarvis-deploy-lib.ps1`'s rollback path, `jarvis_release.py` and `manager-recovery.py` work off T:, and that `install-jarvis.ps1` cannot? Can any listed import candidate, or any other executable input, still reach a recovery tool? Does `-Mode Clone` hold up against what it claims? Is the runbook's classification of every tool right and complete?
3. H1: does `P03_RESTORED_STATE_REPORT.py` cover every category CJ named? Can it miss a hazard, misreport one as safe, leak a secret or setting value, or change a retained file? Is it correct that nothing in P-03 still permits or implies a resume?
4. M3: can the P-03 step 3 block or the runbook step 10 block pass while the target has changed, or run the mutation after a failed check? Is the residual race stated honestly?
5. First review of P-07: is each row of section 3.1 right against the code, including the "No" rows? Does it meet Session B section 10.3? Is anything in it unsafe, misleading or impossible to follow? Is its scope limited to CJ's: start the existing task and verify rows 1-11?
6. Say whether P-03's section 12 wording or P-07's section 12 wording, read as written, could expire a playbook before it is needed. Do not reinterpret CJ's wording: report only. Say whether P-07's two marked readings are sound.
7. Review the clear-and-scan step and `RECOVERY_CLEAR_T_CACHES.ps1`. Can it delete anything outside `__pycache__` under `20_SRC` and `30_SCRIPTS`, or anything that is not a rebuilt cache? Can a failed clearing or a failed scan still let step 3a, 6 or 10 go on? Can a cache appear between the scan and the installer's imports, other than the race already disclosed? Is leaving `40_TESTS` and `70_LOGS` outside the scan safe for the T: tools?
8. **CJ's question: should P-03's trigger be widened to cover a D8 failure that leaves `current` on v1.1.7?** See P-07 section 3.1, the put-back failed row. P-03's trigger requires that the installer reported success, and today this case is uncovered: stop and report. Give a recommendation with evidence. Would `rollback-jarvis.ps1` behave correctly from that state, given that v1.1.7 never started, the backup pair is complete, `history.json` gained no v1.1.7 row and `current` may be v1.1.7 or unknown? Would P-03's preconditions and predicates still hold, or what would have to change? Do not edit P-03. The decision is CJ's.
9. Look for anything else that could make either playbook or the runbook unsafe. Label every claim CONFIRMED, UNVERIFIED or HYPOTHESIS.

HARD LIMITS:
- Read-only. The one file you may write is `60_AUDIT/AUDIT_20261105_p03_p07_recheck.md`.
- No access to `C:\Jarvis` of any kind, including reads.
- Do not run the installer, rollback scripts, the drill or the test suite. Do not run `RECOVERY_TOOLS_PREFLIGHT.ps1 -Mode Clone`, which writes to C:. `-Mode ScanT` is read-only and allowed.
- Do not run `RECOVERY_CLEAR_T_CACHES.ps1` without `-ListOnly`.
- Do not clear, delete or change any cache or file. Do not create, move or delete any tag. Do not change `20_SRC`, `30_SCRIPTS`, `40_TESTS`, config, helpers or either playbook.
- No credentials, Credential Manager, DPAPI or secrets.
- Do not sign either playbook. P-07's ID and both expiries are CJ's and settled: report problems, but do not rule on them.

REPORT: `60_AUDIT/AUDIT_20261105_p03_p07_recheck.md`, with these parts:
- `## 1. Verdict`, then one bold line: **READY**, **READY WITH MINOR FIXES** or **NEEDS CORRECTIONS**. Give a separate plain line for each of P-03 and P-07.
- `Audited HEAD:` with the full SHA, and the blobs you reviewed.
- The reviewer's tool and exact model name.
- A status table for H1, H2 and M1 to M6.
- New findings by severity (CRITICAL, HIGH, MEDIUM, LOW), each with location, what happens, what should happen, evidence, confidence and the smallest fix.
- Answers to tasks 2 to 9, by number.
- What you could not check, and the exact test that would settle each item.

FINISH: Commit that one file with a clear message, push with a normal `git push`, and confirm the push. Touch nothing else. Then stop.

---
