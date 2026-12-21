# HANDOFF 2026-12-02 — v1.1.35 BUILD (D152): sub-agents (research child), route-reason codes, unchecked claims, Brave dropped

Builder: Claude Code (Opus 5.5), unattended under **D152** (D144-D151 terms carry). Labels: CONFIRMED (ran and saw) /
UNVERIFIED / HYPOTHESIS. Live v1.1.34 untouched in this phase (read-only `mode=ro` reads only).

## Phase A (read-only) — `70_LOGS/v1135/v1135_A_subagents_report.md`
- CONFIRMED: sub-agents have never run live: 0 `agent_link`, 0 `agent_management_policy`, 0 `agent_lifecycle`, 0
  `agent_delegation`, 0 `manage_agents` task steps ever (`v1135_grants_read.txt`). CJ's two optional grant changes are
  NOT made (research-helper `use_ai` 30/h 200/day; send-card-check Gmail grant 20 active).
- CONFIRMED (code elimination + offline reproduction): task 627's 2 local answers = `subscription_lanes.admit` ->
  `refused_privacy` (logged `refused_class`): the AI-authored privacy tiers read the whole answer prompt, public page
  excerpts included. CJ's question, headings, titles, addresses, snippets and every stored quote classify ALLOW
  (`v1135_A_627_classify.txt`), so the trigger was page text. Which rule: HYPOTHESIS (page text is never stored; test:
  re-fetch the 10 pages and rebuild the two prompts).

## What changed and why (Phase B, test-first; RED `70_LOGS/v1135/v1135_red.txt` 49/67 on `4203871`)
1. **Sub-agent (item 1)** `cited_research.py`: a Deep run whose plan has 2+ sub-queries hands the LAST one to ONE child,
   `research-helper.sub-1`, right after planning. The child is part of research-helper's own fixed workflow (not a stored
   or linked agent): tools = research-helper's own LIVE `use_ai`, `web_search`, `web_fetch` grants with the same scope and
   limits, read fresh at every use (`child_grants`; never wider; no other tool), through `grants.use` (permission layer
   `subagent/child_tool`, kill, pause, cancel, taints, rate caps for child AND parent via `by_child` rows). Its searches,
   pages and AI calls come out of the parent run's caps (share: 1 search, <= 3 pages, <= 1 + claims AI calls); the
   parent's AI-calls-a-day cap counts children. Limits: depth 1, 1 child per run (and `subagents.MAX_CHILDREN`), the
   parent's `max_tokens`, `CHILD_SECONDS` 240, its AI share. Cancel / pause / kill reach it at its next step and end a
   model call in flight. Trace: F1 task record (mode `incremental`): research-helper `manage_agents` step
   `{"action":"run","child":...,"sub_query":n}` -> the child's own `web_search` / `web_fetch` rows (`parent_step`) ->
   result evidence (child, budget, steps, claims kept / unchecked / removed, sources, AI calls, seconds); action log
   `subagent_started` / `subagent_done|failed`; the report's `children` list. The child's checked claims ARE that section
   of the parent's report (citing its pages, marked "by sub-agent"); its pages also feed the overview. A child that fails
   leaves its sub-query to the parent (a privacy-refused search drops it, as for the parent).
2. **Route reason (item 2)** `wrapper.py`, `trace.py`, `subscription_lanes.py`, `db.py`, `calls.js`: every skipped
   provider row records ONE fixed code in `call_log.route_reason` (**migration 48**; `trace.ROUTE_REASONS`; anything else
   is stored as `other`). `trace.timing` gives each fallback its reason and `left` = the first provider in line the call
   left and why; the dashboard's Recent AI calls table has a "Why it left" column. **Task-627 fix:** a PUBLIC research
   run's answer call names its excerpt entries (`public_web`); `admit_detail` classifies the prompt without them; a
   secret anywhere still refuses; an entry not in the prompt refuses; a private (D143) call (`private_route`) and a mail
   call ignore it. Only `cited_research` passes it (test).
3. **Unchecked claims (item 3)**: a claim whose support check never ran stays in its section after the verified ones,
   marked unchecked (report, markdown "### Unchecked claims", Research Desk "(unchecked: ...)"); `check.unchecked`;
   not counted in `verified` / `pass_rate`; citation `verified: false`; `sourced_facts` verified only. "Does not support"
   and "quote not on page" are still removed.
4. **Brave dropped (item 4)**: `research_desk.BUILTIN_ENGINES = "google cse,yahoo"`; the 3 s gap stays.
5. **Builder review fixes** (`b36eef9`, a review sub-agent found no blocker, 9 LOW; RED `v1135_red_review.txt`): an
   interrupted research run fails `interrupted` as before (not `uncertain_tool_completion` / re-queued); the record state
   is the run's; only a privacy refusal drops the child's sub-query; child section keyed by index (heading collisions);
   an unexpected child error is recorded; report wording names unchecked claims; the private child skips private result
   URLs like the parent. Not changed (LOW, logged): with a record present the run-wide step ceiling counts record rows
   only (the parent's own search / page caps still bound it); CJ has no separate off switch for the research child (it
   uses no grant research-helper does not already hold; pause / kill / revoke stop it).
