# Handoff: Step 1 close, GUI v0.2, Step 2 build (JARVIS-ENGINE) - 2026-10-19

Builder: Claude Code (Opus 5.5), machine `CJ`, Python 3.12.10, Windows 11. One unattended session. Range: `f1b1e29..HEAD` (34 commits, ending with this handoff's commit).
Evidence labels: **CONFIRMED** = I ran it and saw the result (log named). **UNVERIFIED** = built, not tested for real. **HYPOTHESIS** = my inference.

## Summary

The dashboard now says what each project is for, shows where it stands on a progress bar, lets you filter and search, and opens a full page with each project's history. Jarvis's AI-call safety rules are built and tested with stand-ins: everything is switched off, nothing can cost money, and private work can only ever go to Claude.

Codex's five findings on the last check are fixed, your answers are recorded as decisions D25 and D26, and the old Jarvis code moved into the numbered folders with every test still passing. Three scripts are ready for you to run later; nothing was installed, connected or stored tonight.

---

## 1. Codex findings O1-O5 (`60_AUDIT/AUDIT_20261019_step1-fixpass-step2-prep.md`)

| Finding | Status | Where |
|---|---|---|
| O1 MEDIUM, inherited data class | FIXED in design and BUILT. The effective class is the most restrictive of the lane, the calling agent, every ancestor from the trusted tree, and every carried retrieval or delegation result. CONFIRMED by tests: a sensitive parent with a public lane and free providers is refused with zero attempts and the denial logged; a delegation case and a retrieval case are refused the same way; a forged wider child is still refused; removing the ancestry check fails these tests (mutation run). | `10_DOCS/STEP2_DESIGN.md` 2.3-2.4; `20_SRC/jarvis_engine/lanes.py`, `wrapper.py`; `40_TESTS/test_engine_wrapper.py` (DataClass), `test_engine_lanes.py` |
| O2 MEDIUM, data-root boundary | FIXED in design and BUILT. Fixed base `C:\Jarvis`; `JARVIS_HOME` must be it or under it; checked before any mkdir or SQLite open and again right before each; refuses AITOOLS by volume GUID or serial under any letter or mount, any junction or link on the path, unknown, unreadable or ambiguous volumes, UNC/device paths, `..`, outside the base, unset. No override parameter exists (a test checks the signatures). Tests use injected volume answers and junctions inside temp folders only; one read-only check asks Windows about the real T: and confirms the refusal creates nothing. Each redirect layer was proven on its own by mutation. | design section 3; `dataroot.py`, `db.py`; `test_engine_dataroot.py`, `test_engine_db.py` |
| O3 MEDIUM, GUI control gates | FIXED in the map. Every JUA Phase 5 control (pause/resume, approve/reject, launch a terminal agent, edit settings, train a node, key entry) now has "works from the GUI and each use is logged" attached to the step or gated deferred round that delivers it. D17's empty terminal is kept separate from a future agent launch; the Step 2 key script does not satisfy the GUI key-entry gate; training's gate moves with training. D24's "none is dropped" claim and C5 are corrected. | `10_DOCS/OPENJARVIS_PARITY_MAP.md` D24 "GUI control gates", 4.1 C5 |
| O4 LOW, curly apostrophe | FIXED. "Needs CJ’s decision" and "Needs CJ’s decisions" are accepted; generic and suffix headings are still refused, and a left quote mark is not treated as an apostrophe. | `20_SRC/jarvis_gui/plainfields.py`; `40_TESTS/test_gui_d20.py` (`fd9c353`) |
| O5 LOW, CJ's choices | FIXED. D25 #1-6 applied in the design and the code: venv at `C:\JarvisDev\venv` with exact pins; chain Groq -> Cerebras -> OpenRouter (free) -> Claude, max 4, a 4-entry config loads, disabled entries skipped and not counted, overlong refused; $0 spend policy refused at load and at call time; PowerShell no-echo key entry; `JarvisTest:<random>` probe; purpose and caller labels fixed and validated; key absent from every sink. | design; `config.py`, `wrapper.py`, `trace.py`, `keystore.py`; scripts in `30_SCRIPTS` |

## 2. Decisions recorded

- **D25 Step 2 operating choices** (CJ, 2026-10-19), all 11 items, in the parity map. D23 now carries the restart rule (D25 #7), C3 is marked confirmed (D25 #9), the money research agent's place is settled (D25 #10), and D19 carries the plain-English rule 11.
- **D26 GUI v0.2**, in the parity map. "Open folder in Explorer" is recorded as not approved; D17's one launcher is unchanged.

## 3. GUI v0.2 (D26)

What changed, for CJ:
- **About** on every card (shortened) and on the project page (in full), with a "draft" tag until you confirm it. Source order: a RESUME `ABOUT:` field, then `10_DOCS/PROJECT_ABOUT.json`, then "No description yet."
- **Plain English (rule 11).** Every generated sentence now leads with what happened and what it means. Rule 11's jargon (commit, blob, parsing, SHA, schema and similar) joined the forbidden words, checked live across all 14 repos. JARVIS-ENGINE's own RESUME PLAIN SUMMARY, decisions and needs were rewritten the same way.
- **Stage bar** Plan -> Build -> Audit -> Fix -> Ready from real data only; "stage unknown" greyed when there is nothing to go on.
- **Filter chips** (Needs me, Codex's turn, Claude Code's turn, Idle, Turn unclear), **search** over name and About, **sort** by last activity, name or needs-me count; remembered in the browser inside try/catch.
- **Project page**: About, stage and whose turn, Open in terminal, **Copy path** (clipboard only), What happened with the move, What it needs from you, Decisions made, alerts, the **Activity** timeline (newest first, from real commits, handoffs and audits, each linked to its document through the safe viewer where one exists), and every handoff and audit.
- **Recent activity** strip under the inbox: the newest 20 events across all projects.
- Polish: hover states, a sliding panel, status accents; reduced motion respected.
- Still the D17 exception: read-only toward T:, the containment guard, the per-start token, escaping, stdlib only, no CDN, no new launcher. Named documents are served only if the exact name is in the guard's own list of that folder.

Before and after (generated text, same live data, 2026-10-19; old wording from `f1b1e29`):

| Project | Before | After |
|---|---|---|
| CUTROOM | "The project notes say it's your turn." | "Claude Code finished trial 5 days ago. It's now your turn." |
| TECH-RESOURCES | "The project notes say it's your turn." | "Claude Code finished audit fixes build plan 6 days ago. It's now your turn." |
| HALLOWELLHOUSE | "Codex mostly approved v1.8.1 credit graphics performance 7 days ago, with a few small fixes. It's waiting for Claude Code to make them." | "Codex approved v1.8.1 credit graphics performance 7 days ago, with a few small fixes for Claude Code to make." |

Browser check (CONFIRMED by the builder, Chrome, a server started read-only on port 8799 for the check and stopped afterwards): the inbox, feed strip, chips with counts, search and sort, cards with About, draft tags and stage bars, the project page with timeline and document lists, a named audit opening (HTTP 200), a traversal name and a name for RESUME refused (404), the light theme, the "Needs me" chip showing 7 of 14, and no console errors. Not checked: phone width, reduced-motion behaviour in a browser, Copy path in a real clipboard.

### The 14 drafted About lines (for CJ to confirm; all `"confirmed": false`)

1. **00_SHARED**: The shared rulebook, templates and session scripts that every AITOOLS project uses, so Claude Code and Codex work the same way in each one. *(drafted from AITOOLS_SYSTEM.md; the folder has no README or RESUME)*
2. **AITOOLS-PROTOCOL**: Sets the rules for how AITOOLS projects report their progress, through handoff cards and a status file, so Jarvis can watch them without ever changing them.
3. **CHESS-COACH**: Blunderbook: pulls your chess games, analyzes them on this PC and writes a plain-English report on the mistakes you keep making, with examples from your own games.
4. **CUTROOM**: Turns long gameplay recordings into vertical YouTube Shorts for the CJsOnCall channel, plus a Premiere Pro timeline of the chosen moments.
5. **DESKTOP-SORT**: Sorts a copy of the laptop's Desktop files into tidy folders, ready to be copied back once they have been checked.
6. **HALLOWELLHOUSE**: Hollowell House, a 3D haunted-house escape game for kids, made by Clarity.
7. **JARVIS-ENGINE**: Jarvis itself: an always-on helper that watches the AITOOLS projects without ever changing them, shows them on this dashboard, and will run budget-capped AI helpers and alerts. *(the GUI shows JARVIS-ENGINE's own RESUME `ABOUT:` field instead, which says the same)*
8. **PILOT-WOL**: An empty starter project. No goal has been written down for it yet.
9. **PRACTICE**: A practice project for the AITOOLS way of working. Its first tool reports how much free space each drive has and how healthy it is.
10. **REAL ESTATE WHOESALE**: An empty starter project. No goal has been written down for it yet.
11. **RELAY**: A parked idea for a helper that would pass work back and forth between Claude Code and Codex automatically, without changing the normal way of working.
12. **TECH-RESOURCES**: Merges the two Engineering SharePoint libraries into one Technical Resources folder tree, built on this PC first and then uploaded.
13. **TEST01**: A test project. No goal has been written down for it yet.
14. **WIN-BASELINE**: A safe, checkable setup for standalone Windows 11 Pro production PCs that stops unwanted Windows Update prompts. It can check a PC without changing anything, and it can be undone.

## 4. Restructure (5a): proof

- Move commit **`1661201`** "Step 2: restructure legacy into numbered folders": 16 `git mv` renames (`main.py`, `core/`, `skills/` -> `20_SRC/`; four `scripts/*.py` -> `30_SCRIPTS/`) plus only the design's path edits (config ROOT, the tracker message, script docstrings and sys.path, the legacy test paths). One commit; rollback is `git revert --no-edit 1661201`.
- The commit just before it (`0683e31`) completed `Scripts.test_make_test_tracker` (D25 #1): a Workbook-double test that runs now, and a real-workbook test that skips until openpyxl exists. So both sides of the move ran the same tests.
- **Before** (`0683e31`): full suite `Ran 232 tests`, `OK (skipped=14)`, exit 0 (`70_LOGS/step2_premove_suite.txt`); legacy `Ran 22`, `OK (skipped=5)`, exit 0, isolation IDENTICAL (`step2_premove_legacy.txt`). CONFIRMED.
- **After** (the move, staged then committed): full suite `Ran 232 tests`, `OK (skipped=14)`, exit 0 (`step2_postmove_suite.txt`); legacy `Ran 22`, `OK (skipped=5)`, exit 0, isolation IDENTICAL (`step2_postmove_legacy.txt`). CONFIRMED.
- `git log --follow 20_SRC/core/router.py` still reaches `4eb2096` and `8a474ef`. CONFIRMED.
- **Spawn-site grep at the move commit** (`70_LOGS/step2_move_spawn_grep.txt`, and `40_TESTS/test_step2_gates.py`, which re-reads the move commit's tree from git): the only process-start users in `20_SRC` are `jarvis_gui/collect.py` (read-only `git`) and `jarvis_gui/terminal.py` (the D17 empty shell); no line that starts a process names `claude`; the legacy `core/`, `skills/`, `main.py` have none. No `jarvis_engine` package existed yet. CONFIRMED.
- Left behind: the empty folder `scripts/` stays on disk (git no longer tracks it). I did not delete it because I did not create it; CJ may remove it.

## 5. Step 2 build (5b-5f)

New package `20_SRC/jarvis_engine/` (stdlib only; imports nothing from `core`, `skills` or `jarvis_gui`):
`dataroot.py` (O2 guard), `config.py` + `default_config.json` (chain max 4, $0 spend policy, D16), `lanes.py` (O1), `db.py` (WAL, FULL, integrity check, schema version, migrations), `caps.py` (atomic reservation, ancestors' ceilings, in-flight recovery), `pause.py` (persistent pause/kill), `trace.py` (call log, fixed labels, GUI summary), `openai_compat.py` + `providers.py` (Groq, Cerebras, OpenRouter on an injected urllib transport), `claude_cli.py` (disabled, cap 0, the only Claude spawn site), `keystore.py` (ctypes Credential Manager, fail closed), `credprobe.py` (CJ-run probe), `wrapper.py` (the one `call()`).

Shipped config: every provider disabled with cap 0, Claude disabled with cap 0, the example lane and the root agent sensitive, $0 ceiling. A test confirms every call is refused before any provider is reached.

Order note: the wrapper imports the key store, so the key store (5e) was committed before the wrapper (5d). Commit `c127985` on its own imports `claude_cli.py`, which arrived in the next commit `5868593`; that single intermediate commit cannot import its provider module. I did not rewrite history; both are pushed together.

### Step 2 acceptance (D24 Step 2 list, extended by the revised design section 8)

All results from `70_LOGS/step2_acceptance.txt` (112 engine tests OK, exit 0; 9 gate tests OK, exit 0) unless stated.

| # | Item | Result |
|---|---|---|
| 1 | Legacy characterization passes before and after the restructure | **PASS** (section 4) |
| 2 | No `claude` spawn site in `20_SRC` at the restructure commit | **PASS** (`test_step2_gates`, grep log) |
| 3 | After it, the only Claude spawn site is `jarvis_engine/claude_cli.py` | **PASS** (`test_step2_gates`) |
| 4 | Claude DISABLED, cap 0: refused, recorded, nothing spawned | **PASS** (`test_engine_wrapper.ClaudeLane`, `test_engine_claude`; fake runner, process starts blocked by an audit hook) |
| 5 | Data root from `JARVIS_HOME`, guarded (O2) | **PASS** for the new engine (`test_engine_dataroot` 17, `test_engine_db`). **NOT BUILT** for the legacy `core/config.py`, which still puts `data/` next to the code: changing legacy behaviour was out of scope for this session (Needs CJ decision 4) |
| 6 | SQLite contract | **PASS** (`test_engine_db` 6: WAL, FULL, schema, closed connections, newer DB refused, corrupt and not-a-database refused) |
| 7 | One attempt per provider; 4-entry chain loads; disabled not counted; overlong refused | **PASS** (`test_engine_config`, `test_engine_wrapper.Chain`) |
| 8 | Data class enforced per call | **PASS** |
| 8a | O1: sensitive parent, public lane, free provider -> refused, logged, zero attempts | **PASS** |
| 8b | O1: delegation | **PASS** |
| 8c | O1: retrieval | **PASS** |
| 9 | Caps per agent with ancestors, per lane, per provider; 8 threads race for the last slot; in-flight recovery | **PASS** (`test_engine_caps` 9) |
| 10 | One row per attempt or refusal; no keys or prompts; fixed labels | **PASS** (`test_engine_trace`, `test_engine_wrapper.Refusals.test_labels_are_validated_and_never_stored_raw`) |
| 11 | Key store fails closed; key absent from every sink | **PASS** with the fake backend (`test_engine_keystore` 7, `test_engine_keys` 2: DB, WAL and SHM bytes, stdout, stderr with a console handler, a file log, results, errors, GUI summary JSON; a prompt-in-DB mutation was caught). **SKIP** for the real Credential Manager: by D25 #6 only CJ runs the probe |
| 12 | Groq, Cerebras, OpenRouter against fake transports; no socket | **PASS** (`test_engine_http` 8; `test_engine_wrapper.EndToEndHttp` reaches OpenRouter through a fake transport) |
| 13 | $0 spend policy at load and at call | **PASS** (`test_engine_config.SpendPolicy`, `test_engine_wrapper.Refusals.test_paid_routing_refused_at_call_time`) |
| 14 | Pause persists across a restart and blocks calls | **PASS** (`test_engine_pause`, `test_engine_wrapper.Refusals`) |
| 15 | T: snapshot unchanged by the suite | **PASS** (live 14-repo proof and legacy isolation, section 7) |

## 6. Test results (all CONFIRMED, machine CJ, 2026-10-19)

| Run | Result | Log |
|---|---|---|
| Full suite, not live: `python -B -m unittest discover -s 40_TESTS -t 40_TESTS` | `Ran 353 tests`, `OK (skipped=14)`, **exit=0** | `70_LOGS/big_nonlive.txt` |
| Full suite, `JARVIS_GUI_LIVE=1` | `Ran 353 tests`, `OK (skipped=6)`, **exit=0** | `70_LOGS/big_live.txt` |
| Legacy subset, 3 runs | each `Ran 22 tests`, `OK (skipped=5)`, **exit=0**, isolation IDENTICAL | `70_LOGS/step2_legacy_x3.txt` |
| Step 2 acceptance | engine `Ran 112`, OK, exit 0; gates `Ran 9`, OK, exit 0 | `70_LOGS/step2_acceptance.txt` |

The six live skips: the real-workbook tracker test and the real generator test (no openpyxl), the voice download, STT and TTS scripts, and the file-symlink case (no symlink privilege). The eight extra non-live skips are the live GUI tests. The wrapper's own warning lines in the console output carry only call ids and failure categories.

## 7. Read-only and C: proof

- **14 repos: YES, IDENTICAL.** HEAD, `git status --porcelain` and `.git/index` time were the same before and after the live run for all 14 (`70_LOGS/gui_alpha_readonly_proof_20261019-073144.txt`). CONFIRMED.
- **JARVIS-ENGINE tree: IDENTICAL** in every legacy run (isolation proofs in `70_LOGS`). CONFIRMED.
- **C:: YES.** Before and after the final runs (`70_LOGS/step2_c_snapshot_before.json`, `..._after.json`): `C:\JarvisDev` absent both times, `C:\Jarvis` (the data-root base) absent both times, the list of entries at the top of C: the same, and no `jx-*` test folder left in `%TEMP%`. Limits: this does not prove that nothing at all changed elsewhere on C:; it shows the designed locations were never created and the tests cleaned up their temp folders. One leftover empty temp folder from my own earlier probe was removed before the "before" snapshot.

## 8. CONFIRMED vs UNVERIFIED

CONFIRMED: everything in sections 4, 6 and 7; the browser check in section 3; the parse of the three scripts by the PowerShell 5.1 parser (not run).

UNVERIFIED (with the settling test):
- The real Credential Manager calls (CredWriteW, CredReadW, CredDeleteW, CredFree, the struct layout, the 2560-byte limit). Settle: CJ runs `30_SCRIPTS\probe-credential-store.ps1`; expect `RESULT: PASS`.
- `set-provider-key.ps1` writing a real key (its compiled helper and struct layout). Settle: after the probe passes, CJ stores one key; a later session checks `KeyStore().present("groq")` is True without reading the value.
- The venv install and the pinned versions on Python 3.12.10. Settle: CJ runs `setup-dev-venv.ps1`, then `C:\JarvisDev\venv\Scripts\python.exe -B -m unittest discover -s 40_TESTS/legacy -t 40_TESTS -v`: the real-workbook and generator tests must run, not skip.
- Provider base URLs and model names in `default_config.json`, OpenRouter's `:free` suffix rule (HYPOTHESIS), each provider's data terms (6.3). Settle: read each provider's docs before enabling it.
- `claude -p` reading the prompt from stdin (HYPOTHESIS). Settle: `claude --help` when CJ enables the lane.
- The real urllib transport against a real server (never exercised; no network allowed).
- Real concurrency beyond 8 threads in one process (the race test passed; separate processes not tested).
- GUI at phone width and under reduced motion in a real browser.

## 9. Known issues and limits

- The stage bar follows the handoff and audit files. Where RESUME's owner decides the turn (for example TECH-RESOURCES: "Your turn"), the bar can still say "Audit" because the newest handoff has not been checked. Both are true; it may read oddly.
- Commit `c127985` alone cannot import (`claude_cli.py` came one commit later); see section 5.
- The empty `scripts/` folder remains on disk (untracked).
- The GUI does not read the call log yet; its "Model calls" node says the engine side is built and switched off.
- `delegate()` and `retrieved()` are the tagging helpers; nothing in Jarvis delegates or retrieves yet (Step 3 and later must use them).
- Python strings holding a key cannot be wiped; a key lives in the wrapper for one attempt.
- The timeline's documents open as they are now, not as they were at that point in history.

## 10. Needs CJ decision

1. Confirm or edit the 14 About lines (set `"confirmed": true` in `10_DOCS/PROJECT_ABOUT.json`, or write an `ABOUT:` line in each project's RESUME).
2. Which lanes and whether the root agent are marked public (the shipped root is sensitive, so no free provider can be reached), and the daily caps per agent, lane and provider (all 0 now).
3. Pinned hashes for the venv packages (not fetched offline), or accept version pins only.
4. The legacy `core/config.py` still writes `data/` next to the code. Give it `JARVIS_HOME` (a behaviour change to legacy code, its own reviewed commit), or retire the legacy console when the new engine has an entry point.
5. Remove the empty `scripts/` folder (one command: `Remove-Item T:\010_AITOOLS\JARVIS-ENGINE\scripts`; it is empty).
6. Earlier items still open: provider accounts; the AITOOLS-PROTOCOL plan and template update (now including `ABOUT:`); old `%TEMP%` experiment files from Phase 0.

## 11. Scripts for CJ to run, in order (none were run here)

1. `30_SCRIPTS\setup-dev-venv.ps1`: any time; needs the internet; creates `C:\JarvisDev\venv`.
2. `30_SCRIPTS\probe-credential-store.ps1`: before entering keys; expect `RESULT: PASS`.
3. `30_SCRIPTS\set-provider-key.ps1 -Provider groq`, then `cerebras`, then `openrouter`: after creating each account. Prints `stored`.
Storing keys switches nothing on. Details: `30_SCRIPTS/README.md`.

## 12. Files touched

- Design and plan: `10_DOCS/STEP2_DESIGN.md`, `10_DOCS/OPENJARVIS_PARITY_MAP.md`, new `10_DOCS/PROJECT_ABOUT.json`.
- GUI: `20_SRC/jarvis_gui/{about.py (new), timeline.py (new), collect.py, plain.py, plainfields.py, server.py, README.md, static/app.js, static/app.css, static/index.html, static/filters.js (new)}`.
- Engine (new): `20_SRC/jarvis_engine/*`.
- Moved: `main.py`, `core/`, `skills/` -> `20_SRC/`; `scripts/*.py` -> `30_SCRIPTS/` (with the listed path edits).
- Scripts (new): `30_SCRIPTS/{setup-dev-venv.ps1, set-provider-key.ps1, probe-credential-store.ps1, requirements-dev-venv.txt, README.md}`.
- Tests: new `40_TESTS/{engine_support.py, test_engine_*.py, test_step2_gates.py, test_gui_v02.py}`; changed `test_gui_d20.py`, `test_gui_plain.py`, `test_gui_turn.py`, `test_gui_live.py`, `legacy/test_legacy_characterization.py`, `legacy/__init__.py`.
- `RESUME.md`.

## How to run and test

```powershell
Set-Location T:\010_AITOOLS\JARVIS-ENGINE
$env:PYTHONDONTWRITEBYTECODE='1'; $env:GIT_OPTIONAL_LOCKS='0'
python -B -m unittest discover -s 40_TESTS -t 40_TESTS                       # everything except the live GUI checks
$env:JARVIS_GUI_LIVE='1'; python -B -m unittest discover -s 40_TESTS -t 40_TESTS   # plus the live checks and the 14-repo proof
python -B -m unittest discover -s 40_TESTS -t 40_TESTS -p "test_engine_*.py" -v    # Step 2 only
```
The dashboard: `30_SCRIPTS\run-gui-alpha.ps1` (unchanged).

---

## AUDIT SCOPE FOR CODEX

Range **`f1b1e29..HEAD`**. Please check:

**Part A: O1-O5, D25, D26 (plan and Step 1 close)**
- O4 code and tests (`fd9c353`).
- `10_DOCS/STEP2_DESIGN.md` revision (`5db9c27`): O1 (2.3-2.4), O2 (section 3), O5/D25 (1.4, 2.2-2.8, sections 4-5, 8).
- `10_DOCS/OPENJARVIS_PARITY_MAP.md` (`93e292b`, plus the L1 update in the handoff commit): the O3 "GUI control gates" table, corrected D24 supersedes line and C5, D23 restart rule, C3 confirmation, D25, D26, 6.8/6.9.
- Whether Step 1 can now be closed.

**Part B: GUI v0.2 (D26)** (`86f33d9`..`da50750`, `19b3aa6`)
- About source priority and the drafts file handling (`about.py`); the 14 drafts are drafts, not facts.
- Rule-11 wording and the extended banned-word list (`plain.py`); the rewritten JARVIS-ENGINE RESUME text.
- Stage derivation (never guessed), chips, `filters.js` (Node test), localStorage in try/catch.
- Timeline and feed built only from real records (`timeline.py`), the named-document route in `server.py` (only names in the guard's own list), escaping (`app.js` uses textContent; innerHTML only in the existing markdown viewer).
- That the D17 guarantees hold: read-only toward T:, no new launcher, no CDN, the token and guard unchanged.

**Part C: Step 2 build**
- The move commit `1661201` and its proof (section 4), including the spawn-site grep and `test_step2_gates.py`.
- `20_SRC/jarvis_engine/` against the revised design: the guard (any way past it?), config refusals and the $0 policy at load and call, O1 inheritance in `lanes.py` and `wrapper.py`, the cap reservation's atomicity, the call log's labels and prompt fields, the key store's fail-closed paths and ctypes declarations (UNVERIFIED against the real API), the Claude module never starting while disabled, the one-attempt chain.
- The key-sink test's coverage (`test_engine_keys.py`) and whether any sink is missing.
- The three CJ-run scripts (read them; do not run them): label check, nothing written to T:, `Read-Host -AsSecureString`, no plain-text key in PowerShell, `JarvisTest:` only.
- The intermediate commit `c127985` import gap (section 5) and whether that matters for the gate.
