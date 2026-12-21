# Phase 0 scoped second re-audit - 2026-10-17

## Verdict

**NEEDS CORRECTIONS.** F5, F6 and F7 are FIXED as documentation contracts; A1 is closed. F1's rollback correction is sound, but its new U4 block does not enforce failure handling between commands, and the historical WAL experiment's location remains unverified.

Audited HEAD: `7cfcb57dc9e2e50baf65a55dab6288e8dbc90144`. Static review only; no repository code, skill, script, compilation, package installation or deployment ran. Only this report was written; no scratch artifacts or folders were created. Date obtained with `Get-Date -Format yyyyMMdd`: `20261017`.

## Preconditions and integrity

**CONFIRMED:** file reads and PowerShell/Git execution work. Network was used for Git fetch and the report push only. Initial sandbox attempts to read the volume label and fetch were denied; approved retries succeeded. Volume label is exactly `AITOOLS`; working directory and Git top level are `T:\010_AITOOLS\JARVIS-ENGINE`. RESUME was read first, followed by the newest handoff.

**CONFIRMED:** after fetch, `git status -sb` returned `## main...origin/main` with no changes. HEAD and origin/main both equalled the audited SHA. `git merge-base --is-ancestor 4775f7c HEAD` returned 0.

**CONFIRMED:** `git log --oneline --stat 4775f7c..HEAD` contains exactly the expected commits, oldest first: `841b32d` (F1), `b570940` (F5), `eba3333` (F7), `8111ea2` (F6), `6ad6ac0` (status/gate record), `7cfcb57` (handoff). None missing or unexpected. Individual fix patches and the combined patch were inspected.

**CONFIRMED:** `git diff --stat 4775f7c..HEAD` lists only:

- `10_DOCS/PHASE0_GROUND_TRUTH_20261017.md`
- `RESUME.md`
- `50_HANDOFF/HANDOFF_20261017_phase0-reaudit-fixes.md`

**CONFIRMED:** `git rev-parse HEAD:CLAUDE.md` is `6592e61bbd4f379e3f287f741dc3e2a0955eba07`. Diff of the legacy CLAUDE and ENGINE_NOTES paths is empty; stat diff of `main.py core skills scripts` is empty. The full patch of `6ad6ac0` changes only the introductory status and g.3 audit gate record, with no finding-substance changes.

## Findings, highest severity first

### F1 - PARTIALLY FIXED; remaining MEDIUM - U4 failure checks are prose only

**CONFIRMED by reading the exact block:** `10_DOCS/PHASE0_GROUND_TRUTH_20261017.md:331-341` invokes unittest, SQLite backup and self-check sequentially without capturing/checking each native exit code before the next command. It does not capture/assert the discovered count either. The instruction to stop on failure follows the entire block. In ordinary PowerShell execution, a nonzero native exit does not itself stop the following command; a later success can replace `$LASTEXITCODE`. Thus copying this block cannot enforce the stated pre-deployment gate. No actual failed deployment is claimed.

**Should happen/recommended fix:** check and abort immediately after each command, including the required test count and successful backup, before invoking the next stage. Keep the existing explicit paths and isolated data/log arguments. This is a new executable-block gap within the requested F1 review, not a claim that the previous sidecar defect persists.

### P1 - LOW - historical WAL experiment provenance is incomplete

**CONFIRMED record gap; historical execution/location UNVERIFIED:** handoff `50_HANDOFF/HANDOFF_20261017_phase0-reaudit-fixes.md:16-60` names a session scratchpad and provides throwaway `wal_probe.py` source, but gives neither its absolute directory argument nor a retained execution transcript. The F1 commit repeats the result without adding those records. Inspection of existing `70_LOGS`, including ignored files, found no matching WAL probe or result.

**CONFIRMED from supplied source:** the probe uses standard-library SQLite, shutil, os and subprocess, with an inline child Python process; it imports no repository modules. It would create `jarvis.db`, its WAL/SHM and `backup.db` below its supplied directory, delete any pre-existing files with those names there, add 500 rows plus `extra`, and copy the backup over the main file. Its second restore deletes the failed set rather than moving it; the printed label `move-restore` therefore overstates what that probe demonstrates. The documented R3 itself correctly requires moves and contains no delete.

**UNVERIFIED:** where this particular experiment actually ran, its exact invocation, whether its target was disposable, and whether it wrote outside this project. No confirmed real-database access or repository execution is established. The available older `70_LOGS/py_compile_20261017.log:3` names a C: scratchpad for a different compilation experiment; that cannot establish this WAL probe's path.

**Recommended fix:** retain the original absolute invocation, script contents, resolved output paths and stdout inside project logs, and distinguish deletion-based probe cleanup from move-based rollback validation. Exact search already performed: `rg -uuu -n --glob '*.log' --glob '*.py' --glob '*.txt' 'wal_probe|550|copy-restore|move-restore|scratchpad' 70_LOGS`. Re-running that command after the original transcript is preserved would expose the missing record. No new reproduction can prove where the historical run occurred; that requires its original transcript. Optional reproduction was skipped to preserve the one-file write scope.

## Each requested finding against the previous recommendation

Quotes below are from the previous audit; document line references are at audited HEAD.

### F1

> Still wrong: "Copying leaves the failed `jarvis.db-wal` and `jarvis.db-shm` at the restore destination." Required: "move the entire failed DB/WAL/SHM set" and "check integrity and schema compatibility before restarting the previous release."

