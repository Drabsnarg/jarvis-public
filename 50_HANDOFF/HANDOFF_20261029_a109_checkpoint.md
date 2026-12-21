# CHECKPOINT (not a finished handoff): A109, paused mid PART 3 — transfer to Codex

Written 2026-10-29 ~14:35 by Claude Code at CJ's request ("pause implementation and prepare a
transfer to Codex"). Nothing below PART 3 is marked complete. Unfinished work is left in place,
uncommitted, not stashed.

## Task
CJ's request named "fix SP-02-R1". Note: SP-02-R1 was already fixed earlier (e06fa69, re-pin f032926)
and Codex audited it READY (0d104ab). The work in progress in this session is the **A109 run**
(prompt: local AI fixes, small fixes, GUI polish, verification/handoff). This checkpoint covers A109.

## Done and committed (pushed to GitHub, main = e42e6d3)
- **PART 1, A109-01 local AI fixes — 1d67e38.** think:false by default; per-model (Settings) and
  per-agent (Model tab) "Let the model think" with a separate thinking budget (default 4096);
  thinking never shown as the answer, kept out of history/logs unless "Keep the model's thinking" is on;
  plain empty-reply reasons (empty_thinking / empty_reply; call log records bad_response, a cancel as
  abandoned — no DB migration); budgets chat 800 / agents 1024, Local-only agents up to 8192, cloud
  attempts clamped to 4096; keep_alive setting; chat streams local replies with Cancel (one stored
  record, transient engine_state "chat:stream"); routine model for agents; chat turns setting (default
  10) + size limit; last local speed (tokens/s, load) noted; check-ai.ps1 -Run sends think:false and
  prints answer, speed, load time; registry pins re-approved.
  Files: 20_SRC/jarvis_engine/{ollama,openai_compat,wrapper,brain,chat,agents,production}.py,
  registry.json, 20_SRC/jarvis_gui/runtime.py, static/{chat,settings,agent-console}.js,
  30_SCRIPTS/check-ai.ps1, 40_TESTS/test_a109_local_ai.py (new), test_check_ai.py, test_local_lane.py.
- **PART 2 — f7c82eb.** A109-02 installer: a stop (same release installed) prints Found + STOPPED with
  no contradictory plan; PATH wording (new PowerShell window or fully restarted Terminal) in installer
  and docs; app window icon (static/icon.svg, static/jarvis.ico from 30_SCRIPTS/make_jarvis_icon.py,
  /icon.svg and /favicon.ico routes, shortcut IconLocation); page-side window size/place memory
  (UNVERIFIED that Edge honours resizeTo/moveTo); launch-argument regression test
  40_TESTS/test_a109_app_window.py (both shells); pins re-approved.
- **e42e6d3**: RESUME.md progress line "A109 PROGRESS: done PART 1, PART 2; resume at PART 3".

## Tests actually completed (CONFIRMED)
- PART 1 at 1d67e38: full suite from a disposable clone (run-test-suite.ps1 -CopyName a109-part1):
  **1165 tests OK (17 skipped), exit 0** — log 70_LOGS/a109_part1_copy.txt (local, 70_LOGS is untracked).
- PART 2 at f7c82eb: same, -CopyName a109-part2: **1168 tests OK (17 skipped), exit 0** —
  70_LOGS/a109_part2_copy.txt.
- Not yet run: the live mode (-Live) suite for either commit; the final .staging-v1.0.6 / -Live runs.

