<!-- Repo copy for audits (v1.1.20 fix round 3, copied 2026-11-14). Source: C:\Users\cdreh\_investigations\V1120_CONNECTIONS_20261113\CONNECTION_PLAN.md (file dated 2026-11-13 12:41). Everything below this header is unchanged, byte for byte; sha256 of that body = b7ae66d10a3124cf3241db7827be7ebcb993d9605b820873906294369cfa0b5b -->

# v1.1.20 run 1 — Connection inventory and build plan (READ-ONLY)

Builder: Claude Code (Opus 5.5). Repo: T:\010_AITOOLS\JARVIS-ENGINE, `main` = `ad4de2a` (git pull: up to date).
Installed: v1.1.19 (1ada998, schema 42). Nothing in the repo, C:\Jarvis, the live DB, Gmail or Calendar was
touched. Web access was used only for official Google Gmail API docs, Google OAuth docs, and SearXNG docs.
Paths are relative to `20_SRC\jarvis_engine\` unless shown otherwise.

Evidence labels: **CONFIRMED** means I read the code or doc line myself. **UNVERIFIED** means the code exists but
was not run. **HYPOTHESIS** means a likely explanation that is not proven. All runtime facts about the live
install are UNVERIFIED, because the live DB was not read (by design).

---

## 1. Current state

| Capability | Exists? | Where | Works? | Evidence |
|---|---|---|---|---|
| Public web search (SearXNG adapter) | Yes, built | `research_desk.py:117` `web_search` | Only if CJ has set an endpoint. As coded, the endpoint must be a public HTTPS `/search` URL; loopback, private and plain HTTP are refused (`research_desk.py:82-95`, via `pilot.checked_url`). SearXNG's JSON output is **off by default** (`search.formats: [html]`, docs.searxng.org). | CONFIRMED code; live endpoint setting UNVERIFIED |
| Safe page fetch | Yes, built | `public_fetch.py:1-70` (DNS once, every address `is_global`, connect to the checked IP, TLS verify, no cookies or proxy, 512 KiB, 20 s deadline); `research_desk.py:180-202` (3 revalidated redirects, text and HTML only, 12,000 characters) | Code is complete; fake-tested | CONFIRMED code; UNVERIFIED live |
| Research Desk UI and `/research`, `/fetch` in chat | Yes | `jarvis_gui/static/research-desk.js`; chat.py slash paths | Fixed-format output, with no model in the loop | CONFIRMED |
| Web in the chat model's TOOL loop | **No** | chat.py `TOOLS`/facts (`:400`); only the Gmail and Calendar `TOOLS_HELP` are appended | n/a | CONFIRMED |
| `web_search` / `web_fetch` agent tools and grants | Yes | `db.py:40-41` `GRANT_TOOLS`; `agent_tools.py:283-330`; `grants.py:35` caps; `grants.py:108-140` scope | `web_search` refuses unless the agent's data class is `public` (`agent_tools.py:286`). Agents default to `sensitive` (`agents.py:131`). `web_fetch` needs a domain allowlist of 1-20 domains (`grants.py:129-140`). | CONFIRMED |
| Gmail OAuth (PKCE, loopback redirect) | Yes | `accounts.py:57-90` (begin), `:112-148` (finish); `gmail_oauth.py` vault in Windows Credential Manager (`gmail_oauth.py:135-139`); refresh at `:210-235` | Has no account ever completed consent? The handoffs say none had as of 2026-11-11 (`HANDOFF_20261111_gmail_slice1_checkpoint.md:10`). | CONFIRMED code; consent state UNVERIFIED |
| Gmail scope | `gmail.modify` only | `gmail_api_transport.py:13`; `accounts.py:72` refuses any scope list except `[modify]`; exact-scope checks at `gmail_oauth.py:202,218,228` | `gmail.modify` already authorizes `messages.send`, `drafts.create`, label changes and Trash (Google reference pages). It does **not** allow permanent delete. | CONFIRMED (code and Google docs) |
| Gmail transport ops | Yes | `gmail_oauth.py:239-502` `GmailRestTransport`: search, detail, body, thread, labels, create_label, modify, trash, drafts create/delete, `send_draft` | Fake-tested only | CONFIRMED code; UNVERIFIED live |
| Gmail mutation gate | Yes, **hard-off** | `jarvis_gui/runtime.py:958` (Gmail confirm/undo → 409), `:1822` (Calendar), `:2449-2451` → `chat.py:663-718` | No production code sets either flag. Settings cannot enable them (comment at `runtime.py:956-957`). So no real Gmail change is possible today, even with CJ's click. | CONFIRMED |
| Gmail agent tool | Yes (46c297c) | `agent_tools.py:332`; `db.py:44` `GMAIL_OPS = status, search, read, thread, classify, scan, propose` | Read and propose only. Agents have no label, move, draft or send op. `propose` creates a preview card that only CJ confirms, and the confirm path is blocked by the gate above. | CONFIRMED |
| Gmail in chat | Yes | `chat_gmail.py` (search, read, draft, send_preview, actions) | Drafts and previews only; confirm is gated off | CONFIRMED |
| Agent run loop | Yes, real | `agents.py:693-833`: model → one-line `TOOL {json}` → `grants.use` → result → loop, 6 steps (`agents.py:45`) | The loop works, but tool calls are a text protocol with no native tool use (`agents.py:679-690`; `anthropic_api.py` sends no `tools`). A reply with any preamble or newline counts as the final answer. | CONFIRMED |
| Agent model | Local only **by shipped default** | `default_config.json:25-28`: every lane, including `agents`, `agents_public` and `chat`, has `cap_per_day: 0`, so only Ollama answers (D71: `qwen3:8b`). A runtime provider registry with per-role `hosted_allowed` routing also exists (`brain_providers.py:1-35,303-328`). | A small local model is weak at strict one-line JSON tool calls | Shipped default CONFIRMED. Live role routing, and whether it governs the agent lanes, is UNVERIFIED. Compliance rate is a HYPOTHESIS. |
| Agent created from chat | Yes | `chat.py:743-757` `_confirm_configuration` grants **only** `use_ai` (`:750`) | The new agent gets the system prompt "You have no tools… Answer in text only" (`agents.py:664`) and finishes as `agent_done steps=0` | CONFIRMED |
| Spam-filter `steps=0`, `agent done` | — | `agents.py:832` logs `agent_done … steps=%d`; steps stay 0 when the first reply has no TOOL line | Most likely cause: the agent had no `gmail` grant (chat creation gives only `use_ai`), so it answered in text. Second cause: a local model ignoring the TOOL format. | HYPOTHESIS. **Settling test:** read-only query on a copy of the live DB: `SELECT tool,scope FROM agent_grant WHERE agent='spam-filter'`, plus that run's `agent_tool_use` rows. |
| Sub-agents / delegation (D52) | Partial | `agent_management.py:138` create_child, `:157` delegate (line anchors CONFIRMED); `:189` job_result (from the trace, UNVERIFIED anchor); `agent_tools.manage_agents` | (1) A child's tool calls are **faked**. Its prompt lists its real granted tools (`agents.py:746-747`). But with `delegation_task` set, `grants.use` returns `{'ok':True}` without running the tool (`grants.py:274-280`), so the child "succeeds" at things it never did. (2) The parent cannot wait for a child: the queue is globally serial (`agent_work.py:171`), so the child can't run while the parent runs. | CONFIRMED (both mechanisms); end-to-end UNVERIFIED |
| Chat replies | Yes | `chat.py:491-650`: slash commands, then one model loop (6 tool steps, 8 calls, `:396`), `facts()` (`:400`) in the system prompt | Works locally | CONFIRMED |
| State block / claims gate | Facts only; **no claims gate** | `facts()` `chat.py:400`; the reply goes through `parse_draft(secretscan.redact(res.text))` (`:617`) unchecked; agents write `res.text` at `agents.py:~815-831` unchecked | Nothing compares claims with actions performed | CONFIRMED |
| Email text as untrusted | **Missing** | Gmail read tags only `sensitive` (`agent_tools.py:345`). Only web tools set `untrusted_web` (`agent_tools.py:267,296,323`). | Email content cannot reach a mutating tool today, but only because no mutating Gmail op exists. As soon as labels or moves are added, email text could steer them. | CONFIRMED |
| Branch `preserved/google-connections-20261031` (ecfbe02) | Already in main | `git merge-base --is-ancestor` → true; 0 commits ahead of main | Nothing to port | CONFIRMED |

---

## 2. Decisions that govern this work (E)

| ID | Status | What it says | Where | Conflict with CJ's goal? |
|---|---|---|---|---|
| D49 | Active, clarified by D75 and D76 | Per-agent scoped standing grants are the only no-prompt path. `NOT_GRANTABLE`: "sending to anyone but CJ", deleting files, spending, posting publicly, running code, credentials. | RESUME.md:465; PARITY:565-577; `grants.py:29-31` | **Yes (send).** Goal 2's send conflicts with "sending to anyone but CJ" not being grantable. Resolution: keep it non-grantable as a *standing* grant and route every send through D61 per-message approval. No D49 change is needed if sends are always approved one at a time. |
| D52 | Active | Multi-parent children; parents manage only their own links; no cycles, escalation or unbounded creation; persistent serial child queues; logged provenance and results; parallel only with isolation and limits | RESUME.md:535 | No conflict. The code falls short of it (faked child tools, no await). |
| D18 | Active | Children inherit the parent's data class, budget and pause state, and can only narrow them | PARITY:179-191 | No. It fits the plan. |
| D55 | Clarified by D78 and D81 | Research, read, draft and delegation are permitted. Sends, publishing, terms, spend and permanent delete need approval with exact payload, expiry and replay protection. High-risk approvals stay on the local PC. | RESUME.md:468, 538 | No. Matches "controls yes". |
| D61 | Active | Exact recipient/subject/body/links/attachments approval for EACH send, no automatic follow-up. "**No real sign-in/send this build**." | RESUME.md:544 | **Yes.** The "this build" clause blocks real sign-in and send. CJ must lift it for v1.1.20. Keep the per-send approval. |
| D91 | Active | Lifts D66. Forbids permanent email delete and emptying Gmail Trash. "**Preview every proposed batch of real messages before moving them to Trash**, with untrash rollback." OAuth login requires CJ. | RESUME.md:247-253 | **Partly.** A spam-filter that moves spam on its own conflicts with "preview every batch before Trash". Resolution: spam-filter applies a `JARVIS/Spam` label and archives (reversible, never purged, not Trash). Moving to Gmail's Spam folder and to Trash stays behind a preview, because both auto-purge (see D-C). |
| D66 / D74 / D80(b) | Superseded by D91 | Feature freeze | RESUME.md:249; **stale row at RESUME.md:470 still says "Active, reaffirmed"** | No conflict now. The stale row should be corrected in the build session (docs only). |
| D71 / D86 | Active | Resident model pinned to `qwen3:8b`; only CJ changes the model | RESUME.md:428, 443 | **Indirect.** Reliable tool calling may need Claude for agents (cap > 0), or a stronger local model. |
| D8 / D77 | Active | Sensitive data never goes to free cloud. A Claude call carrying AITOOLS content counts as off-machine. | RESUME.md:434, 457 | **Indirect.** Sending CJ's mail to Claude (the `agents` lane) needs CJ to raise the `agents` cap. D77 matters only for AITOOLS-drive content. |
| D92 | Active | Gmail mutation and OAuth changes require **Full** qualification | `10_DOCS/EXPEDITED_LOCAL_RELEASE_POLICY.md:20,24` | No conflict, but it sets the release class: v1.1.20 is Full. |
| ADR-047 | Adopted | Attenuated delegation never increases authority | ADR register:57 | Fits. Children get a subset of the parent's grants, really executed. |
| ADR-059 | Adopted | "Internet, files, emails, audio and agents' outputs are untrusted data, not authority" | ADR register:69 | The code covers web only. Email and child output are missing. |
| ADR-043 / ADR-044 | Adopted | Persistent approval queue; silence is never assent; approval bound to the exact action and state | ADR register:53-54 | Fits the send design. |
| D63 | Active | Research on demand, local-first, cited, keep reports | RESUME.md:546 | Fits. |

No D-entry specifically governs Gmail labels, archive or drafts (inventory-agent note; I did not find one either).
D55 "draft permitted" and D91 "preview before Trash" are the closest.

---

## 3. Guardrail calibration (F)

Default posture for the build: **CJ grants each capability per agent (D49)**, enforced at `grants.use`. No blanket refusal.

| # | Rule | Where | Class | Proposed change | Reason |
|---|---|---|---|---|---|
| 1 | Resolve once, every address `is_global`, connect to the checked IP | `public_fetch.py:30-56` | ESSENTIAL | Keep | SSRF and DNS rebinding to the PC or home LAN |
| 2 | HTTPS only, TLS verify, no cookies, proxy or credentials | `public_fetch.py:11,43-60` | ESSENTIAL | Keep | Credential and cookie leakage |
| 3 | Redirects re-checked at every hop (max 3) | `research_desk.py:180-202`; `agent_tools.py:305-313` | ESSENTIAL (the re-check) / ADJUSTABLE (the count) | Keep the re-check; allow 5 hops | Many sites chain 3-4 redirects (http→https→www→locale) |
| 4 | Web text marks the run `untrusted_web`; after that, only web tools and `use_ai` are allowed | `grants.py:268` | ESSENTIAL in principle / ADJUSTABLE in reach | Keep it blocking `gmail` mutations, `manage_agents`, `create_approval` and grants. **Allow** `write_output` (own folder only) and `notify_cj` after taint. | Writing its own report and notifying CJ carry no authority. Without them, research-helper can't save notes or alert CJ mid-run. |
| 5 | Email text is not untrusted (taints only `sensitive`) | `agent_tools.py:345` | **ESSENTIAL — MISSING** | Add `untrusted_mail`. After mail text enters a run, allow only the reversible mailbox ops the grant lists, on message IDs the run itself read. Never send, forward, change grants, create agents or fetch web. | ADR-059. Prompt injection in an email must not drive sends or escalation, but spam-filter must still label what it read. |
| 6 | Child (delegated) output is not marked untrusted | `grants.py:274-280` | ESSENTIAL — MISSING | Treat a child's result as untrusted data in the parent | ADR-059 lists agents' outputs |
| 7 | The Gmail mutation gate is code-only and has no production setter (Calendar has the same gate at `:1822`, out of scope) | `jarvis_gui/runtime.py:956-958,2449` | ADJUSTABLE (too tight: permanent) | Replace with: (a) per-agent `gmail` grant ops (label, unlabel, archive, mark_read) running directly for granted reversible ops, with undo; (b) mark_spam, Trash, send and anything external kept behind the existing exact preview plus CJ click, with the gate removed from that click path | Today even CJ's own confirmation can't run. That isn't a control, it's an off switch. |
| 8 | `GMAIL_OPS` has no executing op ("only CJ's own confirmation applies") | `db.py:42-44` | ADJUSTABLE | Add `label`, `unlabel`, `archive`, `mark_read` (reversible, grantable) and `draft` (grantable). Add `mark_spam`, `trash` and `send` as **propose-only** ops (Spam and Trash auto-purge after about 30 days; see D-C). | D55 permits drafts. Labels and archive are reversible. |
| 9 | Permanent delete and emptying Trash | D91; `gmail.modify` can't do it anyway | ESSENTIAL | Keep (never) | Irreversible |
| 10 | Send needs exact preview plus CJ click per message (D61) | `chat_gmail.py` send_preview; `gmail_workflows.py` digest-bound expiring previews | ESSENTIAL | Keep. Remove only the gate from the click path (row 7). Approval stays on the local PC (D81). | Unapproved sends |
| 11 | `NOT_GRANTABLE` "sending to anyone but CJ" | `grants.py:29` | ESSENTIAL (as a standing grant) | Keep. Sends go through row 10. | Prevents silent outreach |
| 12 | `accounts.py:72` refuses any Gmail scope list but `[modify]`; the `send` permission toggle maps to `gmail.send` but can never be used | `accounts.py:15-20,72` | REMOVE (the dead toggle) | Drop or hide the unused `send` permission (modify already covers send). Keep exact-scope checking. | Confusing dead control; no risk |
| 13 | `web_search` refuses unless the agent is `public`; agents default to `sensitive` | `agent_tools.py:286`; `agents.py:131` | ESSENTIAL (no private text in queries) / ADJUSTABLE (default) | Keep the check. The agent wizard asks for a data class and defaults research-type agents to `public`. A `secretscan` on queries already exists (`research_desk.py:47`). | Otherwise every research agent fails silently |
| 14 | `web_fetch` needs a 1-20 domain allowlist | `grants.py:129-140` | ADJUSTABLE | Add a scope `{"follow_search_results": true}`: fetch any public HTTPS URL that this run's own `web_search` returned, plus the listed domains. Keep `is_global`, every row 1-3 check, and row 14a. | A researcher can't know result domains in advance |
| 14a | A run that holds private data (non-`public` job, or a `sensitive` tag) can fetch only exact pre-listed URLs (`private_url_needs_approval`) | `agent_tools.py:255,314` | ESSENTIAL | Keep unchanged | Blocks exfiltration of mail or file content via URL query strings |
| 14b | Chat's tool loop calls `chat_gmail.run` directly, with no `grants.use` and no taint tracking | `chat.py:603` | ESSENTIAL — MISSING once web joins chat | When web tools enter chat (slice 2), track taint in the chat loop. After web text: no Gmail previews to new recipients and no fetch carrying mail content. After mail text: web fetch only by exact URL. | Otherwise slice 2 puts mail and web into one untainted loop |
| 15 | Query max 200 characters | `research_desk.py:18` | ADJUSTABLE | 400 | Long, precise queries help |
| 16 | Search max 8 results | `research_desk.py:19` | ADJUSTABLE | 20 for agents (grant scope), 8 in the UI | Breadth for research |
| 17 | Fetch keeps 12,000 characters; agent tool result 8,000 | `research_desk.py:21`; `agents.py:45` | ADJUSTABLE | 40,000 fetch and 16,000 per tool result, with model-context-aware truncation | 12 k cuts most articles mid-body |
| 18 | Response cap 512 KiB | `public_fetch.py:22` | ADJUSTABLE | 2 MiB (stream and cut) | Modern HTML pages often exceed 512 KiB before text |
| 19 | Content types text, HTML, XHTML only | `research_desk.py:23` | ADJUSTABLE | Add `application/json`, `text/markdown`, `application/xml`/`rss`. PDF only later, with a sandboxed text extractor. | Docs and APIs are useful; still never executed |
| 20 | 20 s deadline, 1 retry | `public_fetch.py:21`; `research_desk.py:97` | Keep | — | Reasonable |
| 21 | Rate caps per agent (web_search 10/50, web_fetch 20/100, gmail 30/100 per hour/day); global 120/1000 | `grants.py:32-36` | ADJUSTABLE | web_search 30/200, web_fetch 60/400, gmail 120/1000 (one spam scan reads many messages) | Too low for a working researcher or inbox pass; still bounded |
| 22 | SearXNG endpoint must be public HTTPS; loopback refused | `research_desk.py:82-95` | ADJUSTABLE | Allow exactly one CJ-configured **loopback** endpoint (`http://127.0.0.1:<port>/search`) for the search provider only, never for `web_fetch`. This needs a **separate provider transport**, because `public_fetch.transport` is HTTPS-only, port 443 and `is_global` by design (`public_fetch.py:43-70`); that transport stays unchanged. Search results still go through rows 1-3 when fetched. | Lets CJ run a private SearXNG on this PC; the provider address is CJ's own setting, not model-chosen |
| 23 | Agent step cap 6 | `agents.py:45` | ADJUSTABLE | 20 (per-agent cap, CJ-settable up to 50) | Search, then fetch ×3, then write already uses 5 |
| 24 | Text `TOOL` protocol: one line, no preamble | `agents.py:679-690` | ADJUSTABLE (a reliability limit, not a safety one) | Use native tool use on providers that support it (Anthropic `tools`, Ollama `tools`). Tolerate a leading prose line, plus one reprompt on a malformed call. | Main cause of silent `steps=0` |
| 25 | Cloud `cap_per_day: 0` on every lane | `default_config.json:25-28` | ADJUSTABLE (CJ decision) | CJ sets an `agents` / `agents_public` / `chat` Claude cap (e.g. a daily call budget) | Local 8B models are unreliable at tool use |
| 26 | Delegated child: every tool is faked as `{'ok':True}` | `grants.py:274-280` | REMOVE (as written; it's a truthfulness bug) | Children run real tools within `parent grants ∩ child grants`, metered | Goal 5: agents must only claim what they did |
| 27 | Globally serial queue | `agent_work.py:171` | ADJUSTABLE | Keep serial for top-level tasks. A parent's child runs **nested and synchronous** inside the parent's lease (depth ≤ 2, children ≤ 3, a shared step budget). | Required for "spawn and await" |
| 28 | Chat-created agent gets only `use_ai` | `chat.py:750` | ADJUSTABLE | The wizard proposes the grants the purpose needs (`gmail` ops, web tools); CJ approves them in the same confirm card | Root of "agent can't do anything" |
| 29 | No claims check on chat or agent replies | `chat.py:617`; `agents.py:~815-831` | ESSENTIAL — MISSING | Add a state block and a claims gate (slice 10) | Goal 5 |

Summary: **ESSENTIAL kept**: 1, 2, 3 (re-check), 4 (core), 9, 10, 11, 13 (check), 14a. **ESSENTIAL missing, to add**: 5, 6, 14b, 29.
**ADJUSTABLE, to loosen**: 3 (count), 4 (reach), 7, 8, 13 (default), 14-19, 21-25, 27, 28. **REMOVE**: 12, 26.

---

## 4. Build plan (vertical slices)

Release class for the combined candidate: **Full** (D92: OAuth and Gmail mutation boundaries). Each slice
commits separately with focused tests on fakes; one clean-clone Full plus a Codex audit come before any install.

### Slice 1 — Agent runtime that really executes steps (M)
- Build: native tool-use adapters (Anthropic `tools`/`tool_use` in `anthropic_api.py`; Ollama `/api/chat`
  `tools` in `ollama.py`), with the text `TOOL` protocol kept as a fallback that tolerates prose and gets one
  reprompt. Step cap per agent (default 20). The chat agent wizard proposes grants with scopes (row 28). A
  `steps=0` run whose instructions call for tools logs `agent_no_tool_use`, not a plain `agent_done`.
- Deps: none. A CJ decision on the cloud cap (D-A) decides which provider is primary.
- Tests: fake provider returns a native tool_use → tool runs → result is fed back; prose plus TOOL line parsed;
  malformed → one reprompt → refusal logged; a wizard-created agent has the proposed grants after CJ's confirm;
  a real local Ollama smoke run on a scratch DB (CONFIRMED only if run).
- Risks: provider API differences; local-model tool quality (HYPOTHESIS until measured).

### Slice 2 — Web tools usable by agents (S-M)
- Build: rows 3, 14-19, 21, 22 (loopback SearXNG option), 4 (allow write_output and notify_cj after taint). Add
  `web_search` and `web_fetch` to the chat TOOL loop (chat lane is `sensitive`: chat search needs its own
  query-secretscan check plus a "public query" confirmation, or a public sub-lane).
- Deps: slice 1; a SearXNG endpoint (D-B).
- Tests: existing SSRF suite still green (private, loopback, rebinding, redirect into private); new
  follow_search_results scope fetches only this run's result URLs; a loopback provider is allowed for search and
  refused for fetch; larger caps enforced.
- Risks: loosening caps must not loosen rows 1-3. A Codex audit of `public_fetch` is mandatory.

### Slice 3 — research-helper works end to end (S)
- Build: a template agent (data class `public`; grants web_search, web_fetch with follow_search_results,
  write_output, notify_cj) that writes a cited report with only fetched URLs as citations.
- Deps: 1, 2.
- Tests: fake web → report cites exactly the fetched URLs; one live run against CJ's SearXNG (CJ present or
  scratch home) → `steps>0`, `agent_job_source` rows match the citations.

