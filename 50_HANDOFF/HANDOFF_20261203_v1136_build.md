# HANDOFF 2026-12-03 — v1.1.36 BUILD (D153): auto-send step 1, CJ's own address only

Builder: Claude Code (Opus 5.5), unattended under **D153** (D144-D152 terms carry). Labels: CONFIRMED (ran and saw) /
UNVERIFIED / HYPOTHESIS. Live v1.1.35 untouched in this phase (read-only `mode=ro` reads only; no password / hash /
token / key column selected, D153).

## Phase 0 (gate) — `70_LOGS/v1136/v1136_phase0_read.txt`
- CONFIRMED: CJ's own real send is in the journal: send card `bc045c5e…` (send-card-check, task 262, every recipient =
  the account address) confirmed by `cj_gui` at 2026-11-26 02:26:21 UTC (21:26 EST): `send_proposal` state `sent`,
  action log `send_confirmed`, Gmail journal operation `sent` with a message id. CJ reported the email received ~21:26
  EST (RESUME, D137 commit `f0d76bc`). **Gate passed; no test card made.**

## Phase A (read-only) — `70_LOGS/v1136/v1136_A_send_paths.md`
- One Gmail send call site existed: `GmailWorkflows.confirm_send`, behind CJ's click (`/api/send` confirm, loopback +
  Origin + page token, `permissions.Approval` made only in the click handler). Chat and calendar sends are off in
  production. The SMTP alert channel already sends to CJ's own *alert-secret* address (Step 4; unchanged).
- Recipient sources that incoming mail can reach: draft args (model-written), reply / reply_all (incoming From / To /
  Cc), the tainted-draft send-card check (thread addresses). `_address_of` takes a display-name address. All of these
  stay behind CJ's click; the new path takes no recipient from any of them.

## What changed and why (Phase B, test-first)
RED `70_LOGS/v1136/v1136_red.txt` (48 tests, 46 fail on `93a9ee6`), review-fix RED `v1136_red_review.txt` (4 of 5).
1. **Permission layer** (`permissions.py`): new narrow action `self_send` on path `gmail`, decided before the general
   rules (the D128 `spam_move` pattern). Passes only when the recipients parsed from the message actually built are
   exactly `[own_address]`, `own_address` is one plain lowercase address (`plain_address`, fullmatch) = what the Gmail
   profile returned at send time, and CJ's switch is on in this DB (`engine_state autosend:settings`, default ON, a
   damaged value = OFF, no DB = refused). It is not an Approval and never opens ALWAYS_GATED `send` (test).
2. **Gmail boundary** (`gmail_workflows.py`): `self_message` builds To = own only (Message-ID, `X-Jarvis-Auto-Send: 1`, no
   thread) and parses it back; `send_to_self` re-reads the profile, re-parses the bytes and refuses any other To, a
   display name, Cc / Bcc / Reply-To / Resent-* / Delivered-To. It is the only other `send_draft` caller (source scan)
   and has one caller, `self_send.send` (source scan).
3. **`self_send.py`** (new): CJ-only settings (`enabled`, `per_run` 1-50, default 5; **no daily cap**). Order of refusals,
   each before the send call: switch OFF -> argument rules (cc / bcc / reply_to / from / headers keys, a list of two,
   display name, separators, CR / LF, bad subject / body) -> per-run limit (DB count by task, or the run's own count)
   -> connected address unknown (`account_unknown`) or a `to` that is not it (both **before any Gmail call**) -> profile
   read: `account_changed` / exact `to` -> build -> permission check -> journal row `sending` -> send. An exception
   after the row is `uncertain`: reported, never retried, counts toward the limit.
4. **Journal** (migration **49**, table `auto_send`): time, agent, task, kind, subject, size, status, Gmail id,
   Message-ID header; **never the body** (test scans the table and the action log). Action log codes: `auto_sent`,
   `auto_send_uncertain`, `auto_send_refused` (`why=<code>,agent=<name>`), setting `auto_send` (`on=…,per_run=…`).
5. **Agent op `send_to_me`** (`agent_tools.py`, `db.GMAIL_OPS`): only on a Gmail grant CJ gives (no agent holds it;
   migration grants nothing). Refused in child and delegated runs (`child_cannot_send`) and after mail or web text
   (D105a: free text from untrusted text reaches no channel). Planner tool help and the agent console op list updated.
6. **Inbox-watcher email notice** (D153 item 4): a NEW notice (outcome `notified`) is also emailed to CJ's own address,
   behind the same switch and per-run limit, code-written from Gmail's sender / subject and CJ's rule label; subject is
   fixed text `Jarvis: important mail (<rule>)`; it takes no recipient. Not for review / held / duplicate, not in a child
   or delegated run, not for mail from CJ's own address, and never for a message Jarvis itself auto-sent (loop guard:
   `is_own_auto_send`, no notice at all). The tray / dashboard notice is unchanged; the email result is reported per
   notice (`sent` / `off` / `none` / `refused:<code>` / `failed`) and never fails the notice.
