# Handoff: fix pass for the 7 audit findings (S2-1 to S2-5, G2-1, T2-1)

Date: 2026-10-19. Builder: Claude Code (Opus 5.5), machine CJ, Python 3.12.10, Windows PowerShell 5.1 and PowerShell 7.
Audit answered: `60_AUDIT/AUDIT_20261019_step1close-guiv02-step2.md` (commit 7fe2b83; 0 CRITICAL, 1 HIGH, 5 MEDIUM, 1 LOW).
Range: `7fe2b83..HEAD` (seven fix commits plus this handoff commit).
Evidence labels: **CONFIRMED** = I ran it and saw the result. **UNVERIFIED** = code exists, not run. **HYPOTHESIS** = a possible explanation, not proven.

## 1. In plain words: what is safer now

- **The engine's database can no longer be steered somewhere else.** Before, Jarvis checked its data folder but not the database file itself or its helper files. A link planted in their place could have sent writes outside the approved folder. Now each of those files must be a plain file in the right place, on the right drive. Jarvis holds the checked file open while the database opens it, so it can't be swapped mid-open, and it re-checks afterwards.
  - **Correction (2026-10-19, D27):** this holds for mistakes and for links that exist before an open. It does not hold against a hostile program already running as CJ that plants a helper-file link during the open itself: the database may write through it first, and for the journal file the open can even succeed (audit R7-1, accepted risk under D27).
- **Pause now stops every new model call, even one already on its way.** Before, Jarvis checked the pause switch once at the start of a call. Pausing a moment later still let the call through, and its fallbacks after it. Now the switch is checked again just before each attempt, in the same step that counts it against the limits. A request that has already been sent still finishes. Nothing new starts after it.
- **A half-read list of drives no longer counts as "safe".** If Windows stops partway through listing drives, or can't read one, Jarvis now refuses to use any data folder and says why.
- **The project-description file on the dashboard gets the same protection as every other document.** It can no longer be read through a redirected folder.
- **The venv setup script can only install to `C:\JarvisDev\venv`.** It refuses links and redirects, checks the actual drive identity rather than the letter, and stops if anything can't be read. Its checks are tested on throwaway folders; the script itself was not run.
- **Nothing can reach the network or start `claude` by accident.** Building a provider without explicitly handing it the real connection now fails. The real connection is wired in exactly one file, and no test touches that file.
- **The "keys never leak" test now really checks the database's journal files** while they are full, and it covers provider error replies that echo the key back.

All 7 findings are fixed. Every fix has a test that failed on the old code and passes now. Both full suite runs passed (385 tests, exit 0), the 14 other repos are unchanged, and nothing was left on C:.

## 2. Each finding

Every "before" log is the new test run against the unfixed code, and every "after" log is the same test passing. All are in `70_LOGS` (ignored by git, on this disk).

