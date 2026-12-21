# HANDOFF 2026-11-12 — v1.1.18 daytime candidate: Full failures fixed except one; NOT installed

Builder: Claude Code (D35 outage takeover from Codex). Auditor: Codex.
Status: **NOT QUALIFIED, NOT INSTALLED.** Installed system unchanged (v1.1.18 from fe30a54, unqualified D93 install).

## What happened
1. Codex's clean-clone D92 Full run on candidate dfbb554 had COMPLETED (not orphaned):
   1755 tests, **12 failures**, 18 skipped, exit 1, 1591 s. Log `70_LOGS/daytime_20261112_full_dfbb554.txt`
   (clone `%TEMP%\jarvis-suite-copy\daytime-dfbb554-full`, removed by cleanup). [CONFIRMED]
2. Each failure rerun alone 3x; attribution run on a `git archive fe30a54` export. [CONFIRMED]
3. 11 failures fixed in **f61fe71833f0ac40445deee2223164c802ceab0f** (pushed; origin = HEAD). [CONFIRMED]
4. Clean-clone Full on f61fe71: **1755 tests, 1 failure, 18 skipped**, exit 1, 1108 s.
   Log `70_LOGS/daytime_20261112_full_f61fe71.txt`. [CONFIRMED]
5. The remaining failure is **pre-existing in installed v1.1.18** and needs a CJ decision (below).

## Failures and fixes
| Test | Class | Cause | Fix in f61fe71 |
|---|---|---|---|
| test_gui_v02 no_cdn (also the a106 staging-copy inner run) | test expectation | new local `/research-desk.js` | added to exact script list |
| test_gui_ui_round same_origin | product | `https://` in two Research Desk placeholders | scheme dropped |
| test_gui_ui_round + test_sphere_controls rule 11 | product | visible word "JSON" (index.html) | sentence reworded |
| test_gui_ui_round sphere front | test expectation | Settings fold titles renamed (readability work) | new titles, plus Appearance / Privacy |
| test_sphere_controls drawers | test expectation | new `research` drawer + shell.js route | `research` added |
| test_worker_management_browser | test expectation | Settings wording renamed | new strings (same checks) |
| test_system_monitor_browser | **product regression** (04ecd3d) | settings.js always put private-access setup in the drawer host, so the manager "AI & model" dialog lost it | route by target box (settings.js:303) |
| test_step2_gates network | false positive | the English word "requests" in a docstring and a message | product text reworded; gate unchanged |
| registry pins | consequence | .py edits change service tree pins | 7 services repinned with `registry.tree_pin`; 5 unpinned job entries untouched |
| test_private_access_browser | intermittent | `Failed to fetch` POST /api/chat, multi-test runs only | none; passed 3/3 alone and in the f61fe71 Full |
| **test_step2_gates imports** | **product, pre-existing** | `20_SRC/jarvis_engine/chat.py:464` `/brief` imports `jarvis_gui.runtime.RuntimeView` inside the engine process (since 1536a18; in installed fe30a54) | **NOT FIXED** |

Fails on fe30a54 too: both step2 gates [CONFIRMED]. The 6 GUI failures and system_monitor pass on fe30a54 [CONFIRMED].

## Why the import gate was not fixed
`RuntimeView.situation()` pulls 12 GUI read-model methods; Core runs in the engine process
(`cli.py:839`) and every entry point is inside `jarvis_engine`, so there is no injection point outside
the boundary. The honest fix moves the Situation read model into `jarvis_engine` with the GUI delegating
(touches Situation, Daily Brief, Calendar, Gmail read paths). Allowlisting the import would weaken a gate
whose docstring says no GUI exception is needed. Neither is a takeover-run change. [Lead decision]

## Files touched (f61fe71)
20_SRC/jarvis_gui/static/settings.js, 20_SRC/jarvis_gui/static/index.html,
20_SRC/jarvis_engine/google_calendar.py, 20_SRC/jarvis_engine/brain_providers.py,
20_SRC/jarvis_engine/registry.json, 40_TESTS/test_gui_v02.py, 40_TESTS/test_gui_ui_round.py,
40_TESTS/test_sphere_controls.py, 40_TESTS/test_worker_management_browser.py

## How to test
- Full: `powershell -NoProfile -ExecutionPolicy Bypass -Command "[System.Diagnostics.Process]::GetCurrentProcess().PriorityClass='BelowNormal'; & '.\30_SCRIPTS\run-test-suite.ps1' -Log 70_LOGS\<name>.txt -CopyName <name>; exit (Get-Variable LASTEXITCODE -ValueOnly)"`
- Single test: `python -B -m unittest <module.Class.test>` with `40_TESTS` on PYTHONPATH and a throwaway JARVIS_HOME.

## CONFIRMED vs UNVERIFIED
- CONFIRMED: the counts above; 9 fixed tests 3/3 alone; 40 affected modules OK except step2_gates;
  installed v1.1.18 healthz 200 `{"ok": true}`, dashboard 200, `jarvis.cmd doctor` "nothing wrong",
  last good backup 2026-11-12 07:00 UTC.
- UNVERIFIED: f61fe71 has no independent audit. No installer dry run, tag, backup or rollback drill was run
  (gate not reached). The settings.js routing was checked by browser tests only, not by eye.

## Known issues
- Release blocker: engine→GUI import (above). It is also present in installed v1.1.18.
- 10_DOCS/RELEASE_v118_INSTALL_RUNBOOK.md is the **v1.1.8** runbook; no v1.1.18 runbook,
  rollback playbook or failed-Apply playbook exists yet.
- D86 resident-model digest pinning remains deferred (CJ).

## Codex audit request (diff-only)
TOOL: Codex. MODEL: Codex default (non-Claude). EFFORT: medium.
Audit `git diff dfbb554 f61fe71` only. Answer:
1. settings.js:303 routing is correct for drawer `connections()`, re-render `connections(box)` and manager
   `JarvisConnectionsPanel(connectionBox)`. No double render and no wrong surface.
2. Each test edit tracks an intended 04ecd3d change and keeps its assertion. No gate weakened.
3. Rewording two product strings instead of narrowing the `\brequests\b` gate: acceptable?
4. The registry.json pins equal `registry.tree_pin` on a clean f61fe71 clone (verify reports 0 changed),
   and the job entries are unpinned as before.
5. Record the open step2 import finding with your severity. Do not mark it fixed.
Write `60_AUDIT/AUDIT_20261112_f61fe71_full_fixes.md`: audited HEAD SHA, then a **Verdict** whose first
bold word is exactly READY or NOT READY.
