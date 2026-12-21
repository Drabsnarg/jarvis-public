NOT READY — a confirmed HIGH whole-run ceiling bypass remains, and every part has incomplete checklist coverage.

# Full-codebase audit results — 2026-11-15

PROGRESS: COMPLETE | PIN: 673eb9f9ad7d56e7579f7b5e636f672af746e463 | Parts: 15 | DONE: 1..15 | NEXT: DELTA plan

The plan and per-part checklists are in `AUDIT_PLAN_full_codebase_20261115.md`.

## Part 1 — Permissions, grants, approvals and action gates

**Status: PARTIAL.** The central gate, grant use path and selected approval paths were traced; a complete enumeration of every effect sink and the full grant-intersection implementation belongs to later parts. Files assigned: 14 (plan inventory).

| Checklist | Status | Evidence |
|---|---|---|
| P1.1 Every effect sink, exact CJ approval and dev profile | PARTIAL | `permissions.py:30-54,116-150` (`_decide` gates send/permanent_delete/spend_money in both profiles); `action_approvals.py:59-82` (`decide`/ `consume` bind kind, digest, actor before consumption); `gmail_workflows.py:507-529` (`confirm_send` calls the gate). `approval_queue.py:350-401` validates review code, file state and digest. Other sinks remain for their domain parts. |
| P1.2 Grant intersection, scope and taint before effects | PARTIAL | `grants.py:132-216` (`clean_scope`), `301-359` (`effective` and `use`), `agent_tools.py:198-235` (card/notify effect). The child `grant_view` construction and all taint paths await Parts 2, 4 and 5. |
| P1.3 Rate/daily caps, refusals and resume | PARTIAL | `grants.py:360-405` checks rate caps before `agent_tools.run`, then inserts `by_child` usage for ancestors; `caps.py:40-81` reserves AI calls in one transaction and fails closed on pause. `test_sphere_grants.RatesRevokeAndTools` and `test_v1120_r5.Budgets` passed; resume paths await Part 2. |

**Tests run at PIN:** `python -m unittest test_v1120_s2.MailTaint test_v1120_s2.MailTaintResume test_sphere_grants.RatesRevokeAndTools test_v1120_r5.Budgets` from `40_TESTS`, with `PYTHONPATH=..\20_SRC`: 31 tests, OK (12.093 s). Tests cover mail-taint refusal, grant revoke/rate limits and selected child budget behavior. They do not test the web-taint notification/card path below.

**Finding P1-F1 — MEDIUM, CONFIRMED (code path):** After a public web result, a granted agent may invoke `notify_cj` with model-written `text`. `grants.py:349-352` expressly allows `notify_cj` under web taint. For a `jarvis` channel, `agent_tools.py:220-229` calls `_card(..., "task", ...)`, which inserts a `kind='task'` card at `agent_tools.py:198-206`, then emits a notification. Email/push channels also create the task card at lines 230-235. Thus untrusted web text can shape a task card and alert content; the D105a mail-text restriction at `grants.py:355-359` does not apply to web taint. Recommended fix: let web-tainted runs use only a code-generated, data-bound notice, or remove `notify_cj` from that taint allowlist. Add a test that a web-tainted `notify_cj` cannot insert a task card with model text. No existing Part 1 test exercises this case.

**Known issue:** The supplied “notify_cj on the web-taint allowlist can write kind='task' cards with model text” is **still present at PIN** (P1-F1). The whole-run ceiling and parent daily-cap attribution require the Part 2 trace; no disposition is asserted here.

**Coverage limit:** `approval_queue.py`, `actionlog.py`, `approvals.py` and the assigned tests were sampled by entry point or test name; their entire behavior was not independently checked. This part remains in the DELTA list unless later parts supply the missing evidence.

## Part 2 — Agents, subagents, planner and task record

**Status: PARTIAL.** Production scheduling, the two run loops, grant intersection and record recovery were traced. The assigned template/team code and several test modules remain sampled rather than fully reviewed.

| Checklist | Status | Evidence |
|---|---|---|
| P2.1 Production callers, plan/check record and recovery | PARTIAL | `agent_work.py:106-134` calls `agents.run(..., planned=True)`; `agents.py:876-905` selects `planner.run` for granted multi-step work, otherwise legacy; `planner.py:96-129,136-159,227-260` persists a plan before tools, records checks and restores taint. `task_record.py:136-175` reads rows and returns first non-pass. Team/template callers remain to check. |
| P2.2 D112 structural limits, budgets and attribution | PARTIAL | `subagents.py:35-92,133-210` checks depth, child count, grant intersection and child budgets; `grants.py:360-405` enforces tool rate caps, ceiling and by_child rows. Root ceiling and legacy resume defects below limit this result. |
| P2.3 Transcript, child failure and tests | PARTIAL | `agents.py:897-975` has a growing legacy transcript; `planner.py:152-155` refuses a failed row on resume; `task_record.py:174-175` chooses the first non-pass row. Tests below cover basic F1 recovery but not these edge cases. |

**Tests run at PIN:** `python -m unittest test_v1120_s3.F1ContextLoss test_v1120_s3.F1Resume test_v1120_s3.F1PlanRules test_v1120_s3.SubAgents` from `40_TESTS` with `PYTHONPATH=..\20_SRC`: 17 tests, OK (5.897 s). The earlier Part 1 run included `test_v1120_r5.Budgets` (31-test aggregate, OK). These test paths do not exercise root-only ceiling, optional child-only run_steps, legacy restart bounds or a long transcript.

### Findings (severity order)

- **P2-F1 — HIGH, CONFIRMED (code path and prior pinned-lineage reproduction):** The whole-run step ceiling can be bypassed. `grants.py:369-376` calls `check_ceiling` only when `ctx.subrun` exists, and for root tools after a child only tests `ceiling_hit`. `subagents.py:161-166` creates `subrun` on the first child, and `80-92` sets `ceiling_hit` only when a further child tool attempts to exceed the limit. A root-only run ignores explicit `caps.run_steps`; after a child fills the ceiling, a root effect can still run. The previous s4 audit reproduced both on the same code at `890fe3d`; I independently traced the paths at this PIN. Recommended fix: initialize/rebuild tree accounting for every run and call the ceiling check before every root and child non-AI effect. Add root-only and root-after-child tests.
- **P2-F2 — MEDIUM, CONFIRMED (exact code path):** Queued delegation can raise `KeyError: 'run_steps'` when a child spec has optional `caps.run_steps` and its parent does not. `agents.py:850-859` iterates every child cap but indexes `parent['caps'][k]` without an optional-key check. `agent_work.py:112-128` supplies `delegation_task` and invokes that path; `agents.clean_spec` accepts a child-only optional ceiling (`agents.py:197-205`). The worker catches the error and marks the task `error_KeyError` at `agent_work.py:95-103`. Recommended fix: clamp shared cap keys explicitly and handle optional `run_steps` with `.get`; add a queued-delegation test.
- **P2-F3 — MEDIUM, CONFIRMED (exact code path):** A legacy-loop task can resume with child-count and ceiling state reset. `agents.py:897-905` restores a checkpoint transcript, but `subagents.py:153-166` reconstructs earlier children only if an F1 task record exists; for a legacy task it creates a fresh `children: 0` shared state and empty child budgets. The documented maximum of three child runs per root run can therefore be exceeded across restart. Recommended fix: checkpoint the child count/budgets for legacy runs or prevent legacy delegation resume without durable accounting; test a crash after child runs.
- **P2-F4 — MEDIUM, CONFIRMED (exact code path):** A child's successful `use_ai` increments the parent's `agent_tool_use` rows as `by_child` (`grants.py:398-401`). The parent's daily AI check counts every successful parent row regardless of `why` (`grants.py:290-292`, `agents.py:920-923`, `planner.py:68-73`). A child can therefore consume the parent's daily AI-call allowance, contrary to D112's per-agent daily cap. Recommended fix: distinguish child rows for parent daily AI checks while retaining parent rate accounting; test a parent call after child calls at its daily limit.
- **P2-F5 — MEDIUM, CONFIRMED (code path; runtime impact unmeasured):** The legacy transcript grows after every step with up to 2,000 characters of arguments and 16,000 of the result (`agents.py:45-47,895,927,970-972`) and is sent again on each model call. At the 50-step cap, roughly 900,000 characters can accumulate, likely exceeding model context or causing large repeated calls. Recommended fix: bound or summarize old tool entries while keeping the checkpoint source of truth; test a many-step fake-model run and measure prompt length. The exact provider failure threshold is unverified.
**Policy observation (not a finding), CONFIRMED:** A failed child row in a planned record remains `fail` (`grants.py:385-397`), and `task_record.first_unfinished` returns the first non-pass row (`task_record.py:174-175`). On a later attempt, `planner.py:152-155` ends with `step_check_failed`. This follows the accepted failed-step policy. Any future retry behavior would need an explicit CJ decision and a test; no uncertain child effect should replay silently.

### Known-issue dispositions in this part

| Earlier item | At PIN | Evidence |
|---|---|---|
| Whole-run ceiling bypass (s4 HIGH) | Still present | P2-F1, `grants.py:369-376` |
| F1 planner unreachable from production | Fixed | `agent_work.py:128` passes `planned=True`; `agents.py:891-893` selects planner for eligible tasks |
| Child optional `run_steps` / parent missing KeyError | Still present | P2-F2, `agents.py:856` |
| Sub-agent bounds reset on legacy resume | Still present | P2-F3, `subagents.py:153-166` |
| `by_child` counts against parent's daily AI cap | Still present | P2-F4, `grants.py:290-292,398-401` |
| Legacy transcript unbounded | Still present | P2-F5, `agents.py:927,970-972` |
| Failed child row stops planned parent after recovery | Still present, subject to accepted failed-step policy | P2-F6, `task_record.py:174-175`, `planner.py:152-155` |

**Coverage limit:** The queued-delegation KeyError, legacy resume cap and transcript size were established from exact code paths, not executed as full task simulations. Part 2 stays PARTIAL for the unreviewed assigned files and integration edges.

## Part 3 — Claims, chat and report evidence

**Status: PARTIAL.** The claims engine and both answer-sink hooks were checked. The wider chat/calendar/web reply flows and assigned tests were not fully traced.

