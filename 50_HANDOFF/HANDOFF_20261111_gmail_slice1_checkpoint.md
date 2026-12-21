# Checkpoint — Gmail vertical slice 1 in progress (2026-11-11)

Session ended at CJ's usage limit. Baseline was `6837a01` (= origin/main, v1.1.17 installed,
schema 40, D92 active). No installation, no real Gmail/Calendar/provider call, no real mutation
occurred. All tests below ran on fakes. Pre-existing untracked files (.aider*, da, the 2026-11-10
pause handoff) are untouched.

## Root causes traced (slice 1 brief)

1. "Gmail Setup Required" in the installed app is truthful: no account has completed OAuth
   consent; only CJ can do that (CONFIRMED by code read of gmail_oauth/accounts/runtime).
2. Chat could not use email because chat.py made exactly one model call over five read-only facts
   with no tool protocol at all (CONFIRMED).
3. The spam-filter agent honestly reported no email access because the grant catalog
   (db.GRANT_TOOLS) has no Gmail tool — nothing CJ could even grant (CONFIRMED).
   [Correction 2026-11-13: superseded by commit 46c297c, which added the grantable `gmail` agent
   tool (read and propose only). A chat-created agent still gets only `use_ai`
   (chat.py `_confirm_configuration`); see V1120 run-1 plan and D99.]
4. Latent defect found and fixed: `Triage.trash_confirmed` executed `transport.trash()` for every
   non-"none" operation, so a confirmed batch containing "archive" or "label:" entries would have
   been TRASHED. Latent only because the GUI mutation gate `_gmail_mutations_enabled` is never
   enabled. Fixed with per-action dispatch, per-action reconciliation and undo (CONFIRMED by
   test_gmail_workflows ActionDispatch tests). Also fixed: confirming an actions-based preview
   always failed its `proposed_action` equality check, so such previews could never be confirmed.

## Committed and tested this session (all CONFIRMED by runs recorded below)

- `73a4518` Gmail workflow boundary: GmailRestTransport extended (bounded search, detail, body,
  thread, labels, modify, drafts, send — all inside gmail.modify); Triage per-action dispatch fix;
  new `20_SRC/jarvis_engine/gmail_workflows.py` (reads, drafts, digest-bound expiring send
  previews, single-use confirmation, GmailAccess with exact connection-state reasons and the
  route to Accounts & Connectors). Tests: `40_TESTS/test_gmail_workflows.py`.
- `a6d5e76` Gmail through Jarvis Chat: bounded TOOL loop in chat.answer (max 6 tool steps / 8
  model calls), `20_SRC/jarvis_engine/chat_gmail.py` tool dispatcher, send/action previews wait
  as chat cards, CJ's click (chat.confirm → runtime) executes behind the existing
  `_gmail_mutations_enabled` gate (still off everywhere), chat.js renders both cards,
  core/cli/production wire `production.gmail_access`. Tests: `40_TESTS/test_chat_gmail.py`.

Focused runs (PYTHONPATH=20_SRC, unittest discover, all exit OK):
- test_gmail_workflows: 17 passed. test_gmail_triage: 17 passed. test_gmail_production: 16 passed.
- test_chat_gmail: 7 passed. test_sphere_chat: 10. test_a109c_local_ai: 15. test_a109_local_ai: 32.
- test_a109d_corrections: 13. test_guided_creation: 3. `node --check` chat.js passed.

NOT run: complete suite, staged D4, browser suites (test_gmail_review_browser, test_gui_*),
installer dry run. UNVERIFIED: real Gmail behavior of the new transport methods (fake-only);
chat cards in a real browser (chat.js syntax-checked only, no browser test yet).

## Remaining for slice 1 (next session resumes HERE)

1. Agent `gmail` tool: extend `db.GRANT_TOOLS` with "gmail" + migration 41 rebuilding
   `agent_grant`'s CHECK (copy the migration-14 rebuild pattern; migrations 13/14 interpolate the
   current GRANT_TOOLS, so fresh DBs are consistent automatically); `grants.clean_scope` for
   scope {"ops": subset of status/search/read/thread/classify/scan/propose, "account": optional
   32-hex}; DEFAULT_CAPS["gmail"]; `agent_tools.gmail()` routed via a new `grants.Context.gmail`
   field (set from `core.gmail` in `agent_work._context`); TOOL_HELP entry in agents.py.
   The planned design: read + propose only; "propose" creates a triage action preview in the
   account journal (the Gmail Review UI reloads proposals from that journal, so CJ confirms
   there, behind the same mutation gate) plus one agent approval card. GmailUnavailable becomes
   a readable tool result carrying the exact reason, never a generic "no email access".
   Test harness pattern: test_sphere_grants.py Case.run_agent (agents.run with call=script,
   tools=ctx). Add 40_TESTS/test_agent_gmail.py.
2. Browser check for the chat cards; add focused checks to the affected browser suite only.
3. Then commit/push slice 1 complete; continue with pasted-prompt sections 4 (AI Brains &
   Providers), 5 (Calendar), 6 (Daily Brief), 7 (settings readability), 8 (tray icon).

## Classification

Under D92 this work changes credentials/OAuth/email permission boundaries → the combined
candidate requires **Full** qualification later (complete clean-candidate suite by a low-cost
Codex/Luna session, then independent Codex review). Do not claim qualification or audit.

Next action: CJ starts a fresh builder session to continue from "Remaining for slice 1" above.
