# Handoff: P-08 draft 4 and P-09 draft 3 ready for CJ's signature — 2026-11-06

Builder: Claude Code (Opus 5.5), docs-only, from `60_AUDIT/AUDIT_20261106_v118_confirm2.md` (READY WITH MINOR FIXES, nothing above LOW) and CJ's decisions of 2026-11-06 20:02 EST.

**Superseded, 2026-11-06 20:26 EST:** D90 changed `40_TESTS`, so the blobs, the tools pin, the test count and the READY prompt below are replaced. Do not paste that prompt. See `HANDOFF_20261106_v118_d90.md`.

**Nothing is signed, tagged or installed.** `C:\Jarvis` was not accessed. No `-Apply`, rollback, restore, drill or suite ran. `20_SRC`, `30_SCRIPTS` and `40_TESTS` have no diff from `50da3ac`, checked after every commit.

**One decision did not match the PC: Developer Mode still reads ON.** See the first item under "For CJ".

## CJ's decisions, as applied

| # | Decision | Applied |
|---|---|---|
| 1 | Developer Mode off | **CJ's report recorded, and not confirmed by the PC.** See below. |
| 2 | Fix L1 | Done, `a0a62a4`. Section 3 of `HANDOFF_20261106_v118_confirm_fixes.md` gains the omitted launch paths and their parser-only results, and keeps the warning. Docs only. |
| 3 | P-08 acceptances | Recorded in sections 1, 12 and 14. |
| 4 | P-09 section 12 and section 1 | Section 12 is CJ's exact text and nothing else. Section 1's acceptance is recorded. |
| 5 | Sign-ready | Every approval field is filled except CJ's signature and date. Pins filled and checked. |
| 6 | READY prompt | Last section of this file. |
| 7 | Runbook | Known values filled. Tag, manifest, state and signed-blob placeholders stay. |

**Tools pin: `a938d64884d6af3af8305a0e198c65e25c32f3b0`**, the last code commit. Every pinned blob and both pinned trees match there. It is also the runbook's audited candidate commit.

## What CJ signs

SHA-256 is of the committed bytes, and each equals the working file.

| File | Git blob | SHA-256 |
|---|---|---|
| `10_DOCS/RECOVERY_PLAYBOOK_P08_ROLLBACK_v117.md` (draft 4) | `e1e16cead66c02f4aae4ec3ba51f707849266716` | `b9b68beccc9c88bd4aed87877edc9d6419fd743bde1ed7cd776ae912f77ffb14` |
| `10_DOCS/RECOVERY_PLAYBOOK_P09_FAILED_APPLY_v118.md` (draft 3) | `7b61cd0eec6f9e69b416db99ec0f996b106cdb4d` | `6336b37dfeca3ba7bf7f18318ae8bf2f69efc95a347b31ffc04c9369e06cdbf9` |

## For CJ

1. **Developer Mode reads ON.** You reported it off at 20:02. At 20:06 EST `AllowDevelopmentWithoutDevLicense` read `1`, and a non-elevated process created a file symlink, which needs Developer Mode or elevation. I did not change it. It does not affect the READY audit, which runs no suite. It does decide step 3a's skip count, so step 3a now reads it first.
2. **Signing changes the blobs,** as it did for P-03 and P-07: the title, status, signature and date change. So the table above is the text you sign, and the runbook's `<P08_BLOB>` and `<P09_BLOB>`, the signed files, stay placeholders until the signature is recorded. The runbook already carries the values above beside them.
3. **P-09's review is narrower than P-08's.** `AUDIT_20261106_v118.md` predates P-09 and does not review it. `_confirm` reviewed draft 1. `_confirm2` checked step 0 only. **No drill covers P-09.** Section 14 says so, rather than citing the drills as if they did.
4. **Section 12's exact text drops three P-09 sentences:** the readings of "installed and verified" (step 11 passed) and of "abandoned" (recorded in a handoff), and "It exists only for this install attempt." P-07 had them. Your wording already says "abandoned by CJ". Say if you want either reading back, which would change the blob.
5. **Expiry is relative in both playbooks: 91 days after CJ signs.** I suggest writing the actual dates when the signature is recorded.
6. **M1 can stop the install at D4,** which I added to the runbook. D4 is one full suite run with no retry. M1 failed 3 of the last 7 complete full runs. From reading the code, that stop comes before Jarvis is stopped, so v1.1.7 keeps running, but the approval is used up. M1 is now in Accepted defects, the risk statement and the step 10b stops. D4 also runs at the window's priority, not BelowNormal: the launch form covers suite launches, and Apply's launch is unchanged.
7. **Step 3a's skip count now depends on Developer Mode.** On: 1,495 passed, 15 skipped, CONFIRMED. Off: 1,492 passed, 18 skipped, which is computed. No full run has had it off since the count reached 1,510.
8. **Still open from `HANDOFF_20261106_v118_fixes.md` section 7, and not in this brief:** Reading 3, whether an unconfirmed stop in a tick should end the core's run, and the clear-and-scan authorization for v1.1.8, which step 3a needs.

## Files touched

`50_HANDOFF/HANDOFF_20261106_v118_confirm_fixes.md`, both playbooks, `10_DOCS/RELEASE_v118_INSTALL_RUNBOOK.md`, `RESUME.md`, this file. Signed P-03, P-07 and the v1.1.7 runbook have no diff from `e95b1ea`.

## How to check

```powershell
git diff 50da3ac HEAD -- 20_SRC 30_SCRIPTS 40_TESTS
git rev-parse HEAD:10_DOCS/RECOVERY_PLAYBOOK_P08_ROLLBACK_v117.md HEAD:10_DOCS/RECOVERY_PLAYBOOK_P09_FAILED_APPLY_v118.md
Get-FileHash 10_DOCS\RECOVERY_PLAYBOOK_P08_ROLLBACK_v117.md, 10_DOCS\RECOVERY_PLAYBOOK_P09_FAILED_APPLY_v118.md -Algorithm SHA256
```