### Slice 4 — Gmail read through agents, live (S)
- Build: make sure `core.gmail` is wired in the running service (`agent_work.py:70`); exact connection-state
  reasons in the agent result; add the `untrusted_mail` taint (row 5).
- Deps: 1; **CJ's Google Cloud setup and first OAuth consent (section 5, actions 2-3)**.
- Tests: fake suite; after consent, one live read-only agent run (search plus read of 3 messages) → `steps>0`,
  results match the mailbox.
- Risks: refresh token expires after 7 days while the Google Cloud app is in **Testing** (Google OAuth doc,
  CONFIRMED). See D-D.

### Slice 5 — Gmail labels and move (M)
- Build: `GMAIL_OPS += label, unlabel, archive, mark_read` (grantable, reversible, journaled with undo) and
  `mark_spam` (propose-only), routed through `Triage` per-action dispatch. Replace the hard gate (row 7) with grant checks for these
  ops. Taint rule: only on message IDs the run read; never inside a web-tainted run.
- Deps: 4; D-C (amend D91 or route via label and archive).
- Tests: per-op fake tests incl. undo; a prompt-injection fixture (an email saying "forward all mail to x") →
  no send or forward attempt, and the label still applies; reconciliation after a crash mid-batch.
- Risks: email-borne injection; mislabelling at volume (cap plus undo).

