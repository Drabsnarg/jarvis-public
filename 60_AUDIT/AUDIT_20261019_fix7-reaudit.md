# Audit: fix-7 scoped re-audit

Date: 2026-10-19. Auditor: Codex. Range: `7fe2b83..470a6ff`.
Audited HEAD: `470a6ffe513b36a4e95ce91ef4ad630079e0b290`.

## Verdict

**CONFIRMED: NEEDS CORRECTIONS.** Six findings are fixed; S2-1 is partial. Final-file and pre-existing-sidecar checks work, but a sidecar planted after those checks can receive SQLite writes outside the approved data folder. The journal case can even return a successful connection without refusing.

**CONFIRMED: Step 1 is NOT DONE; Step 2 is NOT DONE; Step 3 may NOT start under D24.** The combined close still lacks READY because the storage boundary remains incomplete. The unchanged legacy-path deferral also remains explicit in acceptance item 5; this audit does not silently promote that item to complete.

## Preconditions and scope

**CONFIRMED:** Read RESUME.md first, then newest handoff `50_HANDOFF/HANDOFF_20261019_fix-7.md`, previous audit, changed implementation/tests/docs, and relevant supporting code. File reads and command execution work. Network is restricted; escalation enabled the required fetch. Working directory is `T:\010_AITOOLS\JARVIS-ENGINE`; the escalated Get-Volume query returned label exactly `AITOOLS`.

**CONFIRMED:** Fetch succeeded. Initial status was `## main...origin/main`, porcelain empty; HEAD equaled origin/main. `git merge-base --is-ancestor 470a6ff HEAD` returned 0. Every auditor Git invocation set `GIT_OPTIONAL_LOCKS=0`; test Git helpers also set it. Requested log:

```text
470a6ff Handoff: 7 audit fixes
60a4114 Tests: T2-1 key-sink scan covers WAL/SHM and echoed errors
5cfbd36 Engine: S2-5 no default real transport or runner
4d4c456 Scripts: S2-4 venv path locked to C:\JarvisDev\venv, fail closed
12c30f1 GUI: G2-1 About drafts read through the guard
28f79a3 Engine: S2-3 volume enumeration fails closed on errors
3e89306 Engine: S2-2 pause checked at every attempt admission
8791121 Engine: S2-1 guard final DB file and sidecars
```

**CONFIRMED:** Only this report is a tracked deliverable. Saved probes/output are in ignored `70_LOGS`; probe fixtures were disposable C: temp folders. No link targeted T:. No real provider request, Credential Manager operation, Claude spawn, production.py import, real setup script run, install, or real terminal launch was performed. Production.py was read as text only. PowerShell tests extract function definitions from the setup script's syntax tree; its main body never executes. The disposable forbidden-import test file was read by the scan, never imported, and deleted.

## Seven-finding status

All statuses below are **CONFIRMED** by current source inspection and executed tests/probes, with limits stated below.

| Finding | Status | Evidence |
|---|---|---|
| S2-1 | **PARTIAL** | `db.py:100-115`, `dataroot.py:324-429`: main DB and existing WAL/SHM/journal entries checked before connect; main entry held and verified. FinalFile tests pass except privileged symlink skip. Independent late-sidecar hard-link probe writes 28,872 bytes to an outside WAL target, 32,768 to an outside SHM target, and 512 to an outside journal target. WAL/SHM refuse and close afterwards; journal returns successfully. See R7-1. |
| S2-2 | **FIXED** | `caps.py:50-78` reads persisted state inside BEGIN IMMEDIATE before cap counting/insertion, for each fallback through `wrapper.py:151-163`. PauseAtAdmission tests cover key-lookup race, pause between attempts, killed/unknown state and already-sent completion. Independent pause-in-present probe returns `refused_paused`, zero attempts; reservation returns with `in_transaction=False`, zero attempt rows. After resume the cap=1 call succeeds. Refusal row/log are tested. |
| S2-3 | **FIXED** | `dataroot.py:124-153`: only error 18 ends enumeration normally; unreadable details or other errors raise with a reason; valid enumeration handle closes in finally. Enumeration tests cover errors 5/21, unreadable metadata and normal completion. Independent first-call error 5 raises `listing volumes failed (Windows error 5)` without closing an invalid handle. Reconstructed mid-list error-5 probe also refuses. |
| G2-1 | **FIXED** | `about.py:59`, `guard.py:132-150,213-244`: internal About read checks project/folder/leaf and opened handle before reading. Real temp-only 10_DOCS junction probe returns empty drafts and `10_DOCS is a link`. AboutContainment tests also cover project junction and after-open mismatch. `10_DOCS` remains absent from ALLOWED and direct viewer reads refuse. |
| S2-4 | **FIXED** | `setup-dev-venv.ps1:32,168-237,258-284`: fixed approved path, parent reparse/final-path checks, volume GUID/serial checks, unreadable identity/label/list refusal, existing venv Python validation before execution. Tests pass 39 checks in powershell.exe and pwsh. Only extracted functions run, with disposable paths and injected answers; fake python.exe is never executed. |
| S2-5 | **FIXED** | HttpProvider/ClaudeCli/build/build_all/Engine reject missing required transport/runner; adapters supplied directly remain the explicit fake-adapter path. `production.py:13-16` is the sole engine composition point for real functions. Seven injection tests pass. Actual no-import test fails on a disposable tree containing a forbidden import; fixture then deleted. No production import occurs. STEP2_DESIGN 2.8 now requires explicit injection; negative socket tests remain. |
| T2-1 | **FIXED** | `test_engine_keys.py:80-157` keeps a connection open, asserts nonempty WAL and SHM, scans them before close, and proves fresh WAL visibility with a canary. Echoed-key/prompt 400/429 JSON and 200 error-object controls are exercised. Independent Path.read_bytes instrumentation lists `jarvis.db`, `jarvis.db-shm`, `jarvis.db-wal`; test succeeds. Successful secret-reflecting answer remains explicitly outside its claim. |