| Checklist | Status | Evidence |
|---|---|---|
| P3.1 Passed evidence through claims.gate to sinks | COVERED | `claims.py:50-81,121-199` maps passed rows/current chat uses to claim families; `agents.py:998` and `chat.py:786` invoke the gate. `claims.py:150-163` strips row evidence down to tool/op/agent, causing P3-F2. |
| P3.2 Negation, multiple actions, target, proposals and child attribution | PARTIAL | `claims.py:84-118,129-145,166-177`; direct probes below found P3-F1 through P3-F4. `test_v1120_s4.GateUnit` and `AgentClaims` passed but omit these combinations. Child attribution is implemented by `record_items` and tested by `NestedChildClaims` in the source test module; not rerun here. |
| P3.3 State block and recent-record horizon | PARTIAL | `claims.py:189-257` limits chat evidence to eight records within seven days and renders task states; `chat.py:503` exposes the block. `test_v1120_s4.ChatClaims` passed. The wider restart/display behavior remains unverified. |

**Tests run at PIN:** `python -m unittest test_v1120_s4.GateUnit test_v1120_s4.AgentClaims test_v1120_s4.ChatClaims` from `40_TESTS` with `PYTHONPATH=..\20_SRC`: 17 tests, OK (10.283 s). Direct `claims` probes at PIN returned no notes for each of: `I never sent A, but I sent B.`; `I archived message B.` with a passed Gmail archive of A represented by tool/op; `I trashed the message.` with a passed propose-only Gmail `trash` op; `I queued the task.` with pending `task`; `I created the document.` with pending `approval`. These calls returned `[]` from `find_claims` or the note list despite no matching completed effect.

### Findings (severity order)

- **P3-F1 — MEDIUM, CONFIRMED (direct probe):** A negated first action hides a later positive action of the same family in one sentence. `claims.py:105-117` uses one `pattern.search` and skips the family when that hit is negated. `find_claims("I never sent A, but I sent B.")` returned `[]`. Recommended fix: iterate matches and test negation per occurrence. This confirms the s4 claims-gate finding.
- **P3-F2 — MEDIUM, CONFIRMED (direct probe):** An effect on one item backs a claim about another. `claims.py:46-81,129-130,150-163` matches only tool/op, omitting message IDs and claimed target. `gate("I archived message B.", [{"tool":"gmail","op":"archive"}])` returned no note even when the completed archive was of A. Recommended fix: retain code-checked affected IDs and compare with the claimed target, or annotate claims whose target cannot be established. This confirms the s4 target finding.
- **P3-F3 — MEDIUM, CONFIRMED (direct probe and effect trace):** A propose-only Gmail Trash operation backs “I trashed the message.” `agent_tools.py:542-558` creates only a preview/card for `trash`; `claims.py:59-60` excludes an op containing “propose” but accepts the literal `trash` op. The probe returned no note. Recommended fix: classify Gmail `trash` and `mark_spam` as proposal evidence until a CJ-confirmed effect is recorded; test both.
- **P3-F4 — MEDIUM, CONFIRMED (direct probes):** Pending card kind is accepted as proof of an unrelated completed action. `claims.py:84-97,135-139` lets any pending kind back “created” and pending `task` back “queued”; the probes `gate("I queued the task.", [], pending=["task"])` and `gate("I created the document.", [], pending=["approval"])` returned no notes. A card may exist without a queued task or created document. Recommended fix: distinguish card creation from downstream task/document effects and use exact effect evidence.

**Known issues:** The s4 negation and target MEDIUMs remain (P3-F1/F2). The propose-only Trash/Spam and generic pending-kind issues also remain (P3-F3/F4). No finding here is a CJ policy choice; CJ's click remains required for Gmail Spam/Trash, as the effect path at `agent_tools.py:542-558` confirms.

**Coverage limit:** Chat's surrounding tool-selection and state-display paths, `chat_calendar.py`, `chat_gmail.py`, `chat_web.py`, and the other assigned files/tests require later review; this part remains PARTIAL.

## Part 4 — Gmail actions, drafts, spam filter and send cards

**Status: PARTIAL.** The agent Gmail action path, triage journal and send-card confirmation were traced and focused fake-transport tests passed. OAuth, real transport error paths and every assigned file were not fully reviewed. No new finding was confirmed in this part; the claims-gate proposal error is P3-F3.

| Checklist | Status | Evidence |
|---|---|---|
| P4.1 Op selection, grants, owner/read IDs and journal | PARTIAL | `grants.py:142-166,310-359` validates scoped ops and checks taint; `agent_tools.py:443-477` checks granted op, exact read IDs and cap before change; `gmail_triage.py:457-505` claims each reversible batch before effects; `gmail_workflows.py:507-529` gates sends. OAuth/transport boundary awaits a separate check. |
| P4.2 Spam-filter 20/run, proposals and send replay | PARTIAL | `agent_templates.py:22-36,67-82` grants label/archive with `JARVIS/Spam` and `max_changes_per_run: 20`; `agent_tools.py:525-558` journals changes or creates a Spam/Trash proposal; `gmail_triage.py:269-360` checks exact preview/digest and claims before effect; `send_cards.py:43-93,129-163` blocks child/scheduled proposals, binds draft preview, consumes pending card once and invokes `confirm_send`. GUI action handler `runtime.py:1155-1160` is reached through protected POST routing, but browser acceptance was not performed. |
| P4.3 Mail taint, draft recipients and refusals | PARTIAL | `grants.py:353-359` refuses non-mail operations and free-text notification after mail; `send_cards.py:65-74` restricts a tainted draft to addresses already in its thread; `agent_tools.py:427-440` records only returned IDs. Full draft lifecycle and credential handling remain for delta review. |

**Tests run at PIN:** `python -m unittest test_v1120_s2.GrantableOps test_gmail_workflows.DraftsAndSend test_gmail_triage.TriageTests test_v1120_s3.DraftsAndSend` from `40_TESTS` with `PYTHONPATH=..\20_SRC`: 35 tests, OK (15.091 s). These use fake Gmail transports; no live Gmail, Credential Manager or installed service was touched.

**Policy check:** The template's `mark_spam` call is propose-only (`agent_tools.py:542-558`), while `label` plus `archive` is directly reversible and capped at 20 changed messages per run. Send remains bound to CJ's click via `send_cards.confirm` and `gmail_workflows.confirm_send`. Those policies are not findings. The separate `gmail_triage_mcp.dispatch` exposes a confirm tool only for an explicitly injected triage object (`gmail_triage_mcp.py:12-45`); no production call site was found by a repository search. Its operational reachability remains UNVERIFIED and is a delta check, not a confirmed bypass.

**Coverage limit:** `gmail_oauth.py`, `gmail_api_transport.py`, parts of `gmail_workflows.py` and their tests still need full boundary review. This part stays PARTIAL.

## Part 5 — Search, web privacy and SearXNG

**Status: PARTIAL.** The main query-origin and search transport paths were traced, and focused tests passed. The full fetch/redirect, provisioning and pin verification implementations remain to review. No new finding was confirmed.

| Checklist | Status | Evidence |
|---|---|---|
| P5.1 Every search caller, origin and D100r1 tiers | PARTIAL | `research_desk.py:56-105,188-204,336-356,372-387` routes typed, AI, watchlist and pilot queries through `guard`; `query_privacy.py:187-219` separates CJ-typed secret checks from AI BLOCK/CONFIRM/ALLOW; `chat.py:167-179,616-643` stores a positive CJ-authorship mark on a typed `/research` message. `agent_tools.py:317-335` fixes agent origin in code, `runtime.py:2169-2176` fixes Research Desk origin. Other possible caller paths were searched but not exhaustively traced. |
| P5.2 Mail/web taint, private content and SearXNG boundary | PARTIAL | `research_desk.py:73-98` refuses tainted AI chat or unattended confirmation before URL construction; `agent_tools.py:317-335` refuses sensitive agent search; `research_desk.py:198-204` keeps loopback SearXNG on separate local transport. Redirect and private-address checks in `public_fetch.py` await full review. |
| P5.3 Query patterns, service pin and failure handling | PARTIAL | `searxng_builtin.py:183-217` compares manifest, source, lock, environment, settings and shim before start; `jarvis_services/searxng.py:58-64` strips inherited `PYTHON*` variables. Tests below passed, but installed-service startup and provisioner handling were not exercised. |

**Tests run at PIN:** `python -m unittest test_v1120_s1_fix2 test_research_desk test_v1120_s2_searxng` from `40_TESTS` with `PYTHONPATH=..\20_SRC`: 84 tests, OK (30.378 s). These are local/fake transport checks; no external search or install was invoked.

**Coverage limit:** `query_privacy.classify` is deliberately heuristic (`query_privacy.py:20-23`); unrecognized paraphrases may pass, and policy does not promise semantic detection. I did not label that a defect. Full review of `public_fetch.py`, `searxng_local.py`, the service and 30_SCRIPTS provisioning code remains for DELTA.

## Part 6 — AI wrapper, providers and fallback

**Status: PARTIAL.** D106 routing and cap/fallback paths were checked with fake providers. Adapter internals and all credential/UI interactions were not exhaustively traced. No new finding was confirmed.

| Checklist | Status | Evidence |
|---|---|---|
| P6.1 Sensitive/free/paid routing and fallback | PARTIAL | `lanes.py:21-22,82-84` admits `free_cloud`, `local` and `claude` for sensitive; `paid_cloud` is absent. `wrapper.py:183-215,247-289` applies mode/class filters, reserves before attempt, and allows sensitive AUTO to continue after a capped cloud provider. `wrapper.py:307-348` records a failed attempt and moves on. Focused tests passed; the full adapter chain was not rerun. |
| P6.2 Keys, redaction and caps before calls | PARTIAL | `wrapper.py:252-264` forms reservation limits and calls `caps.reserve` before provider attempt; `caps.py:51-81` checks pause/caps atomically. `brain_providers.py:255-264` stores a key through the injected vault and logs `metadata_only`; `provider_credentials.py:40-62` keeps metadata in state and writes secret bytes to the vault. No real Credential Manager or hosted provider was used. |
| P6.3 Focused forced/auto tests and UI consistency | PARTIAL | `test_local_lane.Routing` includes capped/rate-limited AUTO fallback and forced-free refusal; `test_engine_wrapper.DataClass` checks D106 sensitive free-cloud routing; `test_engine_wrapper.Refusals` checks paid-cloud refusal; `brain_providers.py:56-58,322-332` includes Claude CLI in role choices. The browser form itself was not clicked. |

