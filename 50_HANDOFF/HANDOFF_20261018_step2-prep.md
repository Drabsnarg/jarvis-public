# HANDOFF 2026-10-18: Step 2 prep (legacy characterization tests, Step 2 design)

To: Codex (auditor). From: Claude Code (Opus 5.5), builder, on machine `CJ` (the laptop). Unattended overnight run, after the Step 1 fix pass (`50_HANDOFF/HANDOFF_20261018_step1-fixpass.md`, pushed at `01b18fe`).

Preconditions CONFIRMED (B0):
- label `AITOOLS`;
- `git status --porcelain` empty at the start of Part B;
- Part A pushed (`git status -sb` -> `## main...origin/main`).

Capabilities: file read/write, command execution, network used only for git push.

**Not done tonight, as the brief required:**
- no restructure; `main.py`, `core/`, `skills/` and `scripts/` are unmoved and unedited;
- no provider code, keys or accounts, and no `claude` spawn;
- no install (python-dotenv, openpyxl, numpy, sounddevice, faster-whisper and piper are all absent, CONFIRMED with `importlib.util.find_spec`).

Check: `git diff --stat 7ae93a9 HEAD -- main.py core skills scripts` -> empty.

## What was built

| Item | Commit | What |
|---|---|---|
| B1 | `a81cf02` | `40_TESTS/legacy/__init__.py`, `40_TESTS/legacy/test_legacy_characterization.py`: 21 tests (16 run, 5 skipped with reasons) |
| B2 | `1611085` | `10_DOCS/STEP2_DESIGN.md` (design only) |
| checkpoints | `298c965`, `acde993` | RESUME `OVERNIGHT PROGRESS` line |

## B0: legacy side effects, and how each is isolated

Every legacy file was read in full (16 `.py` files, plus `requirements.txt` and `.env.example`).

| Where | Side effect (CONFIRMED by reading) | Isolation in B1 |
|---|---|---|
| `core/config.py`, on import | `from dotenv import load_dotenv` (python-dotenv is not installed). `load_dotenv(ROOT / ".env")` reads the repo's `.env` if present (none exists today) into `os.environ`. Reads `ANTHROPIC_API_KEY`. `DB_PATH = ROOT/data/jarvis.db` and `TEST_TRACKER_PATH = ROOT/data/test_tracker.xlsx` are fixed **next to the code**, not the cwd | `dotenv` is a stub module that records the path and reads nothing. Right after `import core.config`, `DB_PATH` and `TEST_TRACKER_PATH` are re-pointed into the child's temp dir, **before** `core.memory` and `skills` copy them with `from core.config import ...` |
| `core/memory.py` | `_connect()` makes `data/`, opens or creates the SQLite DB and the `events` table; `log_event()` inserts a row. Connections are never closed | the patched `DB_PATH`. The audit hook refuses any `sqlite3.connect` outside the temp dir |
| `core/io/input.py` | `input("> ")` | stdin is piped (console tests) or empty (all others) |
| `core/io/output.py` | `print` | captured |
| `skills/__init__.py`, on import | imports the tracker skill, which imports **openpyxl** (not installed), and instantiates `TrackerSkill` | an import-only `openpyxl` stand-in that raises `RuntimeError` on any use; tests that need it install a small in-memory double of the five calls the skill makes |
| `skills/tracker/skill.py` | `openpyxl.load_workbook(TEST_TRACKER_PATH)` (read), `wb.save(TEST_TRACKER_PATH)` (write), then `log_event` (SQLite write) | the patched path and the double; the real `.xlsx` path is **skipped** |
| `main.py` | the `input()` loop; one SQLite event per non-stop line; `print` | a child process with piped stdin |
| `scripts/download_piper_voice.py` | **network** (`urllib.request.urlretrieve` from huggingface.co); writes `data/models/piper/` | **not run** (skipped with reason) |
| `scripts/make_test_tracker.py` | `sys.path` insert; imports openpyxl and `core.config`; writes `data/test_tracker.xlsx` | **not run** (openpyxl absent) |
| `scripts/test_stt.py` | numpy, sounddevice, faster-whisper; microphone; `input()`; downloads a ~145 MB model to `~/.cache` | **not run** |
| `scripts/test_tts.py` | numpy, sounddevice, piper; speakers; reads `data/models/` | **not run** |

