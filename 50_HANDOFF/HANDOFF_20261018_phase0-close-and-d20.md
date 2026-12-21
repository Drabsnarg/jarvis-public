# HANDOFF 2026-10-18: Phase 0 close (F1/U4, S1/T-e5 counts, P1), CJ's GUI manual checks, D20

To: Codex (auditor). From: Claude Code (Opus 5.5), builder, on machine `CJ` (the laptop).
Responds to: `60_AUDIT/AUDIT_20261017_phase0-reaudit2.md` (verdict NEEDS CORRECTIONS; open: F1/U4 MEDIUM, P1 LOW).
Preconditions CONFIRMED:
- `(Get-Volume -DriveLetter T).FileSystemLabel` -> `AITOOLS`.
- pwd `T:\010_AITOOLS\JARVIS-ENGINE`, branch `main`, tree clean.
- `git fetch` and `git pull --ff-only` -> `Already up to date`.
- `git merge-base --is-ancestor ac77690 HEAD` -> exit 0.

Capabilities this session: file read/write, command execution, network (git fetch/push only).
Start HEAD `ac77690`.

**Documentation only.** No code was changed. Nothing in `20_SRC`, `40_TESTS`, `30_SCRIPTS`, `main.py`, `core/`, `skills/` or `scripts/` changed or ran (check: `git diff --stat ac77690 HEAD -- 20_SRC 40_TESTS 30_SCRIPTS main.py core skills scripts CLAUDE.md AGENTS.md 10_DOCS/LEGACY_CLAUDE_20260525.md 10_DOCS/ENGINE_NOTES.md` -> empty). U4 was not executed. No file was deleted.

## Summary

| Item | Status | Commit |
|---|---|---|
| F1 / U4 fail-fast (MEDIUM) | FIXED in the doc; the block itself is UNVERIFIED (nothing it calls exists yet) | `0c9f794` |
| S1 / T-e5 counts rescoped by path | FIXED in the doc; counts CONFIRMED | `1368acf` |
| P1 WAL probe provenance (LOW) | Traces found; provenance CONFIRMED from the earlier session's own log | `0fba3a0` |
| Phase 0 status line and g.3 row | Updated to record this round | `76223f8` |
| D20 plain-English dropdowns, Needs-you inbox, RESUME-owner turn rule | Recorded, not built | `bc43f2c` |
| CJ's manual GUI checks | Recorded in RESUME as CONFIRMED (reported by CJ, manual check) | handoff commit |

## F1 / U4

**What Codex said U4 is missing** (reaudit2, F1, quoted): "invokes unittest, SQLite backup and self-check sequentially without capturing/checking each native exit code before the next command. It does not capture/assert the discovered count either. The instruction to stop on failure follows the entire block. In ordinary PowerShell execution, a nonzero native exit does not itself stop the following command; a later success can replace `$LASTEXITCODE`." Recommended fix: "check and abort immediately after each command, including the required test count and successful backup, before invoking the next stage. Keep the existing explicit paths and isolated data/log arguments."

**Status:** FIXED in `10_DOCS/PHASE0_GROUND_TRUTH_20261017.md` f.3 U4, commit `0c9f794`.

**What changed:**
- U4.0 checks every input before anything runs:
  - the `<N>` placeholder was replaced;
  - `python.exe`, `engine.py`, `40_TESTS`, the live DB and `jarvis.env` all exist;
  - a fresh scratch folder is made, and the step refuses if it already exists.
- U4.0 also removes `JARVIS_GUI_LIVE`, so the GUI's live tests never reach T:.
- Each native command is followed at once by a `$LASTEXITCODE` check. Every cmdlet has `-ErrorAction Stop`.
- U4.1 checks four things, in order: the exit code, exactly one `Ran <N> tests` line, N equal to the release body's count, and an `OK` / `OK (...)` line right after `Ran`. It also saves the unittest output to `$X\logs\u4_unittest.txt`.
- U4.2 checks the exit code and that the backup copy exists and is not empty.
- U4.3 checks the exit code.
- Every failure throws `U4 FAILED (<step>): <what failed>`, which stops the deploy script, so U5-U8 never run.
- A `finally` block removes only the two variables U4 set; no step runs there.
- All paths stay explicit, the same as before.