**Tests run at PIN:** `python -m unittest test_local_lane.Routing test_engine_wrapper.DataClass test_engine_wrapper.Refusals test_brain_providers` from `40_TESTS` with `PYTHONPATH=..\20_SRC`: 38 tests, OK (5.969 s), all using fakes/local fixtures. Provider failure log lines were generated by test fakes, not live calls.

**Policy check:** D106 explicitly permits free-cloud providers to handle sensitive data and retains paid-cloud refusal and local AUTO fallback. The code and tested paths align with that policy. D113's forced-local routine-model assertion is accepted policy; it was not treated as a finding.

**Coverage limit:** `ollama.py`, `claude_cli.py`, `brain.py` and every runtime registry failure mode still require fuller review. This part stays PARTIAL.

## Part 7 — Mail watch, event loop, personal memory and tasks

**Status: PARTIAL.** F2 skeleton and inbox-watcher paths were checked with local fixtures. The broader notification and personal-task implementations were sampled only. No new finding was confirmed.

| Checklist | Status | Evidence |
|---|---|---|
| P7.1 Watcher review/notices, cursors and dedupe | PARTIAL | `agent_tools.py:238-259` requires a message read this run and a code-matched rule before `mail_watch.deliver`; `mail_watch.py:205-248` records notices and quiet-hour handling; `agent_work.py:177-199` throttles the event-loop consumer; `event_loop.py:27-66,117-159` reads local sources with cursors and `event_seen`. Race/error handling across all notification paths remains to check. |
| P7.2 Memory approvals, taint and local rules | PARTIAL | `personal_memory.py:35-54` restricts read kinds; `57-105` checks taint at proposal and an exact CJ approval before the sole write; `grants.py:350-359` blocks memory query after web/mail taint; `event_loop.py:74-113` accepts CJ-authored rules, refuses mail-derived notify and starts a task with fixed rule text and per-rule cap. Memory proposal has no production call site at this PIN (repository search); F2 is a skeleton by decision. |
| P7.3 Queue/resume failure and retention tests | PARTIAL | `event_loop.py:117-159` and `agent_work.py:177-199` were inspected; `test_v1120_s3.F2EventLoop` covers fixed-text deduplication, caps and failure-loop exclusion. Personal task and long-term retention behavior were not fully reviewed. |

**Tests run at PIN:** `python -m unittest test_v1120_s3.F2Memory test_v1120_s3.F2EventLoop test_notifications` from `40_TESTS` with `PYTHONPATH=..\20_SRC`: 18 tests, OK (1.609 s). Tests use local DB/fake data; no live mail or PC notification was sent.

**Policy check:** Mail-derived event-loop notifications are refused at `event_loop.py:85-86`; the inbox-watcher's code-decided path owns them. Tasks started by the loop use source `schedule` plus an `event_task` row (`event_loop.py:101-113`), matching the WATCH LIST decision. Those decisions are not findings.

**Coverage limit:** `notifications.py`, `personal_tasks.py`, assigned GUI tests and persistence race cases remain for DELTA.

## Part 8 — Database, configuration and core state

**Status: PARTIAL.** Schema 42-46 and core guard entry points were reviewed; a complete caller-by-caller migration and crash audit was not done. No new finding was confirmed.

| Checklist | Status | Evidence |
|---|---|---|
| P8.1 Migrations/callers and rollback | PARTIAL | `db.py:530-609` defines research schema 42, task record 43, send cards 44, memory/event loop 45 and proposal-state correction 46; `db.py:609,621-639` applies migrations under an IMMEDIATE transaction and refuses a newer DB. `test_engine_db` passed, including upgrade cases; rollback with an actual prior install was outside scope. |
| P8.2 State writes, transactions, locks and recovery | PARTIAL | `db.py:621-639` and `core.py:231-253` establish store/start flow; `dataroot.py:225-292,327-427` checks link/volume/entry paths. The complete state-write and crash interleaving inventory remains open. |
| P8.3 Config defaults, path safety and data tests | PARTIAL | `default_config.json:5` ships `permissions_profile: live`; `config.py:399-436` validates the profile before constructing config; `dataroot.py:30,271-292` confines data home to the allowed base and rejects the AITOOLS volume. Focused config/dataroot tests passed; real host paths were not accessed. |

**Tests run at PIN:** `python -m unittest test_engine_db test_engine_config test_engine_dataroot` from `40_TESTS` with `PYTHONPATH=..\20_SRC`: 56 tests, OK (skipped=1), 6.234 s. These use test roots/fakes and do not touch `C:\Jarvis`.

**Policy check:** Schema 42-to-46 rollback needs the matching data restore per the WATCH LIST; this is a documented release condition, not a finding. The test skip and absence of a real rollback drill limit what these tests prove.

**Coverage limit:** `core.py`, `memory.py`, `keystore.py`, worker config and their full failure modes remain for DELTA.

## Part 9 — GUI server, runtime and access

**Status: PARTIAL.** The POST admission, private session boundary and audit-alert path were traced. The full 2,907-line runtime dispatch and all assigned GUI modules were not reviewed end to end.

| Checklist | Status | Evidence |
|---|---|---|
| P9.1 Authenticated state-changing routes and approval source | PARTIAL | `server.py:555-596` validates body length, Host, Origin, application token, permission route and checks again after body read before dispatch; `server.py:603-739` selects handlers. `private_access.py:166-184,194-227` reloads configuration/session authorization for private requests. Individual runtime handlers still need review. |
| P9.2 Private access body race and bounds | PARTIAL | `private_access.py:92-114,122-176,255-266` defines expiring sessions, origin/host checks, request deadlines and slot limit; `server.py:591-596` rechecks after blocked body read. `test_private_access` passed; real proxy/Tailscale acceptance was not run. |
| P9.3 Server/runtime errors and tests | PARTIAL | `server.py:555-739` has central request refusal paths. `collect.py:786-814` has the same-day audit batch path and P9-F1. The many other runtime operations and their errors remain for DELTA. |

**Tests run at PIN:** `python -m unittest test_gui_collect_batch test_private_access test_gui_server_backlog` from `40_TESTS` with `PYTHONPATH=..\20_SRC`: 32 tests, OK (71.529 s). The HTTP messages were from local test servers only; no installed Jarvis or remote access was used. This duration was measured on a PC with another build/install session potentially active and is not a performance finding.

**Finding P9-F1 — LOW, CONFIRMED (direct probe):** The same-day audit alert ignores a bad verdict beyond the first eight siblings. `collect.py:802` slices `audit_batch(..., sorted(docs))[:8]`, and `803-814` only reads those eight. A direct local probe with ten same-day audit names (newest `a00`, siblings `a01` through `a09`, only `a09` NOT READY) returned nine siblings but `_batch_worst(...) == None`. Recommended fix: scan all guarded same-day siblings or explicitly fail visible when the cap is exceeded; test at least ten audit names. This confirms the s4 LOW gap. The existing same-day batch policy itself is not a finding.

**Coverage limit:** Every runtime handler, secondary auth flow and GUI collector path was not exhaustively reviewed. This part stays PARTIAL.

## Part 10 — GUI browser assets and interaction

**Status: PARTIAL.** All tracked browser JavaScript files parsed; representative form/render paths and tests were checked. The 89 assigned assets and browser flows were not reviewed exhaustively.

| Checklist | Status | Evidence |
|---|---|---|
| P10.1 Browser action inputs to backend and confirmation | PARTIAL | `agent-console.js:383-400` exposes tool-step and whole-run ceiling inputs; `providers.js:178-209` builds role choices from backend data; `chat.js:213-228` renders the web-query confirmation text. `test_v1120_s4.ConsoleBudgets` and `test_providers_gui` passed. Other forms remain untraced. |
| P10.2 Unsafe text, stale state, grants/limits and browser tests | PARTIAL | `ui.js:3-10` makes elements with `textContent`; `providers.js:14` and `chat.js:235-262` also assign text. A targeted search of these files found no dynamic `innerHTML`/evaluation sink. Other scripts and stale-state paths remain to check. |
| P10.3 Packaging and syntax | PARTIAL | `node --check` succeeded for all 41 tracked `20_SRC/jarvis_gui/static/*.js` and vendor JS files. `test_sphere_vendor` passed its asset-serving cases; CSS/font/ICO packaging was not exhaustively inspected. |

**Tests run at PIN:** `python -m unittest test_v1120_s4.ConsoleBudgets test_providers_gui test_sphere_vendor` from `40_TESTS` with `PYTHONPATH=..\20_SRC`: 18 tests, OK (5.814 s), local test server only. `node --check`: 41 JS files, zero failures. No installed browser was controlled.

**Coverage limit:** Most visual behavior and the remaining JavaScript/CSS interaction paths require DELTA review. This part stays PARTIAL.

## Part 11 — Backup, restore, deployment and installer

**Status: PARTIAL.** The encrypted backup, manager-state restore and release identity paths were sampled and fixture tests were run. The full installer and PowerShell recovery matrix remains open. No new product finding was confirmed.

| Checklist | Status | Evidence |
|---|---|---|
| P11.1 Backup/restore bytes, hash/schema and overwrite guards | PARTIAL | `backup.py:227-245` writes a partial encrypted file, verifies its tag and renames only to an absent destination; `backup.py:270-301` cleans plain work files, retains a successful backup on later failure and prunes names matching the backup pattern. `backup_state.py:66-100` bounds archive entries and bytes, checks names and SHA-256 before extracting via exclusive create; `backup_state.py:142-172` checks SQLite integrity/schema and disables restored approvals, active work and private access; `backup_state.py:174-213` keeps displaced manager trees with a crash marker and attempts reversal on failure. Remaining cryptographic and concurrent restore cases need review. |
| P11.2 Installer/deploy/recovery containment and idempotency | PARTIAL | `jarvis-deploy-lib.ps1:59-96,157-193` requires an exact real root or test root, delegates containment to the Python guard, checks AITOOLS repo label and refuses an existing release. `jarvis-backup-lib.ps1:180-228` verifies the encrypted tag before creating restore work, validates the unpacked bundle before stopping the engine, then calls manager recovery. `jarvis_release.py:287-307,417-447` guards paths, refuses an existing staged/final release and verifies staged commit identity. The entire installer and rollback path was not executed or reviewed end to end. |
| P11.3 Pin/release consistency and PowerShell coverage | PARTIAL | `jarvis_release.py:480-529` requires a full frozen commit SHA equal to repo HEAD, explicit bounded authorization and matching dry-run Plan ID for local staging; `jarvis_release.py:564-583,592-605` verifies release file hashes and matching class evidence before promotion. Python fixture tests below passed. PowerShell tests and a real deployment were not run; neither installed Jarvis nor `C:\\Jarvis` was touched. |

