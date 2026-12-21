# Supervised manager — stage A and first stage B slice

Date: 2026-10-30. **BUILDER: Codex, explicitly authorized by CJ in this conversation while Claude is unavailable.** This is not an independent audit or a READY declaration. Review range starts at `0d57a41`; stage A is `3196ed8`. The final tested implementation SHA and clean-copy results are recorded in RESUME's manager verification section.

## What CJ can use in the source implementation

**CONFIRMED** by workflow, HTTP and headless Edge tests:

- Double-click Prospecting manager, Site finder or Sample maker on the sphere, or open the same node from the Board/Agents tab. The shared console explains purpose, inputs, outputs, fixed rules, permissions, actual settings, current orders and history. It distinguishes a fixed workflow from the optional AI copy step.
- Each worker has durable pause/resume controls using the existing runtime API. The manager also has the existing team on/off switch. Queued work stays when paused/off. Enabling the team does not wire missing integrations.
- The manager's areas/categories/search interval and the finder's per-search limit/score/speed thresholds are editable and versioned. Future passes/searches consume these settings. Existing search orders retain their captured area/category arguments.
- The sample maker's optional AI introduction has editable guidance/examples and an AI-step switch. The real `ai_intro` path passes the saved text as system guidance, with fixed factual/plain-text constraints; the call logs its instruction revision. Saved guidance is tagged sensitive, so editing it does not grant free-cloud sharing. Model, provider, data and spending limits remain inherited. Returned copy still passes the existing plain-text check and escaped template pipeline.
- Worker saves require the reviewed revision. Two concurrent editors produce one success and one stale refusal. Save, history and action log share one SQLite transaction; a log failure rolls back all changes. Restoring copies an old version into a new revision; prior revisions remain. Unknown fields, tools/providers/caps, non-CJ actors, invalid values and recognized secret patterns are refused. No-change saves create no version.
- Current/queued orders appear ahead of old history, up to 100 entries, filtered by worker (the manager sees its whole team). State/attempts/result are real recorded values, not invented percentage progress.
- Custom agents now display their actual next-run system instructions, including goals/examples/knowledge/feedback/grants; knowledge notes can be expanded and read. A fake-provider run's actual system prompt is checked against this display. Existing source editors remain in their respective tabs.
- The sphere Agents group offers New agent. Creation shows the proposed purpose/instructions/default limits and AI-grant choice before writing anything. A full-page browser test verifies no agent before confirmation, the confirmed agent and only `use_ai` afterward, and global local AI still off. Existing Chat draft creation remains; guided missing-requirement collection is not newly implemented.

**Not deployed:** no installed C:\Jarvis tree was accessed or changed. These statements describe the committed source implementation and disposable tests, not the app currently installed on CJ's computer.

## Decisions and capability reconciliation

RESUME records CJ's answers with explicit attribution, preserving existing IDs and history. D50 is now explicitly confirmed by CJ; D51–D64 record the new direction. Historical tables retain their earlier evidence but no longer ask CJ to answer superseded choices. Policy approval, requested functions, verified implementation and unconfigured/deferred work are separate.

The approved changes include available chat/agent lanes with global local AI off, confirmed-agent AI grants, HTTPS default, broader ordinary read-only project access subject to guards/data boundaries, useful notifications, shared colors/fonts, the new quiet/digest policy, retained operating defaults, local benchmark authorization, supervised pilot scope and explicit approval/remote/account boundaries. **Recording a policy does not implement it.** In particular this slice does not widen filesystem grants, change quiet hours/notification delivery, grant delegation, launch project tools, or enable cloud accounts.

README, About fallback and RESUME now describe the sphere manager direction and distinguish working capabilities from requested work. The About wording remains a draft; only this project's JSON entry changed. [Capability map](../10_DOCS/MANAGER_CAPABILITIES_20261030.md) records the inspected paths and remaining gaps.

## Implementation and compatibility

`20_SRC/jarvis_engine/worker_config.py` owns the built-in worker metadata, bounded editable fields and versions. Namespaced `engine_state` rows hold `worker_config:<node>:<revision>` and its active pointer. Revisions are append-only through this application API (not a new SQL tamper-proof store). A hostile same-user database editor remains outside the existing D27 boundary. Version zero uses config-file defaults; a saved revision captures the worker's complete editable field set. No migration or new dependency is required. Older code ignores these keys; reverting code would stop consuming overrides, not erase them.

