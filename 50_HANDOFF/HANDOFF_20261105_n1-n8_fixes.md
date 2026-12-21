# Handoff: findings N1 to N8 resolved, P-03 draft 6, P-07 draft 3, new tool pin — 2026-11-05

Builder: Claude Code (Opus 5.5), docs-only, from `60_AUDIT/AUDIT_20261105_p03_p07_recheck.md` (verdict NEEDS CORRECTIONS) and CJ's decisions of 2026-11-05. **Its Codex prompt replaces the one in `HANDOFF_20261105_p07_rulings.md`.**

`C:\Jarvis` was not accessed. No installer, rollback, drill or suite ran. No tag was made. Codex was not invoked. **No real T: cache was cleared:** T: still holds 104 `.pyc` files in 5 folders (CONFIRMED by counting at the end). `git diff 2b4f0a8 HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` was empty after every commit.

## New pin

| | Old | New |
|---|---|---|
| Tool pin commit | `b11a4a75c6d78205323ac3266cee905781aeea16` | `8daf384a406aeec843483c0bde1ce001f8a5cdc4` |
| `RECOVERY_TOOLS_PREFLIGHT.ps1` | `0bf835bc377b26d27637deb4669f580901111c27` | `178d0465968d00e684d8bdcf8dc5e219b013c73c` |
| `RECOVERY_CLEAR_T_CACHES.ps1` | `1d4d00d21a11b9bd0a462c502689c91b7d6ddee5` | `65507dc39b6fe6cae1a76c31d43329ede7196adc` |
| `P03_POST_CHECKS.py` | `dc14d79caf078e9d503090243470b1f5451e7f64` | `0c4e593eacb84b5d5d8b4a941dff631c219e48a4` |
| `P03_RESTORED_STATE_REPORT.py` | `dc57916e19c7652d0ee7f5cb6b3cbf923065a2ff` | `8fb478690e42549010225595431ba70573e9cb32` |
| `INSTALLED_STATE_CHECK_1-6.py` | `0d64fbc609b8e571289ebec4c1a0a40afa0bf72f` | Unchanged |

The `30_SCRIPTS` tree `0442d368ae7654a232845df26a90fa26c42484ee` and `20_SRC` tree `2a5cceb7f5f23531e931719346dd3a83f1ad87d7` are unchanged. P-03, P-07 and the runbook all carry the new values, and `git grep` finds none of the old ones in `10_DOCS`. The two earlier handoffs keep their old values as history, each with a banner pointing here.

## Each finding and how it was resolved

I re-checked every cited file:line first. **I disagree with no finding.** Two carry a note, marked below.

| # | Sev | Resolution | Where |
|---|---|---|---|
| N1 | HIGH | Every path component from the drive root through the repo is checked as a plain folder, then both tree roots, before any plan is built. The plan accepts only files whose names map to a tracked `.py` in the folder's parent. Anything else stops with nothing deleted. Containment is re-checked before each deletion, and a mid-run stop says how many files went. The limit, that the rule reads names and not contents, is stated. | `RECOVERY_CLEAR_T_CACHES.ps1:52,65,80,91,122,138,153,170`; runbook:72-75 |
| N2 | MEDIUM | `comparison` is now `available`, `partial` or `unavailable`, with `comparison_gaps`, `backup_db` and `comparison_limits`. Exit 0 only for `available` with retained files unchanged. Any failure inside a section is caught, so the report still prints. P-03 treats a nonzero exit as stop, stay paused, report, and documents the same-count limit. | `P03_RESTORED_STATE_REPORT.py:60,283,303,311,317,321,390`; P-03:295-303, section 8 |
| N3 | MEDIUM | One task object is read with `-ErrorAction Stop` in try/catch, and only `Ready` allows the start. `Start-ScheduledTask` has `-ErrorAction Stop`, and a failed start never reaches `wait-start`. | P-07:97,148,155-171 |
| N4 | MEDIUM | `core.hooksPath` points at an empty, marker-checked `no-hooks` folder for both the clone and the checkout. The folder is re-checked before each, and again in `-Mode Check`. Git and its filters are disclosed as trusted inputs. | `RECOVERY_TOOLS_PREFLIGHT.ps1:13,158,180,183,208`; P-03:69,72,85 |
| N5 | MEDIUM | Step 10 is now 10a (read-only, what CJ signs against) and 10b (the same gate, then Apply). The approval checklist points at 10a. The exclusive-window and single-use rules are unchanged. | Runbook:105,349-391,555,612 |
| N6 | LOW | The row now says the companion zip and work folder depend on where the snapshot failed: list and keep them, and never use them as a recovery input. | P-07:73, sections 9 and 10 |
| N7 | LOW | `**Next review date:** 2027-01-04` added to both. Expiries unchanged. | P-03:442; P-07:274 |
| N8 | MEDIUM | The health statement is limited to the `dashboard` node and its ancestors. Every restriction is still reported, and neither row authorizes a resume. **Note below.** | P-03:120; P-07:101 |