**Tests run at PIN:** `python -m unittest test_backup test_backup_failures test_backup_snapshot_guard test_manager_release test_expedited_local_install`, with `PYTHONPATH=..\\20_SRC` and `TEMP`/`TMP` under this project's `70_LOGS`: 61 tests, OK (30.428 s). An initial broader 90-test command had five failures and five errors in deployment/restore tests because their test roots on the AITOOLS volume were correctly refused by `dataroot.py:262,285`. That command is not product-failure evidence; these cases need a compliant disposable volume to run. The narrower 61-test run was repeated alone and passed. No installer script, Credential Manager operation, or live restore was invoked.

**Policy check:** The explicit unqualified local install path records deferred gates (`jarvis_release.py:518-529`), consistent with CJ's waiver. This is not a finding.

**Coverage limit:** PowerShell installer, deploy, rollback and restore scripts, their test matrix, real volume containment and concurrency/cleanup failure paths require DELTA review. This part stays PARTIAL.

## Part 12 — Services, workers, alerts and process control

**Status: PARTIAL.** Supervisor stop/start, alert dispatch and scheduler paths were traced, with focused fixture tests. The whole service fleet and process lifecycle were not reviewed end to end. No new finding was confirmed.

| Checklist | Status | Evidence |
|---|---|---|
| P12.1 Service starts, ownership, pause and kill paths | PARTIAL | `supervisor.py:68-110` refuses unknown/paused/held nodes, verifies the registry tree and first fingerprint before launch; `supervisor.py:169-268` closes all service stdin handles, waits, forces a process/job tree when needed and retains an unconfirmed stop. `jobobject.py:92-118,143-179` assigns and terminates Windows jobs and resumes a suspended process. `control.py:121-146` restricts resume to CJ actors and refuses widening a paused ancestor. The tray, launcher and every service worker were not reviewed fully. |
| P12.2 Alert bounds, state recovery and scheduling | PARTIAL | `alerts.py:420-435,477-516` rechecks pause, per-pass send count and time before each outbound call, retains busy alerts without a delivery attempt, and records outcomes; `alerts.py:565-589` lists oldest open alerts, bounded to 1000 per pass. `scheduler.py:92-132` skips paused jobs, records failures without bringing down the core and bounds requested retries. Full delivery/race behavior and backlog beyond 1000 remain open. |
| P12.3 Tests for races, restart and failure | PARTIAL | `test_runtime_supervisor`, `test_runtime_killswitch`, `test_runtime_scheduler`, `test_alerts_dispatch_bounds`, `test_alerts_escalation` and `test_worker_management` passed as local fixtures. `worker.py:45-119` serializes a worker pass, reports thread start failure and joins on close. Soak scripts, real Windows Job Object process trees and actual alert channels were not run. |

**Tests run at PIN:** `python -m unittest test_alerts_dispatch_bounds test_alerts_escalation test_runtime_supervisor test_runtime_killswitch test_runtime_scheduler test_worker_management`, with `PYTHONPATH=..\\20_SRC` and `TEMP`/`TMP` under this project's `70_LOGS`: 48 tests, OK (28.444 s). Local test HTTP only; no live alert channel or unrelated process was touched. Duration was measured with another session potentially active, so it is not a performance result.

**Coverage limit:** Remaining service modules, tray scripts, outbound transport, alert state races, full restart/soak cases and real Windows process-tree behavior require DELTA review. This part stays PARTIAL.

## Part 13 — Other product features and connectors

**Status: PARTIAL.** Project dispatch, file writes, file-inbox moves and connector boundaries were sampled. The broad set of 80 assigned files was not reviewed end to end.

| Checklist | Status | Evidence |
|---|---|---|
| P13.1 Connectors, projects, files and outbound boundaries | PARTIAL | `connectors.py:55-68,126-153` reduces mail to counts and sender totals. `accounts.py:57-88,109-151` checks requested OAuth scopes and keeps tokens in the injected vault, not DB payloads. `google_calendar.py:76-119,258-277` sends through the transport and uses preview `notify_guests` for guest updates. `project_dispatch.py:179-230` recovers running jobs as unknown, consumes an exact approved payload and records a launching job before invoking a CLI. Other connectors and outbound sinks remain open. |
| P13.2 Approvals, paths and data minimization before effects | PARTIAL | `project_changes.py:106-142` requires CJ actor, matching approval/config/file bytes, holds an exclusive Windows file handle and records uncertain state on write failure. `project_guard.py:304-330` checks project content paths, links and open-handle identity. `file_inbox.py:104-142` requires a 10-minute exact preview, compares source digest/destination absence and records intent before rename. Race behavior and all other project effects remain open. |
| P13.3 Representative tests and failure paths | PARTIAL | `test_project_changes`, `test_project_document_security`, `test_project_dispatch`, `test_file_inbox`, `test_connectors` and `test_calendar_connector` ran with local fixtures. One time-dependent calendar test failed as P13-F1 below. Full production Calendar, Drive, capture, voice, skill, CLI and account flows were not exercised. |

**Finding P13-F1 — LOW, CONFIRMED (test reliability):** `test_calendar_connector.py:44-49` schedules a fixture event `now + 2 hours` and expects `RuntimeView.situation()` to include it. At approximately 22:29 America/New_York, that event is on the next local day. `runtime.py:1698-1705` intentionally queries only the current local date, so the situation calendar state is `empty`. The 81-test combined run failed this single case (one unrelated skip), and the case failed identically twice alone. Fix the test by freezing the clock or placing the fixture inside the queried local date; do not widen the daily production query on this evidence. No live calendar was used.

**Tests run at PIN:** `python -m unittest test_project_changes test_project_document_security test_project_dispatch test_file_inbox test_connectors test_calendar_connector`, with `PYTHONPATH=..\\20_SRC` and `TEMP`/`TMP` under this project's `70_LOGS`: 81 tests, 1 failure and 1 skip (31.576 s). The failed case was rerun alone twice and failed identically (0.953 s, 1.053 s). Only fake providers and local test HTTP were used. Timing was measured while another session might have been active and is not a performance finding.

**Coverage limit:** The remaining connectors, CLI, production integrations, project dispatcher races, file operations and local feature tests require DELTA review. This part stays PARTIAL.

## Part 14 — General test harness and maintenance tools

**Status: PARTIAL.** Suite discovery, fixture isolation and representative policy tests were checked. The full harness and all 76 assigned files were not reviewed exhaustively. No new product finding was confirmed.

| Checklist | Status | Evidence |
|---|---|---|
| P14.1 Test helpers mapped to risks and blind spots | PARTIAL | `engine_support.py:35-51` injects fake volume identities while retaining real filesystem link checks; `engine_support.py:54-83` supplies an opt-in socket/spawn audit hook scoped to the calling thread. The hook does not claim to block a newly created thread, so tests that spawn threads need their own isolation check. `test_suite_count.py:13-38` checks that non-live test counts are stable against `setUpClass` skips. Other helpers and maintenance scripts remain open. |
| P14.2 Suite discovery, isolation and mocks | PARTIAL | `run-test-suite.ps1:26-36,66-87` disables live GUI by default, discovers `test_*.py` from `40_TESTS`, records the exit code, and creates a guarded disposable clone only with `-CopyName`. `test_a109_local_ai.py:319-329` accepts D106 free-cloud AUTO with local fallback and separately asserts forced-local behavior, consistent with D113. Tests use fake providers and injected fixtures; they do not prove installed-provider behavior. |
| P14.3 Focused tests for concrete claims | PARTIAL | `test_suite_count`, `test_a109_local_ai` and `test_account_boundaries` passed. The full suite was not run because its disposable clone path and live/installation-related tests exceed this session's boundary; Part 13 also found a time-dependent calendar fixture failure. |

**Tests run at PIN:** `python -m unittest test_suite_count test_a109_local_ai test_account_boundaries`, with `PYTHONPATH=..\\20_SRC` and `TEMP`/`TMP` under this project's `70_LOGS`: 39 tests, OK (19.612 s). These used local fakes and local test HTTP. The duration was measured with another session potentially active and is not a performance finding.

**Policy check:** D113's rewritten routine-model assertion is accepted because it remains within D106; it is not a finding.

**Coverage limit:** Maintenance scripts, full-suite isolation, test-count drift across modes, thread-spawn isolation and the many other test modules require DELTA review. This part stays PARTIAL.

## Part 15 — Vendored dependencies and static assets

**Status: PARTIAL.** Tracked GUI vendor assets and the bundled Windows `psutil` wheel contents were checked against local records. No external provenance fetch or binary inspection was permitted.

| Checklist | Status | Evidence |
|---|---|---|
| P15.1 Inventory and provenance | PARTIAL | The plan assigns 24 vendor/binary/static files to this part. `10_DOCS/THIRD_PARTY.md:3-14` records source URLs, version, licenses and hashes for seven GUI assets and psutil. `test_sphere_vendor.Vendored` checks all seven local asset hashes and their license companions; it passed in Part 10. `psutil-7.2.2.dist-info/METADATA:1-8` identifies version 7.2.2 and BSD-3-Clause; `WHEEL:1-4` specifies cp37-abi3-win_amd64. The original remote source cannot be independently checked without network. |
| P15.2 Packaging and license/security boundary | PARTIAL | `jarvis_release.py:464-474,564-570` manifests/verifies every deployed source file; `sphere.js:19` imports local three.js, `fonts.css:3-7` uses local fonts, and `test_sphere_vendor.Served` checks local serving/CSP. `psutil/_psutil_windows.pyd` SHA-256 matches the value in `THIRD_PARTY.md`; importing bundled psutil reported 7.2.2 from this worktree. The installed release was not checked. |
| P15.3 Manual-review limits | PARTIAL | The minified three.js file, font binaries and Windows `.pyd` were not manually audited. A local `RECORD` consistency scan found P15-F1. Generated `__pycache__` entries in RECORD lack hashes and need not be shipped. |