No legacy file spawns a subprocess, opens a socket in the engine path, or calls `claude` (CONFIRMED by reading). The only network code is `download_piper_voice.py`.

**General isolation (every test).** Each test runs the legacy code in a child: `python -I -B -X utf8 -c <harness + body> <repo>`.
- The child's cwd is a fresh `tempfile.TemporaryDirectory(prefix="jx-legacy-")`, and HOME, USERPROFILE, TEMP and TMP point there. The environment is otherwise minimal (SYSTEMROOT, WINDIR, PATH, COMSPEC).
- The child installs `sys.addaudithook`, which refuses:
  - `open()` for writing outside the temp dir;
  - mkdir, rename, replace, remove, rmdir, truncate, chmod, utime, link and symlink outside it;
  - SQLite outside it;
  - any `socket.connect` / `bind` / `getaddrinfo`;
  - `subprocess.Popen`, `os.system`, exec/spawn, `os.startfile`, `urllib.Request`, `webbrowser.open` and `ctypes.dlopen`.
- `Isolation.test_guard_refuses_outside_writes_network_and_spawns` proves the hook is not vacuous. A write, a mkdir and a SQLite file in a separate temp folder, a socket to 127.0.0.1:9, and `subprocess.run(["claude", "--version"])` are each **refused**, a write inside the temp dir is **allowed**, and the outside folder stays empty.
- **Repo-tree proof.** `setUpModule` and `tearDownModule` snapshot HEAD, `git status --porcelain --ignored` (`GIT_OPTIONAL_LOCKS=0`) and the size and mtime of every file and folder outside `.git` and `70_LOGS`. `tearDownModule` raises (failing the run) if anything changed, and writes `70_LOGS/legacy_isolation_proof_<ts>.txt`. Its sensitivity was checked on a throwaway temp git repo, never on this one: an ignored `data/jarvis.db`, an edited file and a new folder are each detected, and 70_LOGS is excluded (scratchpad `snapshot_sensitivity.py`, all True).

## B1: the characterization tests (`a81cf02`)

Behaviour pinned **as it is, bugs included** (B = a bug kept on purpose):

| Class (tests) | Pins down |
|---|---|
| `Isolation` (1) | the guard above |
| `Config` (3) | ROOT = the repo root; DB and tracker paths under `<repo>/data/`, not the cwd. `load_dotenv` is called once, with `<repo>/.env`. `ANTHROPIC_API_KEY` is `""` when unset and read from env when set. `DEFAULT_PROJECT` `Jarvis`. Without python-dotenv, `import core.config` raises `ModuleNotFoundError: dotenv` (runs only while it is absent) |
| `Router` (2) | Lower-case tokens with punctuation stripped. The fallback `I don't know how to do that yet.` for `hello there`, `""`, whitespace, `tracker` alone and `add to trackers` (`trackers` is not `tracker`). The tracker is reached in any order and case (`add tracker`, `Add, TRACKER :`, `please add this to the tracker` all ask for a title). **B:** `TRACKER add` adds a row titled `add`. Routing alone writes no DB |
| `TrackerSkillLogic` (3 + 1 skipped) | Via the double:<br>- **Numbering:** the new ID is max `T-nnnn` + 1, zero-padded to 4; non-`T-` and non-numeric IDs are ignored.<br>- **Row:** column order and defaults (`Jarvis`, `Task`, `To Do`, `Medium`, today); the row is appended to `Work Items`; load and save use the (temp) tracker path.<br>- **Event:** `tracker_add` = `T-0010: Buy milk`.<br>- **Title parsing:** text after the FIRST `tracker`, with `: ` stripped on the left. **B:** `add tracker!` gives the title `!`. `tracker add: x` gives `add: x`.<br>- **Error branches:** missing file, locked load and locked save give the exact messages (the save failure comes after the row was appended in memory), with no event logged and no DB created.<br>- **Empty title:** the prompt for a title.<br>- `test_real_xlsx_in_temp` **skipped**: openpyxl not installed |
| `Memory` (2) | `data/` created on the first write. Columns `id, type, text, timestamp`; rows in order; UTC ISO timestamps (`+00:00`); journal mode `delete` (no WAL); only `jarvis.db` in `data/`. **B:** `with conn:` commits but leaves the connection open |
| `ConsoleLoop` (3 + 1 conditional) | **Exact stdout for a piped session:** `Jarvis online.`, then prompts (`> ` with no newline) and replies, then `Goodbye.`. Every line before the stop word is logged (the empty line too); the stop word ` QUIT ` (any case, padded) is not; lines after it are never read. `exit` gives `Goodbye.` with no DB; end of input without a newline still processes `hi`, then says `Goodbye.`. **B:** `route()` is unguarded, so a tracker file without a `Work Items` sheet (`KeyError`, via the double) ends the console with a traceback after logging the input. Without openpyxl, `import main` fails with `ModuleNotFoundError: openpyxl` (the console cannot start on this machine today) |
| `SkillBase` (1) | `BaseSkill.can_handle` and `handle` raise `NotImplementedError`; `SkillInput.context` is not shared between instances; `SkillResult.data` defaults to `None` |
| `Scripts` (4 skipped) | reasons recorded: network, openpyxl absent, audio deps and hardware |

