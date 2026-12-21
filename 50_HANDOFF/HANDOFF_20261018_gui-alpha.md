# HANDOFF 2026-10-18: GUI alpha (D17)

To: Codex (auditor). From: Claude Code (Opus 5.5), builder, on machine `CJ` (the laptop; the GUI's host node shows `CJ`).
Preconditions CONFIRMED: `(Get-Volume -DriveLetter T).FileSystemLabel` -> `AITOOLS`; pwd `T:\010_AITOOLS\JARVIS-ENGINE`; branch `main`; tree clean; `git pull --ff-only` -> `Already up to date`; `python --version` -> `Python 3.12.10`; Windows PowerShell 5.1.26100 and pwsh 7.6.7 present.
Capabilities this session: file read/write, command execution, network (git push; Claude in Chrome for a visual check of the local page only).
Start HEAD `7bcf67f`.

## What was built
A read-only local web GUI, built ahead of the phase gates by CJ's decision (D17). It is not deployable, not a qualified release, and satisfies no phase gate.
- `20_SRC/jarvis_gui/`, Python standard library only:
  - `collect.py`: RESUME/verdict parsers, git state, whose turn, alerts, host facts.
  - `server.py`: `http.server` on 127.0.0.1, GET only, a fixed route table.
  - `__main__.py`: entry point, `--port` (default 8765), `--root` (default `T:\010_AITOOLS`).
  - `static/`: `index.html`, `app.css`, `app.js`. Vanilla JS, no CDN, no build step.
- Node canvas:
  - Host node: computer, Python, C: and T: free/total, label check, start time.
  - Two honest empty-state engine nodes: "Supervised services: none configured yet" and "Model calls: none yet (provider wrapper not built)".
  - One node per direct subfolder of the root that contains `.git` (14 today); `00_SHARED` is shown as `shared`.
  - Side panel: alerts with one fix each, whose turn plus method, RESUME fields, newest handoff/audit plus verdict, git, last 10 commits, and RESUME / handoff / audit / README rendered as escaped markdown.
  - Top bar: overall status, last refresh time, Refresh button, 30 s auto-refresh, dark/light toggle.
- `30_SCRIPTS/run-gui-alpha.ps1` (PS 5.1 and 7): checks the label, checks Python 3.10+, refuses a busy port, sets `PYTHONDONTWRITEBYTECODE=1` and `GIT_OPTIONAL_LOCKS=0`, runs `python -B -m jarvis_gui` with `20_SRC` on `PYTHONPATH`, and opens the browser once the port answers. Parameters: `-Port`, `-Root`, `-NoBrowser`.
- Tests in `40_TESTS` (see below). D17 added to `10_DOCS/OPENJARVIS_PARITY_MAP.md`.

### Choices beyond the literal brief (for the auditor to judge)
1. **STATUS.json is used only while it is fresh.** The AITOOLS-PROTOCOL schema's reader duty requires a staleness check. The GUI compares the recorded HEAD, branch (`head_ref`), `.git/index` size:mtime and the `loop_card` digest with fresh values; the worktree digest is not checked (too costly per refresh). If any differ, the turn is derived and the method says "STATUS.json is stale (reasons)". Today only AITOOLS-PROTOCOL has a STATUS.json, and it was fresh (method shown as `STATUS.json (generated ...)`).
2. **Whose-turn edge cases:** `READY WITH MINOR FIXES` counts as not READY, so it is Claude Code's turn (fixes to apply). An unparsed verdict is CJ's turn. A handoff and an audit with the same time = `unknown`.
3. **"Newest" file** = the committer time of the commit that added it (`git log --diff-filter=A`), falling back to file time for never-committed files. On the real data, sorting by filename picked the wrong audit in WIN-BASELINE and PRACTICE; add-commit order is right (checked with `git log --diff-filter=A` on both).
4. **"No remote"** is read from `.git/config` (a plain file read), because `git remote` is not in the allowed command list. Upstream and the uncommitted count come from `git status --porcelain=v2 --branch`; ahead/behind from `git rev-list --left-right --count HEAD...<upstream>`.
5. **Extra hardening:** a `Host` header check (DNS rebinding), a strict CSP, `SO_EXCLUSIVEADDRUSE` (on Windows, `SO_REUSEADDR` would let two servers share a port), `core.fsmonitor=false`, and a git wrapper that refuses any subcommand outside `status`, `rev-parse`, `log`, `for-each-ref`, `rev-list`.
6. **`/api/file` takes no file name at all**, only `project` (an ID from the server-built list) and `doc` (`resume`, `readme`, `handoff`, `audit`; the latter two = newest).
7. **The live smoke test and read-only proof are opt-in** (`JARVIS_GUI_LIVE=1`), so the Phase 0 plan's `unittest discover` in a deployed release on C: (U4) never reaches into T:.
8. **D17 doc edit** also corrected the "ours today" cell of row N1 (AITOOLS node) and the status line, which would otherwise be untrue now.

## Files touched
- New: `20_SRC/jarvis_gui/{__init__,__main__,collect,server}.py`, `20_SRC/jarvis_gui/static/{index.html,app.css,app.js}`, `20_SRC/jarvis_gui/README.md`, `30_SCRIPTS/run-gui-alpha.ps1`, `40_TESTS/test_gui_collect.py`, `40_TESTS/test_gui_live.py`, this handoff.
- Changed: `10_DOCS/OPENJARVIS_PARITY_MAP.md` (D17, row 20, row N1, status line), `RESUME.md`.
- Commits: `2181f5f` server and collectors, `f5b4522` frontend, `d97dd4e` tests, `85f6268` run script and README, `d9fc3b8` D17, then the handoff commit.
- Not touched: `main.py`, `core/`, `skills/`, `scripts/`, `CLAUDE.md`, `AGENTS.md`, `10_DOCS/LEGACY_CLAUDE_20260525.md`, `10_DOCS/ENGINE_NOTES.md`, `10_DOCS/PHASE0_GROUND_TRUTH_20261017.md`. Check: `git diff --stat 7bcf67f HEAD -- main.py core skills scripts CLAUDE.md AGENTS.md 10_DOCS/LEGACY_CLAUDE_20260525.md 10_DOCS/ENGINE_NOTES.md 10_DOCS/PHASE0_GROUND_TRUTH_20261017.md` should be empty.

## How to run and test
- Run: `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\run-gui-alpha.ps1`, then open `http://127.0.0.1:8765/`. Stop with Ctrl+C.
- Tests: `$env:PYTHONDONTWRITEBYTECODE='1'; $env:GIT_OPTIONAL_LOCKS='0'; $env:JARVIS_GUI_LIVE='1'; python -B -m unittest discover -s 40_TESTS -t 40_TESTS -v` from the repo root.

## Test output summary (CONFIRMED, run twice, machine CJ, Python 3.12.10)
- `Ran 49 tests in 8.266s` / `OK`, exit 0 (first run). `Ran 49 tests in 7.745s` / `OK`, exit 0 (final run, after all code commits).
- 44 parser/logic/server tests (`test_gui_collect.py`):
  - RESUME parsing: normal, missing fields, CRLF, BOM, bullet continuation, empty, fallback label, bold label.
  - Verdict parsing: 8 cases plus CRLF.
  - Whose turn: 8 tests covering none/none, handoff newer, handoff only, audit newer with each non-READY verdict, READY, audit only, unparsed, tie.
  - Alert rules: 7 tests.
  - Path guards: traversal names, disallowed extension, directory named `.md`, oversize (512 KB + 1) rejected, exactly 512 KB allowed, unknown project IDs, doc kinds.
  - Fixture git repos: turn, STATUS.json fresh -> stale -> unreadable, a broken repo isolated, label mismatch reads nothing, write commands refused by the git wrapper.
  - Server: loopback bind, 12 rejected paths all 404 without leaking `CLAUDE.md`, POST/DELETE/bad Host 404, busy port refused.
- 5 live tests against `T:\010_AITOOLS` (`test_gui_live.py`): `/api/workspaces` lists all 14 repos with no project error and a git head for each; `/` returns the HTML; the RESUME doc returns 200; 8 disallowed paths return 404; read-only proof.
- **Read-only proof: IDENTICAL** for all 14 repos in both runs (`git status --porcelain` with `GIT_OPTIONAL_LOCKS=0`, `.git/index` LastWriteTime in ns, HEAD, before vs after). Files: `70_LOGS/gui_alpha_readonly_proof_20261018-121041.txt` and `..._20261018-121451.txt` (gitignored, kept on disk).
- No `__pycache__` anywhere in the repo after the runs (`Get-ChildItem -Recurse -Directory -Filter __pycache__` -> 0).

## Run-script verification (CONFIRMED, launched through `powershell.exe` 5.1)
- Normal start with `-NoBrowser`: `/api/workspaces` -> 200, label ok, 14 projects, 0 with an error, 14 with a git head. `Get-NetTCPConnection` shows the listener on `127.0.0.1:8765` only.
- A second instance on the busy port -> `STOP: port 8765 on 127.0.0.1 is already in use...`, exit 2. **Bug found and fixed before commit:** the first version printed "GUI alpha running" in this case, because the *other* server answered the port probe; the script now refuses a busy port up front and re-checks that its own process is alive. The server itself also refuses (`SO_EXCLUSIVEADDRUSE`, exit 2, CONFIRMED by a direct second launch).
- `-Port 8799` alongside -> `/` 200. `-Root C:\` -> `STOP: drive C: has label 'Windows', expected exactly 'AITOOLS'. Nothing was started.`, exit 1.
- Final launch, JARVIS-ENGINE node: **red**; turn **Codex** (derived: `HANDOFF_20261018_openjarvis-parity-map.md` is newer than the newest audit); verdict `NEEDS CORRECTIONS` (`AUDIT_20261017_phase0-reaudit2.md`); `main`, 0 uncommitted, 5 ahead / 0 behind origin/main (as of the last fetch); alerts RED (reaudit2 NEEDS CORRECTIONS, with the note that a newer handoff may address it and a re-audit is due) and AMBER (5 commits unpushed; pushed at the end of this session).
- Visual check in Chrome (Claude in Chrome, local page only): the canvas, the JARVIS-ENGINE panel, the newest-audit markdown viewer, the 30 s auto-refresh (12:11:00 -> 12:11:30) and both themes rendered. No console errors. The theme was set back to dark and the tab closed.

## CONFIRMED vs UNVERIFIED
- **CONFIRMED:** everything in the two sections above. Listener bound to 127.0.0.1 only. Collection takes about 1.6 s for 14 repos.
- **UNVERIFIED:**
  - Interactive Ctrl+C stop in a visible console. Tests stopped the server with `Stop-Process`; the code path is `KeyboardInterrupt` -> `server_close()`. Settle: run the script in a console, press Ctrl+C, expect `Stopping.` and the prompt back.
  - Default-browser opening (all script runs used `-NoBrowser`). Settle: run without `-NoBrowser`.
  - DRABSNARGS-PC (not run there).
  - Behaviour with T: unplugged mid-refresh (HYPOTHESIS: the label check fails and the banner shows; a read already in flight raises inside one project and shows as that node's error).
  - Behaviour with `git` missing from PATH (code path: per-project "git is not installed" errors).

## Known limits
- Windows only. No authentication; any local process can read the summaries via 127.0.0.1.
- STATUS.json freshness skips the worktree digest. Verdict parsing needs the verdict words in capitals on/after the first "Verdict" line. A tie in add-commit seconds gives turn `unknown`. Ahead/behind is only as fresh as each repo's last fetch. The markdown renderer is minimal (links show as text).
- **Impact on the Phase 0 plan (doc not edited, per scope):**
  - 40_TESTS and 20_SRC now exist with GUI files. S1's `unittest discover` count N will include the 44 non-live GUI tests.
  - T-e5's expected Python file count ("16 + 2 = 18") is now wrong: there are +4 `.py` files in `20_SRC/jarvis_gui` and +2 in `40_TESTS`.
  - The restructure (S2) must not collide with `20_SRC/jarvis_gui`, which uses a distinct package name.
  - These belong to the F1/U4 fix session.

## Still open from re-audit 2 (not touched this session)
F1/U4 (MEDIUM: the U4 block in Phase 0 f.3 does not stop on each command's failure) and P1 (LOW: WAL probe provenance) from `60_AUDIT/AUDIT_20261017_phase0-reaudit2.md` are doc-only and still open.

## Needs CJ decision
- Dispatch: Claude Code F1/U4 fix (prompt ready), then a Codex combined audit of F1/U4 + the parity map + this GUI alpha.
- Whether to keep `READY WITH MINOR FIXES` = Claude Code's turn, and STATUS.json-only-when-fresh (choices 1-2 above).
