# Full roadmap run (D33): design notes, one section per part

**2026-10-30 clarification:** This is the 2026-10-21 implementation record. Current status and the single decision list are in [RESUME](../RESUME.md). D38 replaces the earlier local-model setup/routing; D45 replaces the three separate views; D48/D49 add core-run agents, schedules and grants. Optimization remains a stub, skill execution and production Google sign-in remain unwired. Do not infer installation or approval of builder defaults from this design.

Written 2026-10-21 during the unattended run, each section before that part's code. Author: Claude Code (Opus 5.5), builder.
**Status: DESIGN + AS BUILT.** A behaviour is CONFIRMED only where the full-run handoff says a test ran and passed.
Rules for every part (D33): everything new ships OFF or DISABLED; nothing sends, downloads, connects or calls a model for real; transports are injected and the real wiring lives only in `production.py`, where it refuses; `10_DOCS/OUTBOUND_INVENTORY.md` and its allowlist test change in the same commit as any new outbound site.

## Part 1. Hardening (S4BR-01 + Step 5)

**Method.** Attack probes in `70_LOGS/hardening/` (`probe_queue.py`, `probe_sample.py`, `probe_misc.py`); every defect became a failing test first (`*_before.txt`), then the fix (`*_after.txt`), then a commit with a passing full suite. Every saved Codex probe is rerun under the no-network guard (`70_LOGS/hardening/regression.txt`).

**Outbound inventory.** `10_DOCS/OUTBOUND_INVENTORY.md` lists every network, mail, program-start and native-call site with its gate and tests; `40_TESTS/test_outbound_inventory.py` reads every `.py` file's syntax tree and fails on any unlisted (or vanished) site. It also proves that an approved queue item reaches nothing: only the queue, the schema, the dashboard's display and the CLI's listing name the `approved` state; the queue imports no outbound module even indirectly; approving with the launcher, the alert and provider transports replaced by tripwires and sockets and process starts refused touches none of them.

**Self-found defects and fixes.**

| Id | Severity | What | Fix |
|---|---|---|---|
| H1 | MEDIUM | An item whose payload or destination was changed in the database under its unchanged hash was approved (the hash CJ saw still matched the stored one). | `decide` recomputes the hash from the stored action, destination and payload; a mismatch refuses (`changed`) and moves the item to held (`payload_changed`). |
| H2 | LOW | Queue items could be deleted with raw SQL (a decided one too). | Migration 7: a trigger refuses every DELETE on `approval_item` (a REPLACE's implicit delete too). |
| H3 | MEDIUM | With the AI budget at 0 (as shipped) every waiting item was re-ordered every hour forever: 429 build orders in 3 simulated days, unbounded log growth. | No AI retry while the sample-maker's AI budget (its own or any ancestor's cap) is 0 (logged once); otherwise retries back off: `ai_retry_min`, doubling, at most daily. Never an alert. |
| H4 | LOW | The draft trusted the finder to give a one-line name; a name with a line break (`Bcc:` ...) gave a two-line subject (the item was then held, fail closed). | `pitch.draft` cleans the name and website itself. |

**Strengthened (not a defect).** The sample page is checked structurally before it is written (`sample.active_content`): parsed, only the template's own tags (`html head meta title style body header h1 p div span main section h2 ul li footer`), attributes (`lang`, `charset`, `name=viewport`, `content`, `class`) and its own CSS may appear. It replaces a string check that refused harmless escaped text (for example the word `javascript:` in a heading), which turned odd but harmless names into failed jobs and WARNs.

