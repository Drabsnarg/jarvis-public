# Handoff: Step 5, the first agent team (website prospecting), fakes only

Date: 2026-10-20/21 (unattended overnight run). Builder: Claude Code (Opus 5.5). Auditor: Codex.
Range for the audit: `9e5d146..HEAD` (D32: one combined audit of S4BR-01 and all of Step 5).
Design: `10_DOCS/STEP5_DESIGN.md`. Decision recorded: D32 in `10_DOCS/OPENJARVIS_PARITY_MAP.md`.

## 1. In plain words

Jarvis now has its first team: a manager and two helpers that look for local businesses with weak websites, build each one a better one-page sample site with screenshots, and write a short draft note. Everything they make waits in a new **Approvals** panel (and on the command line) for you to approve or reject. **Nothing is ever sent, posted or emailed to anyone: there is no sending code at all, and approving only marks an item approved.** Every draft says it is a concept built from the business's public website and has blanks for your postal address and an opt-out line, which you would fill in yourself. The team ships **switched off**, every AI service stays off, and no real web search, page download or browser is wired in: this round ran only on made-up test data. With the team switched on in a 30-minute test run, the three helpers found the 3 weak test sites, built 3 samples and parked them as "waiting for AI" (because AI is off), with no internet use and nothing on T: changed. Pausing the manager (or everything) stops all three helpers on the next tick.

## 2. Components and commits