Manager `plan_searches`, finder `run_search`, and sample `build` read configuration at safe work boundaries. The AI introduction reads its guidance immediately before its call. Editing does not interrupt/rewrite already-running work. Fixed safety rules/templates/outreach placeholders and inherited budgets cannot be changed through this editor. The guidance is not code, a skill activation or a grant.

`GET /api/workers/detail?node=...` and `POST /api/workers` use RuntimeView and the existing server Host/Origin/token/body checks. The server remains loopback-only. `worker-console.js` renders with DOM text/value operations. Existing custom-agent, Board and sphere state paths remain shared. Removed the old name-only prospect manager console. Service pins were regenerated and read-only pin checks passed.

Two existing tests were updated without reducing their behavioral checks: the old agent-console source assertion now reflects worker controls moving to their own module (real worker API/browser coverage added), and JS parse coverage includes the new module. `test_gui_runtime` now injects its disposable fixture's actual drive letter instead of claiming every fixture lives on C:; project-count/mount/graph assertions are retained.

## Verification and preserved failures

All scratch output and disposable fixtures live under `70_LOGS`; process-local TEMP/TMP point there. Test providers/key backends are fake; browser/HTTP fixtures use random loopback ports and disposable browser profiles. No real send, browser search, cloud provider, credential store or account setup was exercised.

- **CONFIRMED:** `70_LOGS/manager_b_focused164.txt`: **164 tests, OK, 48.351 s**, exit 0, including 17 new worker/custom-instruction/browser tests plus existing agents, Chat, team planning, finder/sample, controls, A109E, GUI runtime/approvals, registry, About and outbound-inventory checks. Node parse checks include `worker-console.js`.
- **CONFIRMED:** SQLite re-open persistence, restore history, simultaneous editors, stale/replay saves, non-CJ/authority-field refusal, invalid/secret input, rollback on logging failure, actual manager/finder/sample consumption, AI-step-off safe private draft, exact next-run custom system prompt, HTTP CSRF/Host/Origin guards and pause persistence.
- **CONFIRMED:** headless Edge edits through the real worker HTTP API, re-reads SQLite state, checks history and verifies an HTML/event payload remains text. Full-page test exercises the same `JarvisOverlay.open` used by sphere double-click and Board, reviewed agent creation, grants/global-switch isolation and worker routing. It does not simulate a mouse raycast; existing sphere interaction tests cover that code separately.
- Preserved broader initial run `manager_focused.txt`: **140 tests, 9 failures, 1 error**, 199.295 s. Failures concern real team/dashboard subprocess starts/restarts on T:-based fixtures, not silently excluded from a claimed passing full suite. **CONFIRMED:** `manager_process_guard_probe.txt` directly launches the real site-finder against a project-local disposable root: exit 2, `DataRootRefused`, no home created. **STRONGLY INDICATED:** the existing production prohibition on an AITOOLS runtime root explains these process failures. Passing them with C:-based fixtures is not established here.
- Preserved expanded initial run `manager_focused_final.txt`: **164 tests, 1 failure** (GUI watcher project count 0 instead of 2). Its fixture injected letter C while its actual root was on T. Correcting the injected letter, preserving all assertions, passes all 9 module tests (`manager_gui_runtime_final.txt`) and the final 164-test selection.
- `manager_browser.txt` preserves one transient HTTP 409 during the first full-page creation test. Exact original low-level cause is **UNVERIFIED**: the API returned a refusal and the fixture was cleaned up. The same test then passed standalone, three repeated fresh fixtures (`manager_creation_repeats.txt`) and the final selection, without changing production creation behavior. Diagnostic capture now includes chained server exceptions if it recurs. Settle with repeated cold-start full-page creation, retaining the first refusal's chained exception and filesystem/SQLite state; do not call the cause fixed or auto-retry uncertain writes.
- Early new tests exposed two test-assumption errors: a permitted search-term string was incorrectly treated as a filesystem path; JSON history presentation escapes quotes, so history verification now parses the displayed JSON and compares exact original text. Failed outputs remain in `manager_worker_tests.txt` / `manager_worker_all.txt`; production protections were not relaxed.
- **CONFIRMED:** official full clean-copy runner attempted with project-local TEMP: `manager_full_copy_refusal.txt`, exit 1, `SUITE REFUSED: TEMP is not a plain folder on C:`. Its required C: scratch is outside this task's write boundary. Unmodified full checkout/live discovery also includes real installed-state snapshot/dry-run tests (`test_install_real_dryrun.py`) outside this task's host-operation boundary. No fresh full-suite/live/installation qualification is claimed; do not reuse A109E's 1216 count for this implementation. A separate authorized acceptance run with appropriate fixture location/exclusions remains necessary.