**Finding P15-F1 — LOW, CONFIRMED (provenance metadata):** `psutil-7.2.2.dist-info/RECORD:3` records `METADATA` with SHA-256 `omOkAiDZIdnLlj_GNtNPgXqi63LCaW4-NGXQiM2xl2s` and size 22,729 bytes, but the committed `METADATA` is 22,187 bytes and fails that hash. A local scan of all 28 RECORD entries found this one hashed mismatch; six absent `.pyc` entries have no recorded hashes and are generated files. The extension itself matches the separately documented hash. This does not establish modified executable code; it weakens the claim that the bundled wheel tree is byte-for-byte the wheel inventory. Regenerate or explain the committed METADATA/RECORD pair and add a local consistency test.

**Checks run at PIN:** Local CSV/hash scan of all 28 `psutil` RECORD entries: one hashed mismatch as above; bundled `psutil` import reports 7.2.2. Part 10's `test_sphere_vendor` passed. No network, installation or binary execution beyond normal module import was used.

**Coverage limit:** Upstream asset authenticity, binary code and installed packaging need an independent follow-up; this part stays PARTIAL.

## Consolidated coverage

All 551 tracked files under `20_SRC`, `30_SCRIPTS` and `40_TESTS` are assigned exactly once in the plan. No generated/log file was in the tracked inventory, so none was excluded. The plan's line counts are physical counts; binary line counts are not meaningful code coverage. Each part has three checklist items. Only P3.1 is COVERED; the other 44 checklist items and all 15 parts are PARTIAL. The per-part sections above contain the evidence and exact limits.

| Part | Files | Checklist items | Status | Evidence |
|---|---:|---:|---|---|
| 1 Permissions/grants | 14 | 0/3 covered | PARTIAL | Part 1, P1.1–P1.3 |
| 2 Agents/planner | 19 | 0/3 covered | PARTIAL | Part 2, P2.1–P2.3 |
| 3 Claims gate | 11 | 1/3 covered | PARTIAL | Part 3, P3.1–P3.3 |
| 4 Gmail effects | 15 | 0/3 covered | PARTIAL | Part 4, P4.1–P4.3 |
| 5 Search/privacy | 23 | 0/3 covered | PARTIAL | Part 5, P5.1–P5.3 |
| 6 AI providers | 15 | 0/3 covered | PARTIAL | Part 6, P6.1–P6.3 |
| 7 Watch/memory/tasks | 12 | 0/3 covered | PARTIAL | Part 7, P7.1–P7.3 |
| 8 DB/core/config | 18 | 0/3 covered | PARTIAL | Part 8, P8.1–P8.3 |
| 9 GUI runtime/access | 27 | 0/3 covered | PARTIAL | Part 9, P9.1–P9.3 |
| 10 GUI browser | 89 | 0/3 covered | PARTIAL | Part 10, P10.1–P10.3 |
| 11 Backup/install | 70 | 0/3 covered | PARTIAL | Part 11, P11.1–P11.3 |
| 12 Services/alerts | 58 | 0/3 covered | PARTIAL | Part 12, P12.1–P12.3 |
| 13 Connectors/projects | 80 | 0/3 covered | PARTIAL | Part 13, P13.1–P13.3 |
| 14 Harness/tools | 76 | 0/3 covered | PARTIAL | Part 14, P14.1–P14.3 |
| 15 Vendor/assets | 24 | 0/3 covered | PARTIAL | Part 15, P15.1–P15.3 |

## Consolidated findings

Confidence means the cited code path or local probe was checked at PIN; it does not imply an installed-system reproduction. No row below is a CJ policy choice. P2's failed-child-row behavior is recorded as a policy observation above and excluded from defect counts.

| ID | Severity | Confidence | File:line | Policy check | Test coverage |
|---|---|---|---|---|---|
| P2-F1 | HIGH | CONFIRMED | `grants.py:369-376`; `subagents.py:161-166` | D112 ceiling bypass | No root-only or root-after-child test |
| P1-F1 | MEDIUM | CONFIRMED | `grants.py:349-352`; `agent_tools.py:198-235` | D105a web-taint gap | No web-tainted notify-card test |
| P2-F2 | MEDIUM | CONFIRMED | `agents.py:850-859` | Optional child cap bug | No child-only cap test |
| P2-F3 | MEDIUM | CONFIRMED | `agents.py:897-905`; `subagents.py:153-166` | D112 legacy-resume bypass | No post-child legacy resume test |
| P2-F4 | MEDIUM | CONFIRMED | `grants.py:290-292,398-401` | D112 per-agent cap bypass | No parent-after-child daily cap test |
| P2-F5 | MEDIUM | CONFIRMED code growth; provider impact UNVERIFIED | `agents.py:927,970-972` | No policy exception | No long-run prompt-size test |
| P3-F1 | MEDIUM | CONFIRMED | `claims.py:105-117` | Claims gate, not policy | Direct local probe; regression test absent |
| P3-F2 | MEDIUM | CONFIRMED | `claims.py:46-81,150-163` | Claims gate, not policy | Direct local probe; regression test absent |
| P3-F3 | MEDIUM | CONFIRMED | `agent_tools.py:542-558`; `claims.py:59-60` | CJ click required; proposal misread as effect | Direct local probe; regression test absent |
| P3-F4 | MEDIUM | CONFIRMED | `claims.py:84-97,135-139` | Pending card misread as effect | Direct local probes; regression test absent |
| P9-F1 | LOW | CONFIRMED | `collect.py:802-814` | Alert gap, not policy | Direct ten-file probe; boundary test absent |
| P13-F1 | LOW | CONFIRMED | `test_calendar_connector.py:44-49`; `runtime.py:1698-1705` | Time-dependent test, not product policy | Combined failure plus two isolated reruns |
| P15-F1 | LOW | CONFIRMED | `psutil-7.2.2.dist-info/RECORD:3` | Provenance metadata, not policy | Local 28-entry RECORD scan |

Counts: **1 HIGH, 9 MEDIUM, 3 LOW**. The main result is **NOT READY** because the HIGH ceiling bypass remains at PIN. This audit also leaves broad partial coverage; passing fixture tests do not certify unreviewed code or an installed system.

## Known-issue dispositions at PIN

| Earlier issue | Disposition | Evidence |
|---|---|---|
| Whole-run step ceiling bypass (s4 HIGH) | Still present | P2-F1, `grants.py:369-376` |
| Claims negation gap (s4 MEDIUM) | Still present | P3-F1, `claims.py:105-117` |
| Claims target mismatch (s4 MEDIUM) | Still present | P3-F2, `claims.py:150-163` |
| Same-day audit alert gap (s4 LOW) | Still present | P9-F1, `collect.py:802-814` |
| F1 planner unreachable from production | Fixed at PIN | `agent_work.py:128` calls `agents.run(..., planned=True)`; `agents.py:891-893` selects planner |
| Web-tainted `notify_cj` writes model-text task cards | Still present | P1-F1, `grants.py:349-352`, `agent_tools.py:198-235` |
| Propose-only Trash/Spam backs completed claim | Still present | P3-F3, `agent_tools.py:542-558`, `claims.py:59-60` |
| Any pending card kind backs completed claim | Still present | P3-F4, `claims.py:84-97,135-139` |
| Child-only `caps.run_steps` raises parent KeyError | Still present | P2-F2, `agents.py:850-859` |
| Legacy resume resets sub-agent bounds | Still present | P2-F3, `agents.py:897-905`, `subagents.py:153-166` |
| `by_child` use_ai consumes parent's daily AI cap | Still present | P2-F4, `grants.py:290-292,398-401` |
| Legacy transcript grows/repeats without a bound | Still present | P2-F5, `agents.py:927,970-972` |
| Failed planned child row stops parent after recovery | Present, accepted failed-step policy | `task_record.py:174-175`; `planner.py:152-155`; policy observation, not a defect |

## DELTA plan

The following ten ranked runs merge every PARTIAL checklist item with the confirmed integration gaps. Each run is about one risk area; together they cover all fifteen parts. All runs remain pinned to the audited commit, so they do not certify later builder changes. Do not treat a delta report as approval to install.

| Run | Risk rank | Parts/files | Why |
|---|---|---|---|
| 1 | 1 — HIGH | 1+2 (33 files): grants, approvals, agents, subagents, planner, task record | Unreviewed effect sinks and grant intersections; P2-F1 ceiling, P1-F1 web-taint, P2-F2/F3/F4/F5 contested integration edges |
| 2 | 2 — HIGH | 3+4 (26 files): claims gate, chat/Gmail effects, drafts, send cards | Four confirmed claims gaps; incomplete OAuth/transport and triage confirm reachability evidence |
| 3 | 3 — HIGH | 11 (70 files): backup, restore, deployment, installer, release scripts | Recovery/overwrite risk and unrun PowerShell matrix; P15-F1 provenance joins packaging |
| 4 | 4 — MEDIUM | 5+6 (38 files): search/privacy/SearXNG and wrapper/providers | Partial query-origin, redirect, pin, adapter and fallback evidence |
| 5 | 5 — MEDIUM | 7+8 (30 files): mail watch, event loop, memory, DB/core/config | Partial persistence, resume, migration, and notification-race evidence |
| 6 | 6 — MEDIUM | 9 (27 files): GUI server/runtime/private access/collector | Most runtime handlers and secondary auth flows unreviewed; P9-F1 alert gap |
| 7 | 7 — MEDIUM | 12 (58 files): services, workers, alerts and process control | Partial process ownership, restart/race, outbound and real Job Object evidence |
| 8 | 8 — MEDIUM | 13 (80 files): connectors, projects, file inbox, CLI and local features | Broad assigned area sampled only; P13-F1 time-dependent calendar test |
| 9 | 9 — LOW | 10 (89 files): GUI browser scripts, styles and interaction | Syntax passed but forms, stale state and rendering paths mostly unchecked |
| 10 | 10 — LOW | 14+15 (100 files): test harness, maintenance tools, vendor/assets | Full-suite isolation and maintenance scripts partial; binary provenance limited; P15-F1 RECORD mismatch |