| Part | What | Commit |
|---|---|---|
| 1 | Design (`10_DOCS/STEP5_DESIGN.md`) and D32 in the parity map | `b811845` |
| 2 | Approval queue: migration 6 (the `approval` log kind; `approval_item`, append-only `approval_history`, `prospect`, `team_work`, `team_ai_use`), `jarvis_engine/approval_queue.py` (states, CJ-only decisions, binding to the exact payload and files, expiry, replay refusal, CAN-SPAM check) | `2651edf` |
| 3 | Site-finder logic: `jarvis_services/prospecting/sources.py` (fixture source, no source), `scoring.py` (explainable weak-site score), `finder.py` (search, dedupe); config section `prospecting`, lane `prospecting` (public, off, cap 0), purpose `sample_copy`; `production.py` stubs that refuse | `8bf29ad` |
| 4 | Sample-maker logic: `prospecting/sample.py` (escaped static page, placeholder renderer, AI step through the wrapper), `pitch.py` (the draft), `jarvis_engine/team.py` (team switch, limits, per-node AI budget, beats, work orders); `production.screenshot_renderer` refuses | `625d49f` |
| 5 | Services and supervision: `jarvis_services/prospecting_manager.py`, `site_finder.py`, `sample_maker.py`, `prospecting/manager.py`, `prospecting/work.py`; core hooks (limits at start, `team.apply` each tick, no team start while off, a CJ resume closes the node's tasks); alert template `team_work_failed`; three registry entries (pinned, autostart off) | `c07a618` |
| 6 | GUI: approvals panel (`static/approvals.js`), routes `/api/approvals`, `/api/approvals/sample` (CSP sandbox), `/api/approvals/shot`, `POST /api/approvals/decide`; team numbers in the network view's Use tab; the Needs-you count | `f166c3c` |
| 7 | CLI: `team status|enable|disable`, `approvals list|approve|reject` | `53cb00d` |
| 8 | End-to-end fake run (`40_TESTS/test_step5_e2e.py`) | `af99b88` |
| 9 | 30-minute soak script `40_TESTS/soak_step5.py`; design wording fix | `7c57d79` |

`registry.json` was re-pinned in every part that changed `jarvis_engine`, `jarvis_gui` or `jarvis_services` (helper `70_LOGS/step5_repin.py`, which re-writes only the hashes; the file round-trips exactly through json).

## 3. D24 Step 5 acceptance

| # | Item | Test | Result |
|---|---|---|---|
| 1 | One end-to-end pitch lands in the queue; killing the service triggers an alert; the builder is unaffected (JUA Phase 4 gate) | `test_step5_e2e.InProcess` (3 flagged, 3 ready, decisions); `test_team_runtime.Failures.test_a_killed_worker_is_restarted_with_one_warn_and_the_rest_runs_on` (real processes: `os.kill` of sample-maker -> exit logged, restart, one WARN `service_restarted`; the acceptance fixture keeps its pid; every file under `20_SRC` byte-identical) | CONFIRMED (suite) |
| 2 | Approving or rejecting a pitch is logged and works from the GUI (JUA Phase 5 gate, part) | `test_gui_approvals.Decide` (real server: token, Host, Origin, JSON; history and action-log rows with actor `cj_gui`); also `test_step5_e2e` (approve in the GUI) | CONFIRMED (suite); seen in a browser: UNVERIFIED |
| 3 | Each approval is bound to the exact action, payload and destination, expires, and cannot be replayed; a lost phone link fails closed | `test_approval_queue.Binding` (changed hash or code, changed sample file -> held, expiry -> held, replay refused, no answer -> expires to held, never forward; approving without a file check refused) | CONFIRMED (suite) |
| 4 | Nothing reaches a person other than CJ without an approval | No sending path exists: `test_approval_queue.NothingOutbound`, `test_step5_e2e.NoSendingCode` (syntax-tree scans), approval under an audit hook refusing sockets and process starts, `test_step5_e2e.InProcess` counts ZERO non-loopback connects, lookups, URL requests and process starts, no alert or delivery rows; the soak (below) | CONFIRMED (suite, soak). Approving sends nothing either |

## 4. Tests and proofs (final code `7c57d79`; this handoff changes only documents)

| Log in 70_LOGS | Result | Exit |
|---|---|---|
| step5_nonlive_1.txt | `Ran 802 tests in 326.382s` / `OK (skipped=16)` | `exit=0` |
| step5_nonlive_2.txt | `Ran 802 tests in 332.984s` / `OK (skipped=16)` | `exit=0` |
| step5_live_1.txt (JARVIS_GUI_LIVE=1) | `Ran 802 tests in 348.567s` / `OK (skipped=7)` | `exit=0` |
| step5_live_2.txt (JARVIS_GUI_LIVE=1) | `Ran 802 tests in 353.620s` / `OK (skipped=7)` | `exit=0` |

- Step 5 added 85 tests (717 -> 802): `test_approval_queue.py` 18, `test_site_finder.py` 14, `test_sample_maker.py` 16, `test_team_manager.py` 12, `test_team_runtime.py` 7, `test_gui_approvals.py` 10, `test_team_cli.py` 5, `test_step5_e2e.py` 3. Four existing tests were updated because they list shipped things exactly: `test_alerts_model` (the v4->v5 migration check now stops at v5), `test_runtime_registry` (the shipped services), `test_gui_v02` (the page's scripts), and `test_site_finder`'s own production check.
- PowerShell in each suite run, Windows PowerShell 5.1 and PowerShell 7: backup 30, deploy 40, deploy recovery 26, alert secrets 43, task definitions 20 checks, all `RESULT: PASS`. Venv guard: `RESULT: PASS (39 checks)`, exit 0, in both (`step5_venv_powershell.txt`, `step5_venv_pwsh.txt`).
- Legacy subset 3x: `Ran 22 tests`, `OK (skipped=5)`, isolation `RESULT: IDENTICAL`, exit 0 each (`step5_legacy_x3.txt`).
- CLI stress: `RESULT: NO FAILURE IN 200 ROUNDS`, exit 0 (`step5_stress.txt`).
- 30-minute soak with the team ON (00:21-00:52, `step5_soak.txt`, exit 0): the committed registry with only the team's test arguments changed (fixture source, placeholder renderer, one area and category; model lane off). Registry problems none; watcher runs 6; prospects 3 flagged, 1 fine, 1 not answering; queue 3 waiting for AI, 0 approved; AI steps refused by the nodes' own budget 3, provider attempts 0; spy channels email 0, push 0 (nothing sent); delivery rows 0; unexpected exits none; 120 TCP-table samples of the watcher and the three team processes; non-loopback network attempts core 0, services 0; 14 repos and 109,542 files compared, changed none; `RESULT: IDENTICAL, NO NETWORK`.
- Proofs (`step5_proof.txt`, exit 0, from read-only snapshots before, prelive, postlive and aftersoak): the other 13 repos identical through the window AND identical to the end of the previous round (`s4br_snap_aftersoak.json`); this project's 267 files (names, sizes, write times; .git and 70_LOGS excluded) unchanged through the window; HEAD `7c57d79` throughout; `C:\Jarvis`, `C:\JarvisDev`, `C:\JarvisBackup` absent; no Jarvis scheduled task (`schtasks JarvisEngine: not installed`); no new jx-* folder; no python process left. `PROOF RESULT: IDENTICAL AND NO LEFTOVERS`.
- Zero real network: the soak's audit hook and TCP table (0 non-loopback), the tests' audit hooks (`forbid_network_and_spawn`, `only_launcher_spawns`, the end-to-end test's outbound counter: 0), and the team code imports no network module (syntax-tree test). Git fetch/pull/push were the only network use.
- Every part was committed only after a full-suite run passed (`step5_p2_full.txt` .. `step5_p8_full.txt`).

## 5. CONFIRMED vs UNVERIFIED

- **CONFIRMED** (run and seen): everything in sections 3 and 4.
- **UNVERIFIED:**
  - The approvals panel, the sandboxed sample frame and the screenshots as seen in a real browser (the JS was syntax-checked with `node --check` and read by tests; no browser was launched, by the brief). Settle: the demo in Chrome.
  - Real web search, real page fetch and real screenshots: not built (stubs in `production.py` refuse). Settle: CJ's choices below, then a later round.
  - A real model writing the intro: only a fake provider through the real wrapper was used. Settle: CJ enables a provider and marks the root and team public.
  - Whether a real business page parses as the fixture pages did (the scoring was tested on fixture HTML only).

## 6. Known issues and limitations

- **The services have the whole guarded DB** (as every service since Step 3, D27). The rule that only CJ decides is enforced in code (actor checks), by a DB trigger (approved/rejected need `decided_by` cj_cli or cj_gui) and by a syntax-tree test (no service calls `decide` or names a CJ actor); a service rewriting rows with raw SQL is out of scope (D27).
- **With the shipped caps (0), the AI step is refused by the node's own budget** (action-log `refuse ai_cap`) before the wrapper; with a cap set but no provider wired in the services, the wrapper refuses it (call-log rows). Either way the item waits for AI and the manager re-orders it every `ai_retry_min` (60 min) forever, one refusal per try. Setting `prospecting.ai_step` to false sends items to review with the template text.
- **Hung detection** covers the two workers (beats); a hung manager is seen only as a live process (as every service).
- **Restart asks** are DB rows any team service could write for a teammate; the core accepts them only for the two workers, only fresh (120 s) and only if running.
- **Fail closed on odd names:** a business whose name or page text contains markup-like text (for example `src=` or `onload=`) is refused (`unsafe_page`), even though the page escapes it; repeated, that ends in one WARN and a suggested fix.
- **Dedupe is forever:** a site seen once (weak, fine or unreachable) is never looked at again.
- **The fixture source and the placeholder renderer are shipped code**, selectable only by registry arguments (`--source fixture:<file>`, `--renderer placeholder`); the committed registry names `none` for both.
- **A CJ resume now closes that node's open suggested-fix tasks** (before: only when a failed node was resumed). Small behaviour change in the core for the team's tasks.
- The panel reloads every 30 s; an open sample frame reloads with it.
- `team_ai_use` counts by local date, as the wrapper's caps do.
- Open issues in RESUME are otherwise unchanged.

## 7. Needs CJ decision

1. **D31 defaults** (from the S4BR handoff): 4 outbound connections at once, a warning after 5 minutes stuck (plus 10 s name-lookup limit, digest retry every 2 minutes, heartbeat not queued). Confirm or change.
2. **Screenshot renderer.** Options: (a) Microsoft Edge headless (`msedge --headless --screenshot`) run only through the registry launcher as a pinned tool, with no network access for the page (it is a local file with no outside resources); (b) no screenshots, the card shows the sandboxed page only (as shipped); (c) another tool. Builder's recommendation: (a), behind its own approval, after a test on the PC; until then (b).
3. **Search source and page fetch.** Which web search (an API with a $0 tier, its terms and key) and whether Jarvis may download each found business's public home page for scoring. Both reach the internet, so each is its own grant (D21). Shipped: none.
4. **Target area and categories** (config `prospecting.areas` and `categories`, empty now: nothing is searched).
5. **Data class and AI budget for the team.** The team's lane is public, but the root agent and the team's entries are sensitive (safe default), so only Claude could serve it, and Claude is off. To use the free services: mark the root and the team public and give the lane, the providers and the team non-zero caps.
6. **AI step on or off** while AI is off: shipped `ai_step: true` (everything waits for AI). `false` puts template-only samples in front of you now.
7. **Builder defaults:** review within 7 days (then set aside), one search per area and category per day, up to 10 results each, weak at a score of 3, slow at 3 s, a copyright 3+ years old counts, a worker silent 10 minutes is restarted, a job is given up after 3 tries.
8. **The draft's wording** and the placeholders (`[YOUR NAME]`, `[YOUR PHYSICAL POSTAL ADDRESS ...]`, `[OPT-OUT LINE ...]`, `[LINK TO THE SAMPLE ...]`, `[ATTACH THE SCREENSHOTS ...]`). Sending stays unbuilt; any send step later is its own decision and round.
9. When to switch the team on (`team enable`): only after v1 is live and items 2-5 are settled.
10. Still open from `50_HANDOFF/HANDOFF_20261020_s4b.md` "Needs CJ decision" 2-6.

## 8. AUDIT SCOPE FOR CODEX

Range `9e5d146..HEAD`, two parts:
- **Part A = S4BR-01** (bounded outbound workers, D31), exactly as `50_HANDOFF/HANDOFF_20261020_s4br.md` "AUDIT SCOPE FOR CODEX" describes (commits `466c5d1`, `b4bf62c`, `13bb0b4`), plus S4B-03 completion.
- **Part B = Step 5** (commits `b811845`..`7c57d79` and this handoff): the approval queue (states, binding, expiry, replay, CJ-only decisions, the DB triggers, the history); D21 enforcement (no sending path; approving triggers nothing); the team services through the fixed launcher only (no new launch site; `20_SRC/jarvis_engine/launcher.py` unchanged); inheritance and caps (effective limits written by the core, the per-node AI budget, pause of the manager stopping the workers); the GUI routes (token, Host, Origin; the sample served only with the sandbox CSP and only if its hash still matches; every text with `textContent`); the CLI; the injected transports (fixture source, placeholder renderer) and the refusing `production.py` stubs; the tests and the soak.
- A plain **READY** clears v1 go-live (Steps 1-4 and the S4BR fix) with **Step 5 shipped DISABLED**: the team's autostart off (`team:prospecting` absent = off), every provider off with cap 0, no search source, no renderer. Then CJ follows the go-live checklist (`HANDOFF_20261020_s4br.md`, checks (a)-(g)).

## 9. Session record (standing rule)

All runs were on this PC from `T:\010_AITOOLS\JARVIS-ENGINE`, writing to `70_LOGS` (git-ignored) and `%TEMP%\jx-*` fixtures removed by the tests. Two leftovers I made were removed with the suite's own `remove_fixture` and are recorded in `70_LOGS/step5_session_record.txt`: `jx-cmd-lnqcnbbo` (a full run I stopped to re-pin) and `jx-engine-ala7c_0d` (the first run of the end-to-end test, before its connection was closed earlier). `jx-demo-kggdj8i5` pre-dates this session and was left untouched. `node --check` (local, no network) was used once to syntax-check the three GUI scripts. Network: git fetch/pull/push only; tests used 127.0.0.1 only. No browser, no real web request, no provider call, no key, no Credential Manager write, no scheduled-task change, no `30_SCRIPTS` file run for real, no `C:\Jarvis`, `C:\JarvisDev` or `C:\JarvisBackup`.