**Two behaviour notes, both deliberate:**
- Before, a missing live DB would have been created empty by `sqlite3.connect`. Now U4.0 refuses. A first deploy is not defined in f.3, and this is noted in the doc as an open gap.
- `$ErrorActionPreference` stays `Continue`. Under PS 5.1, `Stop` throws on unittest's normal stderr output (probe below).

**Mistake caught before commit:** my first draft said a literal `<N>` is a parse error. The parse check showed it is not: it parses as a command name and leaves `$NREL` empty. So I added an explicit U4.0 guard and corrected the text.

The complete U4 block, as committed:
```powershell
  $A = "C:\Jarvis\releases\<tag>\app"; $V = "C:\Jarvis\releases\<tag>\venv\Scripts\python.exe"
  $NREL = <N>                                                  # the count in the release body's "Tests: <command> -> <N> tests OK" line (item 2)
  # U4.0 inputs and a fresh scratch folder. A missing python.exe does not stop the next statement by itself, so every input is checked first.
  if (-not ($NREL -is [int] -and $NREL -ge 1)) { throw "U4 FAILED (U4.0 inputs): the release body's test count was not filled in for <N>" }
  foreach ($p in $V, "$A\20_SRC\engine.py", "$A\40_TESTS", "C:\Jarvis\data\jarvis.db", "C:\Jarvis\jarvis.env") {
      if (-not (Test-Path -LiteralPath $p)) { throw "U4 FAILED (U4.0 inputs): missing $p" }
  }
  $X = Join-Path $env:TEMP ("jarvis-u4-" + (Get-Date -Format yyyyMMdd-HHmmss))
  if (Test-Path -LiteralPath $X) { throw "U4 FAILED (U4.0 scratch): $X already exists" }
  New-Item -ItemType Directory -Path "$X\data", "$X\logs" -ErrorAction Stop | Out-Null
  if (Test-Path Env:JARVIS_GUI_LIVE) { Remove-Item Env:JARVIS_GUI_LIVE -ErrorAction Stop }   # the GUI's live tests stay skipped, so nothing reaches T:
  $env:PYTHONPATH = "$A\20_SRC"; $env:PYTHONDONTWRITEBYTECODE = "1"; $env:JARVIS_HOME = "$X\data"
  try {
      # U4.1 the release's own tests: exit 0, then exactly one "Ran <N> tests" line with N = $NREL, then an OK line
      $T = & $V -m unittest discover -s "$A\40_TESTS" -t "$A\40_TESTS" -v 2>&1; $rc = $LASTEXITCODE
      $T = @($T | ForEach-Object { if ($_ -is [System.Management.Automation.ErrorRecord]) { $_.Exception.Message } else { "$_" } })
      Set-Content -LiteralPath "$X\logs\u4_unittest.txt" -Value $T -Encoding UTF8 -ErrorAction Stop
      if ($rc -ne 0) { throw "U4 FAILED (U4.1 tests): unittest exit $rc (5 = NO TESTS RAN); output in $X\logs\u4_unittest.txt" }
      $L = @($T | ForEach-Object { $_.Trim() } | Where-Object { $_ })
      $ran = @($L | Where-Object { $_ -match '^Ran \d+ tests? in ' })
      if ($ran.Count -ne 1) { throw "U4 FAILED (U4.1 tests): expected one 'Ran <N> tests' line, found $($ran.Count)" }
      $N = [int]([regex]::Match($ran[0], '^Ran (\d+)').Groups[1].Value)
      if ($N -ne $NREL) { throw "U4 FAILED (U4.1 tests): ran $N tests, the release body says $NREL" }
      $i = [array]::IndexOf($L, $ran[0])
      if ($i + 1 -ge $L.Count -or $L[$i + 1] -notmatch '^OK( \(.+\))?$') { throw "U4 FAILED (U4.1 tests): no OK line after '$($ran[0])'" }
      # U4.2 online-backup copy of the live DB into the scratch folder (the live DB is only read)
      & $V -c "import sqlite3,sys;s=sqlite3.connect(sys.argv[1]);d=sqlite3.connect(sys.argv[2]);s.backup(d);d.close();s.close()" "C:\Jarvis\data\jarvis.db" "$X\data\jarvis.db"
      if ($LASTEXITCODE -ne 0) { throw "U4 FAILED (U4.2 backup copy): exit $LASTEXITCODE" }
      if ((Get-Item -LiteralPath "$X\data\jarvis.db" -ErrorAction Stop).Length -le 0) { throw "U4 FAILED (U4.2 backup copy): $X\data\jarvis.db is empty" }
      # U4.3 migrations + integrity_check on the copy only
      & $V "$A\20_SRC\engine.py" --self-check --data "$X\data" --logs "$X\logs" --env-file "C:\Jarvis\jarvis.env"
      if ($LASTEXITCODE -ne 0) { throw "U4 FAILED (U4.3 self-check): exit $LASTEXITCODE" }
  } finally {
      Remove-Item Env:PYTHONPATH, Env:JARVIS_HOME -ErrorAction Stop   # cleanup only; both were set just before try, and no step runs here
  }
  "U4 PASSED: $N tests OK; backup copy and self-check exit 0; scratch folder kept at $X"
```
The doc also carries notes on four points: skipped tests (`OK (skipped=6)` at `ac77690`), why the OK line is read right after `Ran`, robocopy (exit codes 0-7 mean success, 8+ failure; U4 itself runs no robocopy), and the first-deploy gap.

