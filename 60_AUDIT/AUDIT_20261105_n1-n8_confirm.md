# Targeted confirmation: N1 to N8

## 1. Verdict

**READY WITH MINOR FIXES**

P-03: READY for the targeted N1-N8 confirmation (CONFIRMED by inspection); live operation remains UNVERIFIED.

P-07: READY for the targeted N1-N8 confirmation (CONFIRMED by inspection); real task behavior remains UNVERIFIED.

Runbook: READY WITH MINOR FIXES (CONFIRMED): the approval-order fix works as written, with one new LOW overstatement about which checks repeat.

**CONFIRMED:** All eight findings are resolved against CJ's decisions recorded in `50_HANDOFF/HANDOFF_20261105_n1-n8_fixes.md`. This is a targeted confirmation under A8/D69, not a release re-audit, signature, or authorization to install, recover, clear caches, or widen D8 coverage.

Audited HEAD: `38f73dfe532201b0e5f57874e163c95bb819307f`.

Reviewer tool: **Codex**. Exact model name available in session instructions: **GPT-6**, OpenAI, non-Claude. Requested effort: high. **UNVERIFIED:** A more specific runtime model SKU/deployment identifier is not exposed and cannot honestly be recorded as known. No subagent was used. **CONFIRMED:** The handoff identifies the builder as Claude Code (Opus 5.5).

**CONFIRMED:** Read `RESUME.md`, `AGENTS.md`, the specified newest handoff, the original N1-N8 findings, and the changed document/helper text. Working directory is `T:\010_AITOOLS\JARVIS-ENGINE`; `Get-Volume -DriveLetter T` returned exactly `AITOOLS`. File access, command execution, and GitHub network access worked. `git pull --ff-only` returned `Already up to date.` Initial index was empty; existing untracked Aider artifacts and `da` were left alone.

Confidence vocabulary: **CONFIRMED** means exact text/code inspection or an explicitly stated command performed in this session. **UNVERIFIED** means not independently exercised here. **HYPOTHESIS** would mean a conditional scenario, not an observed incident. All references below are relative to the project at Audited HEAD unless a revision is stated.

## 2. Identity checks

**CONFIRMED:** Every requested `git rev-parse` result matched. No replacement HEAD text needed review.

| Revision | File under `10_DOCS/` | Actual blob, matching expected |
|---|---|---|
| HEAD | `RECOVERY_PLAYBOOK_P03_ROLLBACK_v116.md` | `28925ef18de4ea860bf5fd358d3127dc816dfcc7` |
| HEAD | `RECOVERY_PLAYBOOK_P07_FAILED_APPLY.md` | `3d6c5f94bc391a401e52238cc677021153622349` |
| HEAD | `RELEASE_v117_INSTALL_RUNBOOK.md` | `95292151b6f669665ef3e76847792f108cd53024` |
| HEAD | `NEXT_CANDIDATE_PLAN_v118.md` | `937bb2138c72ec560db4b4e4b967b290eb7d2d7e` |
| Tool pin | `RECOVERY_TOOLS_PREFLIGHT.ps1` | `178d0465968d00e684d8bdcf8dc5e219b013c73c` |
| Tool pin | `RECOVERY_CLEAR_T_CACHES.ps1` | `65507dc39b6fe6cae1a76c31d43329ede7196adc` |
| Tool pin | `P03_POST_CHECKS.py` | `0c4e593eacb84b5d5d8b4a941dff631c219e48a4` |
| Tool pin | `P03_RESTORED_STATE_REPORT.py` | `8fb478690e42549010225595431ba70573e9cb32` |
| Tool pin | `INSTALLED_STATE_CHECK_1-6.py` | `0d64fbc609b8e571289ebec4c1a0a40afa0bf72f` |

**CONFIRMED:** Tool pin is `8daf384a406aeec843483c0bde1ce001f8a5cdc4`. Its diff to HEAD for all five specified helpers was empty. `git diff 2b4f0a8 HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` was empty. The specified old-pin `git grep -E` search found nothing in `10_DOCS`. Reviewed the eight changed files shown by `git diff 98ee0cc HEAD -- 10_DOCS`.

## 3. N1-N8 status

