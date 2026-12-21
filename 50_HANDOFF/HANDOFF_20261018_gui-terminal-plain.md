# HANDOFF 2026-10-18: GUI alpha, Open in terminal + plain-English layer (D17 update, D18, D19)

To: Codex (auditor). From: Claude Code (Opus 5.5), builder, on machine `CJ` (the laptop).
Preconditions CONFIRMED: `(Get-Volume -DriveLetter T).FileSystemLabel` -> `AITOOLS`; pwd `T:\010_AITOOLS\JARVIS-ENGINE`; branch `main`; tree clean; `git fetch` + `git pull --ff-only` -> `Already up to date`; HEAD contains `dc9f96d`; Python 3.12.10.
Capabilities this session: file read/write, command execution, network (git fetch/push; Claude in Chrome for the local page only).
Start HEAD `dc9f96d`. `70_LOGS/before.json` = `/api/workspaces` before any change; `70_LOGS/after.json` = after (both gitignored, kept on disk).

## What changed and why
CJ liked the alpha's board, per-project info and document links, but the text read like raw data. He asked for (A) an Open in terminal button, (B) a plain-English layer, (C) D18 in the parity map.

### (A) Open in terminal
- `20_SRC/jarvis_gui/terminal.py` (new): `build_command()`, `checked_project_dir()`, `Launcher` (rate limit, injectable `popen`/`which`/`clock`/`label_reader`).
  - `wt.exe` on PATH -> `[<wt path>, "-d", <folder>]`. Otherwise `[<powershell.exe>, "-NoExit", "-NoLogo"]` with `cwd=<folder>` and `CREATE_NEW_CONSOLE`. Always `subprocess.Popen` with a list, never `shell=True`.
  - **This machine will use wt.exe**: `where.exe wt.exe` -> `C:\Users\Drabsnarg\AppData\Local\Microsoft\WindowsApps\wt.exe` (CONFIRMED that it is on PATH; a real launch is UNVERIFIED).
  - Beyond the brief (for the auditor to judge): a folder name containing `;` always goes to PowerShell, because Windows Terminal treats `;` in its arguments as a command separator (a crafted folder name could otherwise open a second tab running a command). The GUI-only variables `PYTHONPATH`, `PYTHONDONTWRITEBYTECODE`, `GIT_OPTIONAL_LOCKS`, `GIT_TERMINAL_PROMPT` are not passed to CJ's terminal.
- `server.py`: `POST /api/open-terminal` `{"project_id": "..."}`; per-start token; console log only.
- Frontend: "Open in terminal" button under "Your move" in every workspace panel; toast "Terminal opened for <project>" or the server's plain-English error. The token reaches the page as `<meta name="jarvis-token">` (the CSP forbids inline script).

### (B) Plain-English layer
- `20_SRC/jarvis_gui/plain.py` (new), templates only, no model calls: `describe()`, `generate()`, `plain_alert()`, `top_bar()`, `banner()`, `annotate()`, `topic_from_filename()`, `relative_time()`, `card_text()`, `banned_words()`.
- `collect.py`: parses `PLAIN SUMMARY:` from RESUME; each alert gets a `kind` (plus `count`/`days`); `github_remote()` reads `.git/config` for a github.com URL ("backed up to GitHub" vs "the online copy").
- `server.py`: `/api/workspaces` returns `plain.annotate(snapshot)`: `p.plain` per project and `snap.plain = {top, banner}`. Every raw field is still in the JSON.
- UI: top bar = plain counts in the overall colour; cards = first summary sentence (cut at about 110 characters) and plain badges; panel order: What's going on, Your move (+ button), Alerts, Documents (with topics), Recent commits, Details (collapsed; every raw field: turn/why/method, RESUME fields, handoff/audit lines and verdict, git counts, read problems, raw alerts, and Jarvis's own reading when a PLAIN SUMMARY is shown).
- Choices beyond the literal brief:
  1. A tie (handoff and audit at the same time) shows the badge **"Turn unclear"** instead of one of the four labels, so the board does not claim "Idle" when work exists.
  2. The NEEDS CORRECTIONS and MINOR FIXES templates add one waiting sentence ("It's waiting for Claude Code to fix them." / "...to make them."), per writing rule 2.
  3. Extra templates for cases the brief did not list: an audit whose result can't be read; a STATUS.json owner with no matching files; owner `none`.
  4. A topic that would itself contain a banned word becomes "its latest work" / "the latest work".
  5. If a PLAIN SUMMARY already contains "Your move", no generated move line is added (exactly one move line).
  6. Card alert counts read "1 to fix" / "2 to look at" instead of "1 red" / "2 amber" (same colours).
  7. Header subtitle and footer now say there is one button that acts.