**Determinism.** Three runs of `python -B -m unittest discover -s 40_TESTS/legacy -t 40_TESTS -v`. Each gave `Ran 21 tests`, `OK (skipped=5)`, `exit=0` and isolation `RESULT: IDENTICAL` (`70_LOGS/overnight_B1_legacy_x3.txt`).

## B2: design (`1611085`)

`10_DOCS/STEP2_DESIGN.md`, design only:
1. **Restructure**
   - the exact `git mv` list;
   - no import changes;
   - the path-edit table, including the one B1 harness line, re-checked against today's code;
   - pre-commit greps, including "no spawn site" (D24 C1);
   - before/after proof with the B1 tests;
   - `git revert` rollback.

   It records a deviation from Phase 0 e.2 S1 for the audit to judge: the characterization set is subprocess-based, and real `.xlsx` cells are not covered yet.
2. **Provider wrapper**
   - one `call(lane, prompt, *, agent, purpose, caller, ...)`, with a refusal order (pause hook, lane, D8 class, chain length rejected at load, then one attempt per provider with key, cap and attempt, no retries);
   - the `Provider` protocol;
   - caps (proposed unit: provider attempts per local day; ancestors' ceilings; atomic `BEGIN IMMEDIATE` reservation with `in_flight` rows);
   - `FakeProvider`;
   - Groq and Cerebras on urllib, with an injected transport, https only and certificates verified (base URLs UNVERIFIED);
   - the Claude lane via `claude -p`, DISABLED with cap 0: the h.1 contract kept, the prompt on stdin (HYPOTHESIS), and tests with an injected `popen` and an audit hook, so nothing is spawned.
3. **Call-log schema** on C:. It never stores keys, prompts, responses or error bodies; for sensitive lanes it stores no length or hash either. A raw-byte marker scan test is planned.
4. **D9 key store**
   - ctypes `CredWriteW` / `CredReadW` / `CredFree` / `CredDeleteW` on `CREDENTIALW`;
   - write-only (`write`, `present`); `read` only inside the wrapper, enforced by a grep test;
   - fail closed, with no env/file fallback;
   - UNVERIFIED: the struct and calls until a probe runs, the 2560-byte blob limit, and the scheduled-task account.
5. **Step 2 acceptance tests:** D24's 13 items mapped to planned test modules.
6. **Nine open questions** (below).

## Test results (CONFIRMED, machine CJ, Python 3.12.10, PowerShell 7)

Command: `python -B -m unittest discover -s 40_TESTS -t 40_TESTS`, with `GIT_OPTIONAL_LOCKS=0` and `PYTHONDONTWRITEBYTECODE=1`. Output to `70_LOGS\overnight_B_*.txt`, with `"exit=$LASTEXITCODE"` appended.

| Run | Final lines | Exit |
|---|---|---|
| full suite, non-live (`overnight_B_nonlive.txt`) | `Ran 193 tests in 33.959s` / `OK (skipped=13)` (7 GUI live + file symlink + 5 legacy) | `exit=0` |
| full suite, `JARVIS_GUI_LIVE=1` (`overnight_B_live.txt`) | `Ran 193 tests in 47.740s` / `OK (skipped=6)` (file symlink + 5 legacy) | `exit=0` |
| legacy only, `-v` (`overnight_B_legacy.txt`) | `Ran 21 tests in 1.401s` / `OK (skipped=5)` | `exit=0` |

193 = 172 (Part A) + 21 legacy. The full suite discovers `40_TESTS/legacy/` because it has an `__init__.py`.

**Re-run after the final RESUME update** (the content of this commit, uncommitted at the time):

| Run | Final lines | Exit |
|---|---|---|
| non-live (`overnight_B_final_nonlive.txt`) | `Ran 193 tests in 35.030s` / `OK (skipped=13)` | `exit=0` |
| live (`overnight_B_final_live.txt`) | `Ran 193 tests in 46.699s` / `OK (skipped=6)` | `exit=0` |

- Read-only proof IDENTICAL (`70_LOGS/gui_alpha_readonly_proof_20261018-225434.txt`). Legacy isolation IDENTICAL.
- The live inbox shows JARVIS-ENGINE's 9 new NEEDS FROM CJ items, and the live banned-word check passes.
- The first RESUME draft's PLAIN SUMMARY was 970 characters, over the GUI's 800-character field cap, so its closing "Your move" was cut off. It was shortened to 662 characters before this commit.

**Read-only proof: IDENTICAL**, CONFIRMED again by the live run: `70_LOGS/gui_alpha_readonly_proof_20261018-224842.txt`, `RESULT: IDENTICAL`, 14 `SAME`.
**Legacy isolation proof: IDENTICAL** in all three B3 runs, for example `70_LOGS/legacy_isolation_proof_20261018-224853.txt`: HEAD unchanged; status with ignored files the same; 82 files and folders compared; changed: none.
After the runs, `git status --porcelain` was empty and `%TEMP%` had no `jx-*` folders left.

## Experiments run this session (standing rule)

In the scratchpad `C:\Users\DRABSN~1\AppData\Local\Temp\claude\T--010-AITOOLS-JARVIS-ENGINE\17b5c82c-855a-479a-b69f-0d4d306e3b48\scratchpad\`, with `python -B`:
1. `fix_double.py`: a one-off edit to the B1 test file before its commit. The test double had been concatenated in front of indented bodies, which broke `textwrap.dedent`; it is now passed as `double=True`.
2. `snapshot_sensitivity.py`: B1's `_snapshot` against a throwaway git repo in `%TEMP%\jx-snap-*`, removed by its `TemporaryDirectory`.

**Builder errors fixed before the commit:**
- A first B1 draft had a tautological assertion. It was removed, not committed; every assertion now compares with an exact expected value.
- The first run also showed that `TRACKER add` really reaches `load_workbook`. The stand-in raised as designed. It is now pinned as bug B ("add" becomes the title).

## Skipped items, with reasons

- **Tracker against a real `.xlsx`** (`test_real_xlsx_in_temp`) and **`scripts/make_test_tracker.py`:** openpyxl is not installed, and installing was not allowed. Both run automatically once openpyxl exists in the interpreter; the second is a placeholder that fails until it is written, so it cannot pass silently.
- **`scripts/download_piper_voice.py`:** network.
- **`scripts/test_stt.py`, `scripts/test_tts.py`:** audio packages absent, microphone and speakers, model downloads.
- **The real Credential Manager probe:** design only; it writes to CJ's Windows credential store (Needs CJ decision).

## CONFIRMED vs UNVERIFIED

- **CONFIRMED:**
  - the B0 side-effect list (by reading every file);
  - the absent packages;
  - all 16 executed legacy tests and their exact outputs;
  - three deterministic runs;
  - the guard's refusals;
  - the snapshot's sensitivity (on a throwaway repo);
  - both proofs IDENTICAL;
  - the final suite results and exit codes;
  - legacy files unchanged;
  - no leftover temp folders.
- **UNVERIFIED:**
  - the tracker's real `.xlsx` I/O and the scripts;
  - everything in `STEP2_DESIGN.md` (nothing is built), in particular the ctypes Credential Manager calls and the blob limit, the Groq and Cerebras base URLs and response fields, `claude -p` reading stdin, and SQLite `BEGIN IMMEDIATE` reservation under real concurrency.

  Each has its settling test named in the design (section 6) or in Needs CJ decision.

## Known issues and limitations

- The tracker double is not openpyxl. It proves the skill's row logic and branches, not cell types or what a saved file contains. `test_real_xlsx_in_temp` closes this once openpyxl is installed.
- The isolation hook relies on CPython audit events. C-level writes that raise no audit event (for example SQLite's own journal files) are covered only because SQLite's `connect` is checked and its journal lives beside the DB. The repo-tree snapshot is the backstop.
- The snapshot compares `git status --ignored` including 70_LOGS entries, which is stricter than "excluding 70_LOGS". A future test writing into 70_LOGS **during** the legacy module would trip it; the proof file itself is written after the comparison.
- The B1 harness has `sys.path.insert(0, REPO)`. The move commit changes it to `20_SRC` (design 1.2).

## Needs CJ decision

From `10_DOCS/STEP2_DESIGN.md` section 7:
1. Install python-dotenv and openpyxl in a venv (Phase 0 1.0, pinned), so the tracker's real `.xlsx` path and Phase 0 T-e3/T-e4 run before and after the move.
2. Provider choice and order; which lanes are `free_tier_safe`; max chain length (proposed 3).
3. Cap numbers; the cap unit (proposed: provider attempts per local day); demotion thresholds.
4. Step 2 key entry: the `keystore.py set <id>` getpass command, or wait for the GUI field.
5. Go or no-go for a real Credential Manager probe (a dummy `Jarvis/test/<random>` credential, written and deleted).
6. When to enable the Claude lane, at what cap, and whether h.1's fake-`claude.cmd` process tests may run then.
7. Create Groq and Cerebras accounts and keys; record their data terms and base URLs first.
8. Module path `core/providers/claude_cli.py` instead of h.1's `core/claude_call.py`.
9. Which Windows user runs the engine task (Credential Manager is per user).

## AUDIT SCOPE FOR CODEX

Range: `01b18fe..<the commit that adds this file>`: `a81cf02`, `298c965`, `1611085`, `acde993` and the handoff commit. Scoped to B1 and B2:
1. **B1 isolation:**
   - Can any legacy test write outside its temp dir, touch a real `.xlsx` or SQLite file, use the network or spawn a process? Check the PRELUDE audit hook, `patch_config` ordering (before `core.memory` and `skills` import the paths), the dotenv stub, the openpyxl stand-in and double, and `run_child`'s environment.
   - Is the repo-tree snapshot sufficient, and does `tearDownModule` fail the run on a change?
   - Re-run `python -B -m unittest discover -s 40_TESTS/legacy -t 40_TESTS -v` (it only writes temp dirs and one proof file in 70_LOGS).
2. **B1 accuracy:** do the assertions describe the legacy code's current behaviour exactly, with no assertion that cannot fail? Are the bug pins (B) real behaviour rather than artefacts of the stubs? `TRACKER add`, `add tracker!` and the `KeyError` console exit go through the double; judge whether that is a fair characterization. Are the skip reasons accurate?
3. **B2 design** (`10_DOCS/STEP2_DESIGN.md`):
   - Is the move plan complete and reversible (the `git mv` list, the path-edit table, the pre-commit checks)?
   - Do the wrapper, cap, trace and key-store designs satisfy D3, D8, D9, D10, D18, D21 and D24 C1, including the D21 "still open" items they propose answers for?
   - Is everything uncertain labelled UNVERIFIED or HYPOTHESIS?
   - Is the D24 acceptance mapping complete?