**CONFIRMED:** The reconstructed original probes now show the expected missing-injection refusal, error-5 refusal, About junction refusal, final-file check before connect, pause refusal with zero attempts, and all three database sinks scanned. The saved adversarial probe adds first-enumeration-call failure, actual forbidden-file scan, late sidecars, and a genuine post-connect handle mismatch.

**STRONGLY INDICATED:** The new regressions distinguish the old implementation by the inspected diff and the builder's saved before/after logs. Those historical before runs were not independently repeated here; current fixed tests and the original probe behaviors were independently rerun. This is not a claim that the builder's historical executions were witnessed.

## Findings, highest severity first

### R7-1 — HIGH — Late sidecars receive writes outside containment; journal can evade refusal

**CONFIRMED.** Continuation of S2-1, not a second independent storage defect. Files: `20_SRC/jarvis_engine/db.py:101-110`, `20_SRC/jarvis_engine/dataroot.py:408-429`; post-check accepts absent entries at `dataroot.py:329-331`.

What happens: pin_file checks sidecars but only pins the main DB. The probe intercepts sqlite3.connect immediately after all prechecks and plants one hard-linked sidecar. SQLite prepares/migrates the database before the final sidecar check. Outside means outside the injected approved home/data folder, still safely inside a disposable C: fixture.

| Planted late | Initially empty outside target after Store.open | Store result |
|---|---|---|
| `jarvis.db-wal` | 28,872 bytes; SQLite WAL magic `377f0682`; contains `call_log` | DataRootRefused, connection closed |
| `jarvis.db-shm` | 32,768 bytes | DataRootRefused, connection closed |
| `jarvis.db-journal` | 512 bytes; journal magic `d9d505f9` | No refusal; Store.open returns a connection, which the probe closes |

The journal entry disappears during SQLite setup, so the eventual check sees an absent entry and passes. This disproves the handoff's claim that the late-sidecar case is always caught and refused. WAL/SHM refusal occurs after the outside write, so it cannot undo that boundary violation. No AITOOLS write or non-fixture data loss was attempted or observed.

What should happen: SQLite must not write through unchecked sidecar destinations; at minimum the specified late-plant case must never return an admitted connection. Recommended fix: enforce sidecar containment through their actual open/create lifecycle, rather than relying on a path scan after writable SQLite preparation; add late WAL/SHM/journal regression cases asserting outside target bytes remain unchanged. Refuse safely if that guarantee cannot be established. Update the broad handoff/design guarantee to match the implementation until corrected.

Evidence: `python -B 70_LOGS/codex_fix7_adversarial.py`, final output `70_LOGS/codex_fix7_adversarial_final.txt`, exit 0. That probe exits successfully when its observations/assertions execute; exit 0 does not mean the observed product behavior is safe. Earlier unrestricted output independently reproduced the same three writes and stopped on the journal acceptance assertion (exit 1).

### R7-2 — LOW — Claimed post-connect regression test never reaches connect

**CONFIRMED.** File: `40_TESTS/test_engine_db.py:154-177` (`test_handle_check_after_connect_closes_and_refuses`).

