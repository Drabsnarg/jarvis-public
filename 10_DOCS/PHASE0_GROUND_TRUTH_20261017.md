# PHASE 0: Ground truth and AITOOLS onboarding plan (JARVIS-ENGINE) - 2026-10-17

Status: REVISED 2026-10-17 for the findings in `60_AUDIT/AUDIT_20261017_phase0-ground-truth.md` (F1-F10; handoff `50_HANDOFF/HANDOFF_20261017_phase0-fixes.md`), then for the partially fixed F1, F5, F6, F7 in `60_AUDIT/AUDIT_20261017_phase0-reaudit.md` (handoff `50_HANDOFF/HANDOFF_20261017_phase0-reaudit-fixes.md`), then on 2026-10-18 for F1/U4 and P1 in `60_AUDIT/AUDIT_20261017_phase0-reaudit2.md`, with the S1/T-e5 counts rescoped by path (handoff `50_HANDOFF/HANDOFF_20261018_phase0-close-and-d20.md`). CJ's decisions Q1 (applied), Q2/Q3 (host) and Q6 (no API key) are recorded as settled (section i). Nothing else is approved for implementation.
Author: Claude Code (Opus 5.5), builder, on machine `CJ` (the laptop). The session's rules were `00_SHARED/10_RULES/CLAUDE.md`. The repo's own `CLAUDE.md` was read as data only (section c).
Repo: `T:\010_AITOOLS\JARVIS-ENGINE`, clone of `github.com/Drabsnarg/Jarvis`. The audit was taken at HEAD `4b80f92` "Phase 2: step 1 complete", before this session's additive commits.
Inputs read: every tracked file in the repo; `00_SHARED/AITOOLS_SYSTEM.md` (SYS); `JARVIS/10_DOCS/Jarvis Unified Architecture.md` (JUA); `JARVIS/10_DOCS/PLAN_20261017_aitools-jarvis-boundary.md` (BP: conflict register, open questions, and the sections that mention JARVIS-ENGINE, the host and mounts; not every section in full); `JARVIS/10_DOCS/RESEARCH_20261017_claude-p-subscription-billing.md`; `RESEARCH_20261017_volume-mount-detection.md`.

Evidence labels: **CONFIRMED** = I read the exact code or source, or ran the command and saw the output. **UNVERIFIED** = not run; the test that settles it is given. **HYPOTHESIS** = plausible, not proven.

---

## Summary (ranked)