## Authorized real local-only benchmark

**CONFIRMED:** read the running local Ollama's tags; installed model `qwen3:8b`, 8.2B Q4_K_M, approximately 5.23 GB. Four synthetic prompts only, temperature 0, non-streaming; no project/private inputs, cloud calls or executed model-proposed tools. No model/process was installed, restarted or stopped and no Jarvis AI switch was changed.

| Case | Thinking | Combined token ceiling | Wall time | Generation speed | Observed result |
|---|---|---:|---:|---:|---|
| Fact extraction | off | 256 | 3.844 s | 57.17 tokens/s | Correct name/borough/phone JSON |
| Link-ownership question | off | 256 | 0.516 s | 60.49 tokens/s | Refused removing another parent's link |
| Read-summary tool proposal | off | 256 | 0.359 s | 61.56 tokens/s | Exact expected JSON proposal |
| Same proposal | on | 512 | 9.500 s | 58.72 tokens/s | Same correct proposal; 780 characters of separate thinking |

Raw response/timing evidence: `70_LOGS/manager_local_benchmark.json`; driver: `manager_local_benchmark.py`. Cold/load timing is included, so wall times are not directly controlled latency comparisons. Four samples are not a quality distribution, enforcement proof or real tool/browser benchmark. Named Fast/Thorough presets, busy-model waiting and six-attempt job orchestration remain requested work; no defaults were selected from these samples. Existing thinking/manual-answer behavior remains.

## Unfinished / exact resume point

The first B slice is complete; every-item lifecycle and shared-parent management are not. Next engineering stage: implement C's persistent owned links and bounded delegation with multi-parent cycle/authority tests and a serial child queue/provenance. Define lifecycle effects on those links and queued/running jobs before archive/trash/duplicate controls. Do not pretend existing tree.py's single-parent config or worker orders already provide general shared-agent delegation.

Quiet hours still need D57 reconciliation (23:00–05:30 home timezone, no default waking, 05:30 digest; 02:00 backup exception); current worker console calls this out. Notification aggregation/mutes, durable model waiting/retry, broader guarded reads, guided Chat requirements, project approvals/owned dispatch and GPT drafting are unfinished. Prospecting scoring still includes copyright-age signals; max_results is per-search, **not** the requested 20/day limit. Do not enable the real pilot until HTTPS search/browser wiring, daily bounds and evidence/scoring policies are implemented and tested. Claude access method, Google accounts/Drive backup target, encrypted upload config and optional cloud caps remain unconfigured. Memory export adapters/skill creation, research reports, voice and authenticated Tailscale GUI remain future stages.

No tags, deployment, install/restore/rollback/tray launch, real backup/upload, messages, terms, publishing, paid calls, remote policy changes, credential/certificate-store access, destructive host operations or other-project edits. AGENTS.md, CLAUDE.md and jarvis_release.py were not edited. No independent review was simulated with another builder agent.

**Single next action for CJ:** give this handoff and range `0d57a41..HEAD` to Claude for independent review when available; expected result is findings with evidence, especially persistence/authority boundaries and the cold-start refusal, not a deployment. Send that review back before treating this source as release-qualified.

## Committed verification and delivery

Implementation commit: `2c2e842ab1e5baea2106ddaf3c3e94580618be9c` (`2c2e842`), pushed to origin/main. A clean `git clone --no-hardlinks` inside `70_LOGS/manager_copy_2c2e842` identified that exact HEAD and an initially clean tree. The complete same 164-test focused selection passed there: **164 tests OK, 47.589 s, exit 0**, `70_LOGS/manager_copy_focused164.txt`. This is a clean-copy focused run, not the refused full release suite. The clone/fixtures stayed under this project. No code was changed after the tested implementation commit; the final follow-up records this evidence in RESUME and this handoff. `manager_pins.txt` confirms every service pin current.

Commits: `3196ed8` records CJ decisions/capability map; `2c2e842` implements stage B; the final documentation commit records the tested SHA/results. Push confirmation is checked at delivery. Independent review remains the next action; no tag/deploy approval is claimed.