### DELTA 1: 1+2 (33 files): grants, approvals, agents, subagents, planner, task record

~~~text
TOOL: Codex
MODEL: GPT-6 Astra
EFFORT: high

You are the independent JARVIS-ENGINE AUDITOR. Audit commit 673eb9f9ad7d56e7579f7b5e636f672af746e463 only. Read RESUME.md, the newest v1.1.20 handoff, 60_AUDIT/AUDIT_PLAN_full_codebase_20261115.md and 60_AUDIT/AUDIT_20261115_full_codebase.md. In T:\010_AITOOLS\JARVIS-ENGINE, verify T: is labeled AITOOLS, git fetch origin, then create a clean detached worktree with git worktree add --detach T:\010_AITOOLS\JARVIS-ENGINE\70_LOGS\full_codebase_delta1_673eb9f 673eb9f9ad7d56e7579f7b5e636f672af746e463. Confirm git rev-parse HEAD equals the full PIN before reading code.

Scope: Parts 1 and 2 of the plan. Trace every assigned source/test file, each permission and effect sink, grant intersection, web/mail taint, root-and-child D112 accounting, queued delegation optional caps, legacy resume state, parent daily AI attribution and transcript growth. Build focused reproductions for P2-F1 through F5 and P1-F1; distinguish policy from bypass. Record each checklist item as COVERED or PARTIAL with file:line, function or test evidence. Reproduce or refute relevant prior findings with confidence, severity and an exact safe local test. Report new findings only from this scope; no fresh full audit. Do not change production code. Write only 60_AUDIT/AUDIT_20261115_full_codebase_delta1.md in the main checkout. Put scratch output under 70_LOGS. Do not touch 999_PCARCHIVE or anything outside this project.

CJ policy (do not report as findings):
- D112: child agents have independent step budgets; run-wide ceiling = caps.run_steps or parent+children, never above 200; depth <= 2, <= 3 children per parent; per-agent rate and daily AI caps still apply. Report a bypass, not this policy.
- D113: rewritten test_a109_local_ai assertion is policy unless looser than D106.
- D106: free providers such as Groq may handle sensitive data; paid_cloud refused; AUTO falls back to local.
- Sends, Gmail Spam/Trash and permanent delete need CJ's click. Spam-filter means label JARVIS/Spam plus archive, max 20/run; never permanent delete. Inbox-watcher is PC tray/dashboard only.
- v1.1.20 installed UNQUALIFIED by CJ's waiver; this is not a finding.

No network except git fetch/push; no live Gmail/Google, Credential Manager, C:\Jarvis, installs, or external downloads. Do not stash/reset or create/move/delete tags. Another builder may run tests or install concurrently: do not touch its processes. Rerun a failing/slow timing, browser or perf test alone up to three times before reporting; load-only failure is at most LOW, and label any perf measure under load. Finish the report with unresolved evidence and exact next checks. Git add only that delta report, commit "audit: full-codebase delta1 673eb9f", push origin main and confirm the push. Remove your scratch worktree with git worktree remove (no --force); if it refuses, leave it and say so. Report the commit SHA.
~~~

### DELTA 2: 3+4 (26 files): claims gate, chat/Gmail effects, drafts, send cards

~~~text
TOOL: Codex
MODEL: GPT-6 Astra
EFFORT: high

You are the independent JARVIS-ENGINE AUDITOR. Audit commit 673eb9f9ad7d56e7579f7b5e636f672af746e463 only. Read RESUME.md, the newest v1.1.20 handoff, 60_AUDIT/AUDIT_PLAN_full_codebase_20261115.md and 60_AUDIT/AUDIT_20261115_full_codebase.md. In T:\010_AITOOLS\JARVIS-ENGINE, verify T: is labeled AITOOLS, git fetch origin, then create a clean detached worktree with git worktree add --detach T:\010_AITOOLS\JARVIS-ENGINE\70_LOGS\full_codebase_delta2_673eb9f 673eb9f9ad7d56e7579f7b5e636f672af746e463. Confirm git rev-parse HEAD equals the full PIN before reading code.

Scope: Parts 3 and 4 of the plan. Finish every partial checklist item. Reproduce P3-F1 through F4 at PIN and test target/negation/proposal/pending-card combinations. Trace all assigned Gmail OAuth, transport, triage, send-card and draft paths, including whether gmail_triage_mcp confirm is production reachable. Preserve CJ-click rules. Record each checklist item as COVERED or PARTIAL with file:line, function or test evidence. Reproduce or refute relevant prior findings with confidence, severity and an exact safe local test. Report new findings only from this scope; no fresh full audit. Do not change production code. Write only 60_AUDIT/AUDIT_20261115_full_codebase_delta2.md in the main checkout. Put scratch output under 70_LOGS. Do not touch 999_PCARCHIVE or anything outside this project.

CJ policy (do not report as findings):
- D112: child agents have independent step budgets; run-wide ceiling = caps.run_steps or parent+children, never above 200; depth <= 2, <= 3 children per parent; per-agent rate and daily AI caps still apply. Report a bypass, not this policy.
- D113: rewritten test_a109_local_ai assertion is policy unless looser than D106.
- D106: free providers such as Groq may handle sensitive data; paid_cloud refused; AUTO falls back to local.
- Sends, Gmail Spam/Trash and permanent delete need CJ's click. Spam-filter means label JARVIS/Spam plus archive, max 20/run; never permanent delete. Inbox-watcher is PC tray/dashboard only.
- v1.1.20 installed UNQUALIFIED by CJ's waiver; this is not a finding.

No network except git fetch/push; no live Gmail/Google, Credential Manager, C:\Jarvis, installs, or external downloads. Do not stash/reset or create/move/delete tags. Another builder may run tests or install concurrently: do not touch its processes. Rerun a failing/slow timing, browser or perf test alone up to three times before reporting; load-only failure is at most LOW, and label any perf measure under load. Finish the report with unresolved evidence and exact next checks. Git add only that delta report, commit "audit: full-codebase delta2 673eb9f", push origin main and confirm the push. Remove your scratch worktree with git worktree remove (no --force); if it refuses, leave it and say so. Report the commit SHA.
~~~

### DELTA 3: 11 (70 files): backup, restore, deployment, installer, release scripts

~~~text
TOOL: Codex
MODEL: GPT-6 Astra
EFFORT: high

You are the independent JARVIS-ENGINE AUDITOR. Audit commit 673eb9f9ad7d56e7579f7b5e636f672af746e463 only. Read RESUME.md, the newest v1.1.20 handoff, 60_AUDIT/AUDIT_PLAN_full_codebase_20261115.md and 60_AUDIT/AUDIT_20261115_full_codebase.md. In T:\010_AITOOLS\JARVIS-ENGINE, verify T: is labeled AITOOLS, git fetch origin, then create a clean detached worktree with git worktree add --detach T:\010_AITOOLS\JARVIS-ENGINE\70_LOGS\full_codebase_delta3_673eb9f 673eb9f9ad7d56e7579f7b5e636f672af746e463. Confirm git rev-parse HEAD equals the full PIN before reading code.

Scope: Part 11 of the plan, plus P15-F1 only where it affects release packaging. Finish backup/restore hash, schema, cleanup and overwrite guards; inspect every assigned installer/deploy/recovery script and test. Use only disposable roots under 70_LOGS; where AITOOLS guard makes a positive test impossible, mark it UNVERIFIED and specify the compliant external test for CJ. Do not run an install or touch C:\Jarvis. Record each checklist item as COVERED or PARTIAL with file:line, function or test evidence. Reproduce or refute relevant prior findings with confidence, severity and an exact safe local test. Report new findings only from this scope; no fresh full audit. Do not change production code. Write only 60_AUDIT/AUDIT_20261115_full_codebase_delta3.md in the main checkout. Put scratch output under 70_LOGS. Do not touch 999_PCARCHIVE or anything outside this project.

CJ policy (do not report as findings):
- D112: child agents have independent step budgets; run-wide ceiling = caps.run_steps or parent+children, never above 200; depth <= 2, <= 3 children per parent; per-agent rate and daily AI caps still apply. Report a bypass, not this policy.
- D113: rewritten test_a109_local_ai assertion is policy unless looser than D106.
- D106: free providers such as Groq may handle sensitive data; paid_cloud refused; AUTO falls back to local.
- Sends, Gmail Spam/Trash and permanent delete need CJ's click. Spam-filter means label JARVIS/Spam plus archive, max 20/run; never permanent delete. Inbox-watcher is PC tray/dashboard only.
- v1.1.20 installed UNQUALIFIED by CJ's waiver; this is not a finding.

No network except git fetch/push; no live Gmail/Google, Credential Manager, C:\Jarvis, installs, or external downloads. Do not stash/reset or create/move/delete tags. Another builder may run tests or install concurrently: do not touch its processes. Rerun a failing/slow timing, browser or perf test alone up to three times before reporting; load-only failure is at most LOW, and label any perf measure under load. Finish the report with unresolved evidence and exact next checks. Git add only that delta report, commit "audit: full-codebase delta3 673eb9f", push origin main and confirm the push. Remove your scratch worktree with git worktree remove (no --force); if it refuses, leave it and say so. Report the commit SHA.
~~~

### DELTA 4: 5+6 (38 files): search/privacy/SearXNG and wrapper/providers

~~~text
TOOL: Codex
MODEL: GPT-6 Astra
EFFORT: high

You are the independent JARVIS-ENGINE AUDITOR. Audit commit 673eb9f9ad7d56e7579f7b5e636f672af746e463 only. Read RESUME.md, the newest v1.1.20 handoff, 60_AUDIT/AUDIT_PLAN_full_codebase_20261115.md and 60_AUDIT/AUDIT_20261115_full_codebase.md. In T:\010_AITOOLS\JARVIS-ENGINE, verify T: is labeled AITOOLS, git fetch origin, then create a clean detached worktree with git worktree add --detach T:\010_AITOOLS\JARVIS-ENGINE\70_LOGS\full_codebase_delta4_673eb9f 673eb9f9ad7d56e7579f7b5e636f672af746e463. Confirm git rev-parse HEAD equals the full PIN before reading code.

