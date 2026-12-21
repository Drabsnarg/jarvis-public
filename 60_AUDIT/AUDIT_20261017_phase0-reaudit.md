# Phase 0 re-audit — 2026-10-17

## Verdict

**NEEDS CORRECTIONS.** Six findings are FIXED and four are PARTIALLY FIXED. Q1 matches byte for byte, but deployment recovery, restructure verification, exact test expectations, and call-accounting acceptance criteria still need corrections before use as a build contract.

Audited HEAD: `255adad186fb76a378212e8b05aee41e9cadd0f5`. This is a static re-audit, not runtime or deployment approval.

## Preconditions and scope

CONFIRMED: file reads and PowerShell/git execution available. Network used only for git fetch (and the final push). `Get-Volume -DriveLetter T` initially failed inside the sandbox; authorized elevated retry returned exactly `AITOOLS`. Working directory and git top level are `T:\010_AITOOLS\JARVIS-ENGINE`; branch `main`. After fetch, `git status -sb` returned `## main...origin/main`, porcelain was empty, and HEAD and origin/main both equalled the audited SHA. `git merge-base --is-ancestor 255adad HEAD` returned 0.

Read RESUME first, then the newest handoff, original NEEDS CORRECTIONS audit, current ground-truth document, ENGINE_NOTES, legacy rules, root AGENTS, all sixteen tracked Python files, and individual fix diffs. No repo program, skill, test script, package installation, or application network call ran. Only this report is written; no scratch files or folders created.

`git log --oneline --stat 062c92d^..255adad` contains, oldest first: `062c92d`, `030b5b1`, `54fd58c`, `ae4a9d6`, `35d4df8`, `255adad`. **062c92d is the F5 fix, not the pre-fix base or first fix overall.** Q1 and F1–F4/F6 fixes precede this range and were inspected individually. `git show --stat` and actual patches were read for all commits in the table. The handoff's qualified claim is accurate: one primary commit per finding, plus F2 and F4 follow-ups; a literal one-commit-only claim would be false. F6 precedes F5.

## F1–F10

Original finding titles below are quoted from `60_AUDIT/AUDIT_20261017_phase0-ground-truth.md`, not the handoff. Locations in this report refer to the current ground-truth document unless named otherwise.

| ID | Original severity | Fix commit(s) | Status | Confidence | One-line evidence |
|---|---|---|---|---|---|
| F1 | HIGH | 90811af | PARTIALLY FIXED | CONFIRMED | Lines 298–324 add qualification and retained venvs, but R3 does not remove the failed DB sidecars from the live destination before restore. |
| F2 | HIGH | 9aa92a2, 8e52d16 | FIXED | CONFIRMED | Lines 355–381 specify WAL/FULL, local files, closure, integrity/quarantine preservation, transactional migrations and differentiated kill/power tests. |
| F3 | MEDIUM | 903bb7d | FIXED | CONFIRMED | Lines 325–349 specify Interactive/Limited logon task, absolute paths, instance lock, key presence flags and XML/runtime checks. |
| F4 | MEDIUM | 9e137ed, 1bf2c36 | FIXED | CONFIRMED | Lines 383–398 define quiet absence, transitions, ambiguity, bounded probing, tolerant reads and absent-host acceptance counts. |
| F5 | MEDIUM | 062c92d | PARTIALLY FIXED | CONFIRMED | Lines 224–260 correct imported-constant isolation and move paths, but H0 archives HEAD and excludes newly written uncommitted tests. |
| F6 | MEDIUM | 8846c17 | PARTIALLY FIXED | CONFIRMED | Lines 75–124 isolate data and cover error boundaries; line 102's exact three-line console expectation omits input prompts. |
| F7 | MEDIUM | 030b5b1 | PARTIALLY FIXED | CONFIRMED | Lines 454–459 log all attempts, including blocked calls, yet equate all rows with spawned processes. |
| F8 | MEDIUM | 54fd58c; Q1 741fb79; final RESUME 255adad | FIXED | CONFIRMED | Lines 179–185, 279–288, 412–420, 467–477 and ENGINE_NOTES record settled decisions and future hosts. |
| F9 | LOW | ae4a9d6 | FIXED | CONFIRMED | Independent git ls-files/Get-Content count: 16 Python files, 432 physical lines; baseline rev-list count 6. |
| F10 | LOW | 35d4df8; keeper notes already in 741fb79 | FIXED | CONFIRMED | Lines 130–177 distinguish legacy rules/layout/environment, remove K5 and park SDK; K1–K4 trace to legacy text. |