### (C) Parity map (`10_DOCS/OPENJARVIS_PARITY_MAP.md`)
D17 update (launcher exception, quoted), D18 agent hierarchy, D19 plain-English first, NEW rows N14-N18 (supervision tree, per-agent training switch, network view, 3D view, plain-English layer), row 20 "ours today", status line, counts (52 rows: KEEP 2 / ADAPT 24 / DROP 7 / NEW 19). D1-D16 unchanged (`git diff dc9f96d HEAD -- 10_DOCS/OPENJARVIS_PARITY_MAP.md` touches only the lines above).

## Files touched
- New: `20_SRC/jarvis_gui/terminal.py`, `20_SRC/jarvis_gui/plain.py`, `40_TESTS/test_gui_terminal.py`, `40_TESTS/test_gui_plain.py`, this handoff.
- Changed: `20_SRC/jarvis_gui/{server.py,collect.py,README.md}`, `20_SRC/jarvis_gui/static/{index.html,app.js,app.css}`, `40_TESTS/test_gui_live.py`, `10_DOCS/OPENJARVIS_PARITY_MAP.md`, `RESUME.md`.
- Commits: `9f6899b` endpoint, `d814fce` button and toast, `779f960` plain layer, `4a205a2` UI reorder, `17ccba3` tie-wording fix, `8e5b547` POST body fix, `2460b07` tests and README, `7fca0b7` plan (D17/D18/D19), then the handoff + RESUME commit.
- Two extra commits beyond the six asked for, both from bugs found while testing:
  - `17ccba3`: the tie sentence said "at about the same time" even when both times were missing.
  - `8e5b547`: refusing a POST before reading its body made Windows reset the connection (`ConnectionAbortedError: [WinError 10053]` in `test_bad_host_403`), so the page would have shown a network error instead of the 403 reason. Bodies up to 64 KB are now read first; only 1 KB is accepted.
- Not touched (CONFIRMED, `git diff --stat dc9f96d HEAD -- main.py core skills scripts CLAUDE.md AGENTS.md 10_DOCS/LEGACY_CLAUDE_20260525.md 10_DOCS/ENGINE_NOTES.md 10_DOCS/PHASE0_GROUND_TRUTH_20261017.md` -> empty).

## How to run and test
- Run: `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\run-gui-alpha.ps1`, open `http://127.0.0.1:8765/`.
- Tests: `$env:PYTHONDONTWRITEBYTECODE='1'; $env:GIT_OPTIONAL_LOCKS='0'; $env:JARVIS_GUI_LIVE='1'; python -B -m unittest discover -s 40_TESTS -t 40_TESTS -v`

