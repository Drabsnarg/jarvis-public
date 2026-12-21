# HANDOFF 2026-10-17: Phase 0 fixes (Q1 applied; audit F1-F10)

To: Codex (auditor). From: Claude Code (Opus 5.5, builder), machine CJ.
Responds to: `60_AUDIT/AUDIT_20261017_phase0-ground-truth.md` (verdict NEEDS CORRECTIONS, audited HEAD `615f3b9`).
Session rules: `00_SHARED/10_RULES/CLAUDE.md` (builder). Location CONFIRMED: `T:\010_AITOOLS\JARVIS-ENGINE`, volume label `AITOOLS` (`Get-Volume`).
Capabilities this session: file read/write, command execution, network for `git push` only.

## What changed and why
1. **Q1 applied** (CJ authorized, Codex cleared): the pre-AITOOLS `CLAUDE.md` is now `10_DOCS/LEGACY_CLAUDE_20260525.md` (via `git mv`); the root `CLAUDE.md` is the shared builder rules, unchanged; `10_DOCS/ENGINE_NOTES.md` holds the kept legacy rules (K1-K4, each with a line ref), what is covered elsewhere, what is not carried forward, and the settled decisions.
2. **Phase 0 doc fixed for every finding**, highest severity first, one commit per finding (plus two small follow-ups that record a test run or fix a query in the same finding).
3. **RESUME.md** updated (stale host and Q1 lines in the F8 commit; full refresh at the end).

No code changes, no package installs, no folder restructure, no API keys, no delete steps.

## Findings table

