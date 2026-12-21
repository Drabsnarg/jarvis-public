# HANDOFF 2026-12-09: flaky tests (RESUME D160 item 2), branch fix/flaky-tests

Only test files changed; 20_SRC untouched (no re-pin needed). Evidence in `70_LOGS/flaky/`. Browser tests must be run from
PowerShell on this PC: from Git Bash Edge exits at 0.14 s with an empty DOM (every browser test fails), so a Bash run proves nothing there.

## Per test

| Test | Cause | Label | Fix |
|---|---|---|---|
| test_system_monitor ...shared_provider (calls 1 != 0) | `GuiServer.serve_forever` starts the `jarvis-notification-sync` thread, which takes ONE startup sample from the shared provider ~80 ms after start; the test asserted 0 after four fast refused requests. Also the provider's 5 s wall-clock refresh made the later `== 1` depend on how long the test took (the test runs 4.5 s). | CONFIRMED | Test waits for the startup sample (real condition), asserts the 4 refused requests add none, uses a fixed provider clock. Before: injected 0.15 s per HTTP request -> `1 != 0` (repro_before_system_monitor.txt). After: same injection passes; 10/10 runs; 10/10 in a combined load order under 12 CPU burners. |
| test_v1128_partb QueueWait ...time_it_waited (406 < 480) | The busy-model hold (0.6 s) was timed from `t.start()`, but `wrapper.call` does work (model lookup, store opens) BEFORE it starts waiting. Pre-wait work of 0.3 s gives exactly the logged 406 ms. Not a load race on the product; a clock-origin error in the test. | CONFIRMED | The hold now starts when the chat call's first reserve is refused `local_busy` (observed by wrapping `caps.reserve`), then lasts HOLD_S. Assertions unchanged. Before (0.3 s injected pre-wait work): `406 not >= 480.0`. After: passes with the same injection; 10/10 runs; 10/10 in the combined order under load. |
| test_v1132_chat_speed ...within_half_a_second (0.936 s) | Two things measured: (a) the server's startup refresh pass (monitor settings 0.63 s + notification feed + weekly brief = ~0.8 s, 1.1 s under load) overlaps the first requests; (b) plain CPU saturation. Under 20 spinning processes the old test failed 5/5 (0.52 to 0.998 s; 0.935 reproduced). | PARTIAL: (a) CONFIRMED as a timeline (probe_chat_timeline.py); that the fix removes the failure is HYPOTHESIS | Test waits for the startup pass's last step before measuring (limit 0.5 s unchanged). Under saturation it still fails (1.0 to 1.1 s, 4 of 10): a CPU-starved machine breaks a 0.5 s budget; I did not touch the limit. A/B at 12 burners showed no failure in either version, so the improvement is not proven. |
| test_command_palette ...persists_favorites (409) | The route turns OSError/sqlite3/DataRootRefused/DbRefused into 409 "Palette settings are unavailable". Suspect: first store open by the test request colliding with the same thread's first open (`Store.open` retries only 3 times, 10-20 ms, for -wal/-shm sidecar names). | HYPOTHESIS: not reproduced (40 runs under 20 burners, cause-capturing probe: 0 failures; 2-thread open race, 80 opens: 0 errors) | none |
| test_idea_execution_browser (stage captured != researching) | Probe polls for the saved item at most 80 x 25 ms and then reports "complete" whether the save landed or not; the failure shape (item unchanged) fits a save that had not finished. But a 4 s server-side delay on the update did NOT reproduce it (passes), so that is not demonstrated. | HYPOTHESIS | none. Settling test: capture `window.ideaUpdateResponse` (the probe already stores it) in the failure message and run with JARVIS_BROWSER_DIAG. |
| test_a109_sphere_browser test_collapsed (no self-test result) | The failure report shows Edge returned after 1.5 s with `/sphere-core.js` named in the DOM but never answered by the server (88 requests answered), i.e. the DOM was dumped before the page finished loading; script errors followed. Harness/Edge virtual-time behaviour; no server leak found. | HYPOTHESIS | none |
| test_v1128_overlays_browser close_out_rules_at_1280 ('timeout: page ready') | Page never became ready inside the probe's wait; only the one log (ab5d7). Same class as above. | HYPOTHESIS | none |
| test_v1132_page_speed_browser (cold 650 to 2000 ms) | See below. Not explained. | HYPOTHESIS (cause unknown) | none |