What happens: MovedWhileOpening.handle_path always reports an outside path. pin_file calls Pinned.verify before sqlite3.connect, so the test refuses during precheck. `opened` stays empty; its loop checking connection closure executes zero times. The test therefore does not test its named post-connect behavior.

What should happen/fix: switch the injected handle answer only after the connect spy has captured a connection; assert exactly one connection was captured, and assert it is closed on refusal. The saved independent probe does exactly that and confirms the current implementation's real post-connect refusal/close path works. This is a coverage issue, not an observed runtime leak. The pin's finally cleanup is also present in Store.open.

Evidence: exact source path above and `post_connect_handle_refused` / `post_connect_connection_closed: True` in the final saved adversarial output.

## D24 Step 2 acceptance regression check

The previous table's limits remain; previously passing exercised behavior did not regress in the successful full suites. Results below are **CONFIRMED** for executed coverage, not unperformed real integrations.

| D24 item | Current result |
|---|---|
| 1 Legacy before/after | PASS with prior limits: unchanged legacy source in this range; current isolated legacy tests pass. Historical paired logs were not regenerated. Real spreadsheet/audio skips remain. |
| 2 No Claude spawn at move | PASS: SpawnSites reads the move commit and checks the original two GUI process sites. |
| 3 Only Claude module afterward | PASS: source inventory below; no additional spawn site introduced. |
| 4 Claude disabled/cap 0/refused/logged/no spawn | PASS: fake runner tests and wrapper ClaudeLane; shipped providers remain disabled/cap 0. |
| 5 Env/guarded root | INCOMPLETE: enumeration and final-file/pre-planted-sidecar gaps fixed, late-sidecar boundary remains R7-1. Legacy source launch still has the disclosed unguarded ROOT/data path. |
| 6 SQLite contract | PASS: WAL/FULL/integrity/version/migration/close. Containment belongs to item 5. |
| 7 One wrapper/one attempt/chain | PASS: config, Chain and injection coverage; no retry added. |
| 8 Class/ancestry/delegation/retrieval | PASS: restrictive inheritance and zero-attempt denials, with public controls. |
| 9 Caps/ancestors/race/in-flight | PASS: eight-thread race/recovery tests; pause refusal rolls back and preserves capacity. Separate-process stress remains outside coverage. |
| 10 Trace/no sensitive raw text | PASS for tested sinks, now including actual WAL/SHM bytes while open. |
| 11 Key fail-closed/every sink | PASS for fake backend and exercised key/prompt sinks, including echoed errors and WAL/SHM. Real Credential Manager remains unverified. Successful answer reflecting a key is not tested. |
| 12 Fake providers/no network | PASS, now including required construction injection. Real HTTP/Claude composition not run. |
| 13 T: snapshot unchanged | PASS for observed state: independent 14-repo and file snapshot comparison below. |
| 14 $0 at load/call | PASS; trusts configured prices, not real provider account billing. |
| 15 Four loads/disabled skipped/five refused | PASS: config and Chain tests. |
| 16 Pause persists/blocks new calls | PASS with atomic admission semantics: key-lookup race and fallback blocked, logged; already admitted attempts may finish. A reservation that commits before pause is the admission boundary. |

## urllib, socket and subprocess inventory in 20_SRC

**CONFIRMED:** Independent `rg -n "urllib|socket|subprocess|Popen|urlopen" 20_SRC` plus call-path review found these executable call sites/references. Imports, exception types, comments and prose are not additional I/O sites.

| File:line | Site |
|---|---|
| `jarvis_engine/openai_compat.py:68` | urllib.request.Request construction |
| `jarvis_engine/openai_compat.py:70` | urllib.request.urlopen, the real HTTPS request |
| `jarvis_engine/openai_compat.py:66,104` | urlsplit validation (urllib.parse; no I/O) |
| `jarvis_engine/config.py:91,148` | urlsplit base-URL validation (urllib.parse; no I/O; two calls on line 148) |
| `jarvis_engine/claude_cli.py:25` | subprocess.run, real Claude runner |
| `jarvis_engine/production.py:15-16` | explicit references wiring the real transport/runner |
| `jarvis_gui/collect.py:401` | subprocess.run for read-only Git queries |
| `jarvis_gui/terminal.py:84,105` | subprocess.Popen captured as injected launcher default; called through self.popen in launch path |
| `jarvis_gui/server.py:110-111` | socket.setsockopt and socketserver.TCPServer.server_bind for local HTTP server |
| `jarvis_gui/server.py:162,180,214` | urlsplit/parse_qs request parsing (urllib.parse; no I/O) |

