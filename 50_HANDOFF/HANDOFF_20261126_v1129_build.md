# HANDOFF 2026-11-26 — v1.1.29 BUILD (D140): Functional Jarvis Section 2 (research helper with real citations) + fixes A-D

> **Update 2026-11-26 (D141 fix round): the audited HEAD is now `4f622d3`, not `63b1bbc`.** The fix round (research
> freshness, the claim support check, white labels on the light-theme red fill, runs cap ignores retries, plus a
> malformed-reply fallback and a v1.1.28 overlay-test fix) is in `50_HANDOFF/HANDOFF_20261126_v1129_r2.md`, with each
> fix -> its test. Codex audits v1.1.29 at `4f622d3` using both handoffs.

Builder: Claude Code (Opus 5.5) under **D140** (CJ via chat 2026-11-26 10:21 EST; recorded first, `09506cb`).
Labels: CONFIRMED (run and seen), UNVERIFIED, HYPOTHESIS. **No install, no tag.** v1.1.28 stays live (D139).
Note: CJ's pasted prompt ended mid-word ("TH"); anything after it was not received (recorded in D140).

## Result in one line
Section 2 and fixes A-D are built test-first. Code for the audit = **`63b1bbc`** (re-pin = last code commit). ONE Full
suite on a clean clone: **Ran 2585, OK (skipped=17), exit 0**, Quadro D3D11, 0 fallback, 0/146 healthz missed. The live
proof (repo code on live search + live gpt-oss:20b, public questions) checked **42 of 49 claims verified (85.7 %)**, and an
independent re-check found **35 of 35 citations** on their pages. Two quality problems the citation check can't catch:
**question (a)'s answer is out of date**, and (c) has **one misattributed claim**. The Codex audit is next.

## What changed and why
### Section 2 — research helper with real citations
- Audit first (D140 item 1): `10_DOCS/AUDIT_research_before_v1129.md` (`5d3038c`), committed before any build. Today's
  Research Desk report = search snippets only (no AI, no page read); research-helper = planner-driven, URL-only check.
- `20_SRC/jarvis_engine/cited_research.py` (new): the research-helper's queued runs are a **fixed workflow** (the D118
  pattern of `fixed_mail`): code chooses every tool step, the model writes text only and is offered no tools.
  1. AI sub-queries (JSON) -> 2. `web_search` through the agent's own grant (origin `agent`: the AI-authored privacy
     rules; a refused query is never sent and its text is never stored) -> 3. `web_fetch` of exact result URLs
     (`follow_search_results`; PDFs/images/office files skipped so they do not use the cap) -> 4. chunks (700 chars,
     sentence ends) and BM25 excerpts (at most 3 per page) -> 5. claims as JSON, each naming ONE excerpt and a quote
     copied from it -> 6. **code finds every quote on the cited page's fetched text** (normalised case, spacing, curly
     quotes, dashes; ellipsis parts must appear in order; 20-400 chars, 4+ words). A missing source, unknown excerpt,
     short or not-found quote = **unsupported**: removed from the answer and listed apart with the reason.
  - **Quick**: 2 sub-queries, 3 searches, 4 pages, 3 AI calls, one answer. **Deep**: 4 sub-queries, 5 searches,
    10 pages, 8 AI calls, Overview + one section per sub-query. Tool steps never pass the agent's own step cap (20).
    At a cap that kind of step stops cleanly and the run goes on; the report names the caps it hit.
  - Every AI call: `reasoning="low"`, `think=False`, origin `agent`, `mail_tainted=False`, no tools, the system prompt
    says "You have no tools"; one retry (blank / failed / unreadable answer) inside the per-run AI cap; refusals and
    provider caps are not retried. The daily AI budget is checked before each call.
  - Cancel / pause / kill / shutdown are checked before every step; a cancelled run saves nothing.
