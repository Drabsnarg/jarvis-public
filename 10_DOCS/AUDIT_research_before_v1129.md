# Research helper: audit of what exists, before the v1.1.29 build (D140 item 1)

Builder: Claude Code (Opus 5.5), 2026-11-26. Read from the repo at `09506cb` (v1.1.28 code = `7a2aa9a`) and, for the
live state, from `C:\Jarvis\home\data\jarvis.db` opened `mode=ro` (`70_LOGS/v1129_live/lc129_read.py`). Labels:
CONFIRMED (read in code or run), UNVERIFIED, HYPOTHESIS. Nothing was changed by this audit.

## What already works (CONFIRMED by code)
| Piece | Where | What it does today |
|---|---|---|
| Search choke point | `research_desk.guard` (`research_desk.py:60`) | Every query passes the permission layer, then `query_privacy.classify` by origin (cj_typed / ai_chat / agent / watchlist / pilot); BLOCK never sent; CONFIRM refused for unattended origins. |
| SearXNG search | `research_desk.web_search` (`:192`) | One JSON search to the configured endpoint; Jarvis's built-in SearXNG (127.0.0.1:8891, `searxng_builtin`) gets the fixed engine list; results filtered to public HTTPS URLs; max 8 (desk) / 20 (agent). |
| Built-in SearXNG transport | `searxng_local.transport` | Loopback only, fixed port, exact `/search` query keys, no redirect. Live endpoint = `http://127.0.0.1:8891/search` (CONFIRMED live, read-only). |
| Page fetch | `research_desk.web_fetch` (`:282`) over `public_fetch.transport` | GET only, every address public (checked after DNS), each redirect re-checked, 2 MiB cap, HTML -> text (script/style dropped), 40 000 characters kept, marked untrusted. |
| Agent tools | `agent_tools.web_search` (`:319`), `web_fetch` (`:340`) | Public jobs only; `follow_search_results` lets an agent fetch exactly the URLs its own search returned; every fetched page is recorded (`ctx.citations`, `agent_job_source`). |
| research-helper agent | `agent_templates.py:53` | Template: public, local model, `require_citations`, 10 runs/day, 60 AI calls/day, 20 steps. **Exists live** with grants `web_search {}`, `web_fetch {follow_search_results}`, `use_ai {}`, `write_output {}` (CONFIRMED live, read-only). |
| URL citation check | `agents.write_report` (`agents.py:1156-1187`) | A URL in the answer that this job never fetched gets "[not retrieved by this job; unverified]"; a run with `require_citations` and no fetched source returns `refused_sources`. |
| Saved reports | table `research_report` (migration 42), `research_desk.reports` | JSON payload per report; shown under Research Desk -> Saved reports; found by universal search. Live: 0 rows. |
| Dashboard | `research-desk.js`, `index.html:163-175`, `GET/POST /api/research` | Search, read one page, "Save a cited report", watchlists, Saved reports, provider settings. |

## What is missing (CONFIRMED by code: none of this exists)
1. **No AI and no page reading in a report.** `create_report` saves search *snippets* ("Search excerpt (unverified)");
   `model_inference` says "No model inference was used". It never fetches a page.
2. **No sub-queries.** One search per report.
3. **No chunking** of fetched text, and no selection of the passages that answer the question.
4. **No inline numbered citations, no quoted passage, no quote check.** The only check is URL membership in
   `write_report`; nothing checks that a claim's words appear on the page it cites.
5. **No "unsupported" handling** for claims without a source.
6. **No Quick / Deep modes, and no per-run caps** on searches, fetches or AI calls (only the agent's daily caps and
   20 steps).
7. **No fetch time per source and no "which AI answered"** in a Research Desk report (`research_watch_run.model` is
   hard-coded "none — source excerpts only").
8. **No progress and no cancel for research.** "Save a cited report" is one blocking HTTP request; there is no job id,
   no progress read and no cancel. (Agent tasks already have a persisted queue, state and `task_cancel`.)
9. The research-helper agent is **planner-driven** (the model chooses tools); nothing makes it break the question
   down, read enough pages or cite passages.

## What v1.1.29 builds (only the missing parts; everything above is reused unchanged)
- `cited_research.py`: a **fixed workflow** for the research-helper agent (the D118 pattern that spam-filter uses:
  code chooses the tools, the model only writes text). Sub-queries (AI) -> `web_search` (agent tool, origin `agent`:
  the strict AI-authored privacy rules, CONFIRM refused) -> `web_fetch` of exact result URLs (agent tool) -> chunks ->
  ranked passages -> answer with one quoted passage per claim -> **code checks every quote against the fetched page**;
  a failed or missing quote makes the claim "unsupported" (removed from the answer, listed separately).
- Quick and Deep with per-run caps (searches, fetches, AI calls), a clean stop at each cap, cancel between steps.
- The report goes to `research_report` (Saved reports) with sources, fetch time per source and the AI that answered;
  the agent's own markdown report is written by `agents.write_report` as before (so the URL rule still applies).
- Research Desk: start Quick / Deep (queues a research-helper task, run now), live progress, cancel.
- Not changed: guard, query privacy, SearXNG paths, public_fetch, grants, routing (D133 stays a proposal).