## Lead 1 (isolation)
`leak_runner.py` logs live non-main threads after every test. It ran 164 non-browser tests (alphabetical module order) and then
stopped without a summary (stdout went to /dev/null; cause unknown), so this is UNVERIFIED for the suite as a whole. In those 164 tests the only
carry-over was one `serve_forever` thread visible during 5 `test_a107_wording.CertificateCategory` tests. The two real shared-state causes found are
both inside one test: the server's own startup thread (system_monitor, chat_speed) and a wrong clock origin (QueueWait).

## Lead 2 (page speed / dataroot): measured, and it does NOT explain the variance
- `lp_bench_now.txt`: GetLongPathNameW costs 0.59 to 0.66 ms under `AppData\Local\Temp` (4,561 entries there, 1,672 `jx-*` leftovers),
  0.04 to 0.07 ms on C:\Windows and C:\Users, 0.003 to 0.017 ms on T:. lstat is 0.011 to 0.02 ms everywhere.
- `longpath_calls.txt` (seeded store, one request, real `longpath` and `lstat` instrumented): /api/notifications 32 longpath + 206 lstat;
  /api/agents/list 98 + 603; /api/situation 164 + 1,043 (first 196 + 1,249). Cost with the data root under Temp: 24 / 69 / 118 ms in longpath,
  13 / 35 / 64 ms in lstat; on T: 2 / 7 / 10 ms and 3 / 9 / 14 ms. So the product does hundreds of path checks per request and that is
  ~10x dearer under AppData (about 0.2 s of a 0.25 s /api/situation), CONFIRMED as a cost.
- But as the cause of the page-speed failures it is refuted by an A/B on the same checkout: run 1 (TEMP in AppData) failed 7 subtests, cold shell 2.0 to 5.2 s from the
  4th page on (0.3 to 0.4 s before); run 2 (TEMP moved to T:) passed at ~0.75 s; run 3 (TEMP in AppData again) PASSED at ~0.65 s. So the same location
  both fails and passes. The slow stretch is a persistent step change during one run (about 1.6 s extra per cold load, constant ~2 s shell), not
  a per-call cost; its cause is UNVERIFIED (outside the test process: Edge profile creation, Defender, other load; CJ was using the PC). Settling test: repeat
  the run with a system-wide trace (process CPU/disk per 10 s) and see what is busy when the step starts.
- Telemetry is not involved: the test server has no collector (`TelemetryProvider()` default None).

## Proposed product change (NOT implemented; dataroot.py is the security guard)
`dataroot.check()/check_entries()/pin_file()` re-run `longpath` + `realpath` + `lstat` over the whole prefix chain on every call, and a request
makes 30 to 200 calls. Options for a separate reviewed change: (1) cut the number of calls per request (open the store once per request instead of per helper,
and pass the already checked `pin`), which keeps every check; (2) only if the audit agrees, memoise `longpath` of the data-root prefix for the life of a pinned
handle. Not (2) blindly: a cached result can survive a link swap between check and use, which is exactly what the guard exists to catch. Related product note:
a concurrent first store open can end as a 409 ("unavailable") because `Store.open` retries only 3 times for transient sidecar names; unproven (see command_palette).

## How to run
From `40_TESTS` with ProgramFiles / ProgramFiles(x86) / ProgramW6432 set and ANTHROPIC_BASE_URL unset:
`python -B -m unittest test_system_monitor test_v1128_partb.QueueWait test_v1132_chat_speed`. Injection repros: `70_LOGS/flaky/repro_inject.py slow_http|slow_prequeue <test id>`.

## Not done / UNVERIFIED
command_palette, idea_execution, sphere collapsed, overlays 1280, page speed: no root cause proven, nothing changed. chat_speed fix unproven under saturation. No full-suite run on this branch (about 40 min; not done).

## Builder review
- The `test_v1132_chat_speed.py` change is taken out. It moved the measurement to after the startup pass that slows the reply, so it changed what the test proves, and it still failed under load. The slow first reply during that pass (about 0.5 to 1.0 s) stays an open PRODUCT finding.
