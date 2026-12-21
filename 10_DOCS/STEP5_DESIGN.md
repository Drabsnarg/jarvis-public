# Step 5 design: the first agent team (website prospecting) and the approval queue

Written 2026-10-20 before any Step 5 code (HEAD `13bb0b4`). Author: Claude Code (Opus 5.5), builder, machine `CJ`.
**Status: DESIGN.** A behaviour here is CONFIRMED only where the Step 5 handoff says a test ran and passed.
Inputs: parity map D8, D13, D15, D18, D21, D23, D24 (Step 5 list), D25, D27-D32; STEP2/3/4 designs; CJ's Step 5 brief of 2026-10-20.
Gate: D32's combined Codex audit (S4BR-01 + all of Step 5, range `9e5d146..HEAD`), then D24 as normal.

## 1. What Step 5 adds (plain)
A small team under Jarvis looks for local businesses whose websites are weak, builds each one a better one-page sample site with screenshots, and writes a short pitch. All of it waits in a new approval queue. CJ approves or rejects each item in the dashboard or the command line. **Nothing is ever sent, posted or emailed to any business: no sending code exists in this round, and approving only marks an item approved.** This round runs only on fakes: no real web request, no browser, no model call.

## 2. The team in the registry (pinned, S3-1)
Three registry **services** (separate supervised processes, C3/D25 #9), all started only through the core's fixed launcher, each pinned by `registry.tree_pin` over its approved packages (`jarvis_engine`, `jarvis_services`):

| Node | Module | Parent | fs_write | Does |
|---|---|---|---|---|
| `prospecting-manager` | `jarvis_services.prospecting_manager` | `jarvis` | `prospecting` | plans the work, watches both workers, expires old queue items, escalates |
| `site-finder` | `jarvis_services.site_finder` | `prospecting-manager` | none (DB only) | searches the configured areas and categories, scores each site, saves weak ones |
| `sample-maker` | `jarvis_services.sample_maker` | `prospecting-manager` | `prospecting` | builds the sample page, screenshots and pitch draft, puts the item in the queue |

- All three: `autostart: false`, `restart: always`, `max_restarts` 5 per 3600 s (the normal policy), `cap_per_day` 0, `data_class` `sensitive` (the root ships sensitive; declaring `public` would only be refused as a widening at every start, D21 case 2). The team's lane is public (section 6).
- Shipped arguments: `--source none` (finder), `--renderer none` (sample-maker): no search source and no renderer are wired. A test registry may name `--source fixture:<file>` and `--renderer placeholder`; `--config <file>` points a test at its own engine config.
- **Team on/off** is a DB setting, `engine_state` `team:prospecting` = `enabled` | `disabled` (absent = disabled). Only CJ flips it (`jarvis team enable|disable`, actor `cj_cli`, logged `setting team_enabled|team_disabled`). The running core reads it every tick (`jarvis_engine/team.py` `apply`): enabled -> it starts the three through `supervisor.start` (refused while paused, failed or held); disabled -> it stops them and they stay stopped. A CJ `resume --service` of a team node while the team is disabled starts nothing (`refuse team_disabled`). The registry itself is never written (D23).

## 3. Job and data flow
```
manager (every 30 s)            site-finder                         sample-maker
 plan: one "search" order per  claims order -> search(area, cat)   claims "build" order -> template page
 (area, category) per 24 h  -> -> fetch each result -> score ->     -> optional AI step (wrapper) -> pitch draft
 one "build" order per new      dedupe -> prospect row (flagged     -> screenshots (renderer) -> queue item
 flagged prospect               or not_weak)                         ready_for_review | waiting_for_ai | held
 watches beats and orders; expires review items; writes proposed-fix tasks
```
- **Work orders** (`team_work` table): `kind` search | build, `worker`, `args` (JSON), `state` queued | claimed | done | failed, `attempts`, times, `result` (a label). A worker claims the oldest queued order for itself in one `BEGIN IMMEDIATE`; it finishes it `done` or `failed`. Each finish writes one action-log `run` row (code `ok` or a failure label), so the Stats tab counts runs and failures.
- **Beats.** Every worker loop writes `engine_state` `team:beat:<node>`. The manager treats a worker the core reports `running` whose beat is older than `stuck_min` (10) as **hung** and asks the core to restart it (section 7).
- **Search and fetch transports are injected** (S2-5 rule). `search(area, category) -> [{name, url}]`, `fetch(url) -> {status, final_url, html, elapsed_ms}`. Built: `FixtureSource` (a JSON file: search results and pages with fake timings) and `NoSource` (shipped; the finder logs `no_search_source` once and does nothing). `production.py` gains `prospecting_search()` and `site_fetch()`; both raise `NotEnabled` (Needs CJ decision: the search source). No real web request exists in this round.
- **Scoring** (`jarvis_services/prospecting/scoring.py`, deterministic, explainable; each reason has a plain sentence): no HTTPS (+2), no mobile viewport tag (+2), copyright year at least `old_years` (3) old (+1, +2 at 6), page slower than `slow_ms` (3000) in the check (+1), no phone, email or contact link (+1). Weak = score >= `weak_score` (3). An unreachable site is recorded `unreachable` and never pitched.
- **Dedupe**: key = the site's host, lower case, without `www.` and port; `prospect.key` is UNIQUE. A known key is skipped and counted (`skipped_known=N`).
- **Public facts only** (D8/D25 lane: public): the business name, website, phone or email shown on its own page, its page title, description and headings. Nothing else is collected.
- **Sample** (`sample.py`): a template-first static page (escaped text only, **no script tag, no event attribute, no external resource**), mobile layout, a contact section, and a footer "A concept built only from public information on <site>. Not affiliated with <business>." (Before audit A1-02 the footer began "Concept by an independent web designer", an unverified claim about CJ; removed.) Written under the guarded data root only: `<data root>\prospecting\sample-<id>.html` and `sample-<id>-<desktop|mobile>.png` (flat, through `dataroot.ensure_dir` + `check_entries`).
- **Screenshots** through a renderer interface `render(html_bytes, width, height) -> png bytes`: `PlaceholderRenderer` (draws a plain image; tests and demos) and `NoRenderer` (shipped: 0 screenshots, the card shows the sandboxed page itself). `production.screenshot_renderer()` raises `NotEnabled`. No browser is launched (Needs CJ decision: e.g. Edge headless through the registry launcher).
- **The AI step** (optional, `prospecting.ai_step`, default `true`): one call through the existing wrapper, `wrapper.call("prospecting", ..., agent="jarvis", purpose="sample_copy", context=[Tagged(text, node class)])`, asking for a two-sentence intro. The reply is untrusted: reduced to plain text, length-capped, escaped, and dropped if it fails the pitch check. In the service processes no adapter is wired (production wiring not enabled), so the call is refused: with the shipped caps (0) the node's own AI budget refuses it first (action log `refuse ai_cap`); with a cap set, the wrapper refuses it (call-log rows, no provider reached). **Refused or failed -> the item is `waiting_for_ai`**; the manager re-orders a build for it after `ai_retry_min` (60). `ai_step: false` -> template only -> `ready_for_review`.

## 4. Approval queue (D15, D21, D24 Step 5 item 3)
Module `jarvis_engine/approval_queue.py`; tables in the guarded DB (migration 6).
- `approval_item`: `id, ts, prospect_id, node, action ('outreach_draft'), destination (the business website), payload (canonical JSON), payload_sha256, state, hold_reason, ai_tries, ready_ts, expires_ts, decided_ts, decided_by, updated_ts`.
- `approval_history`: append-only (triggers refuse UPDATE, DELETE and id reuse, as the action log): `id, ts, item_id, from_state, to_state, actor, code, payload_sha256`. Every state change writes one history row **and** one action-log row `approval <code>` (new kind) in the same transaction.
- **States**: `new` -> `waiting_for_ai` | `ready_for_review` | `held`; `waiting_for_ai` -> `waiting_for_ai` (another try) | `ready_for_review` | `held`; `ready_for_review` -> `approved` | `rejected` | `held` (expired or changed); `held` -> `rejected` (CJ). `approved` and `rejected` are final. Any other move is refused (`bad_transition`) and logged.
- **Who**: `approved`/`rejected` only by actors `cj_cli` or `cj_gui`; every other move only by a non-CJ actor (`service`, `core`). A test reads every `jarvis_services` module's syntax tree: none calls `decide` or names a `cj_` actor.
- **Binding** (D21 still-open item, settled here): `payload_sha256` = SHA-256 over canonical JSON of `{action, destination, payload}`; the payload lists each sample file with its own SHA-256. `decide(item, decision, sha, actor)` refuses unless the item is `ready_for_review` (`not_ready`: a replay of a decided item is refused, logged and changes nothing), not expired (`expired`: the item moves to `held`), the presented hash equals the stored one (`changed`), and every listed file under the data root still has its listed hash (`changed`: the item moves to `held`). The CLI presents the **review code** (the first 12 hex digits of the hash, shown by `approvals list`); the GUI presents the whole hash it displayed.
- **Expiry**: `expires_ts` = ready time + `review_days` (7). The manager moves expired items to `held` (`expired`); `decide` checks expiry itself, so an expired item is refused even with the manager stopped.
- **Lost phone link fails closed**: there is no phone approval path; only a CJ action through the CLI or the token-protected GUI approves. With no action the item expires to `held`. Nothing ever proceeds by default.
- **Approving triggers nothing.** No module reads `approved` items to act on them; no sending code exists (no SMTP, HTTP or socket import in the team or queue modules, test-checked). Approved means "CJ agrees this could be sent later by hand, after filling in the placeholders".

## 5. CAN-SPAM fields in every draft
Text only, held in the queue. `approval_queue.pitch_problems(draft)` must return nothing before an item may be `ready_for_review` (else it goes `held`, `can_spam_missing`). Required:
- the concept notice: "This is a concept I built from the public information on your website. It is not affiliated with <business> and nothing has been changed on your site."
- `[YOUR PHYSICAL POSTAL ADDRESS - CJ fills this in before sending]`
- `[OPT-OUT LINE - for example: Reply "no thanks" and I will not contact you again - CJ fills this in before sending]`
- a plain, non-deceptive subject ("A free website concept for <business>"), and `[YOUR NAME]` as the sender.
The AI text is never allowed to replace these; the template places them.
- **Honest drafts (audit A1-02, 2026-10-22).** "What the concept has" is written only from `sample.features(page)`, which reads the built page back: the business's phone and/or email if the header shows them, the phone layout (device-width viewport and the @media rule), and "one small page (about N KB) with no scripts and nothing loaded from other sites" when `active_content` is empty. Never claimed: https or any hosting (Jarvis hosts nothing), speed, "details up to date". Explicit blanks for CJ: `[YOUR NAME / WHAT YOU DO]` (replaces "I am a local web designer"), `[YOUR CONTACT DETAILS - CJ fills this in before sending]`, and, when their site showed no phone or email, `[THEIR PHONE / EMAIL - not found on their website; ...]`. Regression: `test_sample_maker.DraftMatchesSample` (every concept line maps to a feature the test itself finds in the stored page).

## 6. Caps and budgets per agent (D18, D21 inheritance, D3)
- The engine config gains lane `prospecting` (`public`, chain Groq -> Cerebras -> OpenRouter -> Claude, **disabled, cap 0**) and purpose `sample_copy`. Effective class of a team call = most restrictive of the lane, the `jarvis` agent and the calling node's effective class (carried as a Tagged context) -> `sensitive` while the root is sensitive -> Claude only -> Claude is off. So every team model call is refused today.
- **Per-node AI budget**: at start the core writes each registry node's effective limits to `engine_state` `limits:<node>` (class, cap, and the chain of ancestors with their effective caps). Before a model call a node reserves one slot in `team_ai_use` in one `BEGIN IMMEDIATE`: today's slots of the node and its descendants are counted against each ancestor's effective cap (a child's use counts against its parent's ceiling, never adds to it). Missing limits = cap 0 (fail closed). Over a cap -> `refuse ai_cap` logged, no wrapper call, the item `waiting_for_ai`. The wrapper's own lane, agent and provider caps apply on top.
- Inheritance otherwise as Step 3: data class, cap, fs_write and pause narrowed by the manager; a widening is refused and logged.

## 7. Supervision, restart, escalation, pause
- **Process restarts are the core's** (one launcher): exit -> logged, restart with backoff, past 5 in an hour -> failed, CRITICAL alert, proposed-fix task (Step 3/4 paths, unchanged).
- **Hung worker**: the manager writes `engine_state` `team:restart:<worker>` = time; the core takes it at its next tick (fresh <= 120 s, team workers only, running only) and ends that process as if it crashed (`stop team_restart`), so the supervisor's normal restart and limit apply.
- **Repeated work failure**: an order is tried at most `max_attempts` (3); past that it is `failed`, the manager writes ONE plain-English proposed-fix task for that worker (template, no AI; none while one is open) and raises one WARN `team_work_failed`. Tasks close when CJ resumes that node, once, whatever state its process is in (audit A1-03: the resume writes `resume_request:<node>`, the core closes that node's tasks up to then and removes the request; a running worker is not restarted).
- **Pause**: everything the core already does: pausing the manager (or all) is an ancestor pause for both workers, so the core stops all three on its first tick and starts none. Each worker also reads the durable pause before claiming an order and between steps, so in-process work stops at the next step.

## 8. GUI
- **Network view**: no new code path for the tree: the manager is drawn under Jarvis and both workers under the manager from the registry `parent`s, with real edges; pulses come only from action-log rows of those nodes (`approval`, `run`, `start`, ...). Use tab: what it does plus the team's real numbers (sites checked, flagged, items waiting); Supervise and Stats as every service.
- **Approvals panel** (new, `static/approvals.js`): one card per item: business name; why the site was flagged (the scoring sentences); the sample preview in `<iframe sandbox>` loading `GET /api/approvals/sample?id=N`, served with `Content-Security-Policy: sandbox; default-src 'none'; style-src 'unsafe-inline'; img-src data:` (scripts can never run) after its hash is checked; screenshots from `GET /api/approvals/shot?id=N&n=K` (PNG, hash-checked); the draft text in a `<pre>`; Approve and Reject buttons -> `POST /api/approvals/decide {id, decision, sha256}` with the per-start token, loopback Host and Origin, JSON (same checks as pause); logged as `cj_gui`. All text via `textContent`.
- **Needs-you inbox**: "N website samples are waiting for your review" in the Jarvis group.
- Plain English (D25 #11), escaping everywhere, no CDN, no new launcher.

## 9. CLI
`jarvis team status | enable | disable` and `jarvis approvals list [--all] | approve --id N --code C | reject --id N --code C`. enable/disable only write the setting and its action-log row; the running core acts.

## 10. Acceptance (D24 Step 5, copied) mapped to tests
| # | D24 Step 5 item | Test |
|---|---|---|
| 1 | One end-to-end pitch lands in the queue; killing the service triggers an alert; the builder is unaffected (JUA Phase 4 gate) | `test_step5_e2e.py` (fixture search -> 3 flagged -> 3 `ready_for_review`; real team processes: kill a worker -> exit, restart, WARN alert; the other services keep running and the code folder is unchanged) |
| 2 | Approving or rejecting a pitch is logged and works from the GUI (JUA Phase 5 gate, part) | `test_gui_approvals.py` (HTTP POST with token/Host/Origin; history and action-log rows; refusals) |
| 3 | Each approval is bound to the exact action, payload and destination, expires, and cannot be replayed; a lost phone link fails closed | `test_approval_queue.py` (changed hash, changed file, expiry, replay, no CJ action -> held) |
| 4 | Nothing reaches a person other than CJ without an approval (D21 case 1 for real outbound actions) | `test_approval_queue.py`/`test_step5_e2e.py` (no send path: syntax-tree scan; approve under a network-and-spawn audit hook; zero outbound) |

## 11. NOT built in this round
Sending of any kind (email, form, post) and any auto-send; real web search or page fetch; a real screenshot renderer or any browser launch; real provider calls from the team (no adapter wired in the services); a phone approval path; a GUI control for areas and categories (they are in the engine config: empty by default, Needs CJ decision).

## 12. As built (2026-10-21; details in `50_HANDOFF/HANDOFF_20261021_step5.md`)
- Built as designed, commits `2651edf`..`7c57d79`. The fixed launcher, the supervisor and the D17 terminal launcher are unchanged; the team's processes start only through the core's supervisor.
- A job interrupted by a pause or a stop goes back to the queue without counting as a try (`team.release`).
- A CJ resume of a node closes that node's open suggested-fix tasks (before: only when a failed node was resumed). Audit A1-03 found it still missed a RUNNING worker (no paused or failed edge); fixed 2026-10-22, `07aef9d`.
- With the shipped caps (0) every AI step is refused by the node's own budget (action log `refuse ai_cap`) and the item waits for AI; see section 3.