**CONFIRMED:** No direct socket connection call was added to the engine; socket is used for timeout classification. GUI HTTPServer inherits its socket creation/listen/accept behavior from the standard library. This inventory covers repository call sites, not third-party internals. The production-only assertion is scoped to engine adapter wiring; the existing GUI terminal deliberately has its own launcher default.

## Test results

**CONFIRMED:** Successful complete runs used `PYTHONDONTWRITEBYTECODE=1`, `python -B -m unittest discover -s 40_TESTS -t 40_TESTS`; live additionally set `JARVIS_GUI_LIVE=1`. Exact final result lines:

`70_LOGS/codex_fix7_nonlive.txt`:

```text
Ran 385 tests in 73.975s

OK (skipped=15)
exit=0
```

`70_LOGS/codex_fix7_live.txt`:

```text
Ran 385 tests in 90.560s

OK (skipped=7)
exit=0
```

**CONFIRMED:** 370 non-skipped non-live and 378 live. Both final suites passed; passing tests miss the late-sidecar attack and the post-connect regression-test gap above.

**CONFIRMED:** One initial sandbox non-live run failed: `Ran 385 tests in 57.804s`, `FAILED (failures=19, errors=54, skipped=15)`, exit 1. Preserved as `70_LOGS/codex_fix7_nonlive_sandbox.txt`. Windows short-path expansion fails inside the sandbox and triggers cascading fail-closed refusals; the saved probe reproduced this before connect. The required sandbox-failure retry ran outside the sandbox and passed. No test/code fix was made. The live suite ran once, outside the sandbox; non-live ran once there after this necessary retry.

**CONFIRMED:**

| Additional run | Exact result | Log |
|---|---|---|
| powershell.exe -NoProfile -ExecutionPolicy Bypass -File 40_TESTS/test_setup_dev_venv.ps1 | `RESULT: PASS (39 checks)`, `exit=0` | `codex_fix7_ps51.txt` |
| pwsh -NoProfile -File 40_TESTS/test_setup_dev_venv.ps1 | `RESULT: PASS (39 checks)`, `exit=0` | `codex_fix7_ps7.txt` |
| Saved adversarial/original probe rerun | `successful True`, `exit=0`; includes unsafe observations R7-1 | `codex_fix7_adversarial_final.txt` |
| Independent pause-in-present/capacity | `refused_paused 0`; `resume_capacity_available ok 1`; `exit=0` | `codex_fix7_pause_capacity.txt` |

## Read-only, C: and temp-folder proof

**CONFIRMED:** Saved `codex_fix7_before_live.json` and `codex_fix7_after_live.json` capture all 14 repos' HEAD, porcelain and index mtime in nanoseconds as exact decimal strings. I compared all fields: repos SAME; files SAME; C existence SAME; temp list SAME. The live suite independently produced `gui_alpha_readonly_proof_20261019-103717.txt`.

| Repository | HEAD prefix, identical before/after | Porcelain | Index mtime |
|---|---|---|---|
| 00_SHARED | 14ca238a1a88 | empty/empty | SAME |
| AITOOLS-PROTOCOL | e2e759eceddf | empty/empty | SAME |
| CHESS-COACH | 5854d9b3f26d | empty/empty | SAME |
| CUTROOM | 5fd6c723ca7c | empty/empty | SAME |
| DESKTOP-SORT | 3bc1e569e5c7 | empty/empty | SAME |
| HALLOWELLHOUSE | 2fce20ad3bc4 | empty/empty | SAME |
| JARVIS-ENGINE | 470a6ffe513b | empty/empty | SAME |
| PILOT-WOL | 4d433199b58b | empty/empty | SAME |
| PRACTICE | b118d6155c03 | empty/empty | SAME |
| REAL ESTATE WHOESALE | 19cc2ac80fc4 | empty/empty | SAME |
| RELAY | 3cd436cf74b8 | empty/empty | SAME |
| TECH-RESOURCES | d2100a21aa7b | empty/empty | SAME |
| TEST01 | 277f46fda7fb | empty/empty | SAME |
| WIN-BASELINE | 32295b7ce684 | empty/empty | SAME |

**CONFIRMED:** All 115 recorded project files retain size/mtime and paths, excluding 70_LOGS and Git internals; archive was not traversed. C:\JarvisDev and C:\Jarvis are absent before and after. No new `jx-*` or Jarvis-named temp folder remains: **new leftover count 0; total matching pre-existing count 1**, namely `%TEMP%\jarvis-dbtest-20261017-170514`, unchanged. No old temp folder was deleted by this audit. The builder's historical three-folder cleanup and 35-try assertion are not independently established by these new snapshots.