**Note on N8.** CJ's wording is slightly wider than the code, which errs on the safe side. `supervisor.py:77` refuses a failed or held state on the node itself only, so a failed mark is not inherited. `Core.ancestors` (`core.py:174-176`) keeps only registry entries, and `jarvis` is an agent, so today the dashboard has no registry ancestor. I kept CJ's wording.

**Note on N4.** With `--no-checkout`, `git clone` itself does not run post-checkout, but it does run `reference-transaction`. The test's positive control shows both firing without the override, so both Git commands need it, as CJ ruled.

## CJ's decisions

| Item | Applied |
|---|---|
| N1 to N8 | As the table above |
| D8 question | **Not adopted for v1.1.7.** "Uncovered = stop, no pre-approved action, report" stays in P-03:101, P-07:62 and the runbook. `NEXT_CANDIDATE_PLAN_v118.md:43,127` adds item 9: rollback takes expected tags, with Codex's D8 drill as its acceptance test. |
| Pins | New pin as above. P-03 draft 6, P-07 draft 3. Stale P-05 comments fixed at `RECOVERY_TOOLS_PREFLIGHT.ps1:2` and `P03_POST_CHECKS.py:4`. The P-07 note about those comments is gone. |

## Choices I made that CJ may want to see

| Choice | Why |
|---|---|
| P-07 accepts `Ready` only, not "anything but Running" | The audit asks for an "explicitly acceptable state". `Stop-JarvisEngineTask` never disables the task (`jarvis-deploy-lib.ps1:311-322`), so `Ready` is what a stopped task shows. `Queued` and `Disabled` also stop. Row 6 now says the same. |
| Step 10a clears nothing, and it also gates on the scan | CJ called 10a read-only. It lists with `-ListOnly`, and it requires the scan to pass. Nothing in steps 6 to 9 should recreate T: caches, so a scan stop there is a surprise worth reporting. 10b could have cleared it, so this is stricter than it strictly needs to be. |
| Step 10a also reads the 1-6 state | The checklist asks for rows 1-11 "just now", and no block ran them. Now one does. |
| An unreadable agent schedule file counts as `partial` | CJ named section errors and the backup. The audit also listed schedules among the things the report cannot establish, so I treated it as a gap too. |
| Cache names match case-sensitively | Python writes them in lower case. A mismatch fails closed. |
| Item 9 sits outside the cut line | It changes no schema, so it could go either side. CJ decides. |
| Earlier handoffs got banners, not rewrites | They are records, and the audit hashed what they say. |

## Audit observations outside N1 to N8, left unchanged

These were in the audit's task answers, not its findings, so they are out of scope here. CJ may want some of them:

- Runbook steps 3a and 6 are separate pastes after clear and scan, so an operator must obey the stop. Only 10b gates by machine (task 7).
- `current` and `verify` exit codes are not captured in the gated blocks (task 4).
- The report prints `SHOW_VALUE` fields without validating them (task 3).
- `schedules` uses `MAX(ts)` where the agent code uses the latest task by ID (task 3).
- P-03 section 7's column heading still says "before resume" (task 3).
- P-07's "writes nothing" wording is broader than its clone setup (task 5).
- The runbook's tool table says `run-test-suite.ps1` must stay on T:, which overstates it, and it omits step 5's inline Python (task 2).
- P-03's "no longer being the retained previous release" clause has no stated activation point (task 6). The expiry is CJ's, so I did not touch it.

## Files, git blobs and SHA-256

SHA-256 is of the committed bytes, read with `git cat-file blob`. Each equals the working file.

