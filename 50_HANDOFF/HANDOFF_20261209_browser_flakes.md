# HANDOFF 2026-12-09: browser flakes, branch fix/browser-flakes (from release/daily-driver 9a542cb)

Run from PowerShell (Edge from Git Bash exits empty). Evidence in `70_LOGS/flaky/` (added with `git add -f`). Helper: `run_py.ps1 -Out <abs file> -Args2 "<python args>"` runs from 40_TESTS, sets ProgramFiles*, removes ANTHROPIC_BASE_URL, writes UTF-8.

## 1. test_idea_execution_browser: CONFIRMED PRODUCT BUG (not a test race), fixed

**Correction to HANDOFF_20261209_flaky_tests.md.** That note read the failure as "stage captured != researching, item unchanged / save not landed". It is not. In the release log the
traceback caret sits at column 539 (68 wide) = the LAST assertion, `item["stage_history"][0]["to_stage"]` ('captured' != 'researching'). Every earlier assertion (stage, problem, evidence, next_action, links) had passed, so the
save was sent, returned 200 and had landed. Only the stage journal was missing the new entry.

Cause: `Store.open` returns an autocommit connection (`isolation_level=None`), and `idea_execution.update()` ran `UPDATE idea_path` and `INSERT INTO idea_stage_journal` as two separate commits (create() the same). A read between them shows the new
stage and fields with the OLD history. The probe's poll #1 is sent together with the save; in the failing log it is the only poll (one `GET /api/idea-path` logged before the update POST, none after the load group), it matched on next_action at once, and read the gap. Virtual time stands still while the save request is in flight, so the poll
cannot retry; that is why a 4 s delay on the whole update never reproduced it (the gap was not widened). Real impact for CJ: a read (or a crash) between the two commits shows an idea at its new stage with no journal entry; tiny window, but real. Not in a security/privacy/grant/send/delete/release path, so fixed.

Fix (`23b23fc`): `idea_execution._atomic` (BEGIN IMMEDIATE, or SAVEPOINT when the caller already has a transaction, same pattern as `availability.atomic`) around `create` and `update` (`link_search_evidence` nests through the savepoint); new `list_with_history` reads the list and every journal in one snapshot, used by `RuntimeView.idea_execution_view` (before: list then history in separate autocommit reads, so a save in between could show the old stage next to the new history). Re-pin `67c3edd` (registry.json via `30_SCRIPTS/repin_services.py --write`, script not edited).

Test first (`test_idea_execution_atomic.py`, real file-backed Store, a second connection reads at the instant the journal INSERT starts, so the window is hit every time):
- before the fix: 3 failures, incl. `a reader saw stage 'researching' with newest journal entry 'captured'` (`idea_atomic_before_fix.txt`);
- after: 5/5 OK plus the 3 existing `test_idea_execution` tests (`idea_atomic_after_fix.txt`). Cases: update visible together, create visible together, failed journal write rolls the row back, update inside a caller's transaction, list read is one snapshot.