**Held (probed, no change needed).** Eight racing decisions from two connections: exactly one wins. REPLACE / upsert of an item to approved by a non-CJ actor, rewriting, replacing or deleting history: refused by triggers. Every new endpoint: a foreign Host (GET and POST), a missing token, a foreign or `null` Origin, a non-JSON body, PUT/DELETE/PATCH/OPTIONS/HEAD: refused, the item untouched. D8: a sensitive root, a sensitive, unknown or missing node class never reaches a free provider (a public control call does). S3-1: the three team entries' pins match the committed code, and a new or changed file under `jarvis_services/prospecting` changes the pin. D31: Step 5's only outbound route (the AI step through the wrapper's provider transport) runs inside `outbound.bounded`; with the cap full a provider call starts no worker. The served sample keeps `Content-Security-Policy: sandbox; default-src 'none'; ...` and the panel's frame `sandbox=""` (no `allow-scripts`).

**Accepted, recorded (D27 scope).** A program running as CJ that writes the database directly can still mark an item approved with `decided_by='cj_cli'` (the CJ-only trigger checks the label, not who wrote it). Approving triggers nothing, so such a row reaches no one.

## Part 2. Profiles and the doctor report (D12)

**Profiles** (`jarvis_engine/profiles.py`), fixed in code, chosen in the guarded DB (`engine_state` `profile`; absent = `home`):

| Profile | Services it lets start by themselves | Quiet hours (22:00-07:00) | Outbound |
|---|---|---|---|
| `home` (default) | the registry's autostart services (today: the AITOOLS watcher) | on | as configured (alerts to CJ, watchdog; providers stay off) |
| `24-7` | the same | off (alerts at any hour) | as configured |
| `offline-only` | the same | on | NOTHING leaves the PC except loopback: alerts, pushes, watchdog pings and the digest wait in their queues (as when the network is stuck, D31), and every model call to a non-local provider is refused (local models allowed) |

- As shipped every profile lets the registry's autostart services start; a profile may list a narrower set (tested with a fixture profile; which services each profile starts is CJ's to decide). A profile can only narrow what starts by itself (a service must be `autostart` in the committed registry AND in the profile's list); it never turns on the prospecting team, any provider or the local lane.
- `use` is CJ-only (`cj_cli`, `cj_gui`), sets the quiet-hours setting to the profile's default (CJ can still toggle it after) and writes one action-log row `setting profile`; the running core applies the change at its next tick (stops an autostarted service the new profile does not list, starts one it does).
- offline-only is enforced in two places: `outbound.bounded` refuses every non-loopback operation while offline (`OutboundOffline`, a kind of `OutboundBusy`, so every channel treats it as "wait and retry later"; nothing is dropped), and the wrapper refuses every non-local provider before any attempt (`refused_disabled`). The core sets the flag every tick from the DB.
- CLI `jarvis profile list | show | use <name>`; GUI: the Doctor tile has the profile switch (POST `/api/profile`, token, Host, Origin, JSON).

**Doctor report** (`jarvis_engine/report.py`): `jarvis doctor --report` prints one plain-English page; the GUI's **Doctor** tile shows the same lines (GET `/api/doctor`). Sections: version (release tag or development folder), the AITOOLS drive, services, health, the last heartbeat, backup age, the approval queue, memory and skills staging (shown as "not set up" until parts 4-5 add them), the profile, providers (cloud: on/off each; local: on/off once part 3B adds it), and what needs CJ (urgent alerts, suggested fixes, held starts, items waiting for review). Read-only; labels and numbers from the DB; no secret is read (presence flags only).

- **Note.** offline-only also stops the watchdog pings (they wait like every send), so the outside watchdog reports Jarvis down while it is on: pause the check in Healthchecks first.

## Part 3. AI call stats and lane benchmarks (D10, D11)

**Stats.** `trace.stats(conn, day=None)` groups the D10 call log (real rows only) by lane and provider: attempts, refusals (by reason), ok and failed attempts, average and slowest latency, tokens in and out, cost. Shown in a **Calls** panel (GET `/api/calls`: today and all time; an empty state "No AI calls yet" when there are no rows) and in each provider node's Stats tab. No prompt or reply text exists in the log, so none can be shown.

**Benchmarks.** One fixed set per lane in `40_TESTS/bench/<lane>.json`: `{"lane", "purpose", "cases": [{"id", "prompt", "expect": {"contains": [...], "not_contains": [...], "max_chars": N, "min_chars": N}}]}` (checks are plain text rules, case-insensitive; no AI judges another AI). `jarvis_engine/bench.py` runs a set through `wrapper.call` (agent `jarvis`, purpose from the set, which must be a configured purpose) and checks each reply. **Skipped without any call** while the lane is off or none of its chain's providers is switched on: "skipped: provider disabled" (in part 3B, a local-only chain says "skipped: local disabled"). `jarvis bench <lane>` prints the result and saves it to `<data root>\bench\<lane>.json`; the CLI builds a real engine (production.py) only after the skip check has passed, so with everything off nothing real is built or called. Tests use the fake provider.

**Release evidence.** A result CJ chooses to commit under `40_TESTS/bench/results/<lane>.json` is copied as a summary into the release record (`RELEASE.json` field `bench`, by `30_SCRIPTS/jarvis_release.py stage`); it is optional evidence and does not gate a release (D11's gate wording is CJ's to settle).

## Part 3B. Local model lane (Ollama), D34

**What.** A provider adapter for a local Ollama server, `jarvis_engine/ollama.py`, talking ONLY to `http://127.0.0.1:<port>` (default 11434), with Ollama's native chat call (`POST /api/chat`, `stream: false`; the request and reply shapes are from Ollama's public docs as remembered, UNVERIFIED until CJ's first real call). The transport is injected (audit S2-5 rule); tests use fakes. The real loopback transport (no proxy, http only, host must be 127.0.0.1) is wired only by `production.py`, wrapped so it refuses while the local switch is off. No script installs Ollama or downloads a model.

**The switch, and nothing else (CJ's choice).** `jarvis local on | off | status` and a GUI toggle (token, Host, Origin; logged `setting local`), stored in the guarded DB (`engine_state` `local:switch`, absent = off). Jarvis never edits its config (D23), so the config's `enabled: true` for the local provider only means "may be switched on"; the switch decides. **No cap, no cool-down, no concurrency limit** on local calls: the wrapper reserves a local attempt with the pause check only, and local attempts do not count against any cap (they still get a call-log row, D10). The **global pause (D21)** still blocks every local call. Local calls do **NOT share the D31 outbound pool** (they are loopback and CJ asked for no concurrency limit): a stalled local server can hold its caller up to the provider's `timeout_s` (socket inactivity, 120 s), and the offline-only profile allows them (loopback).

**Data class.** Local counts as PRIVATE: sensitive lanes may use it (`lanes.ALLOWED_KINDS`). Shipped chains: sensitive `general` = `ollama -> claude` (never free cloud); public `prospecting` = `groq -> cerebras -> openrouter -> ollama -> claude`. That public chain has 5 entries, so D34 raises the maximum chain length from 4 (D25 #2) to **5** (an overlong chain is still refused, never truncated). Both lanes stay disabled with cap 0; Claude stays disabled with cap 0.

**Config.** D16's `LOCAL_MODELS_ALLOWED` becomes True (D34). A local provider's `base_url` must be `http://127.0.0.1:<port>` (loopback, plain http, nothing after the port); anything else refuses the config. The shipped model name `llama3.1:8b` is a placeholder for CJ to change (UNVERIFIED).

**12 GB VRAM guidance (outline for CJ).** Models up to about 14B parameters at 4-bit quantisation (Q4), or 7-8B at higher quality (Q8/FP16 for small ones). Setup, CJ-run, OUTLINE ONLY (no script does this): 1) install Ollama from ollama.com; 2) `ollama pull <model>` (for example an 8B instruct model); 3) set that model name in the engine config's `ollama` entry (a committed, audited change); 4) `jarvis local on`; 5) `jarvis bench general` to measure it.