- `research_desk.save_report` (new): stores the cited report in `research_report` (Saved reports). The payload keeps
  every older field (`sourced_facts`, `confidence`, `conclusion`, `sources[title,url,snippet]`, ...) so chat
  `/research`, universal search, the daily brief and the old renderer keep working; new fields: `kind: "cited"`,
  `mode`, `state`, `sections`, `answer`, `citations[n, url, title, quote]`, `sources[fetched_at, fetch_ms, state]`,
  `unsupported`, `check {claims, verified, unsupported, pass_rate}`, `answered_by`, `caps`, `used`, `stopped_at`.
- `agents.run`: dispatches a queued, root, non-delegated, public research-helper run to `cited_research.execute`
  (next to the spam-filter dispatch). The agent's markdown report still goes through `agents.write_report`.
- Research Desk (`runtime.research_desk`, `index.html`, `research-desk.js`, `brand.css`): **Quick research** and
  **Deep research** buttons (`start`: the question is checked by the rules its searches will meet, origin `agent`,
  unattended; one run at a time; queued as CJ's run-now task), a progress line per run (phase, searches / pages /
  AI calls against the caps, polled every 2 s while the drawer is open), **Cancel** (`cancel`), and the cited report
  view (inline `[n]` links to numbered citations with the quote and the page link, pages read with fetch time, the AI
  that answered, the citation check, unsupported claims apart). "Save a cited report" is renamed **"Save search
  notes"**: it never used AI or read a page (its behaviour is unchanged).

### Fix A — status tags
`brand.css`: badges, chips, the top pill, `.status`, `.badge`, legend words: **Inter 600 uppercase 14.5 px** (was Big
Shoulders Stencil 800 13.5 px), letter-spacing .04em; the rail / sphere counters Inter 600 12.5 px in their 18 px
circles; `#overall` at <= 1100 px 13 px (was 12). Colour tokens unchanged. No rule uses Stencil now (rule: >= 20 px).

### Fix B — alerts on retried tasks
`wrapper.defer_forced_alerts()` (a context variable): inside one agent-task attempt (`agent_work.run_task`) a
forced-brain failure is **held** instead of raising `brain_forced_failed`; `agent_work._final_alert` raises it only if
that attempt ended the task (`failed` or `refused`, or an exception). A retried attempt or a success on retry never
alerts. `agent_job_attempt`, the action log (`agent_job_attempt` rows: `retry_wait:all_failed`) and `call_log` keep
every failure. Chat, CLI, digests and every other caller alert at once as before (D38 unchanged).

### Fix C — Ollama 500s (report only)
`10_DOCS/OLLAMA_500_REPORT_v1129.md`: installed **0.40.16** (2026-11-09) vs latest stable **0.40.18** (2026-11-24);
neither newer release note mentions gpt-oss, the harmony parser, an unmapped function name or a 500. The server log
shows 26 `harmonyparser.go:513 "no reverse mapping found for function name"` -> `500 POST /api/chat` pairs since 11-20
(11-25: 10, 11-26: 2), with names never offered as tools (`assistant`, `web_search`, ...); the planner offers no
native tool list. Recommendation only; nothing installed.

### Fix D — Manrope
`fonts.css` no longer declares Manrope (audit LOW). The file and its OFL licence stay vendored (not declared, not
loaded). `test_sphere_vendor` url list and the a109 test's preload (now Inter) updated.