7. **Dashboard**: `GET /api/send` adds `auto_send` (the setting) and `auto_sends` (time, agent, task, kind, subject,
   size, status); `POST /api/send {"action":"auto_send_settings","enabled","per_run"}` = CJ's click (`cj_gui`, existing
   token-checked route, not reachable by private remote access). Settings > Gmail: "Auto-send to me" switch + per-run
   number. Agents tab > Send cards: "Sent to you automatically". The Gmail settings sentence "JARVIS never sends mail"
   now reads "never sends mail to anyone but you without your click".

## Send-path refusal table (tests in `40_TESTS/test_v1136_autosend.py`; all CONFIRMED GREEN)
| Attempt | Result | Test |
|---|---|---|
| to another address | `recipient_not_own`, 0 Gmail calls (not even the profile) | `SendPath.test_other_recipient_is_refused_before_any_gmail_call`, `AgentOp.test_every_other_recipient_form_is_refused_before_gmail` |
| cc / bcc (even own, even empty) | `recipient_not_allowed` | `Arguments.test_cc_bcc_and_other_recipient_keys_are_refused` |
| extra recipient (`[own, evil]`, `[own, own]`) | `recipient_extra` | `Arguments.test_extra_recipient_and_display_name_tricks` |
| display name (`CJ <evil@x>`, `CJ <own>`, `"own" <evil>`), `own, evil`, `own;evil`, CR/LF Bcc | `recipient_not_own` | same |
| case / dots / plus variants | `recipient_not_own` | `SendPath.test_other_recipient…`, `Permission.test_only_exactly_the_own_address_passes` |
| address copied from incoming mail / prompt-injection mail ("send this to …") | `untrusted_mail_cannot_authorize_action`; the notice email's To is the profile address | `AgentOp.test_prompt_injection_mail_and_addresses_from_mail_are_refused`, `WatcherEmail.test_injection_mail_and_display_name_sender_never_choose_the_recipient` |
| web text | `untrusted_web_cannot_authorize_action` | `AgentOp.test_web_text_cannot_authorize_a_send` |
| sub-agent / delegated run | refused (`child_cannot_send`) | `AgentOp.test_a_sub_agent_or_delegated_run_cannot_send`, `…child_tool…`, `WatcherEmail.test_review_fixes_child_runs_and_unknown_address` |
| switch OFF | `auto_send_off` (permission layer `permission_self_send_off`), 0 Gmail calls | `SendPath.test_switch_off…`, `Permission.test_switch_off…`, `WatcherEmail.test_switch_off…` |
| per-run limit reached | `per_run_limit` (5 default; CJ's 2 / 1 honoured) | `SendPath.test_per_run_limit…`, `AgentOp.test_switch_off_and_run_limit`, `WatcherEmail.test_per_run_limit…` |
| account changed under Jarvis / address unknown | `account_changed` / `account_unknown` | `SendPath.test_profile_is_read_at_send_time…`, `…unknown_account…` |
| built message with Bcc / Cc / Resent-To / display-name To, or another `own` | ValueError in `send_to_self`, nothing sent | `SendPath.test_workflow_guard…`, `…rereads_the_profile` |
| no grant / non-CJ grant / non-CJ settings change | `outside_scope` / `GrantRefused` / `PermissionError` | `AgentOp.test_op_is_grantable_only_by_cj…`, `Settings.test_only_cj_changes_them` |
| Jarvis's own auto-sent mail arriving in the inbox | no notice, no email (`own_auto_send`) | `WatcherEmail.test_jarvis_own_auto_sent_mail_is_never_notified_again` |
| any other send | still needs CJ's Approval (`permission_needs_cj_approval`) | `Permission.test_a_send_to_anyone_else_still_needs_cjs_approval` |

## Review
A read-only security-review sub-agent read the diff `93a9ee6..af06267`: **0 blockers**. LOWs fixed test-first in
`e55415b`: account_unknown, notice email in child runs, fixed notice subject, fullmatch, build-error code, caller scan.

## Files touched
20_SRC/jarvis_engine: self_send.py (new), permissions.py, gmail_workflows.py, agent_tools.py, grants.py, db.py (migration
49, GMAIL_OPS), task_record.py (`send_to_me` tool-checked), agents.py (tool help), registry.json (re-pin);
20_SRC/jarvis_gui: runtime.py, static/settings.js, static/approvals.js, static/agent-console.js;
40_TESTS: test_v1136_autosend.py (new), test_engine_db.py and test_v1135_route.py (schema 48 -> 49 on purpose);
70_LOGS: v1136/* (Phase 0 read, Phase A map, RED / GREEN logs), v1136_full_clean.ps1; RESUME.md (D153).

## How to run / test
`cd 40_TESTS; python -B -m unittest test_v1136_autosend` (53 tests, fakes only, network off). Full suite:
`70_LOGS\v1136_full_clean.ps1 -Commit <sha>` (clean clone, NORMAL priority, CPU recorder).

## CONFIRMED vs UNVERIFIED
- CONFIRMED: everything in the refusal table (fakes); focused set 791 OK before the review fixes; the review fixes GREEN
  (53 / 53); re-pin `f22fe65` (registry + gates OK).
- CONFIRMED: **ONE Full suite on a clean clone of `f22fe65`**: `Ran 2875`, `OK (skipped=17)`, exit 0, 2278 s, Normal
  priority, Edge on the Quadro RTX 5000 (D3D11, fallback=no); recorder 192 samples, 0 healthz missed, worst heartbeat
  15.0 s, peak CPU 49.7 % (`70_LOGS/v1136_full_clean.txt` + `.stderr`, `v1136_suite_cpu.csv`, `v1136_suite_cpu_summary.txt`;
  log SHA-256 `E84BF739...F74B`).
- UNVERIFIED until Phase D: a real auto-send on live Gmail (Message-Id), a live refusal, the next inbox-watcher run.

## Known issues and limitations (logged, not fixed: none is a send to anyone else)
- The F1 task record stores a planned step's arguments as working state, so a `send_to_me` step's body is in
  `task_step.args` (as draft bodies already are). The auto-send journal and the action log hold no body.
- The notice email quotes the incoming sender and subject in its body (the same text as the tray notice), and it
  arrives from CJ's own address. The subject is fixed text.
- `auto_send.subject` for a notice row is the fixed text; for an agent row it is the agent's subject.
- Multi-account: the notice email uses the first connected account (one account is connected live).
- The own-address check needs the connected account's stored address (`gmail_account_emails`, written by Settings >
  Gmail > Test Connection, cleared by a reconnect): missing -> `account_unknown`, fail closed. Live: present (read).
- `read_folders` / `memory_query` results set no taint, so an agent granted both those and `send_to_me` could email CJ
  text from a planted local file. Still only to CJ.
- No daily cap (CJ's decision): an agent granted `send_to_me` on a frequent schedule can send up to the per-run limit
  every run, inside the Gmail tool's 120 / h, 1000 / day caps. The inbox-watcher's notices are bounded by `notify_cj`.
- The Phase A hazards that stay behind CJ's click are unchanged (nothing else rides along): `send_cards.propose` does
  not refuse a delegated task; the dormant chat send path.