**Shown.** Doctor (Local AI on/off), the network view's provider node (on/off, with the toggle in its Supervise tab), and later the holosphere. `jarvis bench` reports "skipped: local disabled" for a lane whose only usable entries are local and off.

## Part 4. Memory and import staging (D6)

**Store.** Migration 8: `memory` (id, source, data class, title, text, created and updated times), `memory_staging` (the same, plus state `staged | merged | rejected`, the secret-scan findings, a redacted preview, who decided and when) and `memory_terms` (a plain token index: lower-case words of 2+ letters, maintained on every write). Search uses **SQLite FTS5** (`memory_fts`, created by `memory.ensure_index` because FTS5 is a compile-time option): CONFIRMED available on this PC (Python 3.12, SQLite 3.49.1). If it is missing, search uses the token index instead (tested both ways); `jarvis memory status` says which.

**Search and the data class (O1).** `memory.search(conn, query, caller_class, k)` returns the top-k memories as `lanes.Tagged(text, class)`; a **public** caller never sees a sensitive memory (it is filtered in SQL before ranking); a sensitive caller sees both. Carried into a model call, each result keeps its class, so the wrapper's effective class is at least as restrictive (the existing O1 rule). Retrieval is **not** wired to any model call yet; when it is, it feeds the local lane first (D34).