### Pre-suite development smoke (live services, ONE public question that is not one of CJ's three)
Harness `70_LOGS/v1129_live/lc129_research.py`: this checkout's code on a scratch data root; live built-in SearXNG
(127.0.0.1:8891) and live Ollama; CJ's model settings copied read-only (mode=ro) so Ollama gets the same model, context
and keep-alive as live (no reload); empty key store; the production page transport; raw page bytes kept in memory only
for an independent re-check of every citation. Run between scheduled live runs (after spam-filter 286 finished).
| Run | Result | What it showed | Fix (test first) |
|---|---|---|---|
| `v1129_smoke_quick` | 6 claims, 4 verified, 2 `quote_not_on_page`; re-check 4/4 | both failures carry U+2011 (gpt-oss's non-breaking hyphen) | the quote check maps every dash, quote and space variant and drops invisible characters; unsupported entries keep the AI's claimed quote |
| `v1129_smoke_quick2` | 4 good pages read, answer = empty claim list | "What is SearXNG and how does it work?" leaves 2 ranking words: navigation text ranked first | Quick/Overview rank by the question + its sub-queries (`focus()`); the prompt asks for a claim for every supported part; an empty answer is asked once more inside the AI cap |
| `v1129_smoke_quick3` | **7 claims, 7 verified (100 %), re-check 7/7**, 12.7 s, ollama gpt-oss:20b x2 | — | — |

## Files touched (`git diff --stat 7a2aa9a 63b1bbc -- 20_SRC 30_SCRIPTS 40_TESTS`: 20 files)
- Engine: `cited_research.py` (new), `agents.py` (dispatch, +4), `research_desk.py` (`save_report`), `wrapper.py`
  (`defer_forced_alerts`), `agent_work.py` (`run_task` + `_final_alert`), `registry.json` (8 sha256 only).
- GUI: `runtime.py` (`start` / `cancel` / `cited` + `modes` in GET), `static/index.html`, `static/research-desk.js`,
  `static/brand.css`, `static/fonts.css`.
- Scripts: `30_SCRIPTS/v1129_contrast.py` (new; the v1.1.28 table + tag pairs). Note for the install: 30_SCRIPTS
  changed, so both preflight tree pins change (as in v1.1.28).
- Tests: new `test_v1129_alerts`, `test_v1129_ui`, `test_v1129_ui_browser`, `test_v1129_research`,
  `test_v1129_research_browser`; updated `test_sphere_vendor` (no Manrope url), `test_a109_sphere_browser` (preload
  Inter), `test_v1120_s1_fix2` (the new guard call `cited_research.start` / origin `agent` pinned; the cj_typed set is
  unchanged).
- Docs/logs: `10_DOCS/AUDIT_research_before_v1129.md`, `10_DOCS/OLLAMA_500_REPORT_v1129.md`, this handoff, RESUME (D140),
  `70_LOGS/v1129_*` and `70_LOGS/v1129_live/*`.
- Live `C:\Jarvis`: **nothing written**. Read only: the DB `mode=ro` (agent grants, model settings, task states, alert
  counts), `ollama --version`, Ollama's own server log, GET `/healthz` and `/`. 0 `.pyc` in `C:\Jarvis\current\20_SRC`.

## Tests (test-first; RED logs in 70_LOGS)
| Item | RED evidence | Now |
|---|---|---|
| B | `v1129_red_alerts.txt`: 5 RED on `2cde6d2` | `test_v1129_alerts` 7 OK |
| A, D static | `v1129_red_ui.txt`: 5 RED on `c5630e2` | `test_v1129_ui` 6 OK |
| A, D in Edge | `v1129_red_ui_browser.txt`: RED in Edge on `c5630e2` (Quadro D3D11) | `test_v1129_ui_browser` OK |
| S2 engine | `v1129_red_research.txt`: 20 RED (no module) | `test_v1129_research` 20 OK |
| S2 Desk in Edge | `v1129_red_research_browser.txt`: RED | `test_v1129_research_browser` OK |
| S2 smoke findings | RED for the dash/space forms, the claimed quote, `focus()`, the empty-answer retry, excerpt-id forms | `test_v1129_research` 24 OK |
Focused set before the re-pin (27 modules incl. research, agents, chat, GUI, overlays, sphere browser): **488 OK
(skipped=1)**. The 2 registry-pin tests were red until the re-pin (expected); 6 OK after it.

## ONE Full suite (CONFIRMED)
`70_LOGS/v1129_full_clean.ps1 -Commit 63b1bbc` (clean clone, NORMAL priority, `JARVIS_TEST_RENDERER` unset = GPU first),
11:09:54-11:36:59 EST: **Ran 2585 tests in 1606 s, OK (skipped=17), EXIT CODE 0** (`v1129_full_clean.txt`, SHA-256
`F2E1C8B1...A283`). 50 Edge runs on the Quadro RTX 5000 (ANGLE D3D11), 0 SwiftShader fallback. CPU recorder
(`v1129_suite_cpu.csv`, SHA-256 `38E11E29...73C4`): 146 samples, peak CPU 49.2 % (Defender top), worst heartbeat 16.5 s,
**missed live healthz 0 of 146**. CJ used the PC meanwhile; the live spam-filter ran during it (task 288 done/ok).

## Live proof (D140 item 5): public questions, AFTER the suite, read-only for everything else
**What "live engine" means here (no install, D140):** the v1.1.29 code from this checkout (`63b1bbc`) ran on a scratch
data root against the live services: Jarvis's built-in SearXNG (127.0.0.1:8891, the live Research Desk endpoint) and
the live Ollama with CJ's model (gpt-oss:20b; model, digest list, measured context and switch copied read-only so
Ollama got exactly the live requests and did not reload). Empty key store, so no cloud lane (live Groq was capped all day
anyway); the research-helper's own setting "local" keeps it on the local model, as live. Runs were between scheduled live
runs (after spam-filter 288). Reports saved as `70_LOGS/v1129_live/v1129_proof_*.json` (the exact Saved-reports
payload) + `.txt` summaries + `.diag.json` (public excerpts and the model's replies); they are NOT in the live Research
Desk (nothing written to C:\Jarvis); after an install, the same questions from the Desk save them there.

| Question | Mode | Claims | Verified | Unsupported | Pass rate | Independent re-check | Pages / searches / AI calls | Time |
|---|---|---|---|---|---|---|---|---|
| (a) current stable Ollama version and what changed | Quick | 2 | 2 | 0 | 100 % | 2 / 2 found | 4/4, 3/3, 2/3 | 11.3 s |
| (b) Gmail spam folder retention | Deep | 22 | 19 | 3 | 86.4 % | 15 / 15 found | 10/10, 5/5, 6/8 | 36.4 s |
| (c) SearXNG vs Brave Search API for a self-hosted assistant | Deep | 25 | 21 | 4 | 84.0 % | 18 / 18 found | 10/10, 5/5, 7/8 | 47.3 s |
| **Total** | | **49** | **42** | **7** | **85.7 %** | **35 / 35** | | |
All answered by ollama gpt-oss:20b. Every run stopped at the page cap (more results than pages allowed) and said so.

**Unsupported claims (all removed from the answers; each with the AI's own quote in the report):**
(b) 3 x `quote_not_on_page`: the AI joined two sentences that are not adjacent on the page ("It does not move to Trash.
Gmail auto-deletes spam after 30 days."). (c) 1 x `quote_too_long` (the AI quoted a navigation bar), 3 x
`quote_not_on_page`, one of them a **false claim** ("Brave Search API offers no per-query cost"): the check removed it.

**Quality problems the citation check does NOT catch (CONFIRMED by reading the reports):**
1. **(a) is out of date.** It answers "v0.40.5, released October 14, 2026", quoting a stale third-party reference card.
   The excerpts it was given also held "Ollama 0.40.18 Release Notes: Latest Version (Nov 2026)" and GitHub's 0.40.18
   "What's Changed" (`v1129_proof_a_quick.diag.json`); the real latest stable is 0.40.18 (fix C). The model was never
   told today's date and has no rule for conflicting sources. HYPOTHESIS: putting the date in the answer prompt and
   asking it to prefer the newest dated or official source (and to say when sources disagree) fixes most of this;
   settle by re-running (a) with that change. **Not built** (it would be code after the clean suite; CJ decides).
2. **(c) claim [14] is misattributed**: "SearXNG offers sub-50 ms response times, automatic failover, and client
   libraries"; the quote is real (you.com's page) but there "It" is another product. Claims [12]/[13] state Brave's own
   marketing as fact. The check proves a quote is on its page, not that the claim follows from it.
3. Deep sections repeat the same facts (b: "30 days" in four sections).

## Health of the live engine (CJ's rule after load on the PC): CONFIRMED, read-only (`lc129_health.py`)
| | before the proof (11:10, during the suite) | after the proof (11:40) |
|---|---|---|
| healthz / dashboard `GET /` | 200 / 200 | 200 / 200 |
| failed_marks | [] | [] |
| failed agent tasks | 125 | 125 |
| open alerts | 0 | 0 |
| live tasks | 286 spam-filter done/ok | 288 spam-filter done/ok (ran during the suite) |

## CONFIRMED vs UNVERIFIED
CONFIRMED: everything in the tables above (run and seen); RED before / green after for every item; the audit doc came
before the build; nothing written to C:\Jarvis.
UNVERIFIED: v1.1.29 on the installed engine (needs a READY audit and CJ's go): the Desk buttons, progress and cancel on
CJ's real screen; fix B on a live Ollama 500 (tested with the real wrapper and the real task runner, not a live 500);
the status tags and the light-theme counters on CJ's screen; Deep research with a cloud lane (none available here); how
often gpt-oss's factual judgement is wrong (3 questions are a small sample).

## Known issues and limitations
- The citation check proves the quoted passage is on the cited page. It does not prove the claim follows from the quote,
  that the page is current, or that the source is reliable (see the live proof). Stated in every report ("Every claim
  shown quotes its page; code found each quote on that page") and here.
- **Contrast (pre-existing, not changed):** light theme `--on-send` #0B1A18 on `--st-failed` #D83A20 = **3.87:1** (needs
  4.5): the rail counter and the critical alert badge. Every tag pair passes. CJ said "same token colours", so not
  changed; a white label there would be about 4.6:1 (CJ decides). `70_LOGS/v1129_contrast.md`.
- Fix C: no Ollama release claims a fix; the 500s remain until Jarvis offers native tools or retries the plan call
  (recommendation only).
- **Live observation, read-only, not caused by this build:** inbox-watcher's daily run counter is 28 against its own cap
  of 24/day (hourly schedule; every retried attempt also counts a run), so it was refused `cap` at 10:30 and 11:30 EST
  (tasks 284, 287) and will be until the UTC day turns (19:00 EST). CJ decides (raise runs_per_day, or a later build
  stops counting retries as runs).
- Research Desk allows one research run at a time; a run waits behind other agent tasks on the one agent worker and
  for the local model (as every agent does).
- Manrope's file and licence stay vendored (not declared, not loaded); removing them is a separate choice.
- Left: `70_LOGS/jx-v1129-full-5cd6c33c` (the suite's clone, kept for inspection, git-ignored); pre-existing uncommitted
  checkout files untouched (incl. `70_LOGS/v1120_s3_perf.txt`, which tests append to).

## How to run and test
- Focused: from `40_TESTS`, `python -B -m unittest test_v1129_alerts test_v1129_ui test_v1129_research` and, with the
  ProgramFiles variables set, `test_v1129_ui_browser test_v1129_research_browser`.
- Full: `powershell -NoProfile -ExecutionPolicy Bypass -File 70_LOGS\v1129_full_clean.ps1 -Commit <sha>`.
- Contrast: `python -B 30_SCRIPTS/v1129_contrast.py` (exit 1 = the 2 pre-existing light-theme pairs).
- Live proof (public questions only; between scheduled live runs): from `70_LOGS/v1129_live`,
  `python -B lc129_research.py quick|deep "<question>" <name>`; health `python -B lc129_health.py`.

## Next single action
Codex audits v1.1.29 at **`63b1bbc`** (CJ starts it). Owner: CJ, then Codex. CJ also decides on (a)'s date / source
rule (above) before or after the audit.