### F1 — remaining HIGH contract gap

> F1 — HIGH — Annotated tags do not establish tested releases; updates and rollback are incomplete

Qualification and stop-before-switch are substantial corrections. However, line 321 says to **copy** the failed DB set to backups and then copy the backup DB into the live directory. Copying leaves the failed `jarvis.db-wal` and `jarvis.db-shm` at the restore destination. No step defines a checkpoint or moving those files out before replacing the main DB. A matching DB/sidecar set is required for reliable rollback; this sequence does not establish one. CONFIRMED omission by reading R1–R4; actual corruption or data loss is not claimed.

The doc should say: “With every connection closed and the engine stopped, move the entire failed DB/WAL/SHM set to the retained rollback directory; restore the standalone online-backup DB into a destination with no old WAL/SHM files; check integrity and schema compatibility before restarting the previous release.” Include a rollback fixture containing uncheckpointed WAL data. Also make U4's engine/interpreter/data arguments explicit and supply `20_SRC` import setup for U4 unittest discovery; its current working directory is C:\Jarvis, not the app source directory. No deploy script exists to fill these gaps implicitly.

### F2

> F2 — HIGH — Shutdown recovery and SQLite durability are absent from the contract

FIXED as a planning contract. Current `core/memory.py:6–30` remains unchanged: source-relative DB, ordinary transactions, no explicit close/pragmas. The document now distinguishes this code from the future contract. Quarantine retains damaged data rather than deleting it. Builder's reported T-db1 result was not rerun and is not adopted as independent runtime proof.

### F3

> F3 — MEDIUM — Task identity is named but privilege and launch behavior are underspecified

FIXED as a planning contract. Registration text agrees with the intended account, logon, Limited privilege and C: action. Actual registration and runtime token remain untested, as explicitly documented.

### F4

> F4 — MEDIUM — Absent-drive behavior lacks a quiet-state acceptance test

FIXED as a planning contract. Transition sequence and expected counts agree with the quiet-state policy. The current app contains no mount implementation; none is represented here as working. T-m3's revised ISO cutoff agrees with `core/memory.py` timestamp format by inspection; the handoff's claimed query execution was not rerun.

### F5 — remaining MEDIUM verification gap

> F5 — MEDIUM — Restructure prerequisites, path edits and proof steps are incomplete

The path mapping now agrees with real config, scripts, tracker message and imports. However, S1 must explicitly stage its newly written tests into the isolated snapshot before testing: H0 archives HEAD and therefore excludes uncommitted new tests. The sequence writes tests, runs H0, and expects discovery to execute them, without specifying how they enter HEAD or the snapshot. CONFIRMED by reading lines 222–227 and H0 lines 84–85; introduced by 062c92d.

The doc should say: “Create an index-based snapshot including the newly staged tests, or explicitly copy the new tests into the fresh archive; verify their presence and a nonzero expected discovered-test count before accepting OK.” T-e5 must also enumerate files and explicitly set its bytecode destination; the referenced section b gives no exact compile command. These are proof instructions, not permission to move code now. Correction to the console probe during this audit: the document's line 251 has two backslashes, a valid regex literal-backslash pattern. An initial one-backslash probe was not equivalent and is not evidence against that line.

### F6 — remaining LOW exact-output gap

> F6 — MEDIUM — “Exact tests” are not fully executable or isolated, and overwrite hazards are omitted