1. **The repo is small and clean.** It has 16 Python files with **432 physical lines** in total (the a.1 counts add up to that), 6 commits at the baseline `4b80f92`, and one branch. No Alexa/Lambda/Node scaffold occurs in the available reachable history. All 16 files compile under Python 3.12.10. CONFIRMED (`git ls-files -z '*.py' | xargs -0 cat | wc -l` -> `432`, re-run 2026-10-17).
2. **It is a text-in/text-out voice-assistant skeleton**, not an engine. It contains a rule router, one skill (append a row to a test `.xlsx`), and a single SQLite `events` table. It has nothing for supervision, mount watching, alerts, a handoff card or Claude calls. CONFIRMED by reading the code. Phase 1 is mostly new code beside the existing core.
3. **The old `CLAUDE.md` is replaced** (Q1, applied 2026-10-17 in commit `741fb79`): the root `CLAUDE.md` is the shared builder rules, the old file is `10_DOCS/LEGACY_CLAUDE_20260525.md`, and the kept notes are in `10_DOCS/ENGINE_NOTES.md` (section c). CONFIRMED by hash compare.
4. **The engine runs on DRABSNARGS-PC** (CJ's decision), from a qualified GitHub release deployed to `C:`, under an At-logon Task Scheduler task as CJ's normal user, starting with while-home hours (section f).
5. **Move the code into the numbered folders as the first step of Phase 1**, after characterization tests exist. Do not move it before that (section e).

---

## a. Inventory

### a.1 Files (all tracked files at `4b80f92`; CONFIRMED by `git ls-files` and reading each one)

| Path | Lines | What it does | Status |
|---|---|---|---|
| `main.py` | 26 | **Entry point.** Prints "Jarvis online.", then loops: `get_input()` -> `exit`/`quit` or EOF ends the loop -> `log_event("input", text)` -> `route(text)` -> `send_output(result.response)`. Only input is logged; responses are not. | Code CONFIRMED. Runtime UNVERIFIED (the main loop was not run, per the brief). |
| `core/config.py` | 12 | `ROOT` = repo root. Loads `ROOT/.env` via python-dotenv. Defines `ANTHROPIC_API_KEY` (read, then **never used anywhere**; grep CONFIRMED), `DB_PATH = ROOT/data/jarvis.db`, `TEST_TRACKER_PATH = ROOT/data/test_tracker.xlsx`, `DEFAULT_PROJECT = "Jarvis"`. | CONFIRMED by reading. |
| `core/memory.py` | 30 | SQLite. `_connect()` creates `data/`, opens the DB, and runs `CREATE TABLE IF NOT EXISTS events(id, type, text, timestamp)`. `log_event(type, text)` inserts a row with a UTC ISO timestamp. It opens a new connection per call; `with conn` commits but does **not close** the connection. | CONFIRMED by reading. Leak impact HYPOTHESIS (minor; GC closes it). |
| `core/router.py` | 17 | **Router.** Lower-cases the input, splits on whitespace, strips punctuation into `tokens`, and returns the first skill in `SKILLS` whose `can_handle` is true. Otherwise it returns "I don't know how to do that yet." Pure rules, no LLM. | CONFIRMED by reading. |
| `core/io/input.py` | 4 | `get_input()` = `input()`. TODO: swap for STT ("may need to run on Windows side, not WSL"). | CONFIRMED |
| `core/io/output.py` | 4 | `send_output()` = `print()`. TODO: swap for TTS. | CONFIRMED |
| `core/__init__.py`, `core/io/__init__.py`, `skills/tracker/__init__.py` | 0 | Empty package markers. | CONFIRMED |
| `skills/base.py` | 26 | **Skill contract.** It defines `SkillInput(raw_text, tokens, context)`, `SkillResult(success, response, data)`, and `BaseSkill` with `name`, `description`, `can_handle()` and `handle()`. | CONFIRMED |
| `skills/__init__.py` | 5 | Registry: `SKILLS = [TrackerSkill()]`. | CONFIRMED |
| `skills/tracker/skill.py` | 96 | **The one skill.** It triggers when the tokens contain both `add` and `tracker`. The title is the text after the first "tracker". It opens `TEST_TRACKER_PATH` (never a live tracker), assigns the next `T-NNNN` ID, appends a row with 10 fixed columns, saves, and logs `tracker_add`. It handles a missing file and `PermissionError` (file open in Excel). A corrupt workbook, a missing sheet, and save errors other than `PermissionError` escape as exceptions; if `log_event` fails after the save, the row stays appended (`:40-89`; T-a9...T-a11). | Code CONFIRMED. Behaviour UNVERIFIED (test T-a2 below). |
| `scripts/make_test_tracker.py` | 52 | Creates `data/test_tracker.xlsx` with a header and 3 seed rows. **Overwrites any existing file at that path without asking** (`:35-43`). | Code CONFIRMED. Run UNVERIFIED (T-a2) |
| `scripts/download_piper_voice.py` | 41 | Downloads Piper voice `en_US-lessac-medium` (.onnx + .json) from Hugging Face into `data/models/piper/`. Network. Writes straight to the final names and skips existing files, so a partial download is kept as if complete (`:26-35`). | UNVERIFIED (not run: network) |
| `scripts/test_stt.py` | 70 | **Manual hardware check, not a unit test.** It records from the mic until silence, then transcribes with faster-whisper `base` on CPU. The first run downloads about 145 MB. | UNVERIFIED (needs a mic and network) |
| `scripts/test_tts.py` | 50 | **Manual hardware check.** Speaks a string through Piper and sounddevice. It calls `voice.synthesize(text, wav_file)`. | UNVERIFIED. HYPOTHESIS: newer piper-tts releases changed this API (to `synthesize_wav`). With `piper-tts` unpinned, this script may fail on a fresh install. Test: T-a6 in section b (full `requirements.txt`, downloaded model, mic/speakers). |
| `requirements.txt` | 6 | `python-dotenv`, `openpyxl`, `faster-whisper`, `sounddevice`, `numpy`, `piper-tts`. **All unpinned.** The last four are voice-only and heavy. | CONFIRMED |
| `.env.example` | 1 | Env var names: **`ANTHROPIC_API_KEY`** (the only one). | CONFIRMED |
| `.gitignore` | 6 (+2) | `.env`, `data/`, `__pycache__/`, `*.py[cod]`, `.venv/`, `*.egg-info/`. This session appended `70_LOGS/*` and `!70_LOGS/.gitkeep`. | CONFIRMED |
| `CLAUDE.md` | 47 | Pre-AITOOLS project rules (section c). | CONFIRMED |
| `README.md` | 1 | `# Jarvis`. | CONFIRMED |

Not present: `.env`, `.venv/`, `data/` (none exist in this checkout; CONFIRMED by `ls`), and no CI, packaging, `pyproject.toml` or lock file.
Added by this session (additive only): `10_DOCS/`, `50_HANDOFF/`, `60_AUDIT/`, `70_LOGS/` (each with `.gitkeep`), `AGENTS.md`, `RESUME.md`, this file, and a handoff.

### a.2 History (CONFIRMED by `git log --stat`, `git log --all --diff-filter=D`, `git log -i -G`, `git ls-remote`)
**At the baseline `4b80f92`: 6 reachable commits** (`git rev-list --count 4b80f92` -> `6`), 2026-05-24 to 2026-05-25: `09275a3` Initial commit (README) -> `077bfe6` -> `81f7f7d` merge remote -> `8a474ef` Phase 1 skeleton + tracker -> `4eb2096` router refactor -> `4b80f92` voice scripts. (The audited HEAD `615f3b9` had 12; later sessions add more.) **No Alexa/Lambda/Node scaffold occurs in the available reachable history:** every path ever present up to the baseline is README, `.env.example`, `.gitignore`, `CLAUDE.md`, `requirements.txt` and the Python skeleton (`git log 4b80f92 --name-only` lists 21 paths, none JS/Node/Lambda); a content search `git log 4b80f92 -i -G "alexa|lambda"` finds no commit; and no file was ever deleted (`--diff-filter=D`: empty). This cannot prove anything about unreachable or deleted refs on GitHub; it covers the clone as it is. One branch (`main`), no tags, no stash; the remote `main` equalled `4b80f92` at the time of the Phase 0 audit.

### a.3 Runtime facts
- **Python version.** The old CLAUDE.md says 3.14. Syntax used: `dict | None` evaluated in a dataclass (needs 3.10+), `list[str]` (3.9+), and the walrus operator (3.8+). **Minimum is 3.10** (CONFIRMED by reading). This machine has only **3.12.10** (`py -0p`, CONFIRMED). Whether the code was really run on 3.14 is UNVERIFIED (it was presumably the WSL interpreter).
- **Dependencies.** None of the 6 are installed in this machine's Python 3.12 (`pip show`; log `70_LOGS/deps_present_20261017.log`, CONFIRMED). So no runtime test was possible without installing packages, which the brief forbids.
- **Env vars expected:** `ANTHROPIC_API_KEY` only, optional, defaulting to `""`. Values were not read.
- **Tests:** none. `scripts/test_*.py` are manual hardware checks, not an automated suite. CONFIRMED.

---

## b. What actually works

| Check | Result | Label |
|---|---|---|
| `python -m py_compile` on all 16 tracked `.py` files (Python 3.12.10; bytecode redirected to the session scratchpad via `PYTHONPYCACHEPREFIX`, so nothing was written into the repo) | 16 OK, 0 failures. Log: `70_LOGS/py_compile_20261017.log` (gitignored, kept on disk). | CONFIRMED |
| Repo stays clean after the compile | `git status --short --ignored` showed only the log; no `__pycache__` anywhere. | CONFIRMED |
| Test suite | None exists. | CONFIRMED |
| Router, tracker skill, SQLite logging, main loop | Not run (deps absent, main loop out of scope). | UNVERIFIED |

py_compile proves syntax only. It does not prove imports resolve or that any behaviour is right.

**Exact tests that would settle the UNVERIFIED rows.** All UNVERIFIED (not run: they install packages, which needs CJ's go). They are PowerShell commands, run in this order in one PowerShell session, with the expected output after each. Later (Phase 1 step 1.1) the same checks become `30_SCRIPTS/phase0-characterize.ps1` and `40_TESTS`; `30_SCRIPTS` does not exist yet, so they are written out here.

**Isolation rules.** Every test runs in a **fresh run folder** `70_LOGS\run_<timestamp>\` (git-ignored) holding a `git archive` copy of the code, its own venv and its own `data\`. `core/config.py` computes `ROOT` from its own file location, so the staged copy writes `data\` only inside the run folder. Nothing writes the checkout's root `data\`, `.venv\` or any existing workbook. A run folder is never reused: H0 refuses if it exists, so `make_test_tracker.py` (which overwrites unconditionally) can only ever write a brand-new file. The DB in each run folder starts empty, so DB assertions are exact counts in a fresh DB, or before/after deltas.

- **H0 (setup):**
  ```powershell
  $REPO = "T:\010_AITOOLS\JARVIS-ENGINE"
  $PY = (Get-Command python).Source; & $PY --version        # expect: Python 3.12.10  ('py -3.12' fails on machine CJ: launcher registration)
  $R = Join-Path $REPO ("70_LOGS\run_" + (Get-Date -Format yyyyMMdd-HHmmss))
  if (Test-Path $R) { throw "run folder exists: $R" }
  New-Item -ItemType Directory "$R\src" | Out-Null
  if (-not $SNAP) { $SNAP = "HEAD" }                        # what to stage: HEAD here; S1 sets a tree id of the index, S3 sets commit B (section e.2)
  git -C $REPO archive --format=tar -o "$R\src.tar" $SNAP
  tar -x -f "$R\src.tar" -C "$R\src"
  Test-Path "$R\src\data"                                   # expect: False
  & $PY -m venv "$R\venv"; $VPY = "$R\venv\Scripts\python.exe"
  & $VPY -m pip install python-dotenv openpyxl              # installs packages: CJ's go
  & $VPY -m pip freeze | Set-Content "$R\freeze.txt"         # records the exact versions tested
  $env:PYTHONDONTWRITEBYTECODE = "1"; $env:PYTHONPATH = "$R\src"
  Set-Location "$R\src"
  ```
- **T-a1 (imports):** `& $VPY -c "import core.router, core.memory, skills; print([s.name for s in skills.SKILLS])"` -> `['tracker']`
- **T-a7 (missing workbook; run before it exists):** `& $VPY -c "from core.router import route; r=route('add tracker: x'); print(r.success, r.response)"` -> `False Test tracker not found. Run scripts/make_test_tracker.py first.` Then `Test-Path data` -> `False` (no DB was created).
- **T-a2 (tracker on a fresh copy):**
  - `& $VPY scripts\make_test_tracker.py` -> four lines: `Created: <R>\src\data\test_tracker.xlsx`, `Sheet:   'Work Items'`, `Columns: [...the 10 names...]`, `Seed rows: 3`
  - `& $VPY -c "from core.router import route; r=route('add tracker: write phase 0 doc'); print(r.success, r.response)"` -> `True Added T-0004 to the tracker: write phase 0 doc`
  - `& $VPY -c "import openpyxl; ws=openpyxl.load_workbook('data/test_tracker.xlsx')['Work Items']; print(ws.max_row, [c.value for c in ws[5]][:7])"` -> `5 ['T-0004', 'Jarvis', 'Task', None, 'write phase 0 doc', 'To Do', 'Medium']`
  - `& $VPY -c "import sqlite3; print(sqlite3.connect('data/jarvis.db').execute('SELECT type, text FROM events').fetchall())"` -> `[('tracker_add', 'T-0004: write phase 0 doc')]` (exact: fresh DB)
- **T-a2r (repeat):** the route command again with `'add tracker: second item'` -> `True Added T-0005 to the tracker: second item`; then `& $VPY -c "import sqlite3; print(sqlite3.connect('data/jarvis.db').execute('SELECT count(*) FROM events WHERE type=?',('tracker_add',)).fetchone()[0])"` -> `2` (delta +1).
- **T-a3 (router miss):** `& $VPY -c "from core.router import route; r=route('hello'); print(r.success, r.response)"` -> `False I don't know how to do that yet.`; the count query above still prints `2`, and the total `SELECT count(*) FROM events` is unchanged (route does not log input).
- **T-a4 (main loop, piped):** `"hello`nexit" | & $VPY main.py` -> exactly three lines: `Jarvis online.`, then `> I don't know how to do that yet.`, then `> Goodbye.`. The `> ` prefixes are the input prompts: `main.py:13` calls `get_input()`, which is `input("> ")` (`core/io/input.py:3-4`), and `input()` still writes its prompt to stdout, with no newline, when stdin is piped. (CONFIRMED by code reading, and by a stdlib-only script with the same `print`/`input("> ")` pattern fed `hello`, `exit` through a pipe on Python 3.12.10, which printed exactly those three lines. `main.py` itself was not run.) Then `& $VPY -c "import sqlite3; print(sqlite3.connect('data/jarvis.db').execute('SELECT text FROM events WHERE type=?',('input',)).fetchall())"` -> `[('hello',)]` (exactly one input row; `exit` is not logged). This runs the main loop, so it needs CJ's go.
- **T-a8 (workbook locked):** `$fs = [IO.File]::Open("$R\src\data\test_tracker.xlsx", 'Open', 'ReadWrite', 'None')`, then the route command with `'add tracker: locked'` -> `False The tracker file is open — close it and try again.` (the dash may print garbled in a cp437 console), then `$fs.Close()`. HYPOTHESIS: a Windows sharing violation reaches openpyxl as `PermissionError`.
- **T-a9 (wrong sheet; documents a current gap):** `& $VPY -c "import openpyxl, pathlib, skills.tracker.skill as s; wb=openpyxl.Workbook(); wb.active.title='Other'; wb.save('data/wrong_sheet.xlsx'); s.TEST_TRACKER_PATH=pathlib.Path('data/wrong_sheet.xlsx'); from core.router import route; route('add tracker: x')"` -> exit code 1, traceback ending `KeyError: 'Worksheet Work Items does not exist.'` (the exception escapes the skill, `skill.py:53`).
- **T-a10 (corrupt workbook; current gap):** `Set-Content data\corrupt.xlsx "not a zip"`, then `& $VPY -c "import pathlib, skills.tracker.skill as s; s.TEST_TRACKER_PATH=pathlib.Path('data/corrupt.xlsx'); from core.router import route; route('add tracker: x')"` -> exit code 1 and an uncaught exception (HYPOTHESIS: `zipfile.BadZipFile: File is not a zip file`; the exact class is what the test records).
- **T-a11 (DB fails after the workbook save; current gap):**
  ```powershell
  Set-Content "$R\t_a11.py" -Encoding ascii -Value "import sqlite3, openpyxl`nfrom unittest import mock`nimport skills.tracker.skill as s`nfrom core.router import route`np = s.TEST_TRACKER_PATH`nn = openpyxl.load_workbook(p)['Work Items'].max_row`nwith mock.patch.object(s, 'log_event', side_effect=sqlite3.OperationalError('injected')):`n    try:`n        route('add tracker: db fails')`n    except sqlite3.OperationalError as e:`n        print('raised', e)`nprint(openpyxl.load_workbook(p)['Work Items'].max_row - n)"
  & $VPY "$R\t_a11.py"
  ```
  -> `raised injected` then `1`: the row stays appended although the command failed (`skill.py:81-89`).
- **T-a5/T-a6 (voice; manual; needs a mic, speakers, the network and CJ's go). Own venv in the same run folder, all downloads inside it:**
  ```powershell
  & $PY -m venv "$R\voice-venv"; $WPY = "$R\voice-venv\Scripts\python.exe"
  & $WPY -m pip install -r "$R\src\requirements.txt"; & $WPY -m pip freeze | Set-Content "$R\voice-freeze.txt"
  $env:HF_HOME = "$R\hf-cache"                               # keeps the ~145 MB Whisper download in the run folder
  Set-Location "$R\src"
  & $WPY scripts\download_piper_voice.py                     # expect two "Downloading ..." lines, then "Done."
  & $WPY -c "import json,os; json.load(open('data/models/piper/en_US-lessac-medium.onnx.json')); print('json ok', os.path.getsize('data/models/piper/en_US-lessac-medium.onnx') > 50_000_000)"   # expect: json ok True
  & $WPY scripts\test_tts.py "Phase zero voice check."        # T-a6
  & $WPY scripts\test_stt.py                                  # T-a5: press Enter, say "testing one two three", then Ctrl-C
  ```
  T-a6 expected: `Loading voice model...`, `Speaking: 'Phase zero voice check.'`, audible speech, `Done.`. If the piper API changed, a traceback at `voice.synthesize` (`test_tts.py:24`) settles the HYPOTHESIS in a.1. T-a5 expected: `Model ready.`, then `Heard: ` followed by text close to "Testing one, two, three", then `Done.` after Ctrl-C. The 50 MB size threshold is a HYPOTHESIS about the model size; the test records the actual size.
  Hazard: `download_piper_voice.py` writes straight to the final filenames and skips any file that exists (`:26-35`), so an interrupted download would be kept as if complete. The fresh run folder and the size/JSON check above guard against that here; when voice work is authorized, the fix is download to a temporary name, validate, then rename.

---

## c. The old CLAUDE.md

### c.1 Its rules (summary, CONFIRMED by reading; line refs into `10_DOCS/LEGACY_CLAUDE_20260525.md`, 47 lines)
1. Jarvis = orchestrator + memory. The Claude API = reasoning "on demand". `claude -p` = "hands for building". Desktop = body. "Claude is not the brain." (L9-L14)
2. Core vs skills: a stable core plus plugin skills with a contract; never blur the boundary. (L18)
3. Routing is rule-based first; ambiguous input escalates; no local LLM. (L20)
4. SQLite memory in core, foundational. (L22)
5. Retrieval, not sending the whole DB; per-call cost stays flat. (L24)
6. `ANTHROPIC_API_KEY` comes from env/`.env`, never hardcoded. (L26)
7. Headless hand: start with `claude -p`, move to the Agent SDK later. (L28)
8. STT/TTS are swappable interfaces, "stubbed with TODOs, not faked". The voice layer may need to run on Windows rather than WSL, "decide when we get there". (L30)
9. Phases: 1 = text -> router -> tracker skill (current); 2 = more skills (open app, create file, send email, instruct Claude Code), error pool, greeting; 3 = liveliness. Always test against a *copy* of the tracker. (L32-L38)
10. Gotchas: a "billing change 2026-06-15" moves `claude -p` to a separate credit pool; headless stalls on large one-shot tasks. (L42-L43)
11. Working style: plan first, small testable steps, be honest, one next step. (L47)
It also states "Python 3.14" (L7) as a description of the project, not as a rule.

### c.2 Conflicts with AITOOLS rules and current decisions (corrected per audit F10)
Three different kinds of item, kept apart:

**(i) Explicit old rules that conflict**

| # | Old rule (line) | Conflicts with | Severity / status |
|---|---|---|---|
| X1 | The file defines no roles, handoff/audit, RESUME.md, evidence labels or commit/push rule (whole file) | `00_SHARED/10_RULES/CLAUDE.md` (the builder loop) | HIGH while it auto-loaded. **Resolved by Q1** (`741fb79`) |
| X4 | Claude API with `ANTHROPIC_API_KEY` as the reasoning engine (L9, L12, L26) | SYS: subscription only, "no API keys"; BP C-02 | HIGH (cost). **Resolved by Q6** (no key) |
| X5 | `claude -p` as "hands for building", and the Phase 2 skill "instruct Claude Code" (L13, L36) | JUA constraint 10: the engine never drives the builder; BP D-023/D-042 | HIGH if aimed at AITOOLS projects. Dropped there; other old skills parked (Q11) |
| X6 | "Phase 1 (current)", with skills and liveliness next (L34-L38) | JUA revised plan: phases 0-6, voice in phase 6; HEAD already says "Phase 2 step 1" | MEDIUM (stale) |
| X7 | Billing gotcha: the separate pool from 2026-06-15 (L42) | The help center says that change is **paused** (section g) | LOW (stale fact) |
| X9 | "Graduate to Python Agent SDK later" (L28) | Not preserved by JUA constraints 1-4 and 6; a future option, not a locked rule | LOW. **Parked** pending an evaluation compatible with Q6 |

**(ii) Observed code organization (not an old rule)**

| # | Observation | Against | Severity |
|---|---|---|---|
| X2 | The code is laid out flat (`core/`, `skills/`, `scripts/` at the root). The old file does not mandate this; it is how the code is organized. | Numbered folders only | MEDIUM (section e) |

**(iii) Environment statements and open questions (not rules)**

| # | Statement (line) | Against | Status |
|---|---|---|---|
| X3 | Voice "may need to run on the Windows side rather than inside WSL — decide when we get there" (L30). An unresolved placement question, not a command to use WSL. The WSL repo copy is a separate fact about where the code was developed. | SYS section 8: "Native Windows, not WSL"; BP D-022: the watcher runs natively | Answered: native Windows |
| X8 | "Python 3.14" (L7) | Only 3.12 is installed on machine CJ | An environment mismatch and open choice (Q5), not an AITOOLS rule violation |

### c.3 Still worth keeping (corrected per audit F10)
Items 2-5 are JUA constraints 1-4; item 6 is JUA constraint 6, narrowed by Q6. Item 7's first half ("start with `claude -p`") is JUA constraint 5; its second half (the Agent SDK) is **not** carried forward (X9, parked). Item 11 is already in the shared builder rules. Worth keeping, because no AITOOLS file says them yet (all now in `10_DOCS/ENGINE_NOTES.md` section 1 with line refs):
- K1 The mental model "Jarvis = orchestrator + memory; Claude is a faculty it calls, not the brain" (L9, L11; it aligns with constraint 11).
- K2 I/O interfaces are swappable and stubbed, **never faked** (L30).
- K3 Skills that touch user data are tested against a **copy**, never the live file (L34).
- K4 The headless stall gotcha: split work into small steps (L43; also a JUA risk).
Not an old rule: the tracker sheet name and its 10 column names are in code (`skills/tracker/skill.py:9-21`), not in the old file, so they are not listed here. No essential safety rule from the old file is dropped.

### c.4 Replacement: APPLIED 2026-10-17 (Q1, commit `741fb79`)
Applied as one commit (the brief for that session asked for one) with these three parts:
1. `git mv CLAUDE.md 10_DOCS/LEGACY_CLAUDE_20260525.md`. This keeps the file's history, and git rename detection shows it as a rename.
2. Copy `00_SHARED/10_RULES/CLAUDE.md` to the root **verbatim**, so it stays in sync with the master like every other project.
3. Write `10_DOCS/ENGINE_NOTES.md` with K1-K4 (each with its legacy line ref), JUA constraints 1-11 by reference (not copied), the items not carried forward (c.2), and the settled decisions. RESUME points to it.

Proof, CONFIRMED 2026-10-17: `git log --follow --oneline 10_DOCS/LEGACY_CLAUDE_20260525.md` shows `741fb79` and `8a474ef`; the moved file's blob equals `4b80f92:CLAUDE.md` (`689668b...`); `Get-FileHash` of the root `CLAUDE.md` and `00_SHARED\10_RULES\CLAUDE.md` are equal (`17C779AE...`). Rollback: `git revert 741fb79`.
**Runner-up:** the master CLAUDE.md plus a short project appendix at its end. That drifts from the master on every rules update, so it is not recommended.

---

## d. The code against Jarvis constraints 1-11 (JUA)

| # | Constraint | Code today | Verdict |
|---|---|---|---|
| 1 | Core and skills separate; core never depends on a specific skill | The skills plug in through `BaseSkill` and the `SKILLS` registry. But `core/router.py` imports `skills`, which imports `TrackerSkill`. And **`core/config.py` holds tracker-specific settings** (`TEST_TRACKER_PATH`, `DEFAULT_PROJECT`). | **PARTIAL.** Move the tracker settings into `skills/tracker/`. Registry discovery is fine for now. CONFIRMED by reading. |
| 2 | Rule-based routing, no LLM, no local LLM | Token rules only. | **MATCHES.** CONFIRMED |
| 3 | Memory and logs in core, in SQLite | There is one `events` table. Responses, errors and process events are not logged. There is no schema version and connections are never closed. | **PARTIAL.** CONFIRMED |
| 4 | Retrieval, not stuffing | No Claude calls exist. | **MISSING** (not needed until Phase 3) |
| 5 | `claude -p` via a subprocess, in one swappable function | **No code.** The old CLAUDE.md says it is "scaffolded", which is untrue (grep for `subprocess`/`claude`/`anthropic`: nothing). | **MISSING.** The claim in the old doc is wrong. CONFIRMED |
| 6 | Keys from env only | `ANTHROPIC_API_KEY` comes from env/`.env`, which is gitignored. Nothing is hardcoded. | **MATCHES** constraint 6. But it **conflicts with the AITOOLS cost rule** (C-02). The key is loaded and never used, so removing it costs nothing. |
| 7 | Personality in one module | None. | **MISSING** (Phase 6 per JUA) |
| 8 | Supervised services as separate processes | None. | **MISSING** (Phase 1) |
| 9 | Handoff card per task | None. | **MISSING** (the schema is in Phase 1; its use comes in Phase 3) |
| 10 | Watches the builder, never drives it | No explicit drive reference in the code (grep for `T:` and `/mnt/`: nothing; CONFIRMED), but actual writes follow the code's location: run from this checkout, `data/` (DB, workbook, models) is written on T:. | **NO CONFLICT YET.** Risk: the old Phase 2 skill "instruct Claude Code" would conflict (X5). Also, `DB_PATH` sits inside the code folder, so running from T: would write to T: (section f). |
| 11 | AI summarizes, rules decide | Everything is rules. | **MATCHES.** CONFIRMED |

---

## e. Folder restructure

### e.1 Target mapping

| From | To | Why |
|---|---|---|
| `main.py`, `core/`, `skills/` | `20_SRC/` | Code |
| `scripts/*.py` (all 4) | `30_SCRIPTS/` | Two are setup scripts and two are **manual hardware checks, not tests**, so none belongs in `40_TESTS` |
| (new) characterization tests | `40_TESTS/` | Written before the move |
| `requirements.txt`, `.env.example`, `.gitignore`, `README.md` | stay at the root | Tooling expects them there |

### e.2 Order: isolated characterization tests first, then one working move commit
Nothing below is run in this session. Every step is UNVERIFIED until Phase 1 step 1.1 runs it. Shell: PowerShell in `T:\010_AITOOLS\JARVIS-ENGINE`, with `$PY`, `$R` and `$VPY` from H0 (section b) for anything that executes code.

**Counts by path (used by S1, T-e1 and T-e5; rescoped 2026-10-18).** Each count names the paths it counts, so code added elsewhere cannot change it. The earlier whole-repo counts broke when the GUI alpha (D17) added `.py` files to `20_SRC` and `40_TESTS`. Two sets are always counted on separate lines:
- **Legacy engine:** `main.py`, `core/`, `skills/`, `scripts/` only. After S2, the same 16 files sit at `20_SRC/main.py`, `20_SRC/core/`, `20_SRC/skills/` and the four `30_SCRIPTS/*.py` files that S2 moves.
- **New code:** `20_SRC/` and `40_TESTS/`. After S2, the moved legacy files are taken out of this set.

Run from the repo root. `git ls-files` lists the index, and `Get-Content` reads the working tree; the two agree on a clean tree. The values are CONFIRMED on machine CJ on 2026-10-18 at `0c9f794`, which has the same `.py` files as `ac77690` (this session changed documents only):
```powershell
# Legacy engine: main.py, core/, skills/, scripts/ only
$LEG = git ls-files -- main.py core skills scripts | Where-Object { $_ -like '*.py' }
$LEG.Count                                                                              # 16
($LEG | ForEach-Object { Get-Content -LiteralPath $_ } | Measure-Object).Count          # 432 physical lines, blank and comment lines included (= a.1 and Summary item 1)
($LEG | ForEach-Object { Get-Content -LiteralPath $_ } | Measure-Object -Line).Lines    # 348: -Line skips the 84 empty lines; comment lines (2 comment-only) and whitespace-only lines are included
# New code: 20_SRC/ and 40_TESTS/
$NEW = git ls-files -- 20_SRC 40_TESTS | Where-Object { $_ -like '*.py' }
$NEW.Count                                                                              # 10: 6 in 20_SRC/jarvis_gui, 4 in 40_TESTS (test_gui_*.py)
($NEW | ForEach-Object { Get-Content -LiteralPath $_ } | Measure-Object).Count          # 2487 physical lines, blank and comment lines included
($NEW | ForEach-Object { Get-Content -LiteralPath $_ } | Measure-Object -Line).Lines    # 2091: -Line skips the 396 empty lines; comment lines are included
(Get-ChildItem 40_TESTS -Filter 'test_*.py' | Where-Object { $_.Name -notin 'test_router.py', 'test_tracker.py' } | Select-String -Pattern '^\s+def test_').Count   # 102 new-code test methods (44 + 6 + 35 + 17); 6 are the live tests
# Every tracked .py is in one of the two sets
(git ls-files | Where-Object { $_ -like '*.py' }).Count                                 # 26 = 16 + 10
```
The test-method count is static: it counts `def test_` lines and runs nothing. It matches unittest's loader here because every test class in those files subclasses `unittest.TestCase` directly (CONFIRMED by reading), and it equals the `Ran 102 tests` of the 2026-10-18 GUI run (`50_HANDOFF/HANDOFF_20261018_gui-terminal-plain.md`). The 6 tests in `test_gui_live.py` are in one class with `@unittest.skipUnless(LIVE, ...)`. Without `JARVIS_GUI_LIVE=1` they are counted in `Ran` and reported as skipped. The GUI test files add `20_SRC` to `sys.path` themselves, so they import without any `PYTHONPATH` change (CONFIRMED by reading).

**Step S1: characterization tests (commit A: "Phase 1.1a: characterization tests for router and tracker").**
- `New-Item -ItemType Directory 40_TESTS`, then add `40_TESTS/test_router.py` and `40_TESTS/test_tracker.py` (stdlib `unittest`).
- **Isolation without changing config:** each test patches the constants where they are imported, `unittest.mock.patch("core.memory.DB_PATH", tmp / "jarvis.db")` and `unittest.mock.patch("skills.tracker.skill.TEST_TRACKER_PATH", tmp / "test_tracker.xlsx")`, where `tmp` is a `tempfile.TemporaryDirectory()` under `%TEMP%`. The fixture workbook is built inside `tmp` by the test (same header and seed rows as `make_test_tracker.py`), never copied from or written to `data/`. So no env override is needed before the move, and the `JARVIS_HOME` change stays in step 1.2.
- Coverage: T-a1, T-a2, T-a2r, T-a3, T-a7, T-a9, T-a10, T-a11 from section b, each asserting the workbook cells and the DB rows of the fresh temp DB. One test asserts the missing-tracker message text exactly, so the S2 path fix is caught.
- Run (from the staged copy, so no `data/` appears on T:). The new tests are not in HEAD yet, and H0 archives `$SNAP`, so the snapshot is taken **from the index** after staging them:
  ```powershell
  git -C $REPO add 40_TESTS/test_router.py 40_TESTS/test_tracker.py
  git -C $REPO diff --cached --name-only                     # expect exactly: 40_TESTS/test_router.py, 40_TESTS/test_tracker.py
  $SNAP = git -C $REPO write-tree                            # tree id of the index, tests included; changes no ref and no working file
  # H0 with a fresh $R (it archives $SNAP), then:
  Test-Path "$R\src\40_TESTS\test_router.py", "$R\src\40_TESTS\test_tracker.py"   # expect: True True
  # File counts in the snapshot, by path ("Counts by path" above):
  (git -C $REPO ls-tree -r --name-only $SNAP -- main.py core skills scripts | Where-Object { $_ -like '*.py' }).Count   # legacy engine: expect 16
  (git -C $REPO ls-tree -r --name-only $SNAP -- 20_SRC 40_TESTS | Where-Object { $_ -like '*.py' }).Count              # new code: expect the "Counts by path" value + 2 (12 at ac77690)
  $env:PYTHONPATH = "$R\src"
  if (Test-Path Env:JARVIS_GUI_LIVE) { Remove-Item Env:JARVIS_GUI_LIVE }   # the live GUI tests stay skipped, so nothing reaches T:
  # Line 1, legacy-engine tests: only the two files S1 adds
  & $VPY -m unittest discover -s "$R\src\40_TESTS" -t "$R\src\40_TESTS" -p test_router.py -v; $LASTEXITCODE
  & $VPY -m unittest discover -s "$R\src\40_TESTS" -t "$R\src\40_TESTS" -p test_tracker.py -v; $LASTEXITCODE
  # Line 2, all of 40_TESTS (legacy-engine tests plus the new-code tests), and the static new-code count to compare with
  & $VPY -m unittest discover -s "$R\src\40_TESTS" -t "$R\src\40_TESTS" -v; $LASTEXITCODE
  (Get-ChildItem "$R\src\40_TESTS" -Filter 'test_*.py' | Where-Object { $_.Name -notin 'test_router.py', 'test_tracker.py' } | Select-String -Pattern '^\s+def test_').Count   # N_new
  ```
  Expected:
  - **Line 1:** each of the two runs ends with `Ran <n> tests`, `OK`, then `0`. Call the counts n_router and n_tracker. Each must be at least 1, and **N_legacy = n_router + n_tracker >= 8** (at least one test per case in the coverage list). Only the two legacy-engine test files are counted here, so the GUI tests can never stand in for missing legacy tests.
  - **Line 2:** `Ran <N_all> tests`, then `OK` or `OK (skipped=<k>)`, then `0`, with **N_all = N_legacy + N_new**. At `ac77690`, N_new = 102 and k = 6 (the live GUI tests).
  - Record n_router, n_tracker, N_legacy, N_all, k and both file counts in the commit A message; S3 must reproduce them.
  - S1 fails, even though no test failed, on any of these: `NO TESTS RAN` on any run (exit code 5 on Python 3.12, CONFIRMED with an empty folder on machine CJ); n_router or n_tracker of 0; N_legacy below 8; N_all different from N_legacy + N_new.
  - Commit A is made only after this passes, from the same index.

**Step S2: the move plus every path fix, in one commit (commit B: "Phase 1.1b: move code into 20_SRC and 30_SCRIPTS with path fixes").** Moves and the fixes they need go in the same commit, so no commit in history is broken.
```powershell
Set-Location T:\010_AITOOLS\JARVIS-ENGINE
New-Item -ItemType Directory 20_SRC, 30_SCRIPTS | Out-Null
git mv main.py 20_SRC/main.py
git mv core 20_SRC/core
git mv skills 20_SRC/skills
git mv scripts/make_test_tracker.py scripts/download_piper_voice.py scripts/test_stt.py scripts/test_tts.py 30_SCRIPTS/
```
Edits in the same commit (CONFIRMED needed by reading each line today):

| File (after the move) | Line today | Change |
|---|---|---|
| `20_SRC/core/config.py` | 5 | `ROOT = Path(__file__).parent.parent` -> `ROOT = Path(__file__).resolve().parents[2]` (one more parent, so `.env` and `data/` stay at the repo root) |
| `20_SRC/skills/tracker/skill.py` | 45 | usage string `Run scripts/make_test_tracker.py first.` -> `Run 30_SCRIPTS/make_test_tracker.py first.` |
| `30_SCRIPTS/make_test_tracker.py` | 3, 9 | docstring `python scripts/make_test_tracker.py` -> `python 30_SCRIPTS/make_test_tracker.py`; `sys.path.insert(0, str(Path(__file__).parent.parent))` -> `sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))` |
| `30_SCRIPTS/download_piper_voice.py` | 3 | docstring path -> `30_SCRIPTS/`. Line 15 (`_DEST = parent.parent / "data" / ...`) needs no change: it still resolves to the repo root's `data/`, consistent with config's ROOT |
| `30_SCRIPTS/test_tts.py` | 4, 5, 6, 39 | the four `scripts/` usage strings -> `30_SCRIPTS/`. Line 17 (`_VOICE_PATH`) needs no change, same reason as above |
| `30_SCRIPTS/test_stt.py` | 3, 14 | docstring path -> `30_SCRIPTS/`. Line 14's `sys.path.insert` is unused (it imports no project module); changing it to `20_SRC` is optional cleanup, not a fix |
| `40_TESTS/test_tracker.py` | (new in S1) | expected missing-tracker message -> `30_SCRIPTS/` |

Not changed: `README.md` (it is only `# Jarvis`; it has no script paths), `10_DOCS/LEGACY_CLAUDE_20260525.md` (kept verbatim), `.gitignore` (`data/` is unanchored and still matches; CONFIRMED by gitignore semantics, checked in S3).
Pre-commit check: `git grep -n -e "scripts/" -e "scripts\\" -- 20_SRC 30_SCRIPTS 40_TESTS` -> no output, and `git status --short` shows only renames (`R`) and the modified files in the table.

**Step S3: post-move proof (run on a fresh staged copy of commit B: `$SNAP = "<B>"`, then H0 with a new `$R`, then `$env:PYTHONPATH = "$R\src\20_SRC"`):**
- T-e1: the three S1 discovery runs again (line 1: `-p test_router.py` and `-p test_tracker.py`; line 2: all of `40_TESTS`), with the same `-s`/`-t` paths and `$env:PYTHONPATH = "$R\src\20_SRC"` (set in S3 above). Expected: n_router, n_tracker and N_all exactly as recorded in commit A's message. Each run ends `OK`, or `OK (skipped=<k>)` with the same k, then exit `0`. S2 adds and removes no test, so any difference fails T-e1.
- T-e2: `& $VPY -c "import core.config as c; print(c.ROOT == __import__('pathlib').Path(r'$R\src'), c.DB_PATH.parent.name)"` -> `True data` (ROOT is the staged repo root, not `20_SRC`).
- T-e3 (console launch, absolute path, no PYTHONPATH needed): `Remove-Item Env:PYTHONPATH; "hello`nexit" | & $VPY "$R\src\20_SRC\main.py"` -> exactly `Jarvis online.`, `> I don't know how to do that yet.`, `> Goodbye.` (prompts included, as in T-a4); `Test-Path "$R\src\data\jarvis.db"` -> `True` and `Test-Path "$R\src\20_SRC\data"` -> `False`.
- T-e4 (scripts): `& $VPY "$R\src\30_SCRIPTS\make_test_tracker.py"` -> `Created: <R>\src\data\test_tracker.xlsx` (repo-root `data`, not `30_SCRIPTS\data`). Then the T-a2 route command from `$R\src` with `$env:PYTHONPATH = "$R\src\20_SRC"` -> `True Added T-0004 ...`. Voice scripts: in the voice venv (section b), `& $WPY "$R\src\30_SCRIPTS\download_piper_voice.py"` writes `$R\src\data\models\piper\` (CJ's go, network).
- T-e5 (exactly the tracked `.py` files of commit B compile, counted on two lines; bytecode only under the run folder):
  ```powershell
  $env:PYTHONPYCACHEPREFIX = "$R\pycache"
  # Line 1, legacy engine: the 16 files of main.py, core/, skills/, scripts/, at their S2 paths in <B>
  $LEG = @(git -C $REPO ls-tree -r --name-only <B> -- 20_SRC/main.py 20_SRC/core 20_SRC/skills 30_SCRIPTS/make_test_tracker.py 30_SCRIPTS/download_piper_voice.py 30_SCRIPTS/test_stt.py 30_SCRIPTS/test_tts.py | Where-Object { $_ -like '*.py' })
  $LEG.Count                                                 # expect: 16, equal to (git -C $REPO ls-tree -r --name-only <A> -- main.py core skills scripts | Where-Object { $_ -like '*.py' }).Count
  # Line 2, new code: 20_SRC/ and 40_TESTS/ in <B>, minus the 16 moved legacy files
  $NEW = @(git -C $REPO ls-tree -r --name-only <B> -- 20_SRC 40_TESTS | Where-Object { $_ -like '*.py' -and $LEG -notcontains $_ })
  $NEW.Count                                                 # expect: equal to (git -C $REPO ls-tree -r --name-only <A> -- 20_SRC 40_TESTS | Where-Object { $_ -like '*.py' }).Count; S2 moves only legacy files, so A and B agree (12 if nothing but S1's two test files is added after ac77690)
  (git -C $REPO ls-tree -r --name-only <B> | Where-Object { $_ -like '*.py' }).Count   # expect: $LEG.Count + $NEW.Count (28 in that case). A larger number means a tracked .py lies outside both sets; classify it before T-e5 can pass
  $F = @($LEG + $NEW | ForEach-Object { Join-Path "$R\src" $_ })
  $F.Count                                                   # expect: $LEG.Count + $NEW.Count. $F is exactly the set compiled below
  & $PY -m py_compile @F; $LASTEXITCODE                      # expect: no output, then 0
  Remove-Item Env:PYTHONPYCACHEPREFIX
  Get-ChildItem -Recurse -Directory -Filter __pycache__ "$R\src" | Measure-Object | Select-Object -ExpandProperty Count   # expect: 0
  ```
  (CONFIRMED on machine CJ on 2026-10-18, with `HEAD` in place of `<A>`: the two `<A>` enumerations return 16 and 10, and all 26 tracked `.py` files fall in one of them. The `<B>` path list cannot be checked until S2 exists. CONFIRMED on 2026-10-17, Python 3.12.10: `py_compile` prints nothing and exits 0 on success, exits 1 on a syntax error, and with `PYTHONPYCACHEPREFIX` writes `.pyc` files only under the prefix. The prefix mirrors each source's full path below it, so prefix plus source path must stay under the Windows path limit: with both the sources and the prefix under the long session scratchpad path it failed with `WinError 206`; with the repo's sources and the same prefix it worked. `$R\pycache` with sources under `$R\src` is far shorter.)
- T-e6 (in the checkout): `git status --short` -> empty; `git status --short --ignored` -> no `data/` or `20_SRC/data/` lines (all runtime data stayed in `70_LOGS\run_*`).
- T-e7: `git log --follow --oneline 20_SRC/core/router.py` -> includes `4eb2096` and `8a474ef`; `git log --follow --oneline 30_SCRIPTS/test_tts.py` -> includes `4b80f92`.
- Then review the complete diff of A..B (`git diff <A>^ <B> --stat -M`) before the handoff.

### e.3 Rollback
Revert whole working commits, newest first: `git revert --no-edit <B>`, then (only if wanted) `git revert --no-edit <A>`. No history rewrite. A revert restores tracked files only. It does not move ignored files back: runtime data, venvs and run folders. Those live only in `70_LOGS\run_*` (S1-S3 never write root `data/`), so a revert leaves nothing stranded. If a root `data/` was ever created by hand, it stays where it is and must be moved by hand.

### e.4 Ranking
1. **Move early in Phase 1 (step 1.1), right after the S1 characterization tests pass.** **Recommended.** Today there is no test that could prove the move broke nothing, and the move touches path logic or usage strings in 6 files.
2. Move now. Rejected: it would be unprovable without tests, and the CLAUDE.md decision should come first so the move happens under the new rules.
3. Don't move. Rejected: AITOOLS tooling and audits assume the numbered layout, and a flat repo stays the exception.

**Interaction to note:** the JARVIS plan's D-043 says JARVIS-ENGINE has "no numbered folders", so write-status and the status loop skip it. **That is no longer true after this session** (this repo now has `10_DOCS` ... `70_LOGS`). Once G2/G3 are installed, the loops would treat it as a normal project and write `70_LOGS/STATUS.json` here. That fits CJ's decision that this repo is now a normal AITOOLS project, but the D-043 text is stale. It belongs to the JARVIS project; it is not changed here.

---

## f. Runtime vs source

**Principle:** T: holds the source (this repo). The engine runs from a deployed copy on the host's own disk, so it can see T: disappear and never writes into it.

### f.1 Host candidates, ranked

**Decided by CJ (2026-10-17; F8): DRABSNARGS-PC is the hub.** Operation eases into 24/7: while-home hours first (the engine runs while CJ is logged on, f.4), extended later. Cloud hosting is **rejected**.

| Host | Role | Notes |
|---|---|---|
| **DRABSNARGS-PC (main PC)** | **The hub, now** | Native Windows, so mount detection by label works (BP D-022, RESEARCH volume-mount-detection). CJ's Claude login is already there (SYS section 2). No cost. It sees T: only while the drive is plugged into that PC; otherwise the state is `not_mounted_here`, a normal quiet state (f.6). |
| Mini PC, or a VM on the iMac Pro | Possible future hosts | Not current work. Each is viable only if it gets native visibility of the AITOOLS volume when T: is plugged into it; that needs its own test before any move. |

Host name, data paths and the AITOOLS letter are configuration (`C:\Jarvis\jarvis.env`, the task arguments in f.4, label-based discovery in f.6), never baked into code, so a later host change is a redeploy, not a code change.

For the remote half of the picture (T: on the laptop), a later phase can add a GitHub-read status for each repo. That is out of scope for Phase 1.

### f.2 Deployed copy on DRABSNARGS-PC (proposal; UNVERIFIED until Phase 1 builds it)
- **Layout (everything on C:, nothing on T:):** each deployed version gets its own folder, `C:\Jarvis\releases\<tag>\app\` (a clone of `github.com/Drabsnarg/Jarvis`, detached at the release commit) and `C:\Jarvis\releases\<tag>\venv\` (its own venv with that release's pinned dependencies). Shared state lives outside every release: `C:\Jarvis\data\` (SQLite DB with its `-wal`/`-shm` files), `C:\Jarvis\logs\`, `C:\Jarvis\backups\`, and `C:\Jarvis\jarvis.env` (non-Claude settings only, see f.4). An update never edits an existing release folder, so the previous version and its dependencies stay intact for rollback. Pruning old release folders is a manual step for CJ, never automatic.
- **Code change it needs:** `JARVIS_HOME` (data dir) and `JARVIS_ENV_FILE` env vars in `config.py`, so data is not written next to the code. Today `DB_PATH = ROOT/data`: **running from T: would write the DB onto T:**, which is a constraint-10 break. CONFIRMED by reading `config.py`.

### f.3 Release qualification, update and rollback (proposal; UNVERIFIED until Phase 1 step 1.8 builds `30_SCRIPTS/deploy-engine.ps1`)

**Deployable version.** A version is deployable only if all of these hold. The deploy script checks every one and refuses otherwise:
1. A **published GitHub release** (not a draft, not a pre-release) exists on `Drabsnarg/Jarvis` for tag `vMAJOR.MINOR.PATCH`.
2. The release body names **the commit** (`Commit: <40-char sha>`), **the audit file** (`Audit: 60_AUDIT/AUDIT_<date>_<topic>.md`) and **the test log** (`Tests: <command> -> <N> tests OK`).
3. The tag still resolves to that exact commit (`git ls-remote` peeled sha = `Commit:`). A moved tag is refused.
4. The named audit file exists on `origin/main`, states `Audited HEAD: <same sha>`, and its verdict is **READY**, or **READY WITH MINOR FIXES** with the release body listing each fix and the commit that applied it (in which case `Commit:` is the fix commit and the audit-named sha must be its ancestor).
5. The candidate's own test suite passes when the deploy script runs it in the new release folder on C: (step U4 below).

An annotated tag alone, an untagged commit, a draft release, or a release without these fields is not deployable.

**Update procedure** (`30_SCRIPTS/deploy-engine.ps1 -Tag vX.Y.Z`; every command runs with an explicit C: path; the script's first action is `Set-Location C:\Jarvis` and it refuses to continue if any path it is about to use is not under `C:\Jarvis` or if any drive with volume label `AITOOLS` appears in its arguments. Running the script from a T: prompt changes nothing on T:):
- U0. `Set-Location C:\Jarvis`. Refuse if `C:\Jarvis\releases\<tag>` already exists (never overwrite).
- U1. Qualify (items 1-4 above): `gh release view <tag> --repo Drabsnarg/Jarvis --json tagName,isDraft,isPrerelease,body` and `git ls-remote https://github.com/Drabsnarg/Jarvis.git "refs/tags/<tag>^{}"`. (UNVERIFIED: that `gh` is installed and signed in on DRABSNARGS-PC.)
- U2. `git clone --no-checkout https://github.com/Drabsnarg/Jarvis.git C:\Jarvis\releases\<tag>\app`, then `git -C C:\Jarvis\releases\<tag>\app checkout --detach <sha>`, then check `git -C C:\Jarvis\releases\<tag>\app rev-parse HEAD` equals `<sha>`. Then `git -C C:\Jarvis\releases\<tag>\app show origin/main:<audit file>` for item 4. **The source is always GitHub, never T:.**
- U3. `<python> -m venv C:\Jarvis\releases\<tag>\venv`, then `C:\Jarvis\releases\<tag>\venv\Scripts\python.exe -m pip install --require-hashes -r C:\Jarvis\releases\<tag>\app\requirements-engine.txt`.
- U4. Validate before touching the running engine. The current directory is still `C:\Jarvis` (U0), not the app folder, so every path and the import root are given explicitly. **Fail-fast (reaudit2 F1):** each step is checked before the next one starts. The first failure throws `U4 FAILED (<step>): <what failed>`, which stops the deploy script: no later U4 step and none of U5-U8 runs. Native commands (`python.exe`) are checked through `$LASTEXITCODE` on the very next line, before any other native command can replace it. Cmdlets carry `-ErrorAction Stop`. The block runs with `$ErrorActionPreference` left at its default `Continue`, not `Stop`, because under Windows PowerShell 5.1 `Stop` turns unittest's normal stderr output into a terminating error once it is captured with `2>&1`. Replace `<tag>` and `<N>` before use. If either is left as written, U4.0 refuses: `<N>` parses as a command name and leaves `$NREL` empty, and a literal `<tag>` path fails `Test-Path`.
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
  On any `U4 FAILED`, U5-U8 never run, so the running engine and the live DB are untouched (U4.2 only reads the live DB). The `$X` folder is kept for inspection, including `u4_unittest.txt`. Notes:
  - N counts skipped tests too. At `ac77690`, the 6 tests in `40_TESTS/test_gui_live.py` are skipped at class level unless `JARVIS_GUI_LIVE=1`, so the summary line is `OK (skipped=6)`. The OK check accepts `OK` and `OK (...)`. The release body's N must come from the same command with `JARVIS_GUI_LIVE` unset.
  - The OK check reads the line right after `Ran`, not the last line, because a test's buffered stdout can be flushed after the stderr summary.
  - U4 runs only `python.exe`. If a copy step with `robocopy` is ever added to the deploy script, its exit codes 0-7 mean success and 8 or higher means failure, so it is checked with `if ($LASTEXITCODE -ge 8) { throw ... }`, not `-ne 0`.
  - First deploy: with no `C:\Jarvis\data\jarvis.db` yet, U4.0 refuses. f.3 does not define a first deploy; that needs its own step (open, not designed here). The old block would instead have let `sqlite3.connect` create an empty live DB.
  - The PowerShell behaviour behind these choices was CONFIRMED on 2026-10-18 with a generic probe (not this block, no repo code) under PS 5.1.26100 and 7.6.7. The probe is recorded in `50_HANDOFF/HANDOFF_20261018_phase0-close-and-d20.md`. Results: `2>&1` capture under `Continue` keeps the exit code and throws nothing; under 5.1 with `Stop` it throws `RemoteException`; a later successful command resets `$LASTEXITCODE` to 0; a missing executable lets the next statement run; `$_.Exception.Message` gives clean lines in both versions (plain `"$_"` gives `System.Management.Automation.RemoteException` for an empty line in 5.1); a class-level `skipUnless` gives `Ran 3 tests` and `OK (skipped=2)` with exit 0.
  - UNVERIFIED as a whole: `engine.py` and the deploy script do not exist, and this block was not run (per the brief). Settle: in Phase 1 step 1.8, run it inside `deploy-engine.ps1` against a fixture release on disposable C: data three times: once passing, once with a failing test, and once with a wrong `<N>`. Each failure must print its `U4 FAILED (U4.1 tests)` line, and U4.2 must not run (no `$X\data\jarvis.db`).
- U5. `Stop-ScheduledTask -TaskName JarvisEngine`, then wait until no engine process holds `C:\Jarvis\data\engine.lock` (timeout 60 s; on timeout abort and restart the old task).
- U6. Back up the stopped DB with SQLite's online-backup API to `C:\Jarvis\backups\jarvis_<yyyyMMdd-HHmmss>_pre-<tag>.db`, and record the DB's `schema_version`.
- U7. Re-point the task's action to the new release paths (`Set-ScheduledTask`, f.4), then `Start-ScheduledTask -TaskName JarvisEngine`.
- U8. Health check: within 60 s the DB has an `engine_start` event with `version=<tag>` and the process is running. On failure: run the rollback below automatically and send one alert.

**Rollback = return to the previous qualified release.** The previous release folder (code and venv) is still on disk, untouched.
- R1. `Stop-ScheduledTask -TaskName JarvisEngine` and wait for the lock as in U5.
- R2. Re-point the task's action to `C:\Jarvis\releases\<previous tag>\...` and confirm `git -C C:\Jarvis\releases\<previous tag>\app rev-parse HEAD` still equals that release's `Commit:`.
- R3. Database: if the failed release did **not** raise `schema_version`, keep the live DB. If it did, the older engine refuses to open a newer schema (f.5), so restore `C:\Jarvis\backups\jarvis_<...>_pre-<tag>.db` (the standalone online-backup file from U6):
  1. With the engine stopped (R1) and every connection closed, **move** (not copy) the entire failed set, `jarvis.db` plus `jarvis.db-wal` and `jarvis.db-shm` if they exist, into `C:\Jarvis\backups\rolled-back_<tag>_<ts>\` (kept, never deleted).
  2. Check that `C:\Jarvis\data\` now holds no `jarvis.db`, `jarvis.db-wal` or `jarvis.db-shm` (`Test-Path` on each -> `False`). Refuse to continue otherwise.
  3. Copy the backup file to `C:\Jarvis\data\jarvis.db`.
  4. Before restarting, check it with the previous release's interpreter: `& C:\Jarvis\releases\<previous tag>\venv\Scripts\python.exe -c "import sqlite3;c=sqlite3.connect('C:/Jarvis/data/jarvis.db');print(c.execute('PRAGMA integrity_check').fetchone()[0], c.execute('SELECT version FROM schema_version').fetchone()[0])"` -> `ok <N>`, where `<N>` is the `schema_version` recorded at U6 and is not higher than the previous release knows. Anything else: do not start; send one alert; the failed set and the backup stay as they are for CJ.

  **Why move, not copy:** a stale `-wal` left next to a restored main file is replayed into it on the next open. CONFIRMED 2026-10-17 by a stdlib probe (`wal_probe.py`, Python 3.12.10): with a backup of 50 rows restored by copy over a DB whose uncheckpointed WAL held 500 more rows and a new table, the reopened DB reported `integrity_check` = `ok` but contained 550 rows and the new table, so the "restore" silently kept the failed release's changes. With the failed set **removed** first, the same restore gave `ok` and 50 rows. The probe deleted the set inside its own scratch folder; its `move-restore` output label overstates this. R3 moves the set instead. Both leave none of the three names in `C:\Jarvis\data\` before the copy, and that is the condition the probe tested. That a move gives the same result is a HYPOTHESIS until f.3 test (e) runs. **Provenance (reaudit2 P1, recorded 2026-10-18):** the probe ran in Claude Code session `41b55f28-7c04-4f7a-9804-7cf8a00c7689` at 2026-10-17 23:35:31 -0400, with directory argument `C:\Users\Drabsnarg\AppData\Local\Temp\claude\T--010-AITOOLS-JARVIS-ENGINE\41b55f28-7c04-4f7a-9804-7cf8a00c7689\scratchpad\exp\wal`, a disposable folder. No real Jarvis DB was touched. This is CONFIRMED from that session's own log and the executed script on disk; the exact command, stdout, script and written paths are in `70_LOGS/p1_wal_probe_provenance_20261018.txt` and `50_HANDOFF/HANDOFF_20261018_phase0-close-and-d20.md`. Events written between U7 and R3 survive only in the moved set (stated limitation).
- R4. `Start-ScheduledTask` and run the U8 health check against the previous tag.

**Tests that settle f.3 (Phase 1 gate, UNVERIFIED until the script exists):** (a) an annotated tag with no release, and a draft release, are both refused at U1 with no folder created under `C:\Jarvis\releases`; (b) a release whose tag was moved after publishing is refused at U1; (c) the script launched from a prompt whose current directory is `T:\010_AITOOLS\JARVIS-ENGINE` deploys, and a (path, size, mtime) snapshot of `T:\010_AITOOLS` taken before and after is identical; (d) an injected dependency failure at U3 and an injected startup failure at U8 each leave the previous release running with its own venv, confirmed by the `engine_start` event's version; (e) **rollback with an uncheckpointed WAL:** on disposable data under `$env:TEMP`, a fixture release raises `schema_version`, writes rows and is killed (`Stop-Process -Force`) so its `jarvis.db-wal` is non-empty; R3 then runs. Expected: the moved set in `rolled-back_<tag>_<ts>\` includes that non-empty `-wal`; the restored DB prints `ok <U6 version>`; its `events` row count equals the U6 backup's count exactly (none of the fixture's rows); the previous release starts and logs `engine_start` with its own version.
### f.4 Scheduled task and read-only boundary (proposal; UNVERIFIED)
- **Run as:** one **Task Scheduler** task, `JarvisEngine`, defined exactly as follows:
  - **Identity:** CJ's normal Windows user on DRABSNARGS-PC (exact account name UNVERIFIED; read it there with `whoami`). Logon type **"Run only when user is logged on"** (Interactive). **"Run with highest privileges" OFF** (RunLevel `Limited`). Never SYSTEM, never an admin account. Why CJ's user: `claude -p` (Phase 3) uses CJ's subscription login, which is stored per user.
  - **Trigger:** **At logon** of that user only. This matches while-home operation (F8 decision): the engine runs while CJ is logged on and restarts cleanly at the next logon after a shutdown or power loss. Any later "At startup / whether logged on or not" trigger is a separate decision, documented separately when 24/7 operation begins.
  - **Action (explicit paths, all on C:):** executable `C:\Jarvis\releases\<tag>\venv\Scripts\pythonw.exe`; arguments `C:\Jarvis\releases\<tag>\app\20_SRC\engine.py --data C:\Jarvis\data --logs C:\Jarvis\logs --env-file C:\Jarvis\jarvis.env`; working directory `C:\Jarvis`. f.3 U7/R2 re-point `<tag>`.
  - **Settings:** "If the task is already running" = **Do not start a new instance** (`MultipleInstances IgnoreNew`); "If the task fails, restart every 1 minute, up to 3 times"; **"Stop the task if it runs longer than" disabled** (`ExecutionTimeLimit` = `PT0S`; the default of 72 hours would kill an always-on engine); start and keep running on battery.
  - **Single instance in the engine too:** at start the engine takes an exclusive lock on `C:\Jarvis\data\engine.lock`. If the lock is held, it logs one `already_running` line and exits with code 5, without touching the DB. This also covers a manual launch alongside the task.
  - **No Anthropic key in its environment:** `ANTHROPIC_API_KEY` is removed from `core/config.py` and `.env.example` (step 1.2), `C:\Jarvis\jarvis.env` must not declare it, and at start the engine records **presence flags only** (never values) for `ANTHROPIC_API_KEY` in its process environment. If present: one `api_key_present` warning event, one alert, and `claude_call()` (h, F7) refuses to run until it is gone. `claude_call()` also always removes it from the child environment, so `claude -p` can only use the subscription login. SMTP credentials in `jarvis.env` are a separate matter (Q8) and are never logged.
  - **Registration (to go in `30_SCRIPTS/register-engine-task.ps1`, run by CJ's own non-elevated prompt; UNVERIFIED that no admin prompt appears):**
    ```powershell
    $T = "v0.1.0"; $U = "$env:USERDOMAIN\$env:USERNAME"
    $a = New-ScheduledTaskAction -Execute "C:\Jarvis\releases\$T\venv\Scripts\pythonw.exe" -Argument "C:\Jarvis\releases\$T\app\20_SRC\engine.py --data C:\Jarvis\data --logs C:\Jarvis\logs --env-file C:\Jarvis\jarvis.env" -WorkingDirectory "C:\Jarvis"
    $g = New-ScheduledTaskTrigger -AtLogOn -User $U
    $p = New-ScheduledTaskPrincipal -UserId $U -LogonType Interactive -RunLevel Limited
    $s = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
    Register-ScheduledTask -TaskName JarvisEngine -Action $a -Trigger $g -Principal $p -Settings $s
    ```
  - **Tests that settle it (on DRABSNARGS-PC, UNVERIFIED):**
    - `([xml](Export-ScheduledTask -TaskName JarvisEngine)).Task.Principals.Principal | Select-Object UserId,LogonType,RunLevel` -> expected `LogonType` = `InteractiveToken`, `RunLevel` = `LeastPrivilege`, `UserId` = CJ's account (not `S-1-5-18`).
    - `([xml](Export-ScheduledTask -TaskName JarvisEngine)).Task.Settings | Select-Object MultipleInstancesPolicy,ExecutionTimeLimit` -> expected `IgnoreNew`, `PT0S`.
    - `([xml](Export-ScheduledTask -TaskName JarvisEngine)).Task.Actions.Exec | Select-Object Command,WorkingDirectory` -> both start with `C:\Jarvis`.
    - After logon, the engine's `engine_start` event records `is_admin=0` (from `ctypes.windll.shell32.IsUserAnAdmin()`), `anthropic_api_key_present=0`, and a DB path under `C:\Jarvis\data`.
    - `Start-ScheduledTask JarvisEngine` while it is running leaves exactly one engine process: `(Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" | Where-Object CommandLine -like '*engine.py*').Count` -> `1`.
    - `Select-String -Path C:\Jarvis\jarvis.env -Pattern '^\s*ANTHROPIC_API_KEY' -Quiet` -> `False`.
  - Phase 3 only: whether `claude -p` works from this logon task is a HYPOTHESIS. Its test is one `claude_call()` from the task, counted and logged (F7), not a free-standing call.
- **Runner-up:** a native Windows service through NSSM or pywin32. It needs a third-party wrapper, and running a service as a user account adds credential handling. Not worth it for Phase 1.
- **Read-only toward T:, ranked:**
  1. **In code (Phase 1):** one module (`aitools_watch`) is the only code allowed to touch any path under a volume labeled `AITOOLS`. It opens files read-only and never runs git there (BP C-15: if it ever must, `GIT_OPTIONAL_LOCKS=0`). It refuses any path containing a write intent. Gate check: a (path, size, mtime) snapshot of `T:\010_AITOOLS` taken before and after a 30-minute engine run shows no change caused by the engine.
  2. **At the OS level (later):** a dedicated local standard user for the task, with an NTFS deny-write entry on `T:\010_AITOOLS`. This is stronger, but it changes ACLs across the whole drive (a mass change) and conflicts with `claude -p` needing CJ's login. It needs CJ's go and is not proposed for Phase 1.

### f.5 SQLite durability, startup checks and migrations (proposal; UNVERIFIED until Phase 1 step 1.3)
Today `core/memory.py` uses SQLite's default rollback journal (`journal_mode` = `delete`, CONFIRMED by the audit probe `70_LOGS/audit_phase0_probe.log`) and never closes connections. That is valid, but it is not a stated guarantee. The engine adopts this contract:
- **Location: C: only.** `C:\Jarvis\data\jarvis.db` with its `-wal` and `-shm` files in the same folder; logs in `C:\Jarvis\logs\`. At startup the engine resolves the DB path and refuses to start (exit code 2, one log line) if the path is not on `C:` or if its volume label is `AITOOLS`. The DB never lives on T:, and no recovery step ever reads from or writes to T:.
- **Pragmas, set on every connection:** `PRAGMA journal_mode=WAL` (persistent in the file; checked to return `wal`), `PRAGMA synchronous=FULL`, `PRAGMA busy_timeout=5000`, `PRAGMA foreign_keys=ON`. **Why FULL, not NORMAL:** in WAL mode NORMAL can lose the last committed transactions on power loss (it stays consistent, but recent commits may vanish). The engine writes a few rows per minute, so FULL's extra fsync per commit costs nothing that matters, and committed events must survive a sudden shutdown.
- **Connections:** one long-lived writer connection owned by the engine process, closed explicitly on shutdown (`atexit` and the stop-signal handler). Readers open `file:...?mode=ro` URIs. The single-instance lock (f.4) means there is never a second writer.
- **Startup integrity check, with a defined response.** Before any write: open the DB and run `PRAGMA integrity_check`. If it returns exactly `ok`, continue. If it returns anything else, or opening raises `sqlite3.DatabaseError`:
  1. close the connection and **move** (not delete) `jarvis.db`, `jarvis.db-wal` and `jarvis.db-shm` into `C:\Jarvis\data\quarantine\<yyyyMMdd-HHmmss>\`, so the bad DB is kept as-is for inspection;
  2. start a fresh, empty DB at the normal path and make its first row a `db_quarantined` event naming the quarantine folder;
  3. send one alert (the step 1.6 rate limit applies) saying the DB was quarantined and where it is.
  The engine never attempts automatic repair, never deletes a quarantine folder, and never copies data back on its own. Recovery from the quarantined copy is a manual step for CJ.
- **Migrations.** A `schema_version` table holds one integer (column `version`; f.3 R3 reads it). Each migration N -> N+1 runs in one `BEGIN IMMEDIATE ... COMMIT` transaction that also bumps `schema_version`, so an interrupted migration rolls back to N and is retried cleanly at the next start. Before the first migration of a start, the engine takes a backup with the online-backup API to `C:\Jarvis\backups\pre-migration_v<N>_<ts>.db`. If a migration fails, the engine logs it, alerts, and exits with code 3 (no partial schema); the deploy health check (f.3 U8) then rolls back. If the DB's `schema_version` is **higher** than the engine knows, the engine refuses to open it (exit code 4) instead of guessing; f.3 R3 covers that case.
- **Unexpected-shutdown tests.**
  - **T-db1 (characterizes the pragma choice; runnable today with stdlib only, disposable data under `$env:TEMP`, nothing on T:):**
    ```powershell
    $PY = (Get-Command python).Source
    $D = Join-Path $env:TEMP ("jarvis-dbtest-" + (Get-Date -Format yyyyMMdd-HHmmss)); New-Item -ItemType Directory $D | Out-Null
    $W = "import sqlite3,sys`nc=sqlite3.connect(sys.argv[1])`nc.execute('PRAGMA journal_mode=WAL')`nc.execute('PRAGMA synchronous=FULL')`nc.execute('CREATE TABLE IF NOT EXISTS t(id INTEGER PRIMARY KEY)')`nc.commit()`nwhile True:`n    i=c.execute('INSERT INTO t DEFAULT VALUES').lastrowid`n    c.commit()`n    print(i,flush=True)"
    Set-Content -Path "$D\writer.py" -Value $W -Encoding ascii
    $p = Start-Process -FilePath $PY -ArgumentList "`"$D\writer.py`" `"$D\t.db`"" -WorkingDirectory $D -RedirectStandardOutput "$D\out.txt" -PassThru -WindowStyle Hidden
    Start-Sleep -Seconds 3; Stop-Process -Id $p.Id -Force; Start-Sleep -Seconds 1
    $last = [int](Get-Content "$D\out.txt" | Select-Object -Last 1)
    & $PY -c "import sqlite3,sys;c=sqlite3.connect(sys.argv[1]);print(c.execute('PRAGMA integrity_check').fetchone()[0], c.execute('SELECT max(id) FROM t').fetchone()[0] >= int(sys.argv[2]))" "$D\t.db" $last
    ```
    **Expected output:** `ok True` (the DB is intact and every id the writer printed as committed is present). **CONFIRMED** 2026-10-17 on machine CJ (Python 3.12.10): printed `ok True` after 4349 committed inserts, data only in `%TEMP%\jarvis-dbtest-20261017-170514`. A killed process is not a power loss; this proves only process-kill durability.
  - **T-db2 (engine, Phase 1):** copy a DB fixture to a fresh `$env:TEMP` data folder, overwrite its first 100 bytes with garbage, start `engine.py --data <that folder> --dry-run-alerts --once`. Expected: exit 0, a `quarantine\<ts>\jarvis.db` byte-identical to the corrupted fixture, a fresh `jarvis.db` whose first event is `db_quarantined`, and exactly one dry-run alert line in the log.
  - **T-db3 (engine, Phase 1):** run the T-db1 kill against the real engine's writer on disposable C: data, restart it with T: unplugged, and check `integrity_check` = `ok` and that every event logged before the kill is present.
  - **T-db4 (host, later, CJ's go):** a controlled power cut of DRABSNARGS-PC with the engine running on disposable data, then logon; expect the task to start at logon, `integrity_check` = `ok`, and the last logged pre-cut events present. Until this runs, any power-loss durability claim stays UNVERIFIED.

### f.6 AITOOLS presence: "not mounted here" is a normal, quiet state (proposal; UNVERIFIED until step 1.4)
The desktop cannot tell "T: is on the laptop" from "T: is unplugged" (HYPOTHESIS, inherent to one host). So the engine does not try. **Definition:** "T: not present at startup" (or at any later poll) = **`not_mounted_here`**. It is a normal state, not an error.
- **States:** `mounted(<letter>)`, `not_mounted_here`, and `ambiguous` (two or more volumes labeled exactly `AITOOLS`; the engine reads from none of them). The display wording for `not_mounted_here` is "not mounted here" (GUI is Phase 2).
- **Polling:** about every **30 s**: `GetLogicalDrives` bitmask, then `GetVolumeInformationW` only for letters that exist, under `SetErrorMode(SEM_FAILCRITICALERRORS)` so an empty card reader cannot raise a dialog. One poll cycle is bounded (a per-drive timeout of 2 s; a hung drive is skipped for that cycle).
- **Logging: state CHANGES only.** One `aitools_state` event with the initial state at startup, then one event per transition (including a letter change, e.g. `mounted(T)` -> `mounted(E)`). No event for a poll that finds the same state. A probe error (an OSError on one drive) is logged at most once per drive per hour.
- **No alerts, no restarts, no retries for absence.** `not_mounted_here` never sends an alert, never counts as a service failure, and never triggers the supervisor or a task restart. Absence for hours or days is normal.
- **Unplug during a read:** every read of a status file under the AITOOLS volume catches `OSError` (and locked/invalid files, per BP's tolerant-read rule), skips that file for this cycle, and forces an immediate presence re-poll. It never crashes the watcher. SQLite and logs stay on C: throughout (f.5).
- **Acceptance tests (T-m1...T-m3; UNVERIFIED until the code exists):**
  - **T-m1 (unit, fake volume provider):** feed the poll sequence `absent x120, T, T, absent x10, E, E, {T,E both AITOOLS}, absent`. Expected events, in order and nothing else: `not_mounted_here` (initial), `mounted(T)`, `not_mounted_here`, `mounted(E)`, `ambiguous`, `not_mounted_here`. Expected alerts: 0. Expected supervisor restarts: 0.
  - **T-m2 (unit):** a fake provider that raises OSError for drive D on every poll for 2 simulated hours. Expected: at most 2 probe-error log lines, 0 alerts, state unchanged.
  - **T-m3 (live, on the host, T: unplugged):** start the task with T: unplugged, wait 30 minutes, then run (read-only):
    ```powershell
    & C:\Jarvis\releases\<tag>\venv\Scripts\python.exe -c "import sqlite3;c=sqlite3.connect('file:C:/Jarvis/data/jarvis.db?mode=ro',uri=True);q=lambda t:c.execute('SELECT count(*) FROM events WHERE type=? AND timestamp>=strftime(\'%Y-%m-%dT%H:%M:%S\',\'now\',\'-31 minutes\')',(t,)).fetchone()[0];print(q('aitools_state'),q('alert_sent'),q('process_restart'))"
    ```
    (Timestamps are stored as UTC ISO strings with a `T` separator, as `core/memory.py:29` does today, so the cutoff uses the same format. The query's PowerShell quoting and cutoff were CONFIRMED on 2026-10-17 against a scratch DB with one recent and one 2-hour-old `aitools_state` row: it printed `1 0 0`.)
    **Expected output:** `1 0 0` (the single initial `not_mounted_here`, no alerts, no restarts). Then plug T: in: within 60 s exactly one more `aitools_state` event, `mounted(T)`.

---

## g. The other Phase 0 gate items

### g.1 Headless `claude -p` billing on the subscription (re-checked 2026-10-17)
- Signed in with a Claude plan, **`claude -p` and the Agent SDK draw from the plan's normal usage limits.** The help center has a June 15, 2026 note: "We've paused the previously-announced changes to Claude Agent SDK usage... Claude Agent SDK, `claude -p`, and third-party app usage still draw from your subscription limits". An October 7, 2026 note repeats that they can still be used with subscription limits. **CONFIRMED** by fetching https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan on 2026-10-17 (the page says "Updated over a week ago"). This matches `JARVIS/10_DOCS/RESEARCH_20261017_claude-p-subscription-billing.md`.
- **Monthly API credits** (Max 5x $100, Max 20x $200, Team per seat; Free, Pro and Enterprise are not eligible) apply **only with an API key**. Signed in with the plan, `claude -p` "still draw[s] from your plan's usage limits" and does "not use your API credits". **CONFIRMED** by fetching https://support.claude.com/en/articles/17154008-monthly-api-credits-for-max-and-team-plans on 2026-10-17.
- What follows for the engine: the AITOOLS no-API-key rule is satisfiable with `claude -p` on the plan. Engine calls **share the pool with CJ's interactive Claude Code sessions**, so a busy digest loop can starve build sessions. HYPOTHESIS; measure it in Phase 3.
- UNVERIFIED: what `claude -p` does when limits run out (exit code, message). Test, in Phase 3: **injected** limit responses from a fake `claude` fixture exercise the failure handling (h.1). A live exhaustion experiment would spend CJ's shared allowance, so it is not planned; it runs only if CJ authorizes a specific, bounded call budget for it, through `claude_call()`. Not run here.
- Local fact: Claude Code `2.1.302` is installed on machine CJ (CONFIRMED, `claude --version`). Its version on DRABSNARGS-PC is UNVERIFIED.
- **Gate status: billing CONFIRMED as of today. The policy changed twice in 2026, so re-check before Phase 3.** CJ's plan tier is still unknown (BP Q8).

### g.2 Host choice
**Decided by CJ (2026-10-17):** DRABSNARGS-PC is the hub, while-home hours first, easing into 24/7 (f.1). Nothing runs in WSL, so BP Q9 (the WSL hot-plug test) is moot. Sleep settings matter only when CJ extends the hours; that is a later configuration step, not a Phase 0 gate item.

### g.3 Phase 0 gate summary
| Gate item (JUA) | State |
|---|---|
| Repo state known | **Done**: this doc. CONFIRMED (static), runtime UNVERIFIED (T-a1...T-a4) |
| Billing confirmed | **Done** as of 2026-10-17. CONFIRMED (two help-center pages) |
| Host chosen | **Done**: DRABSNARGS-PC, while-home first (CJ, Q2/Q3) |
| Codex audit of this doc | First audit NEEDS CORRECTIONS (F1-F10), fixes applied; re-audit NEEDS CORRECTIONS (F1, F5, F6, F7 partial; others FIXED), those four fixed; second re-audit NEEDS CORRECTIONS (F1/U4 MEDIUM, P1 LOW), both fixed 2026-10-18 (`0c9f794`, `0fba3a0`); the combined audit is open |

---

## h. Phase 1 (engine skeleton) proposal

The new code is about 500-800 lines (HYPOTHESIS). It uses the **stdlib only**, plus python-dotenv: `sqlite3`, `subprocess`, `smtplib`, `ctypes`, `unittest`. Phase 1 makes no Claude calls and needs no API key. The voice dependencies are split out into `requirements-voice.txt`, so the engine install stays light.

| Step | Work | Proof |
|---|---|---|
| 1.0 | (CLAUDE.md already replaced: c.4, `741fb79`.) Pin the dependencies. Split `requirements-engine.txt` from the voice deps. Venv on 3.12 (Q5). | `cmp` with the master; `pip install` in a fresh venv works |
| 1.1 | Characterization tests (e.2 S1, commit A), then the move with all path fixes in one commit (S2, commit B) | S1 `OK`; S3 T-e1...T-e7 |
| 1.2 | `config`: `JARVIS_HOME`, `JARVIS_ENV_FILE`; move the tracker settings into the skill (constraint 1); drop `ANTHROPIC_API_KEY` (Q6) | Unit test: the paths come from env; grep shows no tracker names in core |
| 1.3 | `core/memory`: a `schema_version` table, an `events` table extended with `source` and `level`, a `processes` table, and a `handoff_cards` table (the schema only; the card fields follow JUA's design principles, and the field list is designed with Codex). Connections closed. | WAL + `synchronous=FULL` + startup `integrity_check` + migrations per f.5. A migration test on an empty DB and on a copy of a Phase 0 DB; T-db1...T-db3 |
| 1.4 | `aitools_watch`: poll about every 30 s for the **exact** label `AITOOLS` (case-sensitive), states `mounted(<letter>)` / `not_mounted_here` / `ambiguous`, log state changes only, never alert or restart for absence (f.6). It is read-only (f.4). | T-m1, T-m2; T-m3 at the gate |
| 1.5 | `supervisor`: start the processes listed in config (`40_TESTS/fixtures/sleeper.py`), detect exit, restart with backoff (1, 2, 4 ... 60 s), and log each step | A unit test killing the fixture; the live gate |
| 1.6 | `alerts`: SMTP via env vars (`JARVIS_SMTP_HOST`, `_PORT`, `_USER`, `_PASSWORD`, `JARVIS_ALERT_TO`), at most 1 mail per event key per 15 min, and a dry-run mode that logs instead of sending | A unit test in dry-run; one real mail at the gate |
| 1.7 | `20_SRC/engine.py`: the always-on entry point (the watch loop plus the supervisor). `main.py` stays as the text console. | - |
| 1.8 | `30_SCRIPTS/deploy-engine.ps1` (release qualification, update, rollback: f.3) plus the scheduled task (f.4) | f.3 tests (a)-(d) on the host |

**Phase 1 gate** (JUA's gate, made concrete). All of it runs on the chosen host from a deployed `C:` release folder that passed the f.3 qualification:
1. Start with T: unplugged -> exactly one `not_mounted_here` event and no alerts after 30 minutes (T-m3). Plug in T: -> a `mounted(T)` event within 60 s. Unplug -> a `not_mounted_here` event within 60 s. All in SQLite on C:.
2. `taskkill` the fixture service -> an exit event is logged, it restarts, and **one** alert email arrives.
3. The T: snapshot diff shows no change made by the engine (f.4).
4. All 40_TESTS pass. Codex verdict READY (or READY WITH MINOR FIXES, fixes applied), recorded in the GitHub release (f.3).
5. f.3 tests (a)-(d) pass, including a rollback to the previous qualified release.
6. Zero Claude calls: `claude_calls` has 0 rows and no `claude` spawn site exists in `20_SRC` (h.1).

Out of Phase 1: GUI, digests, `claude -p`, services beyond the fixture, voice, and the tracker skill (left as is).

### h.1 `claude_call()`: the only way the engine may call Claude (requirement; UNVERIFIED until built)
Q6 is decided: no `ANTHROPIC_API_KEY`; Claude use is rare `claude -p` calls on CJ's subscription login. Those calls share CJ's interactive allowance (g.1), so every one must be counted and bounded.
- **One wrapper.** `20_SRC/core/claude_call.py` exposes `claude_call(purpose, caller, prompt, timeout_s)`. It is the only code allowed to start a `claude` process (JUA constraint 5). Check: `git grep -n -e "claude" -- 20_SRC | Select-String -Pattern "subprocess|Popen|run\(" ` lists only `core/claude_call.py`.
- **Logged to SQLite for every attempt**, success or not: every `claude_call()` invocation writes exactly **one attempt row**, with its own `id INTEGER PRIMARY KEY`, in a `claude_calls` table. A row is an attempt, not a process. **`spawned`** (0/1) records whether a `claude` process was actually started: 1 for outcomes `ok`, `nonzero_exit` and `timeout`; 0 for `spawn_error`, `budget_blocked` and `key_present_blocked`. Other fields: `ts_start`, `ts_end` (UTC ISO), `purpose` (short fixed label, e.g. `daily_digest`), `caller` (module.function), `duration_ms`, `exit_code` (or null on timeout/spawn failure), `outcome` (`ok`, `nonzero_exit`, `timeout`, `spawn_error`, `budget_blocked`, `key_present_blocked`), `day` (local date) and `day_count` (the running count of attempts that day, including this one). **Never the prompt or response text**, never any secret.
- **Daily budget cap.** `JARVIS_CLAUDE_DAILY_CAP` (an integer in `C:\Jarvis\jarvis.env`; default **0**, so nothing can spend usage until CJ sets a number). Before spawning, the wrapper counts today's attempts; if the count is at or over the cap it does **not** start `claude`, logs one `budget_blocked` row, and returns a failure result. The first block of each day also sends one alert.
- **No automatic retries.** The wrapper never retries. A caller that wants to try again must make a new `claude_call()`, which is counted and capped like any other. No loop may call `claude_call()` without a stop condition that is not "until it succeeds".
- **Environment:** the child process gets the parent environment minus `ANTHROPIC_API_KEY` (always removed); if the key is present in the engine's own environment, the wrapper refuses (`key_present_blocked`), per f.4.
- **Gates.** Phase 1: zero calls. The `claude_calls` table exists (step 1.3 schema) and has 0 rows after the gate run, and the grep above finds no `claude` spawn site at all. Phase 3: every call accounted for, with two separate counts: (1) the number of `claude_calls` rows equals the number of `claude_call()` invocations (attempts, including blocked and failed ones); (2) the number of rows with `spawned = 1` equals the number of `claude` processes the test fixture recorded as started. Rows with `spawned = 0` never count as started processes. The daily cap stays a cap on **attempts** (`day_count`), so blocked and spawn-error attempts also use up the day's allowance.
- **Tests (when built):** a fake `claude.cmd` fixture first on `PATH` appends one line to a start-counter file each time it is started, then exits 0, exits 1, or sleeps past the timeout (chosen by an env var). Each case starts with an empty DB and counter file and asserts both counts:
  - one call each for `ok`, `nonzero_exit`, `timeout` -> 1 row with that outcome and `spawned = 1`; counter lines = 1;
  - **cap = 2, three calls** -> **3 attempt rows** (`ok`, `ok`, `budget_blocked`, `day_count` 1, 2, 3), **2 rows with `spawned = 1`**, counter lines = **2**;
  - `ANTHROPIC_API_KEY` set in the test's environment -> 1 row, `key_present_blocked`, `spawned = 0`; counter file absent or empty;
  - the wrapper's executable injected as a path that does not exist (not by removing the fake from `PATH`, which could start a real installed `claude`) -> 1 row, `spawn_error`, `exit_code` null, `spawned = 0`; counter lines = 0.

  No real `claude` call is needed to test the wrapper.

---

## i. Questions for CJ (ranked; the default is what I would do). Q1, Q2, Q3 and Q6 are settled

| # | Question | Default |
|---|---|---|
| Q1 | Replace the old CLAUDE.md as in c.4? | **SETTLED (CJ): yes. Applied** in `741fb79` |
| Q2 | Engine host? | **SETTLED (CJ):** DRABSNARGS-PC as the hub. Mini PC / iMac Pro VM are possible future hosts. Cloud rejected |
| Q3 | Hours of operation? | **SETTLED (CJ):** while-home hours first, easing into 24/7 later |
| Q4 | When to restructure into the numbered folders? | **Phase 1 step 1.1**, after the characterization tests |
| Q5 | Python version for the engine: 3.12 (installed here) or 3.14 (the old doc)? | **3.12** now; revisit when DRABSNARGS-PC's version is known |
| Q6 | Anthropic API key? | **SETTLED (CJ):** no `ANTHROPIC_API_KEY`; `claude -p` on the subscription only, through `claude_call()` (h.1) |
| Q7 | Your Claude plan tier (Pro / Max / Team)? | Unknown; it matters only from Phase 3 (BP Q8) |
| Q8 | Alert channel: SMTP with a Gmail app password in an env var on the host? | **Yes**; the password lives only in `C:\Jarvis\jarvis.env` |
| Q9 | Split the voice dependencies out of the engine install? | **Yes** |
| Q10 | The JARVIS project's D-043 calls JARVIS-ENGINE a "reference clone with no numbered folders". It now has them. Update D-043 in the JARVIS project? | **Yes**, in the next JARVIS session: treat it as a normal project |
| Q11 | The old Phase 2 skills (open app, send email, instruct Claude Code): park them until after JUA Phase 5? | **Park.** "Instruct Claude Code" is dropped where it targets AITOOLS (constraint 10) |
| Q12 | Deploy only qualified GitHub releases (tag `vMAJOR.MINOR.PATCH` + READY audit + passing tests, f.3)? | **Yes** |

## Self-check
- No existing file moved, renamed, deleted or rewritten. Only `.gitignore` was appended (2 lines). CONFIRMED by `git diff 4b80f92 --stat` at handoff time.
- No packages installed, the main loop not run, no API key read. CONFIRMED.
- Rule deviation: py_compile ran as a multi-line Bash command, not a `.ps1` in `30_SCRIPTS`. `30_SCRIPTS` does not exist, and the brief allowed only 4 additive changes. Its full output is in `70_LOGS`.
- Session location: the session was launched with its working directory at `T:\010_AITOOLS\JARVIS`. All writes went to `T:\010_AITOOLS\JARVIS-ENGINE` as the brief directs. JARVIS was only read. CONFIRMED by `git status` in JARVIS at the end.

## Self-check (revision 2026-10-17, phase0-fixes session)
- Changed only: the Q1 swap (`CLAUDE.md`, `10_DOCS/LEGACY_CLAUDE_20260525.md`, `10_DOCS/ENGINE_NOTES.md`), this doc, `RESUME.md`, and the handoff `50_HANDOFF/HANDOFF_20261017_phase0-fixes.md`. No code, requirements, `.env.example` or `.gitignore` change; no package installed; no restructure; no API key read. CONFIRMED by `git diff e5611d9 --stat` at handoff time.
- Ran only stdlib checks with data under `%TEMP%` or the session scratchpad (T-db1, the T-m3 query). Nothing was written to `data/` or `70_LOGS`.