**Import.** `jarvis memory import <file> [--source LABEL] [--class public|sensitive]` (class default **sensitive**). Local files only: an absolute drive path (no UNC, no URL), a plain regular file (no link or reparse point on it), at most 5 MB, read and never written; `.txt` and `.md` (split into paragraphs; a Markdown heading becomes the title), `.jsonl` (`{"text", "title"?}` per line) and simple `.csv` (a `text` column, optional `title`). At most 2000 items and 20,000 characters each. Everything lands in **staging**, tagged with its source.

**Secret scan** (`jarvis_engine/secretscan.py`, deterministic): private-key blocks, cloud and API key shapes (AWS `AKIA...`, `sk-...`, `gsk_...`, GitHub `ghp_...`, Slack `xox?-...`, Google `AIza...`), bearer tokens, JWTs, `password/secret/token/api key = value` assignments and card-like numbers (13-19 digits passing the Luhn check). Previews show findings redacted (`[REDACTED <kind>]`) by default; the raw text is never shown in the GUI.

**Merge only on CJ's OK.** `memory.decide(item, decision, actor)`, CJ only (`cj_cli`, `cj_gui`; logged as an `approval` row with code `memory_*`): `merge` (only for an item with no findings), `merge_redacted` (merges the redacted text), `merge_as_is` (CJ accepts that item's findings, item by item), `reject`. A flagged item is never merged by a plain `merge`. GUI **Memory** panel: search, the staging list with redacted previews and findings, and the four buttons (token, Host, Origin; JSON).

**Never sent anywhere.** The memory modules import nothing that reaches the network (`test_outbound_inventory`); nothing calls a model with memory in this run.

## Part 5. Skills library and import quarantine (D5)

**Format.** An agentskills.io-style folder: `SKILL.md` with YAML-like front matter (`name`, `description`) and a Markdown body, plus any other files. The exact rules of that format (allowed name characters and lengths, other front-matter keys) are UNVERIFIED (no network was used); Jarvis accepts `name` as 1-64 lower-case letters, digits and hyphens and `description` as 1-1024 characters of plain text, and reads front matter as simple `key: value` lines only (no YAML library).

**Import** (`jarvis skills import <folder or .zip>`, CJ only; local sources only, no git, no network):
- the source path must be an absolute drive path with no link or junction on any part;
- a folder is walked without following links (any link or reparse point inside refuses the whole import); a zip is read entry by entry with every name checked (no absolute path, drive, `..`, backslash or colon trick, no duplicate, no link entry) and each entry read through a size cap;
- limits: at most 500 files, 2 MB per file, 10 MB in total, 8 folders deep, and a zip entry may not expand more than 100 times its packed size (zip bomb);
- the files are copied **into the guarded database** (table `skill_file`; the DB is in the guarded data root, so nothing is unpacked anywhere on disk), with SHA-256 per file and a **tree hash** over every path and content;
- every import lands **QUARANTINED**.

**Static scan** (flags, never runs anything): scripts and executables by name (`.py .ps1 .psm1 .sh .bat .cmd .js .vbs .exe .dll .msi .com .scr .jar`) and by content (`MZ`/`ELF` headers), network use (URLs, `urllib`, `requests`, `fetch(`, `curl`, `wget`, `Invoke-WebRequest`, `socket`) and program starts or code evaluation (`subprocess`, `os.system`, `eval(`, `exec(`, `Start-Process`, `-EncodedCommand`). Findings are stored as labels with counts and the file they were found in.