The major isolation and hazard corrections are sound by code inspection. `git archive` creates a source-relative sandbox, and the DB/workbook assertions agree with the tracker append/log ordering. But line 102 promises three exact console lines. `main.py:14` calls `get_input()` and `core/io/input.py:3–4` calls `input(prompt)` with `"> "`, so piped input still prints prompts. The same expectation is repeated at line 256 by the F5 change. CONFIRMED code path, without running main.

The doc should say: “Output contains `Jarvis online.`, then `> I don't know how to do that yet.`, then `> Goodbye.`; input prompts remain with piped stdin.” Alternatively specify normalization that strips prompts before asserting the three messages. This directly blocks the original exact-test requirement; no runtime failure is claimed.

### F7 — remaining MEDIUM acceptance contradiction

> F7 — MEDIUM — Rare-call policy lacks the required per-call count and purpose logging

The wrapper, purpose/count/outcome requirements, default-zero cap and injected limits are now explicit. However, line 458 requires all `claude_calls` rows to equal process starts, while lines 454–455/459 require rows for blocked attempts with no process. With cap 2, the specified third blocked call means three rows and two starts. A spawn failure creates the same mismatch. CONFIRMED textual contradiction introduced by 030b5b1.

The doc should say: “Every wrapper attempt creates one unique attempt row. Add a `spawned` flag (or equivalent process-start record). Rows marked spawned equal fixture process starts; blocked/spawn-error rows do not count as started processes. Assert three attempt rows and two starts for the cap-2 case.” Preserve the separate daily-attempt cap policy and zero-call Phase 1 gate.

### F8

> F8 — MEDIUM — Record CJ's decisions instead of retaining rejected host and 24/7 assumptions

FIXED. Settled decisions consistently identify the desktop hub, while-home initial operation, cloud rejection, portable future hosts and subscription-only wrapper. Config/path changes are future work, not current code behavior.

### F9

> F9 — LOW — Summary line count and history inference overstate the evidence

FIXED. `git ls-files '*.py'` and per-file `@(Get-Content <file>).Count` independently sum to **16 files / 432 lines**, including blank and comment lines, not executable statements. `git rev-list --count 4b80f92` returns **6**. Read the historical name list and source paths; `git log 4b80f92 -i -G 'alexa|lambda' --oneline` and `git log --all --diff-filter=D --oneline` return nothing. No JS/Node/Lambda scaffold in the inspected reachable history; no inference about unavailable refs. Python/requirements diff from 4b80f92 to HEAD is empty.

### F10

> F10 — LOW — Legacy-rule review invents one retained item and overstates some conflicts

FIXED. K5 is removed as a legacy claim; actual ten-column schema remains in tracker source. WSL placement and Python version are correctly separated from explicit rules, and SDK migration is parked. No essential legacy safety rule appears dropped.

## Q1 raw-byte verification

All matching results below are CONFIRMED by commands, not Git's text diff alone.

| Check | Actual result |
|---|---|
| `git config --get core.autocrlf` | `true` |
| `.gitattributes` | `Test-Path .gitattributes` False; `git ls-files -- .gitattributes '**/.gitattributes'` empty |
| Root CLAUDE SHA256 | `17C779AEA912E2F56E4FB7D545EF4B03B759C6F081B886365E1A62BA4A7ACCAA` |
| Shared CLAUDE SHA256 | `17C779AEA912E2F56E4FB7D545EF4B03B759C6F081B886365E1A62BA4A7ACCAA` |
| Root / shared byte lengths | `3173` / `3173` |
| `git diff --no-index --stat -- <shared CLAUDE> .\CLAUDE.md` | No diff output; Git warned LF would become CRLF next time it touches both files |
| `git rev-parse HEAD:CLAUDE.md` | `6592e61bbd4f379e3f287f741dc3e2a0955eba07` |
| `git hash-object --no-filters <shared CLAUDE>` | `6592e61bbd4f379e3f287f741dc3e2a0955eba07` |
| Q1 commit | `741fb79` |
| `git rev-parse 741fb79^:CLAUDE.md` | `689668b297629eccb3e6771c4536cce307971c51` |
| `git rev-parse 255adad:10_DOCS/LEGACY_CLAUDE_20260525.md` | `689668b297629eccb3e6771c4536cce307971c51` |
| Legacy history follow | `741fb79`, `8a474ef` |