| File | Git blob | SHA-256 |
|---|---|---|
| `10_DOCS/RECOVERY_PLAYBOOK_P03_ROLLBACK_v116.md` (draft 6) | `28925ef18de4ea860bf5fd358d3127dc816dfcc7` | `eef8091a5391fc8a8463d8e88aed3e592eaf7e7375663dc76a51950cbbdf89d3` |
| `10_DOCS/RECOVERY_PLAYBOOK_P07_FAILED_APPLY.md` (draft 3) | `3d6c5f94bc391a401e52238cc677021153622349` | `5bcd5a740be8db971c8342a5ad6c02c225f9e6912bd6e9666fc9e3a658cf9aba` |
| `10_DOCS/RELEASE_v117_INSTALL_RUNBOOK.md` | `95292151b6f669665ef3e76847792f108cd53024` | `e55f68b6372f772e8ae8ca4b57a701c4342704bd838da6ee164ccbf82fbb7966` |
| `10_DOCS/NEXT_CANDIDATE_PLAN_v118.md` | `937bb2138c72ec560db4b4e4b967b290eb7d2d7e` | `c4265cca51f7c087718c286a71513432e3471aacb6d17ed6ceb3a7e8bb071f30` |
| `10_DOCS/RECOVERY_TOOLS_PREFLIGHT.ps1` | `178d0465968d00e684d8bdcf8dc5e219b013c73c` | `2e003600068eefa72cac52d8ef578665f573b1d7e4dd980bc364ce1b419ad8a7` |
| `10_DOCS/RECOVERY_CLEAR_T_CACHES.ps1` | `65507dc39b6fe6cae1a76c31d43329ede7196adc` | `e476587562023112809c4926278bc5ce27790466dd91ab543b988346f1cd3d8e` |
| `10_DOCS/P03_POST_CHECKS.py` | `0c4e593eacb84b5d5d8b4a941dff631c219e48a4` | `0d522e4522100b5f688904a06a13ca3a59e53c877a599d84e94934d06bdc8921` |
| `10_DOCS/P03_RESTORED_STATE_REPORT.py` | `8fb478690e42549010225595431ba70573e9cb32` | `fe8b480f72e3bf80e111e634653b849a0e5e6660123a55d752e7a425f41eaf2a` |
| `10_DOCS/INSTALLED_STATE_CHECK_1-6.py` (unchanged) | `0d64fbc609b8e571289ebec4c1a0a40afa0bf72f` | `dc4623b7b98999ae09115e95fe8e0111208b1ddf7dc6ae000d4bbfb8f4079496` |

Test harness and outputs, gitignored, in `70_LOGS/p03d4_test/n18`. The earlier `test_clear.ps1` and `test_preflight.ps1` are unchanged, because the audit hashed them.

| File | SHA-256 |
|---|---|
| `jx_common.ps1` | `417ba5c2a05597040401bd5c1fadba6c335cc903aceefe26c9a44de1f6a0eabf` |
| `test_clear2.ps1` | `f5bd3b039b370f286814a395a71df99c42ee01edc8f1551092b80b128e96fa41` |
| `clear2.txt` | `8ae0c97019d8413fd2396b2d83648301b2a28da6338f2b5c0b53aca8b2d55933` |
| `test_preflight2.ps1` | `3bf968bea3f10b5652989ce89f5724f370d6e62b4b6504eb08b897cfb66654a6` |
| `preflight2.txt` | `bb31605e3fe49ba56ec7bc584c0be4ef8a4d0f708b3724e805a197c5acc9ba3a` |
| `test_report2.py` | `62e9c980b3936ac04b55fbc1d65cfe0c4e1be50bccf91427911a5a6cff1434ce` |
| `run_report2.ps1` | `39d7a2a614de9ac65cd47a3136852a0964c88772766b1976f623e911454b12c8` |
| `report2.txt` | `6fcbae17c1d3a899c741b4b85247f85efaf4718f711832275fb82b4151f0aa4d` |
| `test_blocks.ps1` | `077b79170be042406af28f59527c897c7dab06e677246a7e82ffc351a95e3158` |
| `blocks.txt` | `bc373a7cc93577bf9fbccb5922f98e05ad33f41498571108e06c1a17ae83368c` |
| `patch_docs.py` | `a88cbc57ceecdf48983580a65af8a7ed0231f79ca5521ece8083622d86fcc4c0` |