Browser proof (`repro_idea_journal_gap.py 0.6`: the journal INSERT of the update sleeps 0.6 s and the list read is held 0.2 s so poll #1 lands in the gap; mimics the real timing):
- before: `'captured' != 'researching'`, caret col 539 width 68 = the failure in the release log (`repro_idea_journal_gap_before.txt`);
- after, same injection: OK (`repro_idea_journal_gap_after.txt`, `idea_browser_after_fix.txt`).
The ORIGINAL natural occurrence was not reproduced without injection (it needs a few-microsecond window); label: CONFIRMED mechanism + CONFIRMED fix against the injected gap; that it is the only cause of the natural failure is the best fit (same assertion, same single poll, polls=1), not separately proven.

Probe and messages (same commit): the 80-poll fall-through now throws `saved idea not visible after N polls; update response=...` instead of reporting "complete"; every field assertion names its field and carries polls and the whole result (`idea_browser_message_before_fix.txt` shows `... stage_history[0].to_stage (newest journal entry) after the save (polls=1): {...}`). No assertion loosened, no retry, no limit raised (the poll condition is NOT extended to wait for the journal: that would hide this bug).

## 2. test_a109_sphere_browser test_collapsed ('no self-test result'): HYPOTHESIS (this is the known M1), message improved

Evidence (v1138_full_clean_r4d.txt): Edge exit 0 after 1.5 s (normal runs 2.3 to 2.5 s), `/sphere-core.js` never answered by the server (88 other requests were), no `net::ERR` line, then `sphere.js` threw (`reading 'motion'`). That is exactly the "M1" signature (HANDOFF_20261106_v118_fixes.md: "scripts never answered", closed with cause UNVERIFIED; RESUME records a machine-level loopback stall as a hypothesis). Note test_collapsed is not in M1_TESTS (the D90 retry list), only test_collapsed_at_1280 is.

Tried: 3 s delay on the first `/sphere-core.js` request (`repro_slow_script.py`, `repro_sphere_delay_3s.txt`): Edge WAITS (5.2 s run) and the test passes. So a merely slow server does not make this failure; it needs the request to be lost or never read. Listen queue is 64, ThreadingHTTPServer, HTTP/1.0 (one connection per request), so a 60-script burst is not queue-limited. Nothing reproduced; no product code involved found.

Improvement so the next occurrence explains itself (`browser_support.py`, no behaviour change): the Recording handler now counts connections accepted and request lines READ, and `report()` adds `server side: N connections accepted, M request lines read; read but not answered when Edge left: [...]`. That separates "request reached the server and was stuck/unanswered" from "never reached the server" (the settling question). Unit tests in `test_browser_support.py` (2 new). The existing `JARVIS_BROWSER_DIAG=<folder>` also keeps Edge's netlog for a repeat run.

## 3. test_v1128_overlays_browser close_out_rules_at_1280 ('timeout: page ready'): HYPOTHESIS, message improved

Only one occurrence (v1138_full_clean_ab5d7.txt): Edge 2.0 s, probe reached `phase: start`, the 600 x 25 ms (15 s virtual) wait for the page never succeeded. The probe rides inside `/busy.js`, the LAST classic script, so everything before it had run; what was missing is one of `window.UI/JarvisApi/JarvisDrawer`, `#palette-open`, or the `#jarvis-menu-slot` button (built by later/module scripts). Not reproduced. Same class as section 2 (a script/module not delivered, virtual clock ran on) but UNVERIFIED.
Improvement: the wait label is now computed at the timeout: `page ready: missing [...]; page scripts with no completed fetch [...]; readyState ...`. Demonstrated by refusing `/shell.js` (`repro_drop_script.py`, `overlays_message_with_missing_script.txt`): `missing ["window.JarvisApi","window.JarvisDrawer","#jarvis-menu-slot button"] ... readyState complete`. (A 404 counts as a completed fetch; a request that never completes shows in the second list.) Assertion and the 15 s limit are unchanged.

## Product findings to report (not changed)
- Other multi-statement writers on the autocommit store may share the shape of the idea bug (two commits where one is meant). Not audited; a grep for `conn.execute` pairs without BEGIN in the modules that write a row plus a journal is the settling check.
- Idea create/update in the browser also re-renders from `load()` after the save, so nothing else races there.

## Files
`20_SRC/jarvis_engine/idea_execution.py`, `20_SRC/jarvis_gui/runtime.py` (one line), `20_SRC/jarvis_engine/registry.json` (re-pin); `40_TESTS/test_idea_execution_atomic.py` (new), `test_idea_execution_browser.py`, `test_v1128_overlays_browser.py`, `browser_support.py`, `test_browser_support.py`. Nothing in 30_SCRIPTS, installer, gates, 60_AUDIT, C:\Jarvis.

## Run
From 40_TESTS (PowerShell): `python -B -m unittest test_idea_execution_atomic test_idea_execution test_idea_execution_browser test_browser_support test_v1128_overlays_browser test_a109_sphere_browser` (54 OK in 88 s, `harness_after.txt`; test_idea_execution alone must come after another test module because it relies on the path set by it, pre-existing). Focused sets incl. test_runtime_registry/core, universal_search, dashboard_service, backup: 66 OK (+1 import error from running test_idea_execution first, pre-existing). No full suite run on this branch (about 35 min, CJ at the PC).

## 4. Edge exits after 0.14 s with an empty page (research clone symptom): CONFIRMED cause, fixed in the harness

Cause: the inherited environment variable `__COMPAT_LAYER` (an AppCompat shim list; the agent host sets `__COMPAT_LAYER=DetectorsAppHealth`). With it set, headless Edge returns code 0 after ~0.14 s with 0 bytes of DOM, for any page; even the renderer probe reads nothing (`renderer_selected=(none read) FALLBACK`), so every browser test fails. Same command line passes once the variable is removed from the child environment (direct experiment: 0.04 s / 0 bytes inherited vs 1.26 s / 56 bytes without). Windows PowerShell 5.1 drops the variable (`$env:__COMPAT_LAYER` is empty there, and a `powershell -File` started from Git Bash passes); Git Bash and any host that starts the shell or python directly keeps it. That is why "Git Bash fails, PowerShell passes" was seen; the research agent's PowerShell evidently did pass the variable on (a pwsh/host launch path I cannot see from here: UNVERIFIED which). Ruled out: missing ProgramFiles variables (Edge was found, fails the same with them set), clone path length (both clones are the same depth; research tests passed from PowerShell here: 4 OK, `research_ps_with_pf.txt`), profile directory, concurrency (one run, single process).

Fix (`browser_support.py`): `edge_env()` removes `__COMPAT_LAYER` and `_run` starts Edge with it. Nothing else changes; no assertion loosened. Test `test_browser_support.EdgeEnvironment`: unit check of the filter, and a real-Edge run with the variable set in the test process. Before the fix: `edge ran 0.14 s, code 0, 0 bytes of DOM` (`edge_env_before_fix.txt`); after: OK from Git Bash and PowerShell (`edge_env_after_bash.txt`, `edge_env_after_ps.txt`), and a full browser test from Git Bash passes (`bash_browser_after_env_fix.txt`, 31 OK). This SUPERSEDES the "run from PowerShell only" advice in this and the previous handoff for any clone that has this commit. The jx-build-research clone (and the main checkout, so D4 on the installer path) needs this commit merged; I did not touch that clone. If D4 launches the suite from a parent that carries `__COMPAT_LAYER`, the installer-side run would otherwise fail all browser tests.