Abbreviations: P-03 and P-07 are the playbook paths in section 2; runbook is `10_DOCS/RELEASE_v117_INSTALL_RUNBOOK.md`. Each row is **CONFIRMED by exact inspection**, supported by the retained evidence described in section 5; it does not claim an independent destructive or live test.

| Finding | Status | File:line evidence and result |
|---|---|---|
| N1 | RESOLVED | `10_DOCS/RECOVERY_CLEAR_T_CACHES.ps1:52-88,122-150,153-186`: checks repo ancestors and both tree roots before planning; requires cache names mapping to tracked source; rejects unexpected entries before deletion; repeats containment/reparse checks per deletion and reports partial deletion count. Runbook:72-77 discloses name-only provenance and residual race. |
| N2 | RESOLVED | `10_DOCS/P03_RESTORED_STATE_REPORT.py:60-64,283-293,303-363,379-390`: section exceptions and schedule/backup gaps feed available/partial/unavailable; successful exit requires available evidence and unchanged retained files. P-03:295-305,375 requires nonzero exit to stop and stay paused, and explains same-count limitations. No completeness or resume authority is inferred. |
| N3 | RESOLVED | P-07:97,148-172: final query uses `-ErrorAction Stop`, catches failure, requires exactly one task object in `Ready`; start also uses terminating error handling, and failure cannot reach `wait-start`. `30_SCRIPTS/jarvis-deploy-lib.ps1:311-322` stops without disabling the task, consistent with accepting Ready only. |
| N4 | RESOLVED | `10_DOCS/RECOVERY_TOOLS_PREFLIGHT.ps1:158-165,179-184,206-209`: marker/plain/empty hooks-folder checks precede both Git commands; both explicitly override `core.hooksPath`; Check repeats the folder check. P-03:69-72,85 and helper:13-15 disclose Git/filter trust as CJ accepted. |
| N5 | RESOLVED | Runbook:349-380 separates read-only 10a from approval; :382-404 repeats the automatic gate before one Apply; :612-618 points the approval checklist to 10a. The original circular approval order is removed. New wording issue C1 below does not undo that fix. |
| N6 | RESOLVED | P-07:73,242,255 allows companion/work artifacts according to failure point, requires listing and retention, and forbids using them as recovery input. `30_SCRIPTS/manager-recovery.py:32-36` confirms bundle rename precedes work-folder removal, so a failed operation can leave a complete companion. |
| N7 | RESOLVED | P-03:440-442 and P-07:270-274 add the distinct next review date 2027-01-04, without changing CJ's expiry wording. No ruling on either date is made here. |
| N8 | RESOLVED | P-03:120 and P-07:101 limit the health restriction to dashboard/ancestors, keep reporting every restriction, and authorize no resume. `20_SRC/jarvis_engine/core.py:174-179,232-248`, `control.py:80-84`, `supervisor.py:73-79`, and `20_SRC/jarvis_gui/server.py:260-261` support the distinction from unrelated pauses. The handoff explicitly discloses that failed marks themselves are not inherited; CJ's conservative ancestor wording is retained as directed. |

**CONFIRMED, D8 consistency:** P-03:30,101; P-07:19,62,76; runbook:441 all retain the uncovered case for D8 leaving current on v1.1.7 or unknown: stop, no pre-approved action, report. `10_DOCS/NEXT_CANDIDATE_PLAN_v118.md:43,127-134` contains item 9, expected current/target checks before stopping, and the specified D8 acceptance drill. It expressly excludes this code change from v1.1.7. This confirms the ruling's recording, without approving or widening it.

## 4. New issues only

### C1 — LOW — Step 10b overstates which 10a checks it repeats

- **Location:** `10_DOCS/RELEASE_v117_INSTALL_RUNBOOK.md:365,386,389-404,618`.
- **What happens (CONFIRMED):** New text says 10b repeats every 10a check. The automatic gates and seven reads match, but 10a additionally runs `INSTALLED_STATE_CHECK_1-6.py` at :365; 10b does not repeat that read. The broad statement at :618 has the same ambiguity.
- **What should happen:** Describe the automatic recheck precisely and identify the 1-6 output as the separate 10a evidence CJ reviews.
- **Evidence/confidence:** **CONFIRMED** by direct comparison of both blocks and `git diff 98ee0cc HEAD`. The retained block harness compares the gate and seven selected reads; it does not establish that every 10a operation repeats. This is a documentation overstatement, not evidence of an observed unsafe install. Manual row review remains required at :374-375 and :615.
- **Smallest fix:** Change :386 to say it repeats 10a's automatic gate, and clarify at :618 that the 1-6 state read remains 10a's approval evidence. No installer/helper change or new policy is needed.

