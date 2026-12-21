# HANDOFF 2026-11-16 (night) — v1.1.20 second Apply NOT run: gate G health leg red (live dashboard failed)

Builder: Claude Code (Opus 5.5), under D115 + D115-A1 (CJ 18:26 EST). Docs-only. No code changed
(code diff 6556551..HEAD empty). Staging folder NOT removed, Apply NOT run, nothing sent/granted/scheduled.

## Correction to the 17:35 report and `HANDOFF_20261116_v1120_apply_stopped.md`
Those said live v1.1.19 was healthy after the failed D4. That was a point read at 17:03 (healthz 200,
no failed marks) and it missed a restart loop. CONFIRMED from the live action log (read-only,
`70_LOGS/v1120_dashboard_actionlog.txt`; EST = UTC-5): the live **dashboard** stopped beating at about
16:46:34 EST, was ended as `dashboard_hung` and restarted 6 times (16:48 to 17:18), and at **17:18:21 EST
reached `max_restarts` and is marked failed** (durable; core.py:269 "it stays down until CJ resumes it").
Jarvis emailed CJ alert 11 at 17:19 (Jarvis's own alerting, not a builder send). CJ's 18:26 approval was
given on the stale "healthy" picture.

## Diagnosis (step 1)
| Fact | Evidence | Label |
|---|---|---|
| D4 system_monitor attempts 1-3: Edge timed out 180 s, empty DOM, 107 requests all 200; the last answered request is `POST /api/system-monitor/settings`; the follow-up `GET /api/system-monitor` (the page's `refresh()`) was never answered | `C:\Jarvis\scratch\u4-v1.1.20-20261116-161500\release_tests.txt` 5714-5974 | CONFIRMED |
| Passing 12:46 run: same sequence, then `GET /api/system-monitor` at once, `/fixture-advance` ... to `complete` | `70_LOGS/v1120_r7_full3.txt` 5654+ | CONFIRMED |
| The stall is a request not answered (Edge's virtual time waits on it), not a probe assertion | the two above + `system-monitor.js` save handler | CONFIRMED (read) |
| The live dashboard's own loopback self-check (`http.client` to 127.0.0.1:8765/healthz, no Edge) stopped answering at ~16:46:34, 4 s before D4's first stalled attempt (16:46:38), and kept failing through 17:18; the 17:03-17:30 alone re-runs fell in the same window | action log + `v1120_d4_failed_tests_alone.txt` | CONFIRMED (timing) |
| Loopback was not fully down: D4 answered hundreds of loopback requests at 17:01-17:02 | release_tests.txt timestamps | CONFIRMED |
| At 18:37 the same test passed alone (9.4 s) on the same clone | `%TEMP%\jx-v1120-diag-sm2\run.txt` | CONFIRMED |
| The dashboard has hung before: dashboard_hung on 10-29, 11-06 (also max_restarts), 11-12, 11-13. 11-06 is the day D90 (M1 Edge-stall retry) was made | action log counts | CONFIRMED (counts) |
| One machine-level condition stalls loopback HTTP answers in Python servers (test server and live dashboard alike) for minutes at a time, and the M1 Edge stalls are the same thing | — | HYPOTHESIS |
| Cause of that condition | — | UNKNOWN |

Machine state (`70_LOGS/v1120_machine_state_1840.txt`, `..._state2_1840.txt`): last boot 11-11 19:27; no
CBS/WU reboot pending (PendingFileRenameOperations present); only update today a Defender signature at 13:19
(no Defender scan since 11-12); Edge 157.0.4341.60 unchanged since 11-14, path
`C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe`, no Edge policies; no leftover headless
msedge (only WebView2 of SearchHost/TeamViewer since boot); no listener on the test's ephemeral ports or on
8765/8766 (dashboard failed); TIME_WAIT 6; C: 203 GB free; 453 `jx-*` folders in TEMP; console session;
display 1536x864 logical, 96 DPI; Intel UHD in Code 31 (state since? unknown), NVIDIA OK; clock synced
14:26. TeamViewer: CJ's remote session started 15:15:26 (desktop process, virtual monitor, display on);
Connections_incoming lists it 12:58-16:22 (log time base not checked). Nothing found that starts at 16:46.

## Gate G (step 3)
- Tests: fresh clone of 103d5e8 (clean), each alone x3: system_monitor 3/3 OK (10-12 s), private_access
  3/3 OK (8-9 s), no M1 retry lines. `70_LOGS/v1120_gate_g.txt`. CONFIRMED.
- D90 retry does NOT cover private_access's known "Failed to fetch" mode (settle() retries only a missing
  marker with M1's signature; that failure finds the marker and fails on the loaded page). Code read,
  `40_TESTS/browser_support.py` 50-121, 287-307. So 3/3 was required; it was met.
- **Health leg: RED.** `70_LOGS/v1120_gate_g_health.txt`: current v1.1.19 VERIFIED, ok 42, task Running,
  but healthz null, failed_marks ["dashboard"], doctor "1 problem(s)".
- Gate G also ran with the live dashboard down, so not under D4's normal conditions.

## Why the builder stopped
A failed mark is durable across the installer's stop/switch/start (core.py:268-277), and HEALTHY needs the
dashboard answering. An Apply now would very likely end `HEALTHY: NO` -> P-10 rollback, using up v1.1.20.
Clearing the mark is `control.resume` ("CJ only", actor cj_cli) = a change to CJ's live process: brief
step 2 says STOP and give CJ one action. Exact command from the code (alerts.py:203, cli.py:868-869):
`C:\Jarvis\bin\jarvis.cmd resume --service dashboard`.

## After CJ resumes
Builder: confirm several clean beats, healthz 200, failed_marks [], doctor nothing wrong; re-run gate G on a
fresh clone with the dashboard up; then (D115-A1) reparse check, remove ONLY `.staging-v1.1.20`, STEP10,
`-Apply` once. If the dashboard hangs again after the resume, STOP: that is a live-service defect to report,
not an install step.

## Leftovers (disposable, builder's): `%TEMP%\jx-v1120-d4rerun-2028afda`, `jx-v1120-gateg-7cf4ce08(-diag)`,
`jx-v1120-diag-sm1/2`, tools clones `jx-recovery-tools-*`. Not deleted yet.