Working-tree equality includes BOM and line endings because SHA256 and sizes were computed on the actual files. Committed equality uses raw, unfiltered blob IDs; no redirection/re-encoding was used. Existing equality is not a guarantee of byte equality after an autocrlf checkout.

Shared master committed status: **UNVERIFIED**. The session explicitly permits reading exactly one outside file, shared CLAUDE.md. The conflicting shared-repo status request would inspect additional outside Git metadata, so it was not run. Exact settling command, after authorization: `git -C T:\010_AITOOLS\00_SHARED status --porcelain -- 10_RULES/CLAUDE.md`. Empty means no reported tracked change; nonempty means the local master is uncommitted and its current matching bytes are not backed up by that commit. No claim about its backup status is made here.

ENGINE_NOTES keepers: K1 traces to legacy L9/L11; K2 to L30; K3 to L34; K4 to L43. No invented keeper found. K1's API wording is explicitly superseded by the new Q6 decision, not passed off as old text. Covered-elsewhere items trace to L18/20/22/24/26/47. Advisory informational note: legacy “desktop = body”, broader old skills and phased personality work are summarized or parked; API-key/SDK/billing items are explicitly superseded/parked. No important safety rule was silently omitted. External architecture coverage and current billing policy were not revalidated because those reads/network calls are outside scope.

## Required AGENTS finding

**A1 — LOW / presence CONFIRMED; shared equality UNVERIFIED.** Root `AGENTS.md` exists and contains auditor rules. Its SHA256 is `950FEC9AE4A7D1B3B751EB59278E776C88464F365270160F49E115CA55983537`. Presence supplies the local rules file needed for auto-loading; this audit does not test CLI loader internals. Shared comparison is not possible under the explicit one-outside-file limit. Exact settling command after authorization: `Get-FileHash -Algorithm SHA256 .\AGENTS.md,T:\010_AITOOLS\00_SHARED\10_RULES\AGENTS.md`. Compare the two complete hashes; do not infer equality from an older report. Recommendation: authorize this read in the next dispatch if master equality is required. This administrative finding is included because Step 0 explicitly requires it, not as a newly discovered product defect.

## New findings within scope

No additional independent findings. The defects introduced in the requested range are recorded under F5 (062c92d) and F7 (030b5b1); the repeated console expectation is also in 062c92d. Older remaining gaps are included only because they directly block original F1/F6 correctness. No whole-document expansion was performed.

## What works

- CONFIRMED: raw Q1 working-tree and committed equality, unchanged legacy blob/history, and traceable K1–K4 keepers.
- CONFIRMED: source inventory total, baseline commit count, limited history claim, and no Python/requirements changes from baseline.
- CONFIRMED by inspection: corrected quiet-absence, least-privilege task, SQLite recovery/migration contract, settled decisions and legacy categorization. These remain plans rather than implemented features.

## What could not be checked

Runtime tests were prohibited. No compilation, imports, main loop, skills, workbook/SQLite writing, package installs, voice download, task registration, engine deployment, physical mount or power-loss test ran. Builder success claims are not independent proof. When implementation and authorization exist, use the document's H0 then T-a1–T-a11, S1–S3, f.3 tests (a)–(d), f.4 XML checks, T-db1–T-db4, T-m1–T-m3 and h.1 fixture tests, after correcting the instructions above. In particular the exact future commands `& $VPY -m unittest discover -s "$R\src\40_TESTS" -v` (with the documented PYTHONPATH) and `([xml](Export-ScheduledTask -TaskName JarvisEngine)).Task.Principals.Principal | Select-Object UserId,LogonType,RunLevel` settle test and registration results; neither was run here. Full host acceptance requires the stated physical actions and actual engine implementation, so no present command can prove it today.

Shared AGENTS equality and shared master committed status remain unverified for the conflicting outside-read restriction; exact settling commands are supplied above. No billing browsing or sibling architecture/rules reads were performed. Model selection via `/model` is not exposed as an operation in this session; no model-switch claim is made.