## Commits

| Commit | What |
|---|---|
| `db9cb56` | N1, clearing script |
| `bf2de8a` | N2, restored-state report |
| `8daf384` | N4 and the stale comments. **This is the new pin.** |
| `2eb17e8` | P-03 draft 6 |
| `9baecf7` | P-07 draft 3 |
| `08cc2ec` | Runbook |
| `5a295e5` | Plan item 9 |
| The commit holding this file | This handoff, the two banners and `RESUME.md` |

## How to test

Each writes only inside its own `70_LOGS\jx-n18-<id>` folder and removes it. Run from the repo, on Windows PowerShell 5.1.

```powershell
$pin = '8daf384a406aeec843483c0bde1ce001f8a5cdc4'
powershell -NoProfile -ExecutionPolicy Bypass -File 70_LOGS\p03d4_test\n18\test_clear2.ps1 -Pin $pin
powershell -NoProfile -ExecutionPolicy Bypass -File 70_LOGS\p03d4_test\n18\test_preflight2.ps1 -PinCommit $pin
powershell -NoProfile -ExecutionPolicy Bypass -File 70_LOGS\p03d4_test\n18\run_report2.ps1 -PinCommit $pin
powershell -NoProfile -ExecutionPolicy Bypass -File 70_LOGS\p03d4_test\n18\test_blocks.ps1
```

## CONFIRMED vs UNVERIFIED

**CONFIRMED,** all on disposable roots, on Windows PowerShell 5.1.26100:

| Suite | Result | Covers |
|---|---|---|
| `test_clear2.ps1` | **110 of 110** | N1. Each tree root replaced by a junction, with valid-looking caches behind it so only the root check can stop it. An ancestor junction and a repo junction. Orphans (no source, wrong folder, opt form, untracked source). Nine misnamed names. Each has an external canary that stayed intact. A path swapped after planning, at four levels. The earlier cases. Stop, clear, pass with the real scan on a clone of the pin. |
| `test_preflight2.ps1` | **44 of 44** | N4. A synthetic external `post-checkout` and `reference-transaction` hook through a temp `GIT_CONFIG_GLOBAL`. Both fired in the positive control, and neither fired through `New-ToolsClone`. The empty-folder rules. `Invoke-Preflight -Mode Check` end to end, with only its C:-parent rule stubbed. The earlier cases. |
| `run_report2.ps1` | **115 of 115** | N2. Synthetic schema-22 DBs, run through the real CLI from a clone of the pin. Absent or unreadable backup, failed DB and live DB. Five single-section failures. Malformed settings. A missing schedule file. A same-count change. Retained files byte-identical, no side files, no sentinel in any output. |
| `test_blocks.ps1` | **69 of 69** | N3 and N5. The exact blocks, read from the documents, under mocks that the test proves are what the names resolve to. Mocked query failure, missing task, start failure, every other state, and each failed check. 10a never applies or clears. 10a and 10b share one identical gate and the same seven reads. N6, N7, N8 and the D8 ruling in the text. |
| PowerShell blocks | **26 of 26 parse, 0 errors** | P-03 8, P-07 5, runbook 13, under the 5.1 parser. Parsing is not execution. |

- **The tests can fail.** The old clearing script, from git, emptied an external cache through a junctioned root and deleted a misnamed `.pyc`. Draft 2's P-07 block started the task after a failed query, and went on to `wait-start` after a failed start.
- **The stricter rule does not block the real T:.** `-ListOnly` on it: 104 files in 5 folders, all `cpython-312`, each mapping to a tracked source, nothing changed. Without that, step 3a would have stopped.
- **Git filters.** `core.hooksPath` is unset on this host. Git LFS filters are configured globally, and `.gitattributes` engages none.
- `collect.parse_resume` still reads every `RESUME.md` field (run at the end of this session).

**UNVERIFIED, and the check that settles each:**