## PART 3 (GUI polish) — UNFINISHED, uncommitted, in the working tree
Changed: 20_SRC/jarvis_gui/sphere.py (radial fan layout for group members), static/sphere-core.js
(label avoidance vs labels AND node discs with fallback rings, edge curve/bezier, rim range, route
along tree lines, event kinds, frame modes, view cleaning, palette ranking), static/sphere.js
(near-rewrite: opaque shaded bodies, crisp rims, glow starting at the rim, type icons, tapered curved
ribbon edges, path-following particles coloured by event type, hover focus, tooltip with last event,
eased camera, Recenter, double-click empty = reset, view remembered in localStorage, keyboard,
frame budget smooth/low/still/paused, #selftest=1 / #hover= / #pulse= link options),
static/{index.html, sphere.css, theme.css, ui.css, shell.css, ui.js (scrollable tab bar with fades),
agent-console.js (two-column Overview: status, next run, usage meters, activity), chat.js (labelled
"More" menu, local times), controls.js (window.JarvisActions, Health shows 3D drawing mode and last
local AI speed)}, new static/palette.js (Ctrl+K palette, "/" focuses chat), server.py (/palette.js
route), registry.json (pins re-computed for the WORKING TREE only — must be recomputed before any
commit), 40_TESTS/demo_fullrun.py (--chat-sample), new 30_SCRIPTS/take-a109-screens.ps1, new
40_TESTS/test_a109_sphere_browser.py.

Tests on PART 3 (partial, working tree):
- test_a109_sphere_browser.py (headless Edge self-test): 3/3 OK earlier this session — collapsed
  6 labels, expanded 40 nodes / 32 labels, 0 label-label and 0 label-node intersections, particle
  max 0.001 px off the drawn curve, arrives. Run BEFORE the last sphere-core.js change (farther label
  fallback rings), so it must be re-run.
- Sphere/GUI modules (test_sphere*, test_gui_*, test_a109_*, test_holo_about): 392 run, **1 FAIL**:
  test_gui_v02.Escaping.test_no_cdn_and_no_new_launcher — its fixed script list lacks the new
  "/palette.js". KNOWN BROKEN until that list is updated (expected test update, not a code fault).
- Full suite not run on PART 3. No node.js unit tests yet for the new sphere-core functions.

Screenshots (local): 70_LOGS/a109_screens/before/ (9 shots of the committed state) and
70_LOGS/a109_screens/after/ + after_1280/ (PART 3 working tree). Latest look: labels on plates with
no overlaps, badges/chevrons on groups, particle visible mid-edge, light theme OK, agent console fits
at 1280 px. Open item seen: at 1280 px two group labels had no free spot (fallback rings just added,
not yet re-shot).

## What remains
1. PART 3: add "/palette.js" to test_gui_v02's list; re-run the browser self-test and the GUI modules;
   add node tests for the new sphere-core functions; re-shoot after/1280 and check items 1-17;
   re-pin (python -I -B 30_SCRIPTS\repin_services.py --write) right before committing; full suite;
   commit; update the A109 PROGRESS line; push.
2. PART 4: run-test-suite.ps1 -CopyName .staging-v1.0.6 -> 70_LOGS/a109_nonlive.txt and -Live ->
   70_LOGS/a109_live.txt; PowerShell tests in both shells; write 50_HANDOFF/HANDOFF_20261029_a109.md
   (summary, screenshot list, SHAs, CONFIRMED/UNVERIFIED, Needs CJ decision, CJ STEPS AFTER READY,
   AUDIT SCOPE FOR CODEX 0d104ab..HEAD); update RESUME.md; final line "A109 RUN COMPLETE".
- Needs CJ decision (so far): empty replies and cancels are recorded under existing call-log outcomes
  (bad_response / abandoned) to avoid a DB migration; own outcome labels would need migration 14.

## Running background commands
- No test is running. The PART 1 and PART 2 suite runs finished (results above, logs in 70_LOGS).
- **The throwaway demo dashboard is still running**: python -B 40_TESTS\demo_fullrun.py --port 8799
  --chat-sample (pid 41160, http://127.0.0.1:8799/, its own disposable data root under %TEMP%\jx-demo-*,
  path in the scratch helper's demo.out.txt). Stop it with:
  Get-CimInstance Win32_Process -Filter "Name='python.exe'" | ? { $_.CommandLine -like '*demo_fullrun.py*' } | % { Stop-Process -Id $_.ProcessId }
  then delete that jx-demo-* folder. It touches nothing outside its temp folder; C:\Jarvis untouched.

## Git
- Last commit: e42e6d3 (pushed). Branch main.
- Uncommitted: the 15 modified + 3 new files listed under PART 3 (git status). Nothing stashed.
- Deployed v1.0.5, C:\Jarvis and tags were never touched.