**PARTIALLY FIXED / CONFIRMED**, commit `841b32d`. The rollback portion is **FIXED / CONFIRMED** at lines 347-359: stop engine, close every connection, retain the failed DB and optional sidecars by moving them, require all three live names absent, copy the standalone U6 backup, and check before restart. All live DB paths are on C:. The check is `PRAGMA integrity_check` plus `SELECT version FROM schema_version`, using the previous interpreter; the expected version must equal U6 and be supported by that release. The migration contract explicitly names column `version` at line 400. No delete appears in R3.

**CONFIRMED:** test (e) requires a schema-raising fixture with nonempty uncheckpointed WAL, preservation of that WAL, restored integrity/version, and an `events` count exactly equal to the backup before the previous engine starts. That detects the described retained-extra-rows case; integrity alone would not. U4 explicitly names the interpreter, app/import root, discovery start/top directories, live source DB, temp destination, engine entry point, data/log paths and env file. Its sequencing still needs the immediate checks reported above.

### F5

> Still wrong: "H0 archives HEAD and therefore excludes uncommitted new tests." Required: "Create an index-based snapshot including the newly staged tests" and "verify their presence and a nonzero expected discovered-test count"; T-e5 must enumerate files and set its bytecode destination.

**FIXED / CONFIRMED as a contract**, commit `b570940`, lines 77-93, 223-237 and 263-277. S1 stages only the tests, reviews index names, obtains an index tree with `git write-tree`, and passes that tree to H0's `git archive`. Presence checks cover both test files; discovery supplies explicit start/top directories and import root, requires exit 0/OK and N >= 8, and records N in commit A. Commit A uses the tested index. S3 explicitly selects commit B and requires the same N. T-e5 enumerates B's tracked Python files, maps them to the archived source, checks the expected count, uses `PYTHONPYCACHEPREFIX`, prints the compiler exit code and checks for source-tree caches. Future placeholders such as `<B>` require substitution. Count alone does not prove meaningful coverage; the eight named assertions remain required. No tests were executed in this session.

### F6

> Still wrong: "line 102 promises three exact console lines" but piped input prints prompts. Required: "Output contains `Jarvis online.`, then `> I don't know how to do that yet.`, then `> Goodbye.`"

**FIXED / CONFIRMED by code inspection**, commit `8111ea2`, lines 103 and 266. Both expectations now include prompts. `main.py:10-22`, `core/io/input.py:3-4`, `core/io/output.py:3-4` and the router fallback agree: startup print, prompt and miss response, then prompt and exit response. Exit is checked before input logging. The reported stand-in probe is not adopted as independent main-loop runtime proof.

### F7

> Still wrong: the gate equates all rows with starts despite blocked calls. Required: "Every wrapper attempt creates one unique attempt row" with a `spawned` flag and "three attempt rows and two starts for the cap-2 case."

**FIXED / CONFIRMED as a contract**, commit `eba3333`, lines 489-500. Each invocation has one unique row; spawned outcomes and blocked/spawn-error outcomes are separated. The gate compares invocation count to all rows and fixture starts to spawned rows. Cap 2/three attempts explicitly expects three rows, day counts 1/2/3, two spawned rows and two counter lines. Key-present and nonexistent-executable cases expect zero starts. Daily attempt counting and the zero-call Phase 1 gate are retained. No real Claude call ran; the wrapper remains future implementation.

## A1 - closed

**CONFIRMED:** authorized `Get-FileHash -Algorithm SHA256` comparisons give identical project/shared pairs:

| File | SHA256, both copies |
|---|---|
| AGENTS.md | `950FEC9AE4A7D1B3B751EB59278E776C88464F365270160F49E115CA55983537` |
| CLAUDE.md | `17C779AEA912E2F56E4FB7D545EF4B03B759C6F081B886365E1A62BA4A7ACCAA` |

**CONFIRMED:** `git -C T:\010_AITOOLS\00_SHARED status --porcelain -- 10_RULES/CLAUDE.md` is empty. `git -C T:\010_AITOOLS\00_SHARED rev-parse HEAD:10_RULES/CLAUDE.md` equals the protected project blob `6592e61bbd4f379e3f287f741dc3e2a0955eba07`; latest path commit is `6c4e7b9`. This establishes the matching master is committed locally, without claiming shared-repository push/backup status. No shared file or repository was modified.

## What works and what could not be checked

**CONFIRMED:** scope/integrity checks, preserved Q1 blob, A1 equality/committed status, rollback preservation/check requirements, corrected snapshot/test-count procedure, prompt expectations and consistent attempt/start accounting.

**UNVERIFIED runtime behavior:** implementation of U4/R3, restructure tests and the wrapper does not exist in the reviewed changes; runtime execution was prohibited. Once implemented and separately authorized, the exact U4 commands at lines 333-338, S1 discovery at line 235, T-e1 at line 264 and T-e5 at lines 270-275 are the commands to execute with actual release/commit substitutions. For main-loop output, the exact settling command after H0 is `"hello`nexit" | & $VPY main.py`; it was intentionally not run. For rollback and wrapper acceptance, no honest existing executable command can be supplied: build the fixtures specified in f.3(e) and h.1 first, then run their concrete test entry points. Neither static review nor a successful disposable SQLite reproduction would establish deployment readiness or historical experiment provenance.