Scope: Parts 5 and 6 of the plan. Finish assigned-file review, caller origin/taint/query-privacy checks, public-fetch redirects/private-address refusal, SearXNG pin/startup, adapter/key/redaction paths, D106 AUTO local fallback and cap-before-call. Use fake/local transports only. Record each checklist item as COVERED or PARTIAL with file:line, function or test evidence. Reproduce or refute relevant prior findings with confidence, severity and an exact safe local test. Report new findings only from this scope; no fresh full audit. Do not change production code. Write only 60_AUDIT/AUDIT_20261115_full_codebase_delta4.md in the main checkout. Put scratch output under 70_LOGS. Do not touch 999_PCARCHIVE or anything outside this project.

CJ policy (do not report as findings):
- D112: child agents have independent step budgets; run-wide ceiling = caps.run_steps or parent+children, never above 200; depth <= 2, <= 3 children per parent; per-agent rate and daily AI caps still apply. Report a bypass, not this policy.
- D113: rewritten test_a109_local_ai assertion is policy unless looser than D106.
- D106: free providers such as Groq may handle sensitive data; paid_cloud refused; AUTO falls back to local.
- Sends, Gmail Spam/Trash and permanent delete need CJ's click. Spam-filter means label JARVIS/Spam plus archive, max 20/run; never permanent delete. Inbox-watcher is PC tray/dashboard only.
- v1.1.20 installed UNQUALIFIED by CJ's waiver; this is not a finding.

No network except git fetch/push; no live Gmail/Google, Credential Manager, C:\Jarvis, installs, or external downloads. Do not stash/reset or create/move/delete tags. Another builder may run tests or install concurrently: do not touch its processes. Rerun a failing/slow timing, browser or perf test alone up to three times before reporting; load-only failure is at most LOW, and label any perf measure under load. Finish the report with unresolved evidence and exact next checks. Git add only that delta report, commit "audit: full-codebase delta4 673eb9f", push origin main and confirm the push. Remove your scratch worktree with git worktree remove (no --force); if it refuses, leave it and say so. Report the commit SHA.
~~~

### DELTA 5: 7+8 (30 files): mail watch, event loop, memory, DB/core/config

~~~text
TOOL: Codex
MODEL: GPT-6 Astra
EFFORT: high

You are the independent JARVIS-ENGINE AUDITOR. Audit commit 673eb9f9ad7d56e7579f7b5e636f672af746e463 only. Read RESUME.md, the newest v1.1.20 handoff, 60_AUDIT/AUDIT_PLAN_full_codebase_20261115.md and 60_AUDIT/AUDIT_20261115_full_codebase.md. In T:\010_AITOOLS\JARVIS-ENGINE, verify T: is labeled AITOOLS, git fetch origin, then create a clean detached worktree with git worktree add --detach T:\010_AITOOLS\JARVIS-ENGINE\70_LOGS\full_codebase_delta5_673eb9f 673eb9f9ad7d56e7579f7b5e636f672af746e463. Confirm git rev-parse HEAD equals the full PIN before reading code.

Scope: Parts 7 and 8 of the plan. Finish all assigned files/checklist items, including notification/personal-task lifecycle, F2 event-loop dedupe/retention, DB migrations/callers, core state writes, keystore boundaries and crash interleavings. Use local fixtures; do not access Credential Manager or live mail. Record each checklist item as COVERED or PARTIAL with file:line, function or test evidence. Reproduce or refute relevant prior findings with confidence, severity and an exact safe local test. Report new findings only from this scope; no fresh full audit. Do not change production code. Write only 60_AUDIT/AUDIT_20261115_full_codebase_delta5.md in the main checkout. Put scratch output under 70_LOGS. Do not touch 999_PCARCHIVE or anything outside this project.

CJ policy (do not report as findings):
- D112: child agents have independent step budgets; run-wide ceiling = caps.run_steps or parent+children, never above 200; depth <= 2, <= 3 children per parent; per-agent rate and daily AI caps still apply. Report a bypass, not this policy.
- D113: rewritten test_a109_local_ai assertion is policy unless looser than D106.
- D106: free providers such as Groq may handle sensitive data; paid_cloud refused; AUTO falls back to local.
- Sends, Gmail Spam/Trash and permanent delete need CJ's click. Spam-filter means label JARVIS/Spam plus archive, max 20/run; never permanent delete. Inbox-watcher is PC tray/dashboard only.
- v1.1.20 installed UNQUALIFIED by CJ's waiver; this is not a finding.

No network except git fetch/push; no live Gmail/Google, Credential Manager, C:\Jarvis, installs, or external downloads. Do not stash/reset or create/move/delete tags. Another builder may run tests or install concurrently: do not touch its processes. Rerun a failing/slow timing, browser or perf test alone up to three times before reporting; load-only failure is at most LOW, and label any perf measure under load. Finish the report with unresolved evidence and exact next checks. Git add only that delta report, commit "audit: full-codebase delta5 673eb9f", push origin main and confirm the push. Remove your scratch worktree with git worktree remove (no --force); if it refuses, leave it and say so. Report the commit SHA.
~~~

### DELTA 6: 9 (27 files): GUI server/runtime/private access/collector

~~~text
TOOL: Codex
MODEL: GPT-6 Astra
EFFORT: high

You are the independent JARVIS-ENGINE AUDITOR. Audit commit 673eb9f9ad7d56e7579f7b5e636f672af746e463 only. Read RESUME.md, the newest v1.1.20 handoff, 60_AUDIT/AUDIT_PLAN_full_codebase_20261115.md and 60_AUDIT/AUDIT_20261115_full_codebase.md. In T:\010_AITOOLS\JARVIS-ENGINE, verify T: is labeled AITOOLS, git fetch origin, then create a clean detached worktree with git worktree add --detach T:\010_AITOOLS\JARVIS-ENGINE\70_LOGS\full_codebase_delta6_673eb9f 673eb9f9ad7d56e7579f7b5e636f672af746e463. Confirm git rev-parse HEAD equals the full PIN before reading code.

Scope: Part 9 of the plan. Review every assigned runtime handler and state-changing route, session/Host/Origin/token checks, private-access body races, GUI collector and P9-F1 same-day alert boundary. Use local HTTP fixtures only; no installed Jarvis endpoint. Record each checklist item as COVERED or PARTIAL with file:line, function or test evidence. Reproduce or refute relevant prior findings with confidence, severity and an exact safe local test. Report new findings only from this scope; no fresh full audit. Do not change production code. Write only 60_AUDIT/AUDIT_20261115_full_codebase_delta6.md in the main checkout. Put scratch output under 70_LOGS. Do not touch 999_PCARCHIVE or anything outside this project.

CJ policy (do not report as findings):
- D112: child agents have independent step budgets; run-wide ceiling = caps.run_steps or parent+children, never above 200; depth <= 2, <= 3 children per parent; per-agent rate and daily AI caps still apply. Report a bypass, not this policy.
- D113: rewritten test_a109_local_ai assertion is policy unless looser than D106.
- D106: free providers such as Groq may handle sensitive data; paid_cloud refused; AUTO falls back to local.
- Sends, Gmail Spam/Trash and permanent delete need CJ's click. Spam-filter means label JARVIS/Spam plus archive, max 20/run; never permanent delete. Inbox-watcher is PC tray/dashboard only.
- v1.1.20 installed UNQUALIFIED by CJ's waiver; this is not a finding.

No network except git fetch/push; no live Gmail/Google, Credential Manager, C:\Jarvis, installs, or external downloads. Do not stash/reset or create/move/delete tags. Another builder may run tests or install concurrently: do not touch its processes. Rerun a failing/slow timing, browser or perf test alone up to three times before reporting; load-only failure is at most LOW, and label any perf measure under load. Finish the report with unresolved evidence and exact next checks. Git add only that delta report, commit "audit: full-codebase delta6 673eb9f", push origin main and confirm the push. Remove your scratch worktree with git worktree remove (no --force); if it refuses, leave it and say so. Report the commit SHA.
~~~

### DELTA 7: 12 (58 files): services, workers, alerts and process control

~~~text
TOOL: Codex
MODEL: GPT-6 Astra
EFFORT: high

You are the independent JARVIS-ENGINE AUDITOR. Audit commit 673eb9f9ad7d56e7579f7b5e636f672af746e463 only. Read RESUME.md, the newest v1.1.20 handoff, 60_AUDIT/AUDIT_PLAN_full_codebase_20261115.md and 60_AUDIT/AUDIT_20261115_full_codebase.md. In T:\010_AITOOLS\JARVIS-ENGINE, verify T: is labeled AITOOLS, git fetch origin, then create a clean detached worktree with git worktree add --detach T:\010_AITOOLS\JARVIS-ENGINE\70_LOGS\full_codebase_delta7_673eb9f 673eb9f9ad7d56e7579f7b5e636f672af746e463. Confirm git rev-parse HEAD equals the full PIN before reading code.

Scope: Part 12 of the plan. Finish assigned service and tray source/test files, supervisor launch/stop/restart, worker and scheduler recovery, alert channel bounds/dedupe/retry, outbound worker cap and inherited process ownership. Use fake processes; do not stop or inspect unrelated running processes. State what needs an isolated Windows process-tree drill. Record each checklist item as COVERED or PARTIAL with file:line, function or test evidence. Reproduce or refute relevant prior findings with confidence, severity and an exact safe local test. Report new findings only from this scope; no fresh full audit. Do not change production code. Write only 60_AUDIT/AUDIT_20261115_full_codebase_delta7.md in the main checkout. Put scratch output under 70_LOGS. Do not touch 999_PCARCHIVE or anything outside this project.

CJ policy (do not report as findings):
- D112: child agents have independent step budgets; run-wide ceiling = caps.run_steps or parent+children, never above 200; depth <= 2, <= 3 children per parent; per-agent rate and daily AI caps still apply. Report a bypass, not this policy.
- D113: rewritten test_a109_local_ai assertion is policy unless looser than D106.
- D106: free providers such as Groq may handle sensitive data; paid_cloud refused; AUTO falls back to local.
- Sends, Gmail Spam/Trash and permanent delete need CJ's click. Spam-filter means label JARVIS/Spam plus archive, max 20/run; never permanent delete. Inbox-watcher is PC tray/dashboard only.
- v1.1.20 installed UNQUALIFIED by CJ's waiver; this is not a finding.