### S2-1 (HIGH): guard the final DB file and its sidecars. FIXED, `8791121`
- **What changed:** `dataroot.pin_file` checks `jarvis.db` and every existing `-wal`, `-shm` and `-journal` before `sqlite3.connect`. Each must be absent or a regular file with one name (no reparse point, no hard link), whose real path is itself, inside the data folder, on the data folder's volume, and not AITOOLS by GUID or serial. It then opens `jarvis.db` itself, creating it empty with create-new if absent so never through a link, and holds that handle. The handle is opened without `FILE_SHARE_DELETE`, so Windows refuses any rename or delete of the entry while SQLite opens it by name. After connecting, `Pinned.verify()` re-checks the held handle's real path (`GetFinalPathNameByHandleW`, the GUI guard's method) and the file identity. After the pragmas and migrations, the sidecars SQLite created are checked. Any failure closes the connection and refuses. Files: `20_SRC/jarvis_engine/dataroot.py`, `db.py`.
- **Test:** `40_TESTS/test_engine_db.py` class `FinalFile` (10 tests). It covers a final-file junction, a hard link, a file symlink, and a folder in the file's place. It covers pre-planted junction and hard-link sidecars for all three suffixes. It covers a fake AITOOLS volume and a fake T: real path via injected resolvers, for the file and each sidecar. A post-connect handle mismatch must close the connection and refuse. The held entry must not be renamed or deleted, a normal open with sidecars present must still work, and a control proves the observer is wired. A stopping observer replaces `sqlite3.connect` in every refusal case and asserts it is never reached.
  - Before: `70_LOGS/fix7_S2-1_before.txt`, `Ran 16 tests`, `FAILED (failures=2, errors=17, skipped=1)`, exit=1.
  - After: `70_LOGS/fix7_S2-1_after.txt`, `Ran 16 tests`, `OK (skipped=1)`, exit=0. The skip is the file symlink, because Windows denies the privilege here (error 1314).
- **Probe re-run** (`70_LOGS/fix7_probe_rerun.txt`; the audit had `sqlite_target jarvis.db final_file_checked False`):
  ```
  sqlite_probe planted='none' order=['final_file_checked', 'sqlite_connect jarvis.db'] sqlite_reached=True
  sqlite_probe planted='junction at jarvis.db' order=['final_file_checked', 'refused redirected'] sqlite_reached=False
  ```

### S2-2 (MEDIUM): pause checked at every attempt admission. FIXED, `3e89306`
- **What changed:** `caps.reserve` now reads the persisted pause/kill state (`pause.stored_state`) inside the same `BEGIN IMMEDIATE` transaction that reserves the attempt, for every attempt including fallbacks. Paused, killed, an unknown value or an unreadable state admits nothing. The wrapper writes a `refused_paused` row, logs `call <id> refused at admission: engine paused, N attempt(s) made before`, and stops the chain. An attempt already reserved and sent is **not cancelled** and runs to its end; nothing after it starts. This is documented in `pause.py`, `wrapper.py`, `caps.py` and STEP2_DESIGN 2.3/2.7.
- **Test:** `test_engine_wrapper.py` class `PauseAtAdmission` (4 tests). A barrier race persists the pause from another thread with its own connection while the call is inside the key lookup: zero provider attempts and the refusal is logged. A pause between attempt 1 and attempt 2 means attempt 2 is never made. An attempt already sent completes, and the next call is refused. `killed` and unknown states block reservation.
  - Before: `70_LOGS/fix7_S2-2_before.txt`, `FAILED (failures=2, errors=2)`, exit=1. The key-lookup race gave `(True, 'ok', 1)`, the audit's result.
  - After: `70_LOGS/fix7_S2-2_after.txt`, `Ran 4 tests`, `OK`, exit=0. **CONFIRMED** stable over 25 repeated runs (0 failures). A later batch of 25 runs was used only to look for leftover temp folders, so its pass/fail was not counted.
- **Probe re-run** (the audit had `paused_at_provider [True] provider_attempts 1 result ok`):
  ```
  paused_at_provider [] provider_attempts 0 result refused_paused rows [('groq', 0, 'refused_paused')]
  ```

### S2-3 (MEDIUM): volume enumeration fails closed. FIXED, `28f79a3`
- **What changed:** `WindowsVolumes.aitools_volumes` accepts only a normal end of `FindNextVolumeW` (`ERROR_NO_MORE_FILES`, 18). Any other error, a failed `FindFirstVolumeW`, or any volume whose `GetVolumeInformationW` fails raises `VolumeListUnreadable` with the reason. `check()` turns that into a `volume_list_unreadable` refusal, so a partial list is never returned. File: `dataroot.py`.
- **Test:** `test_engine_dataroot.py` class `Enumeration` (4 tests), with kernel stand-ins: error 5 mid-enumeration, a different ending error (21), unreadable volume details (one volume, then the AITOOLS one), and normal completion, which is the only case that yields a list. The enumeration handle is closed every time.
  - Before: `70_LOGS/fix7_S2-3_before.txt`, `FAILED (failures=3)`, exit=1. Only normal completion passed.
  - After: `70_LOGS/fix7_S2-3_after.txt`, `Ran 21 tests` (whole module), `OK`, exit=0, including the two real read-only resolver tests.
- **Probe re-run** (the audit had `enumeration_error_5_returns []`):
  ```
  enumeration_error_5_raises VolumeListUnreadable: listing volumes stopped early (Windows error 5)
  ```

### G2-1 (MEDIUM): About drafts read through the guard. FIXED, `12c30f1`
- **What changed:** `about.load_drafts` reads through the new `guard.read_internal_bytes`. It gets the same checks as a document: no link at the project folder, `10_DOCS` or the file; containment under the real root; and the after-open handle check. `10_DOCS` is **not** added to `guard.ALLOWED`, so no request can name it. `guard.TooLarge` (a `Refused`) lets callers tell a size problem apart. Files: `20_SRC/jarvis_gui/guard.py`, `about.py`.
- **Test:** `test_gui_v02.py` class `AboutContainment` (5 tests), with a disposable C: temp fixture whose junctions are removed with `os.rmdir`. A `10_DOCS` junction to an outside sibling is refused. A project-folder junction is refused, and so is a file swapped after the check. A real `10_DOCS` control still reads, and `10_DOCS` is still not served.
  - Before: `70_LOGS/fix7_G2-1_before.txt`, `FAILED (failures=3)`, exit=1. The outside marker was read.
  - After: `70_LOGS/fix7_G2-1_after.txt`, `Ran 14 tests` (with the About priority tests), `OK`, exit=0.
- **Probe re-run** (the audit had `about_parent_junction_read ({'p': {'text': 'outside marker', ...}}, '')`):
  ```
  about_parent_junction_read ({}, 'the descriptions file was not read: 10_DOCS is a link')
  ```

### S2-4 (MEDIUM): venv path locked to `C:\JarvisDev\venv`, fail closed. FIXED, `4d4c456`
- **What changed in `30_SCRIPTS/setup-dev-venv.ps1`:**
  - The `-VenvDir` parameter is gone, and `$ApprovedVenvDir = 'C:\JarvisDev\venv'` is a constant.
  - `Test-JarvisVenvPath` accepts only that path after `GetFullPath`. It refuses any reparse point from the drive root down and any final-path redirect.
  - It requires the volume to be `C:\`'s own volume, matched by GUID and serial.
  - It refuses AITOOLS by GUID, by serial or by label.
  - It stops when a volume, a label (null) or the volume list cannot be read, using the S2-3 rule.
  - It runs again right before `python -m venv`.
  - `Test-JarvisVenvPython` checks that `python.exe` is a plain file at exactly `C:\JarvisDev\venv\Scripts\python.exe` (final path) before it is run.
  - The native questions go to a small compiled read-only helper (`Add-Type`, same pattern as `set-provider-key.ps1`).
  - The functions sit above a `# ---- main` line.
- **Test:** `40_TESTS/test_setup_dev_venv.ps1`, Pester-free and run with plain `powershell.exe`, 39 checks. It loads **only the function definitions** from the script's parse tree, so the script body never runs.
  - Static checks: there is no `VenvDir` parameter, the path is a constant, the destination is checked before `venv`, and python is validated before it runs.
  - Behaviour checks, on disposable `%TEMP%` paths: wrong paths (other folders, other drives, UNC, `\\?\`, streams, relative, `..`) are refused.
  - Parent junction, destination junction and `Scripts` junction are each refused. These are real junctions inside temp only.
  - A file in the way is refused, and so is a final-path redirect.
  - A fake AITOOLS volume is refused by identity, by serial alone and by label. Unknown volume, null label, a different volume from `C:\`, a list error and a null list are all refused.
  - A python resolving elsewhere is refused. The approved python passes.
  - Wired into `test_step2_gates.py`, which also asserts that `C:\JarvisDev` was not created.
  - Before: `70_LOGS/fix7_S2-4_before.txt`, `RESULT: FAIL (0 passed, 6 failed)`, exit=1.
  - After: `70_LOGS/fix7_S2-4_after.txt`, `RESULT: PASS (39 checks)`, exit=0. Also PASS under PowerShell 7 (`70_LOGS/fix7_ps_script_tests.txt`).
  - Read-only real-resolver check (`70_LOGS/fix7_S2-4_real_readonly.txt`): `C:\JarvisDev\venv -> []` (accepted, absent) and `T:\010_AITOOLS\jx-not-there -> [the destination volume is labelled AITOOLS]`. `C:\JarvisDev` was still absent afterwards.
- The audit's S2-4 was a code review with no probe output, so there is nothing to re-run beyond the tests above. **No venv was created and nothing was installed.**

### S2-5 (MEDIUM): no default real transport or runner. FIXED, `5cfbd36`
- **What changed:** `HttpProvider`, `ClaudeCli`, `providers.build`/`build_all` and `Engine` (unless finished `adapters` are given) raise `openai_compat.InjectionRequired` when the transport or runner is not passed explicitly. The real `urllib_transport` and `subprocess_runner` are wired only in the new `20_SRC/jarvis_engine/production.py` (`real_engine(...)`), which no test imports. STEP2_DESIGN 2.1, 2.8 and 2.9 now require explicit injection.
- **Test:** `40_TESTS/test_engine_injection.py` (7 tests).
  - Construction without injection is refused at every level.
  - No test module imports `production`: a text scan of all of `40_TESTS`, itself included, with a separate check that the scan pattern catches each import form.
  - Read from the syntax tree: the two real functions are defined once and used only in `production.py`.
  - Existing tests now inject explicitly. The negative socket tests (`test_real_transport_refuses_plain_http_without_a_socket`, `test_socket_is_really_blocked_here`) are unchanged.
  - Before: `70_LOGS/fix7_S2-5_before.txt`, `FAILED (failures=1, errors=11)`, exit=1.
  - After: `70_LOGS/fix7_S2-5_after.txt` (injection + http + claude modules), `Ran 22 tests`, `OK`, exit=0.
- **Probe re-run** (the audit had `transport_default_is_real True`):
  ```
  transport_default_is_real False (InjectionRequired: HttpProvider needs an explicit transport (no default real one))
  ```

### T2-1 (LOW): key-sink scan covers WAL/SHM and echoed errors. FIXED, `60a4114`
- **What changed in `40_TESTS/test_engine_keys.py`:**
  - One connection stays open for the whole run. `jarvis.db`, a non-empty `-wal` and `-shm` are scanned before any checkpoint or close.
  - A canary written through the open connection must then appear in the WAL bytes, proving the scan sees fresh writes.
  - New fake replies echo the key and the prompt: 400 and 429 OpenAI-style JSON errors, and a 200 carrying an error object. A control test confirms every leaky reply really carries the markers.
  - The introduction now says exactly what is exercised. A successful model reply that itself repeats the key would be returned as the reply text, and that case is **not** covered.
- Before (the strict assertions on the old flow): `70_LOGS/fix7_T2-1_before.txt`, `Lists differ: ['jarvis.db'] != ['jarvis.db', 'jarvis.db-shm', 'jarvis.db-wal']`, exit=1.
- After: `70_LOGS/fix7_T2-1_after.txt`, `Ran 3 tests`, `OK`, exit=0.
- Mutation check (not committed): storing the raw prompt in the public hash column is caught **only in the WAL sinks**, which is the gap the audit found. `70_LOGS/fix7_T2-1_mutation.txt`: `FAILED (failures=2)`, sinks `db file jarvis.db-wal` and `db file after canary jarvis.db-wal`.
- **Probe re-run** (the audit had `scanned_database_files ['jarvis.db']`):
  ```
  scanned_database_files ['jarvis.db', 'jarvis.db-shm', 'jarvis.db-wal']
  successful True
  ```

**About the probes:** the auditor's probe scripts were not saved, only their output. `70_LOGS/fix7_probe_rerun.py` rebuilds all of them from that output and the audit text. It blocks sockets and process starts, except the `cmd /c mklink` it needs for temp-only fixture junctions. Its full output is in `70_LOGS/fix7_probe_rerun.txt`, exit=0.

## 3. Test results (CONFIRMED, this machine, after the last fix, HEAD `60a4114`)

All runs used `PYTHONDONTWRITEBYTECODE=1`, `-B` and `GIT_OPTIONAL_LOCKS=0`.

| Run | Result | Log |
|---|---|---|
| Full suite, non-live (the brief's exact command) | `Ran 385 tests`, `OK (skipped=15)`, **exit=0** | `70_LOGS/fix7_nonlive.txt` |
| Full suite, `JARVIS_GUI_LIVE=1` | `Ran 385 tests`, `OK (skipped=7)`, **exit=0** | `70_LOGS/fix7_live.txt` |
| Legacy subset, 3 runs | each `Ran 22 tests`, `OK (skipped=5)`, **exit=0**, isolation IDENTICAL | `70_LOGS/fix7_legacy_x3.txt` |
| PowerShell script tests, 5.1 and 7 | `RESULT: PASS (39 checks)`, **exit=0** both | `70_LOGS/fix7_ps_script_tests.txt` |
| Step 2 acceptance subset | engine `Ran 138`, `OK (skipped=1)`, exit=0; gates `Ran 10`, `OK`, exit=0 | `70_LOGS/fix7_step2_acceptance.txt` |
| Audit probes re-run | all seven show the fixed behaviour, exit=0 | `70_LOGS/fix7_probe_rerun.txt` |

The total went from 353 to 385, which is +32 new tests: engine +26, gates +1, GUI +5. The non-live skips are the previous 14 plus the new file-symlink case (privilege error 1314). The baseline before any fix was 353 tests, `OK (skipped=14)`, exit 0.

## 4. Read-only and C: proof (CONFIRMED)

- **14 repos: IDENTICAL.** `70_LOGS/gui_alpha_readonly_proof_20261019-101504.txt` (written by the live run), `repos: 14`, every repo `SAME` (HEAD, porcelain, index time). The other 13 HEADs are the same as in the audit's table.
- **C: YES.** Before and after the final runs (`70_LOGS/fix7_c_snapshot_before.json` 10:12:39, `..._after.json` 10:16:45):
  - `C:\JarvisDev` was absent both times, and so was `C:\Jarvis`.
  - The top of C: was the same 24 entries.
  - There was no `jx-*` folder in `%TEMP%`.
- **Housekeeping, disclosed:** before taking the "before" snapshot I found three `jx-engine-*` folders in `%TEMP%`, created at 09:14 today by my own repeated S2-2 runs. They held only plain folders and a closed `jarvis.db`, with no links (checked). I removed exactly those three after checking for reparse points. In 35 later repeated runs, plus the final suites and probes, no folder was left behind.
  - **HYPOTHESIS:** an outside process (antivirus or the indexer) briefly held a file while `temp_home`'s `shutil.rmtree(ignore_errors=True)` ran.
  - Settle with: repeat `python -B -m unittest test_engine_wrapper.PauseAtAdmission` (from `40_TESTS`) about 100 times and watch for `jx-engine-*`.
  - A suggested hardening (retry the cleanup a few times) is **not** done; see Needs CJ decision.
- **Limits:** the snapshots show the designed locations were never created and the tests cleaned up after themselves. They do not prove that nothing changed anywhere else on C:. All writes in this session were to this project (code, tests, docs and `70_LOGS`), to `%TEMP%` test fixtures that were removed, and to my scratchpad under `%TEMP%\claude\...`.

## 5. CONFIRMED vs UNVERIFIED

**CONFIRMED:** everything in sections 2–4, plus:
- Windows refuses rename and delete of a held entry (error 32), shown by `test_the_entry_is_pinned_while_sqlite_opens_it`.
- All 4 real volumes on this machine read cleanly, and their enumeration ends with error 18.
- The C# helper compiles and runs under PS 5.1 and 7.
- `C:\JarvisDev\venv` passes the real read-only check, and a T: path is refused.

**UNVERIFIED (with the exact settling step):**
- **File symlink cases.** `test_final_file_symlink` skips without the privilege. Settle: run `python -B -m unittest discover -s 40_TESTS -t 40_TESTS -p test_engine_db.py -v` elevated or with Developer Mode, and expect it to run and pass.
- **SQLite's own handle.** Python cannot reach SQLite's file handle. The fix holds the checked entry so the name cannot change, and verifies the guard's own handle and the file identity. That this is enough rests on Windows sharing rules, CONFIRMED for rename and delete by the test above.
- **Sidecar race.** A sidecar link planted in the instant between the pre-check and SQLite creating that sidecar is caught by the post-check, which refuses and closes. SQLite may already have written through it by then. This is disclosed in STEP2_DESIGN section 3.
  - **Correction (2026-10-19, audit R7-1, D27):** "caught by the post-check" is wrong for the journal: a late `-journal` link can disappear during SQLite's setup, so the open succeeds and returns a connection. For `-wal`/`-shm` the refusal comes after the outside write. R7-1 is an ACCEPTED RISK under D27 (a hostile process already running as CJ); STEP2_DESIGN section 3 states the exact scope.
- **S2-3 on other hardware.** **HYPOTHESIS:** an empty card reader or DVD drive, or a locked BitLocker volume, can fail `GetVolumeInformationW`. If so, the guard (and the venv script) will refuse on that machine until the volume is readable. That is fail closed, as required. Settle: on the host, `$env:PYTHONPATH='20_SRC'; python -B -c "from jarvis_engine.dataroot import WindowsVolumes as W; print(W().aitools_volumes())"`; a list means fine, `VolumeListUnreadable` names the volume.
- **The venv script's main part** (label check, Python check, venv creation, pip install) was not run. The approved python being a plain copy relies on Python's Windows venv default (HYPOTHESIS: copies, not symlinks). Settle: CJ runs `powershell -NoProfile -ExecutionPolicy Bypass -File .\30_SCRIPTS\setup-dev-venv.ps1`, then `C:\JarvisDev\venv\Scripts\python.exe -B -m unittest discover -s 40_TESTS/legacy -t 40_TESTS -v`.
- **`production.real_engine`** is never imported or run, by design. Settle: read it (3 lines) when the first real call is enabled.
- **A model's successful reply that repeats the key** is not covered by T2-1 (stated in the test).
- **Unchanged from the last handoff:** real Credential Manager, provider facts, `claude -p` stdin, and GUI visual and clipboard checks.

## 6. Known issues and limitations

- The GUI and the About reader trust the AITOOLS root itself and do not detect hard links, as before. The engine's DB check does refuse hard links.
- Every DB open now does more checks: a pin, a handle path and per-file volume questions. The suite time is unchanged (≈65 s non-live).
- `temp_home` cleanup can silently leave a folder if a file is held at that instant (section 4).
- The open issues in RESUME are unchanged: legacy `core/config.py` data path, autocrlf, the f.3 deploy path, and others.

## 7. Needs CJ decision

1. **Dispatch Codex** for the scoped re-audit below.
2. **Optional hardening, not built:** make `40_TESTS/engine_support.temp_home` retry its cleanup a few times and then report a leftover loudly, instead of `ignore_errors=True`. Say yes and it goes in the next round.
3. **Only if the host trips S2-3:** if `aitools_volumes()` names an unreadable volume on the host, decide whether to make it readable (for example insert or remove media) or to ask for a design change. Fail-closed is the current rule, and no exception exists.
4. **Still open from earlier rounds:** root agent class, cap numbers, provider facts, scheduled-task account, venv hashes, enabling Claude (STEP2_DESIGN section 9).

## 8. Files touched (7fe2b83..HEAD)

- `20_SRC/jarvis_engine/`: `dataroot.py`, `db.py`, `caps.py`, `pause.py`, `wrapper.py`, `openai_compat.py`, `claude_cli.py`, `providers.py`, and new `production.py`.
- `20_SRC/jarvis_gui/`: `guard.py`, `about.py`.
- `30_SCRIPTS/`: `setup-dev-venv.ps1`, `README.md`.
- `40_TESTS/`: `test_engine_db.py`, `test_engine_wrapper.py`, `test_engine_dataroot.py`, `test_gui_v02.py`, `test_engine_claude.py`, `test_engine_keys.py`, `test_step2_gates.py`, and new `test_engine_injection.py` and `test_setup_dev_venv.ps1`.
- `10_DOCS/STEP2_DESIGN.md` (sections 1.4, 2.1, 2.3, 2.7, 2.8, 2.9, 3, 4), `RESUME.md`, and this handoff.
- Not touched: `CLAUDE.md`, `AGENTS.md`, `10_DOCS/LEGACY_CLAUDE_20260525.md`, `10_DOCS/ENGINE_NOTES.md`, `10_DOCS/PHASE0_GROUND_TRUTH_20261017.md`, the legacy code (`20_SRC/main.py`, `core/`, `skills/`).
- No 30_SCRIPTS file was run, nothing was installed, there was no network use except git fetch and push, and there were no provider calls, keys, Credential Manager calls or `claude` starts.

## AUDIT SCOPE FOR CODEX

- **Range:** `7fe2b83..HEAD`, which is the seven fix commits `8791121`, `3e89306`, `28f79a3`, `12c30f1`, `4d4c456`, `5cfbd36`, `60a4114` plus this handoff commit.
- **Scoped re-audit of the 7 findings**, in order. For each: is the fix complete for what the finding asked, does its test fail on the old code and pass now, and does the re-run probe (`70_LOGS/fix7_probe_rerun.py`) show the fixed behaviour?
  1. **S2-1:** final file and sidecars, the pin, post-connect verification, the residual sidecar race.
  2. **S2-2:** admission in the reservation transaction, fallbacks, and the "already sent" behaviour.
  3. **S2-3:** only `ERROR_NO_MORE_FILES` completes; unreadable details fail closed.
  4. **G2-1:** the parent-chain and after-open checks; `10_DOCS` still not served.
  5. **S2-4:** exact path, reparse and volume identity, null-fails-closed, python validation; tests never run the script.
  6. **S2-5:** no default anywhere; one composition point; the no-import test; negative socket tests kept.
  7. **T2-1:** WAL/SHM scanned while held open, the canary, echoed errors, the corrected claim.
- **Confirm that the Step 2 acceptance table (D24 numbering, as in the audit) is still valid:**
  - Item 5 (guarded root) should now be complete apart from the disclosed legacy-path deferral.
  - Items 10 and 11 (trace and key sinks) should now include WAL/SHM.
  - Item 12 should include construction safety.
  - Item 16 (pause) should include admission races.
  - Every other item should be unchanged by this range.
- **Suggested commands** (same as the audit):
  - `python -B -m unittest discover -s 40_TESTS -t 40_TESTS`, then again with `JARVIS_GUI_LIVE=1`.
  - `powershell -NoProfile -ExecutionPolicy Bypass -File 40_TESTS\test_setup_dev_venv.ps1`.
  - `python -B 70_LOGS\fix7_probe_rerun.py`.