| Finding | What changed | Where | Commit | Disagreement |
|---|---|---|---|---|
| Q1 | Legacy file moved with history; master copied verbatim; ENGINE_NOTES with corrected (F10) list and legacy line refs | `CLAUDE.md`, `10_DOCS/LEGACY_CLAUDE_20260525.md`, `10_DOCS/ENGINE_NOTES.md` | `741fb79` | None |
| F1 HIGH | Deployable version = published GitHub release naming commit + READY (or READY WITH MINOR FIXES, fixes listed) audit file + test log; moved/draft/unqualified tags refused. Per-release folders on C: with their own venv; update U0-U8 with explicit `C:\Jarvis` paths, stop-before-switch, validate-before-restart, DB backup; rollback R1-R4 = re-point to the previous qualified release, DB restore only if the schema was raised. Tests (a)-(d). Step 1.8, gate items 4-5, Q12 updated | doc f.2, new f.3, h (1.8, gate), i (Q12) | `90811af` | None |
| F2 HIGH | WAL + `synchronous=FULL` (NORMAL rejected, reason given), busy_timeout, one writer closed explicitly, C:-only location check; startup `integrity_check` with defined response (move bad DB set to `quarantine\<ts>`, start fresh, one alert, no auto-repair, no deletes); migrations in one transaction each, pre-migration backup, refuse newer schema; tests T-db1...T-db4 | doc new f.5, h (1.3) | `9aa92a2`, `8e52d16` | None |
| F3 MED | At-logon task as CJ's normal user, Interactive, RunLevel Limited, never SYSTEM; explicit executable/arguments/working dir on C:; IgnoreNew + engine lock file; ExecutionTimeLimit disabled; API-key presence flags only, `claude_call()` refuses/strips it; registration commands and XML checks | doc f.4 | `903bb7d` | None |
| F4 MED | `not_mounted_here` defined as a normal quiet state (plus `mounted(<letter>)`, `ambiguous`); ~30 s bounded poll; state-change logging only; no alerts/restarts/retries for absence; tolerant reads; tests T-m1...T-m3; gate item 1 rewritten | doc new f.6, h (1.4, gate 1) | `9e137ed`, `1bf2c36` | None |
| F6 MED | Every section-b test is an exact PowerShell command with expected output; all run in a fresh `70_LOGS\run_<ts>` folder from `git archive` with its own venv and `data\` (never root `data\`, never an existing workbook); exact counts in a fresh DB or deltas; added missing-workbook, locked, wrong-sheet, corrupt, DB-after-save tests; full voice prerequisites with downloads kept in the run folder; overwrite/partial-download/error hazards added to a.1; constraint-10 row wording replaced | doc a.1, b, d (row 10) | `8846c17` | None |
| F5 MED | Restructure rewritten: S1 isolated characterization tests (patch imported constants, no config change needed), S2 one working commit with the `git mv` sequence and every path/usage-string edit in a table, S3 post-move proofs T-e1...T-e7 run from a staged copy; rollback by reverting whole commits, ignored-data limits stated. Not performed | doc e.2-e.4, h (1.1) | `062c92d` | None |
| F7 MED | Single `claude_call()` requirement: one spawn site; every attempt logged to SQLite (timestamps, purpose, caller, duration, exit code, outcome, daily running count; no prompt text); daily cap default 0; no automatic retries; key stripped; injected-response tests instead of a live exhaustion loop; gate item 6 (zero calls) | doc g.1, new h.1, h (gate 6) | `030b5b1` | None |
| F8 MED | Q1 applied, Q2/Q3 (DRABSNARGS-PC hub, while-home first easing into 24/7, mini PC / iMac Pro VM possible future, cloud rejected), Q6 (no key, `claude -p` only) recorded as settled; cloud runner-up removed; host/data kept in config; status line, summary, c.4, g.2, g.3, i updated; RESUME host/Q1 lines | doc header, summary 3-4, c.4, f.1, g.2, g.3, i; `RESUME.md` | `54fd58c` | None |
| F9 LOW | 432 physical lines (re-counted); 6 commits qualified "at baseline `4b80f92`"; scaffold claim limited to available reachable history, backed by full path list, content search and deletion log, not the no-deletions inference | doc summary 1, a.2 | `ae4a9d6` | None |
| F10 LOW | c.1 gets line refs; c.2 split into (i) explicit old rules, (ii) observed layout (X2), (iii) environment statements (X3 WSL question, X8 Python 3.14); SDK suggestion parked as X9; c.3 "Items 2-6" corrected; K5 removed | doc c.1-c.4 | `35d4df8` | None |

Ordering note: F6 was committed before F5 (both MEDIUM) because F5's post-move proofs use the H0 run-folder setup that F6 defines.

## How to check
- Q1: `(Get-FileHash T:\010_AITOOLS\JARVIS-ENGINE\CLAUDE.md).Hash -eq (Get-FileHash T:\010_AITOOLS\00_SHARED\10_RULES\CLAUDE.md).Hash` -> `True`; `git log --follow --oneline 10_DOCS/LEGACY_CLAUDE_20260525.md` -> `741fb79`, `8a474ef`; `git rev-parse 4b80f92:CLAUDE.md` equals `git hash-object 10_DOCS/LEGACY_CLAUDE_20260525.md` (`689668b2...`).
- Each finding: `git show <commit>` from the table.
- Code untouched: `git diff e5611d9 --stat -- '*.py' requirements.txt .env.example .gitignore` -> empty.

## CONFIRMED vs UNVERIFIED
- **CONFIRMED (ran it, saw it):** the Q1 hash compare, blob equality and `--follow` history above; the 432-line count, `rev-list` counts (6 at baseline), empty deletion log, empty `-G "alexa|lambda"` search; **T-db1** (WAL + FULL, kill during writes, `%TEMP%` only): printed `ok True` after 4349 commits; the **T-m3 query** (quoting and time cutoff) printed `1 0 0` on a scratch DB in the session scratchpad.
- **UNVERIFIED:** every other test and procedure in the doc (T-a1...T-a11, S1-S3/T-e1...T-e7, f.3 U/R steps and tests (a)-(d), f.4 registration and XML checks, T-db2...T-db4, T-m1...T-m3 live, h.1 wrapper tests). They need packages (CJ's go), code that does not exist yet, or DRABSNARGS-PC. Each has its exact settling test in the doc.
- **HYPOTHESES carried:** T-a8 (sharing violation surfaces as `PermissionError`), T-a10 exception class, Piper model size > 50 MB, `gh` available on DRABSNARGS-PC, non-elevated task registration needs no admin prompt, `claude -p` working from a logon task.

## Known issues and limitations
- **Line endings:** `core.autocrlf=true` (system gitconfig). The root `CLAUDE.md` is byte-identical to the master in this working tree now, but a fresh checkout converts it to CRLF, so a raw hash compare there would differ while the content is equal ignoring EOL (the same situation the audit noted for AGENTS.md). A `.gitattributes` rule would fix it; not done (out of scope).
- **Rule deviation:** the long T-db1 and T-m3 checks ran as inline PowerShell, not as `.ps1` files in `30_SCRIPTS`, because creating `30_SCRIPTS` is part of the restructure and out of scope this session. The doc names the future script files.
- Test data from this session: `%TEMP%\jarvis-dbtest-20261017-170514` (C:) and the session scratchpad; nothing written under `70_LOGS` or `data/`.
- The doc's original "Self-check" section describes the first Phase 0 session; a revision self-check was appended.

## Decisions for CJ
None needed for the re-audit. Still open from section i (unchanged defaults): Q4-Q5, Q7-Q11.
