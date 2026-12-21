# HANDOFF 2026-12-09: D159 "research with citations", branch feat/d159-research-check

## Read first: the end-to-end run was NOT done
The task asked for a run in a scratch Jarvis home under this clone's 70_LOGS. The data-root guard refuses it
(`70_LOGS/d159/research_dataroot_gate.txt`): `outside_base` with the shipped base, `aitools_volume` with the clone as base.
Earlier scratch runs got past this with `engine_support.FakeVolumes` (T: answers as C:). That is a bypass of a refusing
gate, and the brief forbids bypassing, so it was not used. Nothing under C:\Jarvis was read or written.
**Needed (CJ / main session):** an explicit OK to use the test resolver (as the v1.1.29 / v1.1.32 / v1.1.37 checks did), or one live
question in Research Desk.

Done instead: a live COMPONENT run (`70_LOGS/d159/research_components.py`): real SearXNG 127.0.0.1:8891, real public pages, real
local gpt-oss:20b, the repo's own prompts, parsers, ranking, quote check and support check in Quick's order. It does NOT cover agents.run,
grants, caps, the permission layer, wrapper routing, report saving or the Research Desk page. Query privacy was called with no contact names.

## What changed
- `20_SRC/jarvis_engine/research_desk.py` `_Extractor`: a space at the start and end of every block-level tag (was p / br / li / h1-h3
  starts only). Before, real pages read as "Nafiul HasanAugust 20, 2026" and "human.Sign in", which fuses dates and hides sentence ends. At most one space between
  blocks, so empty tags do not eat the text limit. Hidden tags (script, style...) and every address check unchanged. Also serves /fetch and chat web reads.
- `20_SRC/jarvis_engine/registry.json` re-pinned. `40_TESTS/test_d159_research.py` new, 7 tests.
- Tried and REVERTED: two sentences in ANSWER_SYSTEM ("claims stand alone", "newest only if the quote says so"). On fixed excerpts
  (`research_prompt_ab.txt`) they dropped release dates and did not stop stale answers.

## Inventory
- Ask: Research Desk Quick (2 sub-queries, 3 searches, 4 pages, 12 AI calls) or Deep (4, 5, 10, 40, plus one sub-agent); research-helper agent tasks.
- Back: a saved report: claims with numbered quotes and links, removed claims with reasons, pages read, who answered, caps used.
- Check: (1) code finds the quote in the fetched page text; (2) a local yes/no AI call per claim. Removed claims are listed; unreached ones are shown "unchecked".
- Lanes: research-helper template = local model. Private question: Claude subscription, Groq, local (D143); support check always local. Search: built-in SearXNG 8891 (google cse, yahoo).
- Failures are named: no_sources, no_answer, no_supported_claims, refused searches (no text kept), caps hit, each page's failure state.
- GAP: chat `/research` uses `create_report`: search snippets only, no page read, no AI, no checked citations, and it says so.

## Runs and tests
See `research_findings.md`. Tests: 257 OK (`research_green.txt`). 4 browser tests FAIL in Git Bash and in PowerShell (not re-run after the fix): Edge exits at
0.15 s with an empty DOM, so they prove nothing (`research_existing_tests.txt`, `research_browser_tests.txt`).

## Known limits / next
1. Stale pages: a quote can be real and the claim out of date; nothing checks that. 2. Official sources are only asked for in the prompt. 3. Chat `/research`.
4. The page reader's User-Agent tells every site "one of CJ's own agents".

## UNVERIFIED
The end-to-end run; Deep mode; the browser page; the private route; the full suite.

# Round 2 (2026-12-09): chat /research, page dates, neutral User-Agent
Closes round 1's "Known limits" 1 (by warning), 3 and 4.
- **Chat `/research`** (`chat.py:343`): CJ's typed command makes a card; his Confirm (D156 B2: no task without his click) calls
  `cited_research.start(..., "quick", actor)` (`chat.py:1251`), linked for the D156 report in the same transaction. The D156 message holds no page text (`chat_report._clean`
  unchanged); the page draws the saved report under it (`chat_report.research_for`, `chat.js:75`). So the chat model cannot answer follow-ups from the report.
- **Rules = Research Desk's own** (coordinator, round 3; replaces the stricter check first pushed in 569f257): `_research_send` calls the same
  `research_desk.guard(origin="cj_typed")` as `cited_research.start`, before anything is stored; `start()` runs it again at the click. D100r1 / D100r1-a: only an
  accidental secret or card / account number is refused. D143, D144 / D145: a private question runs on Claude, Groq or local only, and is never in a search query or URL.
- **`/websearch`**: the old snippet search, "search results, not checked". Still D100r1. AI-composed, CJ-approved queries stay here.
- **Dates** (`page_dates.py`, code only): shown beside each citation; for newest/latest/current questions, warnings for undated, over 180 days old, or possibly disagreeing sources. Nothing is dropped.
- **User-Agent**: `web-reader/1.0` (pages), `search-client/1.0` (local search). Live: 13 of 13 public pages read (`research2_live_dates.txt`); 7 gave a date.
- Tests: `test_d159_chat_research.py` new; `test_sphere_chat`, `test_v1120_s1_fix`, `test_v1120_s1_fix2`: `/research` became `/websearch` with every old assertion kept; the secret and non-CJ cases also run on `/research`.
  One row (`cj_typed`, `_research_send`) added to the reviewed search-caller list. Logs `70_LOGS/d159/research2_*`.
- UNVERIFIED: the installed end-to-end run; the chat page in a real browser (JS syntax checked only); the date words on arbitrary pages; the 180-day choice.
- Gate run after merging release/daily-driver (66 modules, research browser tests included): 1270 run, OK, 1 skipped. Log `research2b_gates.txt`.
