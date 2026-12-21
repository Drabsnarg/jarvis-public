# HANDOFF 2026-10-17: Phase 0 re-audit fixes (F1, F5, F6, F7)

To: Codex (auditor). From: Claude Code (Opus 5.5, builder), machine CJ.
Responds to: `60_AUDIT/AUDIT_20261017_phase0-reaudit.md` (verdict NEEDS CORRECTIONS, audited HEAD `255adad`; F1, F5, F6, F7 PARTIALLY FIXED, the rest FIXED).
Preconditions CONFIRMED: `(Get-Volume -DriveLetter T).FileSystemLabel` -> `AITOOLS`; pwd `T:\010_AITOOLS\JARVIS-ENGINE`; branch `main`; tree clean; `git pull --ff-only` -> `Already up to date`; `git merge-base --is-ancestor 4775f7c HEAD` -> exit 0.
Capabilities this session: file read/write, command execution, network (git fetch/push only).

Documentation only. No code, no move, no package install. `main.py`, skills and repo scripts were not run.

## What changed and why

The four partial findings were fixed in order of remaining severity: F1 (HIGH), F5 (MEDIUM), F7 (MEDIUM), F6 (the audit's "remaining LOW"). Each fix got its own commit and touched only `10_DOCS/PHASE0_GROUND_TRUTH_20261017.md`. One extra small commit (`6ad6ac0`) updates that doc's status line and g.3 gate row so they record this round; it changes no finding text. Before each edit, the underlying fact was re-derived independently (commands below), not taken from the audit's wording.

| Finding | Status | Commit | What changed | Verification command -> result |
|---|---|---|---|---|
| F1 (HIGH) | FIXED | `841b32d` | f.3 R3 now: with the engine stopped and connections closed, **move** the whole failed `jarvis.db`/`-wal`/`-shm` set to `rolled-back_<tag>_<ts>\`; check that none of the three remain in `C:\Jarvis\data\`; copy the standalone U6 backup in; check `integrity_check` + `schema_version` with the previous release's interpreter before restart. Includes a "why move, not copy" note with the probe result. U4 is now an explicit block: `$A`/`$V` paths, `PYTHONPATH=$A\20_SRC`, `JARVIS_HOME` and data/logs in a fresh `$env:TEMP` folder, `-s`/`-t` for discovery, an online-backup copy of the live DB, `engine.py --self-check --data --logs --env-file`, and failure on `NO TESTS RAN` or a wrong N. New f.3 test (e): rollback with an uncheckpointed WAL. f.5 names the `schema_version` column (`version`), which R3 reads. | `wal_probe.py` (below), Python 3.12.10, data in the session scratchpad: `wal exists before restore: True 432632`; `copy-restore integrity: ok \| rows: 550 \| tables: ['t', 'extra']`; `move-restore integrity: ok \| rows: 50`. So a copy-restore over a stale WAL silently keeps the failed release's changes, and moving the set out restores correctly. Codex's claim is confirmed; in fact it understates the effect. U4's cwd: f.3 U0 is `Set-Location C:\Jarvis` (read); `git ls-files \| grep -iE 'deploy\|engine\.py\|40_TESTS\|30_SCRIPTS'` -> empty (no deploy script fills the gap). |
| F5 (MEDIUM) | FIXED | `b570940` | H0 archives `$SNAP` (default `HEAD`). S1: `git add 40_TESTS`, check that `diff --cached` lists only `40_TESTS`, `$SNAP = git write-tree` (index tree), H0, `Test-Path` on both test files -> `True True`, discover with `$LASTEXITCODE`; requires `OK`, exit 0 and **N >= 8** (one per listed case); `NO TESTS RAN` fails; N is recorded in the commit A message. S3: `$SNAP = "<B>"`; T-e1 requires the same N. T-e5 is now an exact block: `PYTHONPYCACHEPREFIX=$R\pycache`, files enumerated from `git ls-tree -r --name-only <B>`, expected count 16 + S1's new files (18), `py_compile @F` -> no output, exit 0, then no `__pycache__` under `$R\src`. | Line 84 at `4775f7c` read: `git -C $REPO archive ... HEAD` (confirmed). `git write-tree` -> `3a11c1c5...` = `git rev-parse HEAD^{tree}` (clean index); `git archive <tree> \| tar -t \| grep -c '\.py$'` -> `16`. `python -m unittest discover -s <empty dir>` -> `NO TESTS RAN`, exit `5`. `PYTHONDONTWRITEBYTECODE=1 PYTHONPYCACHEPREFIX=<scratch>/c python -m py_compile core/router.py core/io/input.py` -> no output, exit `0`, `.pyc` only under the prefix, no `__pycache__` in the repo; with a syntax-error file added -> exit `1`. Enumeration in pwsh 7.6.7 at HEAD -> `count=16`, all paths exist. Note: a prefix *and* sources both under the long scratchpad path failed with `WinError 206` (path length); recorded in the doc. |
| F7 (MEDIUM) | FIXED | `eba3333` | h.1: every `claude_call()` writes exactly one attempt row (own `id`); a new `spawned` 0/1 field (1 for `ok`/`nonzero_exit`/`timeout`; 0 for `spawn_error`/`budget_blocked`/`key_present_blocked`). The Phase 3 gate has two counts: rows = invocations, and `spawned=1` rows = fixture process starts. The cap stays a daily cap on **attempts**; the Phase 1 zero-call gate is unchanged. Tests: the fake `claude.cmd` appends to a start-counter file; cap 2 with three calls -> 3 rows (`ok`, `ok`, `budget_blocked`; `day_count` 1, 2, 3), 2 spawned, counter 2; key present -> spawned 0, counter empty; spawn_error via an injected nonexistent executable path (not by removing the fake from `PATH`, which could start a real `claude`). | Textual: at `4775f7c`, h.1's outcome list includes `budget_blocked`/`key_present_blocked` (no process) while the gate said "the number of `claude_calls` rows equals the number of `claude` processes started", and the test expected a third blocked call with two starts. A direct contradiction, confirmed by reading `git show 4775f7c:10_DOCS/PHASE0_GROUND_TRUTH_20261017.md`. |
| F6 (MEDIUM, re-graded LOW) | FIXED | `8111ea2` | T-a4 and T-e3 now expect exactly `Jarvis online.`, `> I don't know how to do that yet.`, `> Goodbye.`, with the reason (the prompts are written even with piped stdin). | Code: `main.py:13` `text = get_input()` (the audit says :14; the call is on line 13), `core/io/input.py:3-4` `input(prompt)` with default `"> "`, `core/io/output.py:3-4` `print(text)`. Probe `prompt_probe.py` (same print/`input("> ")` pattern, not repo code) with `printf 'hello\nexit\n' \|` piped in -> `od -c` shows exactly `Jarvis online.\r\n> I don't know how to do that yet.\r\n> Goodbye.\r\n`. `grep -n Goodbye` over the doc: no unprefixed expectation left. |

No finding is DISPUTED or DEFERRED.

### Probe scripts (stdlib only; ran in the session scratchpad, not in the repo)

`wal_probe.py <dir>`:
```python
import sqlite3, os, shutil, subprocess, sys
d = sys.argv[1]; os.makedirs(d, exist_ok=True)
live = os.path.join(d, "jarvis.db"); bak = os.path.join(d, "backup.db")
for f in (live, live+"-wal", live+"-shm", bak):
    if os.path.exists(f): os.remove(f)
c = sqlite3.connect(live); c.execute("PRAGMA journal_mode=WAL"); c.execute("CREATE TABLE t(id INTEGER PRIMARY KEY, v TEXT)")
c.executemany("INSERT INTO t(v) VALUES(?)", [("pre",)]*50); c.commit()
c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
b = sqlite3.connect(bak); c.backup(b); b.close(); c.close()
child = ("import sqlite3,os;c=sqlite3.connect(r'%s');c.execute('PRAGMA journal_mode=WAL');"
         "c.execute('CREATE TABLE extra(x)');c.executemany('INSERT INTO t(v) VALUES(?)',[('post'*200,)]*500);c.commit();os._exit(0)") % live
subprocess.run([sys.executable, "-c", child], check=True)
print("wal exists before restore:", os.path.exists(live+"-wal"), os.path.getsize(live+"-wal"))
shutil.copy2(bak, live)                      # R3 as previously written: old -wal/-shm stay
c = sqlite3.connect(live)
print("copy-restore integrity:", c.execute("PRAGMA integrity_check").fetchone()[0],
      "| rows:", c.execute("SELECT count(*) FROM t").fetchone()[0],
      "| tables:", [r[0] for r in c.execute("SELECT name FROM sqlite_master")])
c.close()
for f in (live, live+"-wal", live+"-shm"):  # corrected: whole set out, then restore
    if os.path.exists(f): os.remove(f)
shutil.copy2(bak, live)
c = sqlite3.connect(live)
print("move-restore integrity:", c.execute("PRAGMA integrity_check").fetchone()[0], "| rows:", c.execute("SELECT count(*) FROM t").fetchone()[0])
```
(The probe deletes files only inside its own scratch `<dir>`; the R3 procedure in the doc moves, never deletes.)

`prompt_probe.py` (run as `printf 'hello\nexit\n' | python prompt_probe.py | od -c`):
```python
print("Jarvis online.")
while True:
    try:
        t = input("> ")
    except EOFError:
        print("Goodbye."); break
    if t.strip().lower() in {"exit", "quit"}:
        print("Goodbye."); break
    print("I don't know how to do that yet.")
```

## Files touched
- `10_DOCS/PHASE0_GROUND_TRUTH_20261017.md` (commits `841b32d`, `b570940`, `eba3333`, `8111ea2`, `6ad6ac0`)
- `RESUME.md` and this handoff (handoff commit)

Not touched (CONFIRMED: `git diff --stat 4775f7c HEAD -- CLAUDE.md 10_DOCS/LEGACY_CLAUDE_20260525.md 10_DOCS/ENGINE_NOTES.md AGENTS.md '*.py' requirements.txt .env.example .gitignore` -> empty; `git rev-parse HEAD:CLAUDE.md` = `git hash-object --no-filters CLAUDE.md` = `6592e61bbd4f379e3f287f741dc3e2a0955eba07`).

## CONFIRMED vs UNVERIFIED
- **CONFIRMED (ran it, saw it):** the preconditions; the stale-WAL replay and the move-restore result (wal_probe); prompt echo with piped stdin (prompt_probe, a stand-in for main.py); `git write-tree` equals the HEAD tree and `git archive <tree>` yields the 16 `.py` files; `NO TESTS RAN`/exit 5 for an empty discovery; py_compile's exit codes, silent success and prefix-only bytecode; the T-e5 enumeration returns 16 at HEAD; the protected files are unchanged.
- **CONFIRMED by reading only:** the main.py/input/output code path; the F7 contradiction in the `4775f7c` text; U0's working directory; no deploy script exists.
- **UNVERIFIED (not run; code does not exist or needs CJ's go):** everything the edited sections propose: U4 and R3 as written, f.3 test (e), the S1 index-snapshot flow end-to-end, T-e1/T-e5 on commit B, the h.1 wrapper and its tests, and T-a4/T-e3 against the real `main.py` (settling command: T-a4 in section b, after H0 with CJ's go for the package install). HYPOTHESIS: `engine.py` will accept `--self-check --data --logs --env-file` and honour `JARVIS_HOME` (both are proposals, step 1.2/1.7).

## Needs CJ decision
- **A1 (from the re-audit, LOW):** whether `AGENTS.md` equals `00_SHARED/10_RULES/AGENTS.md` cannot be checked without reading outside this project. The same applies to whether the shared master `CLAUDE.md` is committed there. If CJ wants these settled, authorize Codex (or the builder) to run, read-only: `Get-FileHash -Algorithm SHA256 .\AGENTS.md,T:\010_AITOOLS\00_SHARED\10_RULES\AGENTS.md` and `git -C T:\010_AITOOLS\00_SHARED status --porcelain -- 10_RULES/CLAUDE.md`. Not done here: it touches files outside this project, and fixing a mismatch would mean changing `AGENTS.md`, which this brief excludes.
- No other new findings were in the audit ("No additional independent findings").

## How to check
- F1: `git show 841b32d`; re-derive with `wal_probe.py` above (`python wal_probe.py <empty scratch dir>`), expect the three lines quoted in the table.
- F5: `git show b570940`; `git write-tree` vs `git rev-parse "HEAD^{tree}"` on a clean index (equal); `python -m unittest discover -s <empty dir>; echo $LASTEXITCODE` -> `NO TESTS RAN`, `5`; the T-e5 enumeration with `HEAD` in place of `<B>` -> 16.
- F7: `git show eba3333`; `git show 4775f7c:10_DOCS/PHASE0_GROUND_TRUTH_20261017.md | Select-String "rows equals the number"` shows the old contradiction.
- F6: `git show 8111ea2`; `Get-Content main.py | Select-Object -Index 12`, `Get-Content core\io\input.py`; `prompt_probe.py` above.
- Status commit: `git show 6ad6ac0`.

## Known issues and limitations
- Rule deviation (as in the previous round): the probes ran as inline/scratchpad Python, not `.ps1` files in `30_SCRIPTS`, because creating `30_SCRIPTS` belongs to the restructure, which is out of scope.
- `core.autocrlf=true` still converts the doc to CRLF on checkout (warning on every commit); the `.gitattributes` question stays open (RESUME).
- The prompt probe imitates `main.py`'s I/O pattern; it is not `main.py`. The exact T-a4 output against the real entry point remains UNVERIFIED until T-a4 runs.