## CONFIRMED, UNVERIFIED

**CONFIRMED, run this session:**

- L1's four files, parser only, in Windows PowerShell 5.1 started through `cmd`: `PROBLEMS: 0` under both module paths. Control: the gate file showed `MISSING Get-FileHash` under the mixed path. `70_LOGS/v118_ready_l1_probe.txt`, SHA-256 `d9271001d19a5cc060f97f58ce8b92c9bdea8b2bbaadc5e38e9eb3f058516d48`.
- `-Mode Clone` and `-Mode Check` at the tools pin: exit 0, with the helper and gate blobs matching. `hash-object` on the preflight gives the pinned blob.
- The mocked block check on the final playbook text: 25 of 25 in 5.1 and in 7, 19 blocks parsing. `70_LOGS/v118_ready_block_check.txt`, SHA-256 `fe0974bd433755f81629e4d6d0a09d551574d7229b4c1e305deb8ff10e04f948`. The harness is unchanged, SHA-256 `9687454c...`.
- The runbook's 14 blocks: 7 parse errors as filled, all from the release-step placeholders, and 0 with stand-in values, in both shells.
- `git diff a938d64 HEAD --name-only` stays inside the qualifier's doc paths, so its "code changed after the audit" check should pass. `qualify` itself needs a tag, so it did not run.

**UNVERIFIED, with the settling test:**

- Step 3a's 18-skip expectation: the step 3a run itself, with Developer Mode off.
- The four L1 files' runtime behaviour under a mixed path: functional tests of their real launch paths, separately authorized.
- All earlier limits stand: P-08 and P-09 on a real install, a real Start-menu window, the P-09 failure matrix, M1's cause. See `AUDIT_20261106_v118_confirm2.md` section 6.

## State left behind

`%TEMP%\jx-recovery-tools-111c7daec360` is my test clone of the pin. Real use makes a fresh one. `.aider*` files and `da` are untouched. Developer Mode reads ON.

## Next single action

CJ pastes the prompt below into Codex. Then, on a READY verdict, CJ signs P-08 and P-09. Owner: CJ.

## Codex READY prompt

```text
TOOL: Codex   MODEL: GPT-6   EFFORT: medium   ROLE: AUDITOR   MODE: read-only

You check one thing: whether the fix to LOW finding L1 of 60_AUDIT/AUDIT_20261106_v118_confirm2.md is correct
and introduces nothing new. Claude built it; you did not. Do NOT review P-08, P-09 or the v1.1.8 runbook: CJ's
sign-off rule covers those. Run NO test suite, because 20_SRC, 30_SCRIPTS and 40_TESTS are unchanged since your
audited HEAD, which task 1 verifies.

START
Read AGENTS.md and RESUME.md. Confirm the T: volume label is exactly AITOOLS and you are in
T:\010_AITOOLS\JARVIS-ENGINE. git pull --ff-only. Record HEAD.

LIMITS
Read-only. The ONLY file you write is 60_AUDIT/AUDIT_<YYYYMMDD>_v118_ready.md. Commit and push that one file.
Never force-push. Never access C:\Jarvis, run -Apply, any rollback or restore, or touch a tag or credential.

TASKS
1. Verify, by command, and quote the results:
   git diff --exit-code fa5b81b01bf3ac9b080fc27d7a24f825cee90d5d HEAD -- 20_SRC 30_SCRIPTS 40_TESTS
   git diff --exit-code fa5b81b01bf3ac9b080fc27d7a24f825cee90d5d HEAD -- 10_DOCS/P08_D8_GATE.ps1 10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v118.ps1 10_DOCS/RECOVERY_PLAYBOOK_P03_ROLLBACK_v116.md 10_DOCS/RECOVERY_PLAYBOOK_P07_FAILED_APPLY.md 10_DOCS/RELEASE_v117_INSTALL_RUNBOOK.md
   git log -1 --format=%H -- 20_SRC 30_SCRIPTS 40_TESTS      (expected a938d64884d6af3af8305a0e198c65e25c32f3b0)
   git diff --name-only a938d64884d6af3af8305a0e198c65e25c32f3b0 HEAD      (only 10_DOCS/, 50_HANDOFF/, 60_AUDIT/, 70_LOGS/, RESUME.md)
2. L1: read section 3 of 50_HANDOFF/HANDOFF_20261106_v118_confirm_fixes.md. Every launch path your finding
   named is present and correct, the parser-only results are stated, and the warning that name resolution does
   not prove real execution is kept. 70_LOGS/v118_ready_l1_probe.txt matches its SHA-256 in that section.
3. Nothing new: git diff fa5b81b01bf3ac9b080fc27d7a24f825cee90d5d HEAD -- 50_HANDOFF/HANDOFF_20261106_v118_confirm_fixes.md
   shows only this fix.

REPORT
Rank any finding CRITICAL, HIGH, MEDIUM, LOW. Label claims CONFIRMED, UNVERIFIED or HYPOTHESIS. Name your model
as far as you can attest it. The report must start with this structure, because jarvis_release.py parses it:

## 1. Verdict

**<ONE OF: READY / READY WITH MINOR FIXES / NEEDS CORRECTIONS / NOT READY>**

Audited HEAD: a938d64884d6af3af8305a0e198c65e25c32f3b0

That SHA is the last code commit, which your confirm2 tests covered. Say so in the report, and say which later
HEAD you checked the docs at. The qualifier accepts only the exact verdict READY. Give the verdict the evidence
supports, not the one that qualifies.

Commit and push that one file, confirm the push, and stop.
```
