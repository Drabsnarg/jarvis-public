# HANDOFF 2026-12-07 — v1.1.38 BUILD (D154 / D155 item 2): F2 memory

Builder: Claude Code (Opus 5.5) with sub-agents, unattended under **D155** (D154's v1.1.38 spec; D144-D154 terms). Started
after v1.1.37 was ACCEPTED (2026-12-07 15:56 UTC). Labels: CONFIRMED (ran and saw) / UNVERIFIED / HYPOTHESIS. Live v1.1.37
untouched in this phase. No password / hash / token / key column selected. Nothing sent.

## Phase A2 (read-only) and design
- Map of the F2 skeleton and every memory read / write: `70_LOGS/d155/phase0_item2_item6.md` (only the v1.1.20 key/value
  `personal_memory` skeleton existed; nothing in product code called it; 0 embedding calls).
- Design (Plan sub-agent): `70_LOGS/d155/v1138_design.md`.
- Embeddings (CONFIRMED, `70_LOGS/v1138/embed_eval.txt`): gpt-oss:20b, qwen3:14b and qwen3:8b ALL refuse `/api/embed` with
  HTTP 501 "This server does not support embeddings"; none lists an `embedding` capability. Per D154 / D155: keyword search
  ships + the meaning-search hook (OFF); **CJ CHECK:** pull an embedding model (suggested `nomic-embed-text`, about 274 MB;
  exact tag UNVERIFIED) and re-run `python -B 70_LOGS/v1138/embed_eval.py --models <tag>`. Side effect seen: an embed call to
  a chat model unloaded gpt-oss:20b for about 2 minutes (11:00:33-11:02:20; reloaded with keep_alive 24h; nothing installed).
  So `set_embed_model` refuses any model without the `embedding` capability.

## What changed and why (test-first)
1. **Migration 51** (schema 50 -> 51): `memory_fact` (proposed_text immutable, text, source chat / agent / cj, proposer,
   origin_ref, status proposed / accepted / rejected / closed, decision add / update / delete / noop, target_id, supersedes,
   digest, valid_from, valid_to, decided_by / closed_by CJ-only), triggers: no DELETE, insert only `proposed` (or a CJ `cj`
   accepted row), legal moves only, final states final; `memory_fact_terms`, `memory_fact_vec` (derived), `memory_fact_use`
   (append-only); `memory_propose` grant tool (agent_grant rebuilt). Status word `accepted` (shown "Approved"; the
   ApprovedGoesNowhere gate). FTS5 index built at runtime with a terms fallback.
2. **`memory_facts.py`**: propose (secretscan, taint refusal), cleanup decision (plain code: delete cue + overlap -> close;
   containment -> no-op; Jaccard -> update; else add; "delete" CLOSES the target, never removes a row), CJ-only approve /
   approve-with-edit / reject / close / edit / add-anyway / add (F0 `memory_write` Approval with the card digest; a changed
   card is refused), keyword search (+ off hook), retrieval of current accepted facts only, use records, `leaks()`.
3. **Privacy**: `lanes.memory_ok` (Claude subscription lane + local only); `wrapper.call(private_memory=True)` drops every
   other provider with route reason `memory_not_allowed` (after the role-chain merge, before the brain mode; D143 route
   intersected; Codex refused); a memory run is `sensitive` (no web search, exact-URL fetch only, private-OK MCP only);
   chat-origin searches repeating a fact are BLOCKED (`memory_in_query`).
4. **Sources**: chat `/remember ...` / "remember that ..." from CJ's own message (no model sees it) -> a pending card;
   agent tool `memory_propose` (3 a run, 5/h 20/day defaults) refused after mail / web / MCP text and in child / delegated runs.
5. **Retrieval**: chat adds current facts, the reply records which were used (shown "Memory used: #id"); no private AI ->
   retried without facts + "Memory not used"; planner retrieval when the agent holds a live `memory_query` grant; a resumed
   run that used memory stays private; `memory_query` returns current facts and marks the run private (closes the old
   `sensitive`-allows-free-cloud gap); task record `memory_used` (ids).
6. **Dashboard**: `GET/POST /api/memory/facts` (CJ actions as `cj_gui`, exact key sets, page token, 8 KB, not a remote
   POST); Settings fold "Memory facts" (Waiting / Approved / History, decision chip with the target fact, search, add);
   loads nothing until opened.

## Review
Security-review sub-agent on the backend: **3 BLOCKERs** (R1 a cancelled chat answer left the conversation unmarked; R2 a
memory-marked run could delegate; R3 a child's memory read was not recorded against the root task) + 4 LOWs
(`70_LOGS/v1138/v1138_review_backend.md`). All 7 fixed test-first (`test_v1138_memory_fixes.py`, RED 11/13 -> GREEN 13).

## Tests (CONFIRMED unless marked)
- RED backend 102/102 errors (`v1138_red.txt`) -> GREEN 72 + 30 (`v1138_green.txt`); GUI RED 20 (5 F / 32 E) -> GREEN 20
  (`v1138_gui_*.txt`); fixes 13 GREEN; existing modules green (`existing_suites.txt`, agent reports).
- Registry re-pinned (8 service sha256 only, `7f417aa`); pin tests 56 OK.
- Page speed with the new fold: worst cold median 733.5 ms (`v1138_gui_pagespeed.json`).
- **ONE Full suite on a clean clone of `7f417aa`:** `Ran 3079 tests`, **`OK (skipped=17)`, EXIT CODE 0** (11:47-12:24 EST),
  Edge ANGLE D3D11 on the Quadro RTX 5000, fallback=no; recorder 0 of 196 healthz missed, worst heartbeat 14.9 s, peak CPU
  40.3 % (`70_LOGS/v1138_full_clean.txt` SHA-256 `1F318C81...7CCB`, `v1138_suite_cpu.csv`, `v1138_suite_cpu_summary.txt`).
  (test_v1135_route + test_v1135_r1fix did not collide in the full discovery run.)

## Commits
c4e34c7 RED, ac12f84 backend, 931002b GREEN + inventory row, 5d9cbdb dashboard, 1c6a09f page speed, 85e7775 review fixes,
7f417aa re-pin + evidence.

## How to run / test
`cd 40_TESTS; python -B -m unittest test_v1138_memory test_v1138_memory_privacy test_v1138_memory_fixes test_v1138_memory_gui`.
Full suite: `70_LOGS\v1138_full_clean.ps1 -Commit <sha>`.

## UNVERIFIED / known limitations
- Meaning search end to end (no embedding model installed); `LocalApi.embed` / `capabilities` against a real Ollama.
- Live Claude / Ollama behaviour with facts (fakes only); the Memory fold clicked in a real browser.
- Memory-bearing chat answers never use Groq: slower, or "Memory not used" when no private AI is available.
- `leaks()` fails closed (a harmless chat search can be blocked); facts under two content words never trigger it.
- A memory-marked run loses the public-web provenance exemption (fail closed).
- Builder's reading (open for CJ): D154 "add / update / no-op" vs D155 "add / update / delete": all four shown; delete closes.
- No agent holds `memory_propose` or `memory_query` changes by default (grants are CJ's).