6. Tests changed on purpose: `test_v1129b_research` (2: unchecked claims now shown), `test_v1134` (engine list),
   `test_engine_db` / `test_v1128_partb` (schema 48). Re-pin `04d4282`.
7. **Full suite run 1** at `04d4282` (`70_LOGS/v1135_full_clean_run1.txt`): Ran 2814, FAILED (failures=1, skipped=17):
   `test_step2_gates.SpawnSites.test_engine_network_is_only_the_http_client` matched the word for the Python HTTP library
   inside a NEW COMMENT in `research_desk.py` (quoting brave's upstream message). Comment reworded (`510be52`, code
   unchanged), re-pin `62fd9f6`. **Full suite run 2 at `62fd9f6`: Ran 2814, OK (skipped=17), exit 0** (2117 s, NORMAL
   priority, clean clone, GPU auto; `70_LOGS/v1135_full_clean.txt`, `v1135_suite_cpu.csv`, summary: peak CPU 47 %,
   live healthz missed 0 of 182, worst heartbeat 21.1 s). Two runs, not one: the first found a real (wording) defect;
   the passing run is on the code that ships.

## Files touched
20_SRC/jarvis_engine: `cited_research.py`, `wrapper.py`, `subscription_lanes.py`, `trace.py`, `db.py`,
`research_desk.py`, `agent_work.py`, `registry.json`; 20_SRC/jarvis_gui/static: `calls.js`, `research-desk.js`;
40_TESTS: `test_v1135_route.py`, `test_v1135_unchecked.py`, `test_v1135_subagent.py`, `test_v1135_engines.py` (new) and
the 4 above; RESUME.md (D152), 10_DOCS/RELEASES.md (v1.1.34 tag wording note); 70_LOGS/v1135/*, `70_LOGS/v1135_*`.

## How to run and test
From `40_TESTS`: `python -B -m unittest test_v1135_route test_v1135_unchecked test_v1135_subagent test_v1135_engines`
(focused set of 20 modules: `70_LOGS/v1135/v1135_focused_green.txt`, Ran 499 OK). Full suite:
`70_LOGS/v1135_full_clean.ps1 -Commit 62fd9f6` (clean clone, NORMAL priority, GPU-first).

## CONFIRMED vs UNVERIFIED
- CONFIRMED: RED then GREEN for every item (logs above); focused 499 OK; Full suite run 2 at `62fd9f6`: 2814 OK.
- UNVERIFIED (live, Phase D): the child live on the installed engine; the cancel reaching a live child; the Claude lane
  taking public excerpt prompts live; route reasons in the live timing view; Brave gone from live queries.

## Known issues and limitations
- The task-627 rule is a HYPOTHESIS (see Phase A).
- D152 builder readings for CJ: (a) the research child is part of research-helper's run, needing no `manage_agents`
  grant, link or delegation policy (those govern linked agents, unchanged); (b) "children count against the parent's AI
  budgets" = the run caps, the grant's hour / day limits and research-helper's AI-calls-a-day (which now counts
  `by_child` rows in research runs; D112's per-agent daily cap is unchanged elsewhere).
- A research run interrupted by an engine restart is not resumed (as before).

## Fix round 1 (audit r1 NOT READY, `60_AUDIT/AUDIT_20261202_v1135_r1.md`, Codex commit `34a910e` pushed unchanged)
- HIGH (CONFIRMED by the auditor's offline reproduction): `public_web` was accepted from ANY `wrapper.call` caller as
  plain text, so an AI-authored prompt with a phone number could pass the Claude-lane privacy check by naming itself.
  Fix (`06723f7`, test-first: RED `70_LOGS/v1135/v1135_r1fix_red.txt`, the reproduction included; GREEN focused 517 OK
  `v1135_r1fix_green.txt`; re-pin `2e1fe39`): (1) `cited_research.public_web_token` registers a one-call opaque token
  only for entries whose passage is in the normalised text of a page THIS PUBLIC run fetched (`run.texts`, read through
  the web_fetch grant), each entry ending with exactly its passage; never in a private run; dropped after the call;
  (2) `subscription_lanes.admit_detail` accepts only a registered token (a text list, unknown or used token is refused
  `public_web_mismatch`); (3) `wrapper` forwards the token only when the frame-derived caller is
  `jarvis_engine.cited_research.ask` (`wrapper.PUBLIC_WEB_CALLER`); any other caller's token is dropped (full tiers).
- LOW (logged, not fixed, D144): the child's 240 s limit does not interrupt a web search / fetch already in flight (the
  request's own timeout bounds it); a revoke of `use_ai` lands on the next use, not on a model call already admitted.