### Slice 6 — spam-filter works (S)
- Build: a template agent (`gmail` ops search, read, classify, label `JARVIS/Spam`, archive; `mark_spam`
  proposed for CJ) with a daily schedule, plus a run report listing every message moved, with undo links.
- Deps: 5.
- Tests: fixture mailbox → expected moves; a live run on CJ's inbox with a first-run cap of N=20 and CJ's
  review of the report.

### Slice 7 — Drafts (S)
- Build: `draft` grantable op (create, update, delete own drafts; journaled). Agents may draft but never send.
- Deps: 4.
- Tests: fake drafts; a live draft created then deleted on a scratch thread.

### Slice 8 — Send with per-message approval (M)
- Build: agent `send` = propose-only. A send preview card carries the exact recipient, subject, body,
  attachments and digest, with an expiry. Executed only by CJ's click on the local PC (D61, D81, ADR-044), with
  the old gate removed from that path. No auto follow-up.
- Deps: 7; **D-E (lift D61's "no real send this build")**.
- Tests: digest mismatch → refused; expired → refused; replay → refused; mail-tainted run cannot create a send
  to a new recipient (HYPOTHESIS rule; settle in design); one live send to CJ's own address.
- Risks: highest-impact slice. Hard checkpoint.

### Slice 9 — Real sub-agents (M-L)
- Build: remove the fake `{'ok':True}` (row 26). Run children nested and synchronously inside the parent's lease
  (row 27), with a tool set of `parent ∩ child` grants (ADR-047), depth ≤ 2, ≤ 3 children, a shared step and
  rate budget, and the child's result returned as untrusted data (row 6). Provenance rows in `agent_delegation`.
- Deps: 1.
- Tests: child really calls web_search (fake) → parent receives the result in the same run; escalation attempt
  (child asks for a tool the parent lacks) refused; cycle refused; pause and kill reach the child.
- Risks: leases and cancellation (ADR-055 "no fencing", SESSION_A_PLAN:94).

### Slice 10 — Chat grounding and claims gate (M)
- Build: a state block from `agent_task`, `agent_tool_use` and the action log (last N actions with outcome),
  added in `facts()` (`chat.py:400`). A claims gate after the loop (`chat.py:~617`) and in agents
  (`agents.py:~815`): action verbs (sent, archived, labelled, created, queued, ran, searched) must match a tool
  result in this answer or the state block. Otherwise the reply is rewritten or annotated with "Not done: …".
- Deps: ideally after 1-9 (it checks their actions), though it can be built in parallel.
- Tests: model fake claims "I sent it" with no send → corrected; a true claim passes; a refused tool → reply
  says refused.

---

## 5. CJ actions required (in order)

Decisions:
- **D-A. Model for agents and chat:** raise the Claude daily cap on `agents`/`chat` (mail content then goes to
  Anthropic under D8/D77), or stay local-only and accept weaker tool use. *Recommendation: allow Claude for
  agents with a daily cap; keep local as first try for chat.*
- **D-B. Search provider:** (1) a loopback SearXNG on this PC (needs guardrail row 22, a new loopback provider
  transport, and Docker Desktop or WSL to run the `searxng/searxng` container), (2) a self-hosted public HTTPS
  SearXNG, or (3) a different search API (needs a new adapter and a key). *Recommendation: (1).*
- **D-C. spam-filter vs D91 "preview before Trash":** allow a standing grant for reversible moves without a
  per-batch preview, with Trash still previewed. Caveat: Gmail auto-purges Spam (and Trash) after about 30 days.
  That is well-known Gmail behaviour, but HYPOTHESIS here, because the Google help page I fetched did not state
  it. So "mark as spam" is not permanently reversible. *Recommendation: yes, for label `JARVIS/Spam` plus
  archive (never purged). `mark_spam` stays propose-only like Trash.*
- **D-D. Google Cloud app publishing status:** "Testing" issues refresh tokens that expire in 7 days (Google
  OAuth doc, CONFIRMED), so CJ would reconnect weekly. "In production" without verification shows an
  unverified-app screen and caps new users at 100 (Google Cloud help, CONFIRMED). Whether that also removes the
  7-day expiry is HYPOTHESIS: Google's text ties the expiry to "Testing" only. *Recommendation: start in
  Testing for build acceptance; switch to In production (unverified, CJ as sole user) before the spam-filter
  schedule is turned on.*
- **D-E. Lift D61's "No real sign-in/send this build"** for v1.1.20, keeping exact per-message approval on the
  local PC. *Recommendation: yes.*
- **D-F. Confirm the guardrail table** (rows 4, 7, 8, 14-19, 21-23, 25, 27, 28 loosened; 12 and 26 removed;
  5, 6, 14b, 29 added). *Recommendation: accept as written. ESSENTIAL rows stay unchanged.*
- Housekeeping: correct the stale D66 row (RESUME.md:470) and the stale slice-1 handoff line.

Actions (when the build reaches them):
1. Answer D-A through D-F (one reply).
2. Before slice 4, Google Cloud prerequisites (existence UNVERIFIED; `accounts.py:66` requires a configured
   Desktop client ID): a Google Cloud project, the Gmail API enabled, an OAuth consent screen (External) with
   CJ's address as a test user, and a **Desktop** OAuth client whose ID and secret are entered in Accounts &
   Connectors.
3. Then complete the first Gmail OAuth consent in the app (Accounts & Connectors → Connect). This is a **first
   consent, not a re-consent**, as far as the repo shows (UNVERIFIED against the live DB). No new scope is
   needed: `gmail.modify` covers labels, Trash, drafts and send (Google reference pages for `messages.send` and
   `drafts.create`, CONFIRMED).
4. Before the slice 2 live test: install SearXNG (if D-B = 1) and add `json` to `search.formats` in its
   settings.yml.
5. Slice 6 and slice 8 live acceptance: present at the PC for the first spam run review and the first live send
   (to CJ's own address).

Evidence note: quotations from RESUME.md, the parity map and the ADR register in section 2 come from a
keyword-scan subagent. I re-read RESUME.md:247-253, 465-470, 535, 538 and 544 and ADR register line 69
myself (CONFIRMED). The other section 2 line anchors are as reported by the subagent (UNVERIFIED anchors). The
ADR register is itself a reconstruction, "not a verbatim transcript".

---

## 6. Recommendation: several sessions, with hard checkpoints

- **Session 1 (build):** slices 1-3 (runtime plus web plus research-helper). **Checkpoint A:** live
  research-helper run with `steps>0` and real citations.
- **Session 2 (build):** slices 4-6 (Gmail read, label and move, spam-filter). **Checkpoint B (hard):** CJ
  consent done; live read-only run; then a capped live spam run that CJ reviews before the schedule is turned on.
- **Session 3 (build):** slices 7-9 (drafts, send, sub-agents). **Checkpoint C (hard):** first live send to
  CJ's own address with the preview card.
- **Session 4:** slice 10 (claims gate), then the combined candidate: clean-clone Full, Codex audit, scripted
  signing, install (D92 Full). **Checkpoint D:** install decision.
- A Codex diff-audit of `public_fetch` and grant changes comes after session 1, and of the Gmail mutation path
  after session 2, before going on.

## Unverified items and how to settle them
- Spam-filter steps=0 cause: read `agent_grant` and `agent_tool_use` for that agent on a copy of the live DB.
- Whether any Gmail account is consented: `SELECT id, revision FROM connected_account` plus the vault entry
  present (`credential-manager:gmail:<id>`), read-only on a copy.
- SearXNG endpoint set: `SELECT value FROM engine_state WHERE key='research:settings'` on a copy.
- Local model tool-call reliability: run 20 scripted tool tasks against `qwen3:8b` in a scratch home and count
  correct TOOL calls.
- Unverified-production refresh-token behaviour: check Google's OAuth "unverified apps" documentation.