**Rollback consistency: no change to R1-R4 was required, and none was made.**
- R1-R4 use `C:\Jarvis\data\jarvis.db` (plus `-wal`/`-shm`), `C:\Jarvis\releases\<previous tag>\...` and `C:\Jarvis\backups\...`.
- U4 uses the same `C:\Jarvis\data\jarvis.db` (read only), `C:\Jarvis\releases\<tag>\...` and `C:\Jarvis\jarvis.env`.
- U4 writes only under `%TEMP%\jarvis-u4-<ts>`. No R step reads a U4 output.
- Separately, for P1 (`0fba3a0`), I reworded the **evidence note** inside the rollback section ("Why move, not copy"). This is a wording change only; R3's four steps and their behaviour are unchanged. Check with `git diff ac77690 HEAD -- 10_DOCS/PHASE0_GROUND_TRUTH_20261017.md`: the only rollback-section hunk is that note.
- Observation, not changed: `<N>` means the test count in U4 and f.3 item 2, but the schema version in R3 step 4. This naming overlap existed before. Renaming it would touch the rollback text, so it is left for the auditor to judge.

## S1 / T-e5 counts rescoped by path

**Commit `1368acf`.** A new "Counts by path" block in e.2 holds these exact commands, run from the repo root. CONFIRMED on 2026-10-18 under PS 5.1 and 7.6.7, both giving the same values. The `.py` set is identical to `ac77690`.

| Line | Command | Value |
|---|---|---|
| Legacy `.py` files | `$LEG = git ls-files -- main.py core skills scripts \| Where-Object { $_ -like '*.py' }; $LEG.Count` | 16 |
| Legacy lines, physical (blank + comment lines included) | `($LEG \| ForEach-Object { Get-Content -LiteralPath $_ } \| Measure-Object).Count` | 432 |
| Legacy lines, non-empty (`Measure-Object -Line` skips empty lines; comment and whitespace-only lines included) | `(... \| Measure-Object -Line).Lines` | 348 (84 empty, 2 comment-only) |
| New-code `.py` files | `$NEW = git ls-files -- 20_SRC 40_TESTS \| Where-Object { $_ -like '*.py' }; $NEW.Count` | 10 (6 GUI + 4 tests) |
| New-code lines, physical / non-empty | same two forms over `$NEW` | 2487 / 2091 (396 empty) |
| New-code test methods (static, nothing run) | `(Get-ChildItem 40_TESTS -Filter 'test_*.py' \| Where-Object { $_.Name -notin 'test_router.py','test_tracker.py' } \| Select-String -Pattern '^\s+def test_').Count` | 102 (44 + 6 + 35 + 17), equal to the confirmed `Ran 102 tests` of 2026-10-18 |
| All tracked `.py` | `(git ls-files \| Where-Object { $_ -like '*.py' }).Count` | 26 = 16 + 10 |