**CONFIRMED:** No other new issue was identified in the scoped changes. Known observations explicitly excluded by the handoff were not reopened.

## 5. What was verified

**CONFIRMED:** `70_LOGS/p03d4_test/n18/` exists. Read the four harness groups, shared helper and four outputs without executing them. All eleven supplied evidence SHA-256 values match: `jx_common.ps1`, `test_clear2.ps1`, `clear2.txt`, `test_preflight2.ps1`, `preflight2.txt`, `test_report2.py`, `run_report2.ps1`, `report2.txt`, `test_blocks.ps1`, `blocks.txt`, and `patch_docs.py`. Independently hashed committed bytes with `git cat-file blob` and working bytes for all nine document/helper SHA-256 entries; all match the handoff.

**CONFIRMED as retained records, execution UNVERIFIED independently:** Outputs record 110/110 clearer checks, 44/44 preflight checks, 114 report checks plus one wrapper clone check (115 total), and 69/69 block checks. Recorded parsing is 26 blocks with zero errors on Windows PowerShell 5.1.26100.9711. Harness inspection confirms root/ancestor junction tests, orphan/misnamed caches, post-plan substitutions, hook positive controls, missing/partial report inputs, and mocked task/start failures. Their positive controls exercise the previous defects. These are builder records, not auditor reruns or proof of real host behavior.

**CONFIRMED independently this session:** Ran only the permitted clearer `-ListOnly`: 104 files in five folders, ending `WOULD CLEAR ... Nothing was changed.` Parsed all 26 document PowerShell blocks in memory with zero errors on the command host's PowerShell 7.6.9; parsing executes no block. No installer, rollback, drill, test suite, harness, Clone mode, actual clearing, task control, or C:\Jarvis access occurred. No credentials, secret stores, or archive were accessed. The only authored file is this report.

## 6. What could not be checked

All rows are **UNVERIFIED** and remain outside this session's authorized execution. The following tests would settle them; none is requested or authorized by this report.

| Unverified item | Exact settling test |
|---|---|
| Independent reproduction of retained results | Under separate write authorization, rerun the four exact pinned commands in the handoff's How to test section and retain their exit codes/output. |
| Real C: tools-clone setup and executable Git environment | In an authorized session, run the pinned preflight Clone with the full tool-pin commit in an allowed C: TEMP, then Check; require an exact clone, empty marker-checked no-hooks folder, exit 0, and the documented trusted Git/filter assumptions. |
| Actual T: deletion and file-symlink rejection | During the authorized step 3a, clear then ScanT and require the expected clear count and zero candidates. Separately, with Developer Mode on a disposable root, replace a cache file with a file symlink; require refusal and an unchanged external canary. No real clearing occurred here. |
| Real P-07 task/failure behavior and host 10a/10b behavior | On an authorized disposable task/root, force the covered D6/D7/D8 failures and each final query/start failure; require the documented inventory and no unintended start/wait. Exercise 10a/10b under authorized conditions, verify 10a cannot Apply or clear, inspect every required state row before signing, and require failed gates to prevent Apply. |
| Real restored-state report and paused-sibling health | On representative authorized retained data, run the pinned report with the recorded paths, require correct comparison/gaps/exit and unchanged retained hashes. On a disposable engine, pause an unrelated sibling and verify dashboard health while all restrictions remain recorded; dashboard pause must prevent its startup. |
| More specific reviewer model identity | Obtain the runtime deployment/model identifier from an authoritative session metadata source; this session exposes GPT-6 only. No identifier was invented. |

**CONFIRMED:** CJ's signatures, expiry choices, review date, playbook IDs and D8 decision were left unchanged. This report completes only the targeted review.