**Enable.** CJ only (`cj_cli`, `cj_gui`; token, Host, Origin), logged as `approval` rows `skill_*`. Enabling records the **reviewed hash** = the tree hash CJ was shown (the CLI's check code is its first 12 hex digits; the GUI sends the whole hash); a mismatch is refused. **Any content change re-quarantines it:** a re-import of the same name with different content replaces the files and sets it back to quarantined, and every listing recomputes the tree hash from the stored files: one that no longer matches its reviewed hash is set back to quarantined (logged). The DB also refuses an enabled skill whose reviewed hash differs from its tree hash, and an enable not by CJ.

**Never executed.** No code reads a skill to run it; an enabled skill is only marked enabled. The skills module imports nothing that runs programs or reaches the network (`test_outbound_inventory`, and a syntax-tree test that it never calls `exec`, `eval`, `compile` or `__import__`).

**GUI Skills panel.** The list (state, findings), the `SKILL.md` text shown escaped (text only), Enable / Disable.

## Part 6. Training / optimization switch (D7, D18)

- **Per node, default OFF** (`engine_state` `training:<node>`; D18 "training is a per-agent switch with a per-agent budget"). Nodes: the root `jarvis` and every registry service and job. Only CJ switches it (`cj_cli`, `cj_gui`; logged `setting training`), from the CLI or the network view's Supervise tab (token, Host, Origin). This meets the O3 gate for "Train a node": it works from the GUI and every change is logged.
- **Its own budget** (`training_budget:<node>`, runs per day, default **0**), separate from every call cap and from Claude's (D7: "never uses the Claude cap"). Set by CJ (`jarvis training budget NODE N`, logged).
- **Local or free providers only.** A run may use only an enabled `free_cloud` provider or the local lane (while its switch is on), never Claude.
- **Versioned with rollback.** `training_run` (migration 10, append-only): every request is a row (`refused`, `done`, `rollback`) with a version number per node; the active version is `engine_state` `training_active:<node>`; `revert_to` (CJ only; `jarvis training rollback`) points it back at an earlier `done` version and writes its own row.
- **The run engine is a stub.** `training.run` refuses, with the refusal logged (a `refused` row and an action-log row), while the switch is off, the budget is used up, or no allowed provider is available, which is always the case in this round (providers off). Were one available, the stub would record a version with no change ("nothing to optimise yet"); no optimiser is built (D7's DSPy/GEPA-style optimisation stays for a later round).

## Part 7. Holosphere view and About confirmation (D23, D26)

**Holosphere.** A third view toggle, **Board | Network | Holosphere** (Board stays the default on every load). Vanilla JS, a `<canvas>` with a 2D perspective projection, no library.
- **Real data only.** It draws exactly the nodes and edges of `GET /api/runtime` (the network view's graph). The 3D layout is computed by the server (`jarvis_gui/holo.py`, deterministic): Jarvis at the core (0,0,0); agents, services, jobs, the team and every provider (the local one included, on or off) on an inner shell; the AITOOLS drive and its projects on an outer shell, joined by dotted WATCH links. Positions are spread with a Fibonacci sphere, sorted by id, so the picture is the same every time.
- **Projection** (`holo.project`, mirrored exactly in `holo.js`): rotate by yaw about the vertical axis, then pitch about the horizontal one, then a perspective divide with the camera 4 shell-radii away; the result is screen x, y, depth (for drawing far things first) and scale.
- **Motion.** Slow auto-rotation that freezes while the pointer is over the sphere or a node panel is open; drag rotates, the wheel zooms (0.5-3x). Links pulse ONLY on real action-log events (`GET /api/runtime/events`). `prefers-reduced-motion`: no rotation and no pulses.
- **Click** a node: the same Use / Supervise / Stats panel as the network view (the network script exposes it). Labels are drawn on the canvas as text, never HTML.
- **Cost.** The layout for 200 nodes is measured in a test (well under a tenth of a second).

**About confirmation.** On a project page, a drafted About line gets **Confirm** and **Edit** (token, Host, Origin; logged as `setting about_*` when the engine is connected). They write ONLY `JARVIS-ENGINE\10_DOCS\PROJECT_ABOUT.json`, never another repository: the entry's text (Edit), `confirmed: true`, and who and when. Confirmed lines drop the "draft" tag. **A deliberate, narrow exception to "Jarvis never writes T:" (constraint 10), on CJ's instruction:** it is allowed only when the dashboard runs from the development checkout (the folder holding `10_DOCS` is named `JARVIS-ENGINE` and has `.git`); a deployed release folder refuses (Jarvis never writes its own code folder, D23). No link or junction may be on the path; the write is atomic (a temporary file in the same folder, then a replace). The change is an ordinary working-tree edit for CJ (or the next builder session) to commit.

## Part 8. Digest connectors: Gmail and Calendar, read-only, OFF (D12)

**What.** Two read-only connector interfaces for the morning digest (`jarvis_engine/connectors.py`): **Calendar** gives today's events (time and title, at most 20, plain one-line text) and **Mail** gives unread counts only: the total and per key sender (no subject, no body, no address is stored or shown beyond the key-sender labels CJ chooses). Transports are INJECTED; tests use fakes. The real ones would be wired only in `production.py`, which refuses (`NotEnabled`) in this round.

**Switches.** `engine_state` `connector:calendar` and `connector:gmail`, off by default, CJ-only (`jarvis connectors on|off calendar|gmail`, logged `setting connector`); key senders (`jarvis connectors senders a@b.example,c@d.example`, CJ-only, stored in the guarded DB, never in the config or git). A switched-on connector with no wiring is still "not connected".

**Digest.** A "Today" section: while off or unwired, one line "Calendar/Email: not connected." When connected (fakes in tests): "Today's calendar: 09:00 Dentist; ..." and "Unread email from your key senders: N (...)". A connector that fails says "could not be read today" and the digest still goes out (template-first, no AI, D13). The data is personal, so it is sensitive: it goes only to CJ's own email (grant b) and never to a model.

**OAuth (for CJ; NOT built, no script performs OAuth).** Scopes (from Google's docs as remembered; UNVERIFIED): Gmail `https://www.googleapis.com/auth/gmail.metadata` (labels and headers only, enough for unread counts by sender; `gmail.readonly` would also read bodies and is not needed) and Calendar `https://www.googleapis.com/auth/calendar.events.readonly` (or `calendar.readonly`). Token storage: Windows Credential Manager (D9), for example `Jarvis/connector/google_refresh_token`, plus the OAuth client id; whether a refresh token fits a generic credential is open question 6.11. Setup outline for a later, CJ-run script: create a Google Cloud project and a "desktop app" OAuth client; run the script, which opens the consent page in CJ's own browser and receives the code on a 127.0.0.1 redirect; store only the refresh token in Credential Manager; then `jarvis connectors on calendar` / `on gmail`.

## Part 9. Money-research agent: on demand, OFF (D23, D25 #10)

- **A registered, pinned service `research-agent`** (`jarvis_services/research_agent.py`): `autostart: false`, `restart: never` (one job, then it ends), parent `jarvis`, packages pinned like every service. Its registry data class is `sensitive` (as the team's: the root is sensitive, and declaring `public` would only be refused as a widening at every start); its lane `research` is **public**, with the local lane first once CJ switches it on (`ollama -> groq -> cerebras -> openrouter -> claude`; D34 allows 5), disabled with cap 0.
- **Started only on demand.** `jarvis research start "<topic>"` (CJ only) records the request (`engine_state` `research:request`: topic and time; logged); the running core takes it at its next tick and starts the agent through the supervisor and the fixed launcher (refused while paused; a request older than 10 minutes is refused, never acted on later; one at a time). The topic reaches the agent through the guarded DB, never on a command line.
- **The brief.** Structured: the topic, ideas, sources needed, effort, risk, and a fixed notice ("an idea to think about, not advice; Jarvis has not acted on it"). The model step goes through the wrapper (purpose `research_brief`) and any web step through an injected transport; in the service no provider adapter and no web transport is wired (production wiring not enabled), so the model step is refused and logged, the brief stays a template (the topic and the questions to answer), and the item **waits for AI**.
- **Outputs go ONLY to the approval queue** as `research_idea` items (migration 11 rebuilds `approval_item` once to allow that action; every row, index and trigger is kept). Its destination is `none`. Approving an idea only marks it approved: the agent never acts, buys, posts or contacts anyone, and no code reads approved ideas. The idea's payload is checked like a draft (`approval_queue.payload_problems` per action): topic, ideas, sources, effort, risk and the notice must be there.
- **GUI.** An idea card in the Approvals panel ("Research idea": the topic, the brief, Approve / Reject).