| Item | Settled by |
|---|---|
| `-Mode Clone` on a real C: clone, with the `no-hooks` folder | Its first real use. The clone logic ran under `70_LOGS`, and `-Mode Clone`'s own TEMP path did not, to stay in the write limits. |
| A real clearing of T: | Step 3a, the first time it runs |
| Real Task Scheduler behaviour in the P-07 block | The mocks prove the block's decisions only. A forced D6, D7 or D8 failure on a disposable task settles it. |
| Steps 10a and 10b on the real host | Their first real run |
| The report on a real retained database | The first data-restored run, or a representative authorized read |
| A `.pyc` that is a file symlink | Needs Developer Mode. The junction forms were tested. The code path is the same reparse test. |
| Checkout filters | Disclosed as trusted, not tested, per CJ's decision |
| All UNVERIFIED items in the earlier handoffs | As listed there |

## Write limits and scratch

**No write-limit deviations.** Tracked changes are only under `10_DOCS`, `50_HANDOFF` and `RESUME.md`. The harness is under `70_LOGS`, because `30_SCRIPTS` is frozen.

All scratch was in marker-checked `70_LOGS\jx-n18-<id>` folders, each removed after a name, parent and marker check. The report's own temp copies stayed inside them. **Not everything ran clean first time, though nothing was harmed.** The first clearing run crashed on a test bug, an NTFS case collision between two file names, and left its folder, which I removed through the same marker check. Two other harness bugs were fixed and rerun: a dot-sourced `param` blanking a variable, and `action_log`'s append-only trigger. No tool defect came out of them. `70_LOGS\jx-deploy-borqcm5u` and `jx-engine-vqi50mtr` date from 2026-11-01. They are not from this session and I left them.

## Known limits

- The race between the last re-check and a deletion, and between the scan and the installer's imports, remains. Only the exclusive window covers it.
- The clearing rule trusts names. A file with a correct cache name beside a tracked source is deleted without its bytes being read.
- `available` means every section was read, not that every effect is known.
- The D8 case stays uncovered until item 9 of the next-candidate plan exists.

## CJ's next actions, one at a time

1. **Paste the Codex prompt below into Codex.** Expected: `60_AUDIT/AUDIT_20261105_n1-n8_confirm.md` is pushed with a verdict. Send back the verdict.
2. After that, sign P-03 and P-07 once the confirm allows it.

## Ready-to-paste Codex prompt

CJ: paste everything between the two lines into Codex.

---

TOOL: Codex   MODEL: Codex's current default GPT model (any non-Claude model; record the exact model name in the report)   EFFORT: high   MODE: AUDITOR, read-only

ROLE: TARGETED CONFIRM ONLY of the fixes for findings N1 to N8 in `60_AUDIT/AUDIT_20261105_p03_p07_recheck.md`, under rule A8 and D69. Claude wrote the fixes, so you must not be a Claude model. If you are, stop and say so. This is not a re-audit.

START: Read `AGENTS.md` and `RESUME.md`. Confirm you are in `T:\010_AITOOLS\JARVIS-ENGINE` on the volume labeled exactly `AITOOLS`. Run `git pull --ff-only` and report HEAD.