No network except git fetch/push; no live Gmail/Google, Credential Manager, C:\Jarvis, installs, or external downloads. Do not stash/reset or create/move/delete tags. Another builder may run tests or install concurrently: do not touch its processes. Rerun a failing/slow timing, browser or perf test alone up to three times before reporting; load-only failure is at most LOW, and label any perf measure under load. Finish the report with unresolved evidence and exact next checks. Git add only that delta report, commit "audit: full-codebase delta7 673eb9f", push origin main and confirm the push. Remove your scratch worktree with git worktree remove (no --force); if it refuses, leave it and say so. Report the commit SHA.
~~~

### DELTA 8: 13 (80 files): connectors, projects, file inbox, CLI and local features

~~~text
TOOL: Codex
MODEL: GPT-6 Astra
EFFORT: high

You are the independent JARVIS-ENGINE AUDITOR. Audit commit 673eb9f9ad7d56e7579f7b5e636f672af746e463 only. Read RESUME.md, the newest v1.1.20 handoff, 60_AUDIT/AUDIT_PLAN_full_codebase_20261115.md and 60_AUDIT/AUDIT_20261115_full_codebase.md. In T:\010_AITOOLS\JARVIS-ENGINE, verify T: is labeled AITOOLS, git fetch origin, then create a clean detached worktree with git worktree add --detach T:\010_AITOOLS\JARVIS-ENGINE\70_LOGS\full_codebase_delta8_673eb9f 673eb9f9ad7d56e7579f7b5e636f672af746e463. Confirm git rev-parse HEAD equals the full PIN before reading code.

Scope: Part 13 of the plan. Finish every assigned connector/project/file/CLI/local-feature source and test, path and approval checks before effects, token/data minimization, uncertain-state recovery and outbound boundaries. Reproduce P13-F1 with a frozen local clock and test it at a day boundary. Use fakes; no live Google service. Record each checklist item as COVERED or PARTIAL with file:line, function or test evidence. Reproduce or refute relevant prior findings with confidence, severity and an exact safe local test. Report new findings only from this scope; no fresh full audit. Do not change production code. Write only 60_AUDIT/AUDIT_20261115_full_codebase_delta8.md in the main checkout. Put scratch output under 70_LOGS. Do not touch 999_PCARCHIVE or anything outside this project.

CJ policy (do not report as findings):
- D112: child agents have independent step budgets; run-wide ceiling = caps.run_steps or parent+children, never above 200; depth <= 2, <= 3 children per parent; per-agent rate and daily AI caps still apply. Report a bypass, not this policy.
- D113: rewritten test_a109_local_ai assertion is policy unless looser than D106.
- D106: free providers such as Groq may handle sensitive data; paid_cloud refused; AUTO falls back to local.
- Sends, Gmail Spam/Trash and permanent delete need CJ's click. Spam-filter means label JARVIS/Spam plus archive, max 20/run; never permanent delete. Inbox-watcher is PC tray/dashboard only.
- v1.1.20 installed UNQUALIFIED by CJ's waiver; this is not a finding.

No network except git fetch/push; no live Gmail/Google, Credential Manager, C:\Jarvis, installs, or external downloads. Do not stash/reset or create/move/delete tags. Another builder may run tests or install concurrently: do not touch its processes. Rerun a failing/slow timing, browser or perf test alone up to three times before reporting; load-only failure is at most LOW, and label any perf measure under load. Finish the report with unresolved evidence and exact next checks. Git add only that delta report, commit "audit: full-codebase delta8 673eb9f", push origin main and confirm the push. Remove your scratch worktree with git worktree remove (no --force); if it refuses, leave it and say so. Report the commit SHA.
~~~

### DELTA 9: 10 (89 files): GUI browser scripts, styles and interaction

~~~text
TOOL: Codex
MODEL: GPT-6 Astra
EFFORT: high

You are the independent JARVIS-ENGINE AUDITOR. Audit commit 673eb9f9ad7d56e7579f7b5e636f672af746e463 only. Read RESUME.md, the newest v1.1.20 handoff, 60_AUDIT/AUDIT_PLAN_full_codebase_20261115.md and 60_AUDIT/AUDIT_20261115_full_codebase.md. In T:\010_AITOOLS\JARVIS-ENGINE, verify T: is labeled AITOOLS, git fetch origin, then create a clean detached worktree with git worktree add --detach T:\010_AITOOLS\JARVIS-ENGINE\70_LOGS\full_codebase_delta9_673eb9f 673eb9f9ad7d56e7579f7b5e636f672af746e463. Confirm git rev-parse HEAD equals the full PIN before reading code.

Scope: Part 10 of the plan. Review each assigned browser asset and interaction, all state-changing form payloads, unsafe DOM sinks, stale-state handling, grants/limits displays and packaging links. Use local fixture/browser tests only and report visual flows that remain unverified. Record each checklist item as COVERED or PARTIAL with file:line, function or test evidence. Reproduce or refute relevant prior findings with confidence, severity and an exact safe local test. Report new findings only from this scope; no fresh full audit. Do not change production code. Write only 60_AUDIT/AUDIT_20261115_full_codebase_delta9.md in the main checkout. Put scratch output under 70_LOGS. Do not touch 999_PCARCHIVE or anything outside this project.

CJ policy (do not report as findings):
- D112: child agents have independent step budgets; run-wide ceiling = caps.run_steps or parent+children, never above 200; depth <= 2, <= 3 children per parent; per-agent rate and daily AI caps still apply. Report a bypass, not this policy.
- D113: rewritten test_a109_local_ai assertion is policy unless looser than D106.
- D106: free providers such as Groq may handle sensitive data; paid_cloud refused; AUTO falls back to local.
- Sends, Gmail Spam/Trash and permanent delete need CJ's click. Spam-filter means label JARVIS/Spam plus archive, max 20/run; never permanent delete. Inbox-watcher is PC tray/dashboard only.
- v1.1.20 installed UNQUALIFIED by CJ's waiver; this is not a finding.

No network except git fetch/push; no live Gmail/Google, Credential Manager, C:\Jarvis, installs, or external downloads. Do not stash/reset or create/move/delete tags. Another builder may run tests or install concurrently: do not touch its processes. Rerun a failing/slow timing, browser or perf test alone up to three times before reporting; load-only failure is at most LOW, and label any perf measure under load. Finish the report with unresolved evidence and exact next checks. Git add only that delta report, commit "audit: full-codebase delta9 673eb9f", push origin main and confirm the push. Remove your scratch worktree with git worktree remove (no --force); if it refuses, leave it and say so. Report the commit SHA.
~~~

### DELTA 10: 14+15 (100 files): test harness, maintenance tools, vendor/assets

~~~text
TOOL: Codex
MODEL: GPT-6 Astra
EFFORT: high

You are the independent JARVIS-ENGINE AUDITOR. Audit commit 673eb9f9ad7d56e7579f7b5e636f672af746e463 only. Read RESUME.md, the newest v1.1.20 handoff, 60_AUDIT/AUDIT_PLAN_full_codebase_20261115.md and 60_AUDIT/AUDIT_20261115_full_codebase.md. In T:\010_AITOOLS\JARVIS-ENGINE, verify T: is labeled AITOOLS, git fetch origin, then create a clean detached worktree with git worktree add --detach T:\010_AITOOLS\JARVIS-ENGINE\70_LOGS\full_codebase_delta10_673eb9f 673eb9f9ad7d56e7579f7b5e636f672af746e463. Confirm git rev-parse HEAD equals the full PIN before reading code.

Scope: Parts 14 and 15 of the plan. Review remaining test helpers and maintenance scripts, suite discovery/count/isolation and fake-provider blind spots; finish local asset/RECORD/license/hash checks, including P15-F1. Do not fetch vendor assets or install packages. Mark upstream authenticity and binary semantics UNVERIFIED with exact follow-up checks. Record each checklist item as COVERED or PARTIAL with file:line, function or test evidence. Reproduce or refute relevant prior findings with confidence, severity and an exact safe local test. Report new findings only from this scope; no fresh full audit. Do not change production code. Write only 60_AUDIT/AUDIT_20261115_full_codebase_delta10.md in the main checkout. Put scratch output under 70_LOGS. Do not touch 999_PCARCHIVE or anything outside this project.

CJ policy (do not report as findings):
- D112: child agents have independent step budgets; run-wide ceiling = caps.run_steps or parent+children, never above 200; depth <= 2, <= 3 children per parent; per-agent rate and daily AI caps still apply. Report a bypass, not this policy.
- D113: rewritten test_a109_local_ai assertion is policy unless looser than D106.
- D106: free providers such as Groq may handle sensitive data; paid_cloud refused; AUTO falls back to local.
- Sends, Gmail Spam/Trash and permanent delete need CJ's click. Spam-filter means label JARVIS/Spam plus archive, max 20/run; never permanent delete. Inbox-watcher is PC tray/dashboard only.
- v1.1.20 installed UNQUALIFIED by CJ's waiver; this is not a finding.

No network except git fetch/push; no live Gmail/Google, Credential Manager, C:\Jarvis, installs, or external downloads. Do not stash/reset or create/move/delete tags. Another builder may run tests or install concurrently: do not touch its processes. Rerun a failing/slow timing, browser or perf test alone up to three times before reporting; load-only failure is at most LOW, and label any perf measure under load. Finish the report with unresolved evidence and exact next checks. Git add only that delta report, commit "audit: full-codebase delta10 673eb9f", push origin main and confirm the push. Remove your scratch worktree with git worktree remove (no --force); if it refuses, leave it and say so. Report the commit SHA.
~~~

## Plain-language summary for CJ

The audit is not yet trustworthy as a complete sign-off: all fifteen parts have partial checklist coverage.
A confirmed HIGH whole-run step ceiling bypass remains at the audited commit.
Other gaps include claims proof, web-tainted task cards, resume/accounting, and recovery/GUI paths.
Ten ranked DELTA runs cover the unfinished checks; run DELTA 1 first.
The unqualified install waiver is recorded as policy, not as a finding.