**CONFIRMED limit:** This proves unchanged observed state, not absence of transient/restored writes, contents of every C: folder, or all activity by other processes. The report is created after the snapshot; its final commit intentionally changes this repo's HEAD/index.

## Saved probe files and rerun commands

**CONFIRMED:** Every new independent probe was saved before execution in `70_LOGS`:

- `codex_fix7_snapshot.py`: `python -B 70_LOGS/codex_fix7_snapshot.py before_live`; after run, `python -B 70_LOGS/codex_fix7_snapshot.py after_live before_live`. Outputs are the corresponding JSON files; comparison prints changed fields.
- `codex_fix7_adversarial.py`: `python -B 70_LOGS/codex_fix7_adversarial.py`. Final output in `codex_fix7_adversarial_final.txt`; earlier sandbox and initial unrestricted outputs retained. It also executes the already-saved builder reconstruction `70_LOGS/fix7_probe_rerun.py` to rerun the original behaviors and Path.read_bytes instrumentation. Preserve that dependency alongside it.
- `codex_fix7_pause_capacity.py`: `python -B 70_LOGS/codex_fix7_pause_capacity.py`. Output in `codex_fix7_pause_capacity.txt`.

**CONFIRMED:** Existing runnable PowerShell test remains `40_TESTS/test_setup_dev_venv.ps1`, unchanged. Its two outputs are saved alongside the probe outputs. The only test fixture removed explicitly was a disposable C: import-scan file; no 40_TESTS source file was created or edited.

## What works and what could not be checked

**CONFIRMED:** Six fixes work within exercised scope. Final DB entry pinning blocks rename/delete in the existing tests; pre-planted final/sidecar links and fake AITOOLS answers refuse before connect. The independent post-connect mismatch closes the actual connection. Pause transactions/fallbacks, volume error reasons/closure, guarded About reads, venv guards, explicit injection, echoed-error sanitization, real WAL/SHM scanning, and unchanged legacy/GUI tests all pass. R7-1 remains despite those passes.

**UNVERIFIED**, with exact settling commands/procedures (not authorization to perform them):

- Privileged file-symlink checks skip on this host. With Developer Mode or suitable privileges: `python -B -m unittest discover -s 40_TESTS -t 40_TESTS -p test_engine_db.py -v` and `python -B -m unittest discover -s 40_TESTS -t 40_TESTS -p test_gui_guard.py -v`; require the symlink tests to execute rather than skip.
- Real venv/pins/workbook are outside this task. When separately authorized: `powershell -NoProfile -ExecutionPolicy Bypass -File .\30_SCRIPTS\setup-dev-venv.ps1`, then `C:\JarvisDev\venv\Scripts\python.exe -B -m unittest discover -s 40_TESTS/legacy -t 40_TESTS -v`; require spreadsheet tests to execute.
- Real Credential Manager is outside scope: separately authorized `powershell -NoProfile -ExecutionPolicy Bypass -File .\30_SCRIPTS\probe-credential-store.ps1`, expect RESULT: PASS.
- Builder's historical before/after executions were not rerun. Settle by replaying its named focused tests against 7fe2b83 and HEAD in separately authorized disposable baseline checkouts; current exact focused command is `python -B -m unittest discover -s 40_TESTS -t 40_TESTS -p test_engine_db.py -v` (substitute each named engine/GUI test module from the status table). Old source comparison supports the behavior difference but does not prove those historical runs happened.
- Actual sidecar redirection to a different physical volume/T: was deliberately not attempted. The same-volume outside-root write is confirmed; no cross-volume damage is claimed. The settling safe command for the demonstrated defect is `python -B 70_LOGS/codex_fix7_adversarial.py`; cross-volume claims require a disposable second-volume fixture and an injected resolver, never an AITOOLS target.
- Real provider/Claude integration and production composition remain unrun by instruction. No test command can prove actual account billing; current provider primary docs, account settings and a separately approved integration test are required before enabling. No integration approval follows from this report.
- Visual browser/clipboard/mobile/reduced-motion behavior and unrelated deferred Step 4 work were not re-audited. A separately authorized browser fixture session at 390px, reduced-motion emulation and clipboard interaction settles the visual checks; full suite covers the existing programmatic checks only.

## One action for CJ

Send this report to Claude Code for a focused S2-1 correction and R7-2 test correction. Expected result: the saved late-sidecar probe leaves every outside target unchanged and refuses unsafe opens, and the post-connect regression test proves one real connection is closed. Send back the new handoff path and commit range for re-audit.