IDENTITY CHECK, before anything else. Each must print the value shown:
- `git rev-parse HEAD:10_DOCS/RECOVERY_PLAYBOOK_P03_ROLLBACK_v116.md`: `28925ef18de4ea860bf5fd358d3127dc816dfcc7`
- `git rev-parse HEAD:10_DOCS/RECOVERY_PLAYBOOK_P07_FAILED_APPLY.md`: `3d6c5f94bc391a401e52238cc677021153622349`
- `git rev-parse HEAD:10_DOCS/RELEASE_v117_INSTALL_RUNBOOK.md`: `95292151b6f669665ef3e76847792f108cd53024`
- `git rev-parse HEAD:10_DOCS/NEXT_CANDIDATE_PLAN_v118.md`: `937bb2138c72ec560db4b4e4b967b290eb7d2d7e`
- `git rev-parse 8daf384a406aeec843483c0bde1ce001f8a5cdc4:10_DOCS/RECOVERY_TOOLS_PREFLIGHT.ps1`: `178d0465968d00e684d8bdcf8dc5e219b013c73c`
- `git rev-parse 8daf384a406aeec843483c0bde1ce001f8a5cdc4:10_DOCS/RECOVERY_CLEAR_T_CACHES.ps1`: `65507dc39b6fe6cae1a76c31d43329ede7196adc`
- `git rev-parse 8daf384a406aeec843483c0bde1ce001f8a5cdc4:10_DOCS/P03_POST_CHECKS.py`: `0c4e593eacb84b5d5d8b4a941dff631c219e48a4`
- `git rev-parse 8daf384a406aeec843483c0bde1ce001f8a5cdc4:10_DOCS/P03_RESTORED_STATE_REPORT.py`: `8fb478690e42549010225595431ba70573e9cb32`
- `git rev-parse 8daf384a406aeec843483c0bde1ce001f8a5cdc4:10_DOCS/INSTALLED_STATE_CHECK_1-6.py`: `0d64fbc609b8e571289ebec4c1a0a40afa0bf72f`
- `git diff 8daf384a406aeec843483c0bde1ce001f8a5cdc4 HEAD -- 10_DOCS/RECOVERY_TOOLS_PREFLIGHT.ps1 10_DOCS/RECOVERY_CLEAR_T_CACHES.ps1 10_DOCS/P03_POST_CHECKS.py 10_DOCS/P03_RESTORED_STATE_REPORT.py 10_DOCS/INSTALLED_STATE_CHECK_1-6.py` must be empty.
- `git diff 2b4f0a8 HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` must be empty. If it is not, stop and report.
- `git grep -E "b11a4a75|0bf835bc|1d4d00d2|dc14d79c|dc57916e" -- 10_DOCS` must find nothing.
If a blob differs, review HEAD's text and say so in the report.

READ: `50_HANDOFF/HANDOFF_20261105_n1-n8_fixes.md` first, then the N1 to N8 sections of the audit, and the changed text in the files above. `git diff 98ee0cc HEAD -- 10_DOCS` shows every change. Check claims against the code they cite. If `70_LOGS/p03d4_test/n18/` exists, read the harnesses and outputs and check the SHA-256 values in the handoff. If it does not, say so.

TASK:
1. For each of N1, N2, N3, N4, N5, N6, N7 and N8: **RESOLVED**, **PARTLY RESOLVED** or **NOT RESOLVED**, with file:line evidence. Judge each against CJ's decision as recorded in the handoff, not against a wider ideal.
2. Confirm the D8 ruling is stated consistently: uncovered in P-03, P-07 and the runbook, with item 9 in the next-candidate plan.
3. Report only **NEW** issues introduced by these changes, by severity (CRITICAL, HIGH, MEDIUM, LOW), each with location, what happens, what should happen, evidence, confidence and the smallest fix. **Do not re-audit settled items.** The handoff's list of audit observations outside N1 to N8 is known: do not report those again.
4. Label every claim CONFIRMED, UNVERIFIED or HYPOTHESIS.

HARD LIMITS:
- Read-only. The one file you may write is `60_AUDIT/AUDIT_20261105_n1-n8_confirm.md`.
- No access to `C:\Jarvis` of any kind, including reads.
- Do not run the installer, rollback scripts, the drill, the test suite or the `70_LOGS` harnesses. Do not run `RECOVERY_TOOLS_PREFLIGHT.ps1 -Mode Clone`, which writes to C:. `-Mode ScanT` is read-only and allowed.
- Do not run `RECOVERY_CLEAR_T_CACHES.ps1` without `-ListOnly`.
- Do not clear, delete or change any cache or file. Do not create, move or delete any tag. Do not change `20_SRC`, `30_SCRIPTS`, `40_TESTS`, config, helpers or either playbook.
- No credentials, Credential Manager, DPAPI or secrets.
- Do not sign either playbook. Expiries, the review date, IDs and the D8 ruling are CJ's and settled: report problems, but do not rule on them.

REPORT: `60_AUDIT/AUDIT_20261105_n1-n8_confirm.md`, with these parts:
- `## 1. Verdict`, then one bold line: **READY**, **READY WITH MINOR FIXES** or **NEEDS CORRECTIONS**. Give a separate plain line for each of P-03, P-07 and the runbook.
- `Audited HEAD:` with the full SHA, and the identity-check results.
- The reviewer's tool and exact model name.
- A status table for N1 to N8.
- New issues only, by severity, or a line saying there are none.
- What you could not check, and the exact test that would settle each item.

FINISH: Commit that one file with a clear message, push with a normal `git push`, and confirm the push. Touch nothing else. Then stop.

---
