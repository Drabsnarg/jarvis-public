# HANDOFF 2026-11-30 — v1.1.31 BUILD (D145 phase D): the Claude subscription lane as main brain

Builder: Claude Code (Opus 5.5), unattended under **D145** (gate met: v1.1.30 ACCEPTED, `HANDOFF_20261130_v1130_install.md`).
Scope = D144's v1.1.30 scope as recorded (D142 built), items 1-6. Labels: CONFIRMED (run and seen), UNVERIFIED, HYPOTHESIS.

## Audited HEAD and scope
**Audited HEAD: `ef428db`.** Scope for the audit: `v1.1.30` tag (`7fe9369`)..`ef428db`: `f712540` the build (code + tests),
`ef428db` registry re-pin (8 sha256 values only). Later commits are docs / evidence only (check with `git diff-tree`).

## What changed (each test-first; tests `40_TESTS/test_v1131_claude_brain.py`, 30)
1. **Mail (D142).** `wrapper._call`: a `mail_tainted=True` call keeps only providers `lanes.mail_ok` accepts: the built-in
   `claude -p` subscription lane and local; every other candidate (Codex, Groq, Cerebras, OpenRouter, every runtime
   provider from CJ's role chain) is skipped `refused_class` before any attempt. `subscription_lanes.admit`: the Claude
   lane admits `mail_tainted=True` (origin + permission checks kept; the only privacy rule for mail is an accidental
   secret -> `refused_privacy`); Codex and unknown taint (`None`) still `refused_mail_taint` (fail closed, D121). Private
   research with mail: Claude + local, never Groq (`lanes.private_research_chain(mail=True)`); Groq keeps D143's
   research allowance for mail-free private research.
2. **Brain chain.** New mode `claude_first` (`brain.MODES`, `agents.MODELS`, Settings and both agent model pickers):
   `brain.claude_first` orders the built-in Claude subscription lane, then the built-in Groq (only where the lane lists
   it and the class allows free cloud), then local; Codex, Cerebras, OpenRouter and runtime providers are left out. It
   falls back on refusal, cap, timeout or error (the cap rule now continues for `claude_first` on every class) and is not
   a forced mode (no `brain_forced_failed` alert). The spam judge is forced `mode="local"`; research support checks were
   already local. **Effective chain per job:** `brain.effective_chains` -> `/api/brain/status` `jobs` -> Settings ("Which
   AI answers each job, in order"); an agent with a Gmail grant shows its mail chain.
3. **Private entry paths.** `cited_research.guard`: a model-written question (chat card, delegated task) is no longer
   local-only (supersedes D143 reading (c)); `cited_research.start` (Research Desk) checks CJ's question as `cj_typed`
   (D100r1: only an accidental secret refused; supersedes reading (e)); search / fetch boundaries unchanged.
4. **Settings.** The builder may NOT set the Claude cap, brain modes or agent models: `subscription_lanes.set_cap`
   refuses a non-CJ actor (tested), `brain.set_mode` and `agents.edit` call `_cj(actor)` first (code read, CONFIRMED).
   Nothing was set. CJ's clicks are listed below.
5. **Prompt injection.** Hostile mail text with plans answered by "Claude": ungranted tools (create_task,
   create_approval, notify_cj, manage_agents, web_search) refused; Gmail changes refused by the fixed-workflow rule; a
   send to a new recipient only ever makes a card (nothing sent); the planner call after mail carries
   `mail_tainted=True`. These passed on v1.1.30 too (the guarantees do not depend on the provider).
6. **Per-call timing.** Every attempt row now records `queue_wait_ms` (cloud too; no schema change). `trace.timing`:
   per call the lane, caller, who answered (provider, model), wait, model time, attempts, fallbacks (failed or refused
   in line) and skipped count; `/api/calls` `recent`; `calls.js` "Recent AI calls" table.
Removed dead code: `cited_research.MODEL_DRAFTED` and `_source`.

## Tests
- RED on `e2d4363` (v1.1.30 code + the new file): 20 of 30 fail / error, the 10 passing are the guards (injection,
  unknown taint, secret, unchanged orders) (`70_LOGS/v1131_red.txt`). GREEN 30/30 (`v1131_green.txt`; two test-only
  corrections recorded there: a call's class comes from its context, so the sensitive-lane test passes one; free cloud
  may serve sensitive work where a lane lists it, so the test's line is mail).
- Updated on purpose (each with a comment naming the decision): `test_v1129c_private_research` (chat card routes on the
  D143 lanes; mail never to Groq), `test_v1129_research` (Desk accepts a private question; refuses a secret, twice),
  `test_v1120_s1_fix2` (Desk start is a `cj_typed` CJ path), `test_v1122_fixround` (spam judge `mode="local"`),
  `test_v1123` (mail to Claude allowed; Codex never; unknown taint unchanged).
- Focused 78 non-browser modules: Ran 1344, 13 failures = 10 stale registry pin + the 3 pinned tests above (then
  updated: 130 OK) (`70_LOGS/v1131_focused.txt`). After the re-pin: registry modules 96 OK.
- **ONE Full suite** (clean clone of `ef428db`, NORMAL priority, recorder beside it): **Ran 2697, OK (skipped=17), EXIT
  CODE 0**, 1768 s; recorder 160 samples, peak CPU 47.2 %, worst heartbeat 16.4 s, **0/160 healthz missed**; Edge on the
  Quadro D3D11, fallback=no (`70_LOGS/v1131_full_clean.txt` SHA-256 `97272303...c799`, `v1131_suite_cpu.csv`
  `1622eb61...6d04`, `v1131_suite_cpu_summary.txt`). Live health after it: healthz 200, dashboard 200, failed_marks [],
  failed 128 (unchanged), 0 open alerts (`70_LOGS/v1131_health_after_suite.txt`).

## Settings clicks for CJ (only CJ may set these; nothing was set by the builder)
1. Settings -> AI brain panel -> **Advanced settings** -> "Claude's daily limit (your Claude subscription; 0 = off)":
   type **100** -> **Save**.
2. AI brain panel -> "How Jarvis chooses AI": click **"Claude first, then Groq, then local AI"**.
3. AI brain panel -> Advanced settings -> "AI choice for each type of work": set **Chat** (its own choice is "Use only
   local AI" today, which overrides the global choice) to **"Same as all of Jarvis"** (or "Claude first, then Groq, then
   local AI"); do the same for any other type of work you want on Claude (today chat, general, prospecting and research
   each have their own "local").
4. Agents -> **research-helper** -> **Model** tab -> **"Claude first (then Groq, then local)"** -> Save.
5. Agents -> **inbox-watcher** -> **Model** tab -> **"Claude first (then Groq, then local)"** -> Save (its planner
   then asks Claude first; mail text goes only to Claude or local). Leave spam-filter as is (its judge is local only).

## Known issues / UNVERIFIED
- A real Claude subscription call (live cap is 0): UNVERIFIED until CJ sets the cap (phase F proves the fallback chain
  if it stays 0).
- The `jobs` list shows the configured order, not a live prediction (a provider may still refuse at the call).

## Next single action
Codex audits v1.1.31 at `ef428db` (builder launches it under D145). Owner: builder, then Codex.