## Test results (CONFIRMED, machine CJ, Python 3.12.10)
- `Ran 102 tests` / `OK`, exit 0, three times with the final code (14.4 s, 13.6 s, 10.3 s; the last one after every commit except the handoff/RESUME), plus one `-v` run for the per-file counts. Per file: `test_gui_collect` 44 (unchanged), `test_gui_live` 6 (5 + 1 new), `test_gui_plain` 35 (new), `test_gui_terminal` 17 (new). 0 skipped (the junction test ran).
- The first full run had 1 error (the WinError 10053 above), fixed in `8e5b547`.
- Live banned-word check: no banned word in any generated summary, move line, card, alert, fix or top-bar text of the 14 real repos (77 texts on the run before the RESUME edit, 74 after: JARVIS-ENGINE now shows its PLAIN SUMMARY, and its generated text is still checked).
- Unit banned-word check: more than 1000 generated texts across every owner x handoff x audit x missing-field x shared x error combination. It also checks that no "None", "null", "undefined", "not found", "(empty)" or "unknown" appears in a sentence, and that there are no double spaces or " ." / " ,".
- **Read-only proof: IDENTICAL** for all 14 repos in every run (`git status --porcelain` with `GIT_OPTIONAL_LOCKS=0`, `.git/index` LastWriteTime, HEAD, before vs after). Latest: `70_LOGS/gui_alpha_readonly_proof_20261018-152102.txt`.
- No `__pycache__` in the repo afterwards (count 0).
- Visual check in Chrome (Claude in Chrome, local page `127.0.0.1:8790` only): board with the plain top bar and cards; JARVIS-ENGINE panel sections in order (What's going on, Your move, Alerts, Documents, Recent commits), Details collapsed, the audit document opens (`60_AUDIT/AUDIT_20261017_phase0-reaudit2.md`), no console errors after a reload. **The Open in terminal button was not clicked.** Tab closed, server stopped.

## Security checks and the tests that prove them (`40_TESTS/test_gui_terminal.py`)
| Check | Result | Test |
|---|---|---|
| Token missing, empty, wrong, one char extra, one char short | 403, no launch | `test_missing_or_wrong_token_403` |
| Token compared with `hmac.compare_digest`, new on every start, in the page, placeholder gone | yes | `test_token_is_in_page_and_new_per_start` (+ code `server.Handler._token_ok`) |
| Host not exactly `127.0.0.1:<port>` / `localhost:<port>` | 403 | `test_bad_host_403` |
| Origin present and not `http://127.0.0.1:<port>` / `http://localhost:<port>` (incl. `null`, https, suffix tricks, other port) | 403 | `test_bad_origin_403` |
| Good localhost Host + Origin | 200 | `test_good_origin_and_localhost_host_allowed` |
| GET `/api/open-terminal` | 405 | `test_get_405` |
| Unknown project, folder without .git, traversal, empty, `C:\`, non-string, missing key | 404 | `test_unknown_project_404` |
| Not JSON content type / bad JSON / body > 1 KB | 415 / 400 / 400 | `test_bad_body_and_content_type` |
| 1 launch per project per 2 s (per project; allowed again after 2 s) | 429 | `test_rate_limit_429` |
| Label `OTHER`, unreadable, wrong case | 409, no launch | `test_label_mismatch_no_launch` |
| Label re-checked inside the launcher itself | 409, no launch | `test_label_rechecked_inside_launcher` |
| Folder is a junction (not a real direct child) | refused, no launch | `test_junction_project_refused` |
| Popen gets a list, no `shell`, wt `-d <realpath>` | yes | `test_success_uses_wt_with_args_list` |
| No wt.exe: powershell `-NoExit -NoLogo`, `cwd`, `CREATE_NEW_CONSOLE`, folder with a space | yes | `test_powershell_fallback_when_no_wt` |
| `;` in the path never reaches wt's arguments | PowerShell used | `test_semicolon_in_path_uses_powershell` |
| GUI-only env variables not passed on | yes | `test_terminal_env_drops_gui_only_variables` |
| Popen failure | 500 with a plain message | `test_popen_failure_is_reported` |
| Launch logged to the console | yes | `test_success_uses_wt_with_args_list` (log captured) |

## Before / after (real data, `70_LOGS/before.json` vs `70_LOGS/after.json`)
- Top bar: `RED: 14 workspaces, 2 red, 3 amber` -> `2 need fixing · 3 need a look · 9 all good`.
- **AITOOLS-PROTOCOL**:
  - Before: `Stage: BUILD - Phase 1 (prototype writer) built and gated; awaiting Codex audit of Phase 1` / `Turn: Codex`.
  - After: `Claude Code finished phase 1 write status about 3 hours ago.` / `Codex's turn`.
  - Panel: "... It's waiting for Codex to check it. Your move: open Codex in this project and have it audit the newest handoff."
- **JARVIS-ENGINE**:
  - Before: `Stage: PLANNING. Phase 0 status unchanged: ground truth; second re-audit 60_AUDIT/AUDIT_20261017_phase0-reaudit2.md = NEEDS CORRECTIONS, F1/U4 (MEDIUM) and P1 (LOW) still open. New 2026-10-18: ...` / `Turn: Codex`.
  - After (from its new PLAIN SUMMARY): `Claude Code added an Open in terminal button and plain-English summaries to the Jarvis GUI.` / `Codex's turn`.
  - Before the RESUME edit, the generated card read: `Claude Code finished GUI alpha about 3 hours ago.`
  - Alert after: "Codex's last check (phase 0 re-audit 2) found problems that still need fixing. Claude Code has sent newer work since then, which may fix them. Fix: Have Codex check the newest handoff."
- **HALLOWELLHOUSE**:
  - Before: `Stage: v1.8.1 is built and tested. Waiting for the Codex audit (v1.8.0 and v1.8.1) and for CJ to play it.` / `Turn: Claude Code`.
  - After: `Codex mostly approved v1.8.1 credit graphics performance 6 days ago, with a few small fixes.` / `Claude Code's turn`.
- Also: `00_SHARED` `Stage: not found` -> "Shared rules and scripts used by every project."; `RELAY` `Stage: PARKED by CJ ...` -> "No build or review activity recorded yet." (see known limits).

## CONFIRMED vs UNVERIFIED
- **CONFIRMED:** everything under "Test results", the security table (fake Popen), wt.exe on PATH, the visual check, the protected-file check.
- **UNVERIFIED:**
  - **A real terminal launch.** No real terminal was opened (per the brief). Settle: CJ relaunches the GUI, clicks Open in terminal on JARVIS-ENGINE, and expects a new Windows Terminal window/tab whose prompt is at `T:\010_AITOOLS\JARVIS-ENGINE`, with nothing typed, plus the toast "Terminal opened for JARVIS-ENGINE".
  - That `Popen` can start the `WindowsApps\wt.exe` app execution alias directly. HYPOTHESIS: it works, as it does from cmd; if not, the toast shows "Windows couldn't start wt.exe (...)" and nothing else happens.
  - Whether wt opens a new window or a tab in an existing one depends on CJ's Windows Terminal settings.
  - The PowerShell fallback in a real console (tested only with the fake Popen).
  - DRABSNARGS-PC.

## Known limits
- Templates follow the handoff/audit loop only. They do not read STAGE or NEXT ACTION prose. So:
  - TECH-RESOURCES reads "waiting for Codex" although its RESUME says it waits on CJ's answers.
  - RELAY (parked) reads "No build or review activity recorded yet."
  - A PLAIN SUMMARY from the agents is the intended fix (D19; adding the field to the templates belongs to AITOOLS-PROTOCOL).
- A PLAIN SUMMARY wins even when a newer audit has landed since it was written. Jarvis's own reading is under Details.
- Topic wording is mechanical ("audit fixes build plan", "v1 E fixes").
- Relative times are computed at each refresh (30 s), against the add-commit time.
- Any local program that can load the page can read the token and open a terminal; it still cannot choose what runs in it or which folder outside the project list is used.
- Each launch is logged to the console only, as asked: there is no persistent action log yet (N11).
- The Phase 0 doc's counts are now further off (doc not edited, per scope): 96 non-live GUI tests in S1's N; T-e5's expected 18 `.py` files is now 28 (26 tracked today: 16 engine + 6 GUI + 4 tests, plus T-e5's 2 planned).

## Still open (not touched this session)
Reaudit2 F1/U4 (MEDIUM) and P1 (LOW).

## Needs CJ decision
- Whether "Turn unclear" for ties and the extra templates (choices 1-3) are acceptable.
- Then: dispatch the F1/U4 fix and a Codex combined audit of F1/U4 + the parity map + the GUI alpha (both handoffs).