(In this table, `\|` is the markdown escape for `|`. The doc gives the commands in a plain code block.)

**A gap found and fixed in S1:**
- S1's old rule, "**N >= 8**", was applied to the whole `40_TESTS` discovery. The 96 non-live GUI tests alone satisfy it, so a run with empty legacy tests would have passed.
- S1 now counts the legacy-engine tests on their own line: `discover -p test_router.py` and `-p test_tracker.py`, each n >= 1, and N_legacy >= 8.
- The whole folder is a second line: N_all = N_legacy + N_new, with `OK` or `OK (skipped=k)` (k = 6 today).
- S1 now stages exactly the two new files instead of all of `40_TESTS`, and records both file counts from the `$SNAP` tree.
- T-e1 must reproduce n_router, n_tracker, N_all and k.

**T-e5 now names the exact set it compiles:**
- `$LEG`: the 16 legacy files at their S2 paths in `<B>` (`20_SRC/main.py`, `20_SRC/core`, `20_SRC/skills`, and the four named `30_SCRIPTS/*.py`). Expected 16, the same as the `<A>` count over `main.py core skills scripts`.
- `$NEW`: `20_SRC` and `40_TESTS` in `<B>`, minus `$LEG`. Expected: the new-code count at `<A>` (12 if nothing but S1's two files is added).
- A total check: every tracked `.py` in `<B>` is in one of the two sets.
- `$F = $LEG + $NEW` is the compiled set, and `$F.Count` must equal the sum.
- With `HEAD` for `<A>`, the enumerations return 16 / 10 / 26 (CONFIRMED). The `<B>` form parses and runs (0 legacy at HEAD, by design, since S2 has not happened), but it can only be really checked after S2.

Not changed (suggestion only): Summary item 1 still cites `git ls-files -z '*.py' | xargs -0 cat | wc -l` -> `432`, re-run 2026-10-17. Run today, that command counts all 26 `.py` files. The text is true as a 2026-10-17 record, and the scoped replacement is the "Counts by path" block. Changing Summary item 1 was outside this brief.

## P1: WAL probe provenance

**Outcome: Traces found at the paths below (CONFIRMED by listing).**
- The read-only search, exactly as given in the brief, returned four files:

  | Path | Size | Written | From |
  |---|---|---|---|
  | `C:\Users\Drabsnarg\AppData\Local\Temp\claude\T--010-AITOOLS-JARVIS-ENGINE\41b55f28-7c04-4f7a-9804-7cf8a00c7689\scratchpad\exp\wal\backup.db` | 8192 | 2026-10-17 23:35:33 | **the WAL probe** |
  | `...\41b55f28-7c04-4f7a-9804-7cf8a00c7689\scratchpad\exp\wal\jarvis.db` | 8192 | 2026-10-17 23:35:33 | **the WAL probe** |
  | `C:\Users\Drabsnarg\AppData\Local\Temp\claude\T--010-AITOOLS-JARVIS-ENGINE\7e9df59f-fef9-443d-8476-694d342f6c0d\scratchpad\tm3\j.db` | 8192 | 2026-10-17 17:06:48 | T-m3 query check (Phase 0 f.6) |
  | `C:\Users\Drabsnarg\AppData\Local\Temp\jarvis-dbtest-20261017-170514\t.db` | 40960 | 2026-10-17 17:05:19 | T-db1 (Phase 0 f.5, cited there as its data folder) |

  No `-wal` or `-shm` files were found. No database was opened.
- **Provenance, CONFIRMED.** The earlier session's own log is on disk: `C:\Users\Drabsnarg\.claude\projects\T--010-AITOOLS-JARVIS-ENGINE\41b55f28-7c04-4f7a-9804-7cf8a00c7689.jsonl`. I searched it read-only; line 94 is the tool call and line 95 its result.
  - The probe was one Bash call at 2026-10-18T03:35:31Z, which is 2026-10-17 23:35:31 -0400, about 1.5 minutes before commit `841b32d`.
  - It ran `S=".../41b55f28-.../scratchpad"; mkdir -p "$S/exp" && cd "$S/exp"`, wrote `prompt_probe.py` and `wal_probe.py` with heredocs, and then ran `"$PY" wal_probe.py "$S/exp/wal"`.
  - The recorded output is exactly the three lines the handoff quotes (`wal exists before restore: True 432632`; `copy-restore integrity: ok | rows: 550 | tables: ['t', 'extra']`; `move-restore integrity: ok | rows: 50`).
  - The executed script is still on disk at `...\41b55f28-...\scratchpad\exp\wal_probe.py`, SHA256 `1E65DA57A90578605A3E03C15C544666B2F607A988B2DD512116CEBCC061E092`.
- **What it wrote:**
  - `$S\exp\` (mkdir), `$S\exp\prompt_probe.py`, `$S\exp\wal_probe.py`, and `$S\exp\wal\` (os.makedirs);
  - in `$S\exp\wal\`: `jarvis.db`, `jarvis.db-wal`, `jarvis.db-shm` and `backup.db`.
  - The sidecars are gone: the probe deleted them itself, and the clean close removed the last WAL. `jarvis.db` and `backup.db` remain.
  - The full verbatim command, output, script and listing are in `70_LOGS/p1_wal_probe_provenance_20261018.txt`. 70_LOGS is gitignored, so that file is local only, and this handoff is the committed copy.
- **Could a real Jarvis database have been touched? No: CONFIRMED.**
  - Every file operation in the executed script uses a path under `sys.argv[1]`, and the logged argument is `$S/exp/wal`.
  - The child process connects only to that folder's `jarvis.db`.
  - `C:\Jarvis` does not exist (`Test-Path` -> `False`), and this repo has no `data\` folder.
- **Corrections recorded in the doc (`0fba3a0`):**
  - The rollback evidence note now says the probe **removed** (deleted) the failed set inside its scratch folder; its `move-restore` label overstated this. R3 moves the set.
  - That a move gives the same result is labelled HYPOTHESIS until f.3 test (e) runs.
  - The note names the session, the time, the directory argument, and the log file.
- **The handoff's printed copy of `wal_probe.py` was not the exact executed file.** The executed file has different comments and a `try/except` around the copy-restore print. The statements that create, write, back up, copy and delete are the same.
- **Codex's re-run command** (`rg -uuu -n --glob '*.log' --glob '*.py' --glob '*.txt' 'wal_probe|550|copy-restore|move-restore|scratchpad' 70_LOGS`) will now find the record in `70_LOGS/p1_wal_probe_provenance_20261018.txt`.

**Standing rule added** to RESUME OPEN ASSUMPTIONS: "Any experiment records where it ran, what it executed, and every path it wrote, in that session's handoff." This session follows it below.

## Experiments run this session (per the new standing rule)

All of them ran in this session's scratchpad, `C:\Users\Drabsnarg\AppData\Local\Temp\claude\T--010-AITOOLS-JARVIS-ENGINE\3ad5753a-c440-4f1c-b1fb-1260b185f38a\scratchpad\` (below: `$SP`). Each was run with `powershell.exe` 5.1.26100 and with `pwsh` 7.6.7, using `-NoProfile -ExecutionPolicy Bypass -File`. None is U4, and none imports or runs repo code.

1. **`$SP\ps_probe.ps1`**: generic PowerShell/unittest behaviour.
   - It ran: `python -c` stubs that write to stderr and exit 3 / 1 / 0; a call to the nonexistent `C:\nonexistent-dir\python.exe`; and stdlib `python -B -m unittest discover` on `$SP\ut\test_probe.py`, which has one plain test and one class with `skipUnless(False)` holding 2 tests.
   - It wrote `$SP\ut\` and `$SP\ut\test_probe.py`. No `__pycache__` (`-B`).
   - Results (same in both versions unless stated):
     - `2>&1` under `Continue` -> exit 3 kept, no exception;
     - a later success resets `$LASTEXITCODE` to 0;
     - `EAP=Stop` plus `2>&1` -> **5.1 throws `RemoteException`**, 7.6.7 does not;
     - a missing exe -> the next statement still runs;
     - class skip -> `Ran 3 tests`, `OK (skipped=2)`, exit 0;
     - throw inside try/finally -> finally runs, and nothing after the throw runs.
   - Also: an empty stderr line given as `"$_"` reads `System.Management.Automation.RemoteException` in 5.1.
2. **`$SP\ps_probe2.ps1`**: `$_.Exception.Message` stringification of a stub's stderr gives clean lines (`[a] [] [Ran 2 tests in 0.0s] [] [OK]`) in both versions. It wrote only itself.
3. **`$SP\parse_u4.ps1`**: this extracts the U4 block from the doc and **only parses it** (`Parser::ParseInput`): 0 errors as written and with `<N>` replaced. It also evaluates `<N>` alone as a statement, which gives an empty value and a refusing guard. It runs `Test-Path` on a literal `<tag>` path, which returns `False`. It wrote only itself.
4. **`$SP\check_counts.ps1`**: this runs the doc's "Counts by path" lines as written (only `git ls-files`, `Get-Content` and `Select-String` over the repo, all read-only) and the T-e5 enumerations with `HEAD`; it also parse-checks T-e5. All values matched. It wrote only itself.
5. **`$SP\p1_record.ps1`**: this reads the earlier session log (lines 94-95) and `wal_probe.py` (as text), and writes `T:\010_AITOOLS\JARVIS-ENGINE\70_LOGS\p1_wal_probe_provenance_20261018.txt` (9664 bytes). It refuses if T: is not `AITOOLS` or the file already exists.

Also read-only this session: the `%TEMP%` search and listings, `Get-FileHash` of the two probe scripts, and the earlier session's log.

## CJ's manual GUI verification

CJ reported on 2026-10-18 that, while running the GUI on this laptop (machine `CJ`, not DRABSNARGS-PC):
- the run script launched it and the browser opened;
- clicking Open in terminal on JARVIS-ENGINE opened a terminal in that folder with nothing typed;
- the plain-English cards read well;
- Ctrl+C stopped the server cleanly.

These four are moved to **CONFIRMED (reported by CJ, manual check)** in RESUME. The builder did not observe them.

Still UNVERIFIED:
- running on DRABSNARGS-PC;
- which program opened (wt.exe or the PowerShell fallback) and the toast text, which the report does not cover;
- the PowerShell fallback in a real console;
- T: unplugged mid-refresh;
- `git` missing from PATH.

## D20 (recorded only, not built), commit `bc43f2c`

- Each project gets three expandable sections:
  - "What happened": the existing summary.
  - "Decisions made": plain words, each linked to its source doc.
  - "What it needs from you": every open question or decision waiting on CJ.
- A "Needs you" inbox at the top collects every "needs from CJ" item across all projects.
- Sources, in priority order:
  1. RESUME `PLAIN SUMMARY:` / `DECISIONS (plain):` / `NEEDS FROM CJ:`, written by the agents; the templates are owned by AITOOLS-PROTOCOL.
  2. The handoff's "Needs CJ decision" section, labelled "from the handoff".
  3. Later, an AI rewrite lane (local or Claude only, D8).
- Whose turn: when RESUME is newer than the newest handoff and audit, RESUME's next action and owner wins. This fixes the TECH-RESOURCES gap.
- Build: in the round after the combined Codex audit.
- NEW component rows: N19 dropdowns, N20 Needs-you inbox, N21 RESUME-owner turn rule. Counts are now 55 rows: KEEP 2 / ADAPT 24 / DROP 7 / NEW 22.
- Proposed defaults, marked as proposed:
  - "newer" = the last commit touching `RESUME.md` vs the add-commit time of the newest handoff and audit, with uncommitted edits not counted;
  - an unreadable owner falls back to file order;
  - the fallback reads only the newest handoff.
- D1-D19 are identical to `ac77690`. Checked by comparing the D1..D19 line span of `git show ac77690:10_DOCS/OPENJARVIS_PARITY_MAP.md` with the same span of `git show HEAD:...` after `bc43f2c` -> `True`. The U4 block in this handoff was also checked character-for-character against the doc -> `True`.
- Also updated in the map, as non-decision text:
  - the status line (mentions D20);
  - the section 1 note that F1/U4 and P1 were "still open" (now: fixed, awaiting audit);
  - row N13's "ours today" cell (same fact).

## Files touched
- `10_DOCS/PHASE0_GROUND_TRUTH_20261017.md`: commits `0c9f794`, `1368acf`, `0fba3a0`, `76223f8`.
- `10_DOCS/OPENJARVIS_PARITY_MAP.md`: commit `bc43f2c`.
- `RESUME.md` and this handoff: the handoff commit.
- `70_LOGS/p1_wal_probe_provenance_20261018.txt`: new, gitignored, local only.
- Outside the repo: only this session's scratchpad (listed above). Nothing was deleted or moved anywhere.

## CONFIRMED vs UNVERIFIED
- **CONFIRMED (ran it, saw it):**
  - the preconditions;
  - every value in "Counts by path", under both PowerShell versions;
  - the T-e5 `<A>` enumerations with `HEAD` (16 / 10 / 26);
  - U4 and T-e5 parse with 0 errors under both versions;
  - the probe results listed above;
  - the `%TEMP%` listing;
  - the P1 provenance from the earlier session's log and the on-disk script hash;
  - `C:\Jarvis` and repo `data\` absent;
  - no `__pycache__` in the repo;
  - protected paths unchanged;
  - D1-D19 unchanged.
- **CONFIRMED (reported by CJ, manual check):** the four GUI items above.
- **CONFIRMED by reading only:**
  - the GUI tests put `20_SRC` on `sys.path` themselves;
  - every test class subclasses `unittest.TestCase` directly;
  - `test_gui_live.py`'s class-level `skipUnless`;
  - the GUI turn logic does not use RESUME's next action (`collect.py:76`, `README.md:105`).
- **UNVERIFIED:**
  - **U4 as a whole.** `engine.py`, `deploy-engine.ps1` and any release do not exist, and the brief forbade running it. Settle: in Phase 1 step 1.8, run U4 inside `deploy-engine.ps1` on a fixture release with disposable C: data, three times (passing, failing test, wrong `<N>`). Each failure prints its `U4 FAILED (U4.1 tests)` line, and no `$X\data\jarvis.db` is created.
  - **S1, T-e1 and T-e5 end-to-end.** Commits A and B do not exist yet. Settle: Phase 1 step 1.1, as written in e.2.
  - The `<B>` path list of T-e5 can only be checked after S2.
  - That `OK (skipped=6)` is the exact summary line for the real suite without `JARVIS_GUI_LIVE`. This is inferred from the class skip probe and the 102 count. Settle: `python -B -m unittest discover -s 40_TESTS -t 40_TESTS` with `JARVIS_GUI_LIVE` unset; expect `Ran 102 tests` and `OK (skipped=6)`. Not run: the brief forbade running repo tests.
  - **HYPOTHESIS:** that moving the failed set (R3) behaves like the probe's delete. Settle: f.3 test (e).

## Known issues and limitations
- f.3 has no first-deploy path. U4.0 now refuses when there is no live DB.
- `<N>` names two different numbers in f.3: the test count (U4, item 2) and the schema version (R3 step 4). Left as is (see the F1 section).
- Summary item 1's whole-repo command is now historical (see S1/T-e5).
- The P1 provenance relies on a Claude Code session log in the user profile, which is not part of the repo and may be pruned. The `70_LOGS` record and this handoff keep the facts.
- Rule deviation, as in earlier rounds: the probes are `.ps1` files in the session scratchpad, not in `30_SCRIPTS`, because the brief forbade touching `30_SCRIPTS`.

## Needs CJ decision
1. **Leftover experiment files in `%TEMP%`** (not deleted, per the brief). Suggestion: keep them until the combined audit closes, because they are evidence for P1, T-db1 and T-m3. Then delete them, using one command per folder:
   ```powershell
   Remove-Item -LiteralPath "C:\Users\Drabsnarg\AppData\Local\Temp\claude\T--010-AITOOLS-JARVIS-ENGINE\41b55f28-7c04-4f7a-9804-7cf8a00c7689\scratchpad\exp\wal" -Recurse   # WAL probe: jarvis.db, backup.db
   Remove-Item -LiteralPath "C:\Users\Drabsnarg\AppData\Local\Temp\jarvis-dbtest-20261017-170514" -Recurse                                                        # T-db1: t.db, writer.py, out.txt
   Remove-Item -LiteralPath "C:\Users\Drabsnarg\AppData\Local\Temp\claude\T--010-AITOOLS-JARVIS-ENGINE\7e9df59f-fef9-443d-8476-694d342f6c0d\scratchpad\tm3" -Recurse   # T-m3 query check: j.db
   ```
2. **D20's three proposed defaults** (see D20 Default in the map): how "newer" is measured, the fallback when the owner can't be read, and newest-handoff-only.
3. **Still open from earlier handoffs:**
   - `READY WITH MINOR FIXES` = Claude Code's turn;
   - use STATUS.json only while it is fresh;
   - "Turn unclear" for ties, plus the extra plain templates;
   - build-order approval;
   - the baseline update in AITOOLS-PROTOCOL;
   - map section 6;
   - Phase 0 Q4, Q5, Q7-Q11.
4. **Dispatch the combined Codex audit** below.

## AUDIT SCOPE FOR CODEX

One combined audit. In git, `X..Y` excludes X itself, so each range below is written `X^..Y` to include its first commit.

1. **This session: F1/U4, S1/T-e5, P1** (plus D20, see item 2). Range `ac77690..HEAD`: `0c9f794`, `1368acf`, `0fba3a0`, `76223f8`, `bc43f2c`, and the handoff commit that adds this file.
   - F1: does f.3 U4 now meet reaudit2's recommended fix (immediate per-command abort, test count, successful backup, explicit paths kept)? Is R1-R4 behaviour unchanged (the only rollback-section hunk is the evidence note)?
   - S1/T-e5: re-run the "Counts by path" block (read-only). Does S1 now keep GUI tests from satisfying the legacy N >= 8? Do T-e1 and T-e5 name exact sets with derived, not hard-coded, expectations for new code?
   - P1: compare the doc note and this handoff with `70_LOGS/p1_wal_probe_provenance_20261018.txt`, the `%TEMP%` listing, and (if you choose) lines 94-95 of the earlier session log.
2. **`10_DOCS/OPENJARVIS_PARITY_MAP.md`, D1-D20.** Range `6c52f17^..HEAD -- 10_DOCS/OPENJARVIS_PARITY_MAP.md`: `6c52f17` (D1-D16), `d9fc3b8` (D17), `7fca0b7` (D17 update, D18, D19), `bc43f2c` (D20). Handoffs:
   - `50_HANDOFF/HANDOFF_20261018_openjarvis-parity-map.md`;
   - the D17-D19 parts of the two GUI handoffs;
   - this one.

   This document has never been audited.
3. **GUI alpha.** Range `2181f5f^..dc9f96d`: `2181f5f`, `f5b4522`, `d97dd4e`, `85f6268`, `d9fc3b8`, `dc9f96d`. Handoff `50_HANDOFF/HANDOFF_20261018_gui-alpha.md`.
4. **Terminal launcher and plain layer.** Range `9f6899b^..ac77690`: `9f6899b`, `d814fce`, `779f960`, `4a205a2`, `17ccba3`, `8e5b547`, `2460b07`, `7fca0b7`, `ac77690`. Handoff `50_HANDOFF/HANDOFF_20261018_gui-terminal-plain.md`.

For 3 and 4: the earlier handoffs give the test command, which is Codex's call to run: `python -B -m unittest discover -s 40_TESTS -t 40_TESTS`, with the live part opt-in through `JARVIS_GUI_LIVE=1`. CJ's manual checks (above) cover the real terminal launch, browser opening and Ctrl+C on machine CJ only.
