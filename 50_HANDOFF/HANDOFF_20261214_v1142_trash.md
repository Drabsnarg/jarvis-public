# HANDOFF 2026-12-14: v1.1.42 part B, trash alone (D167 / D169)

Builder: Claude Code (part B builder). Branch `feat/v1142-trash`, cut from `origin/feat/v1142-looser` (db59f5a), then merged with `origin/feat/v1142-looser`
at 4cd832a (includes fc283d0, plan audit r1) per the coordinator's L7 message.
Plan: `10_DOCS/ACC_PLAN.md` section 8 B. Not merged.

## What changed and why
CJ approved (D167) "move to trash on its own". D169 says it ships OFF behind the CJ-only switch `trash_alone`
(`freedoms.py`, already built, not changed here).

- **Switch OFF (default):** an agent's `trash` op works as before: an exact preview plus an approval card. No Gmail change.
- **Switch ON:** an agent's `trash` op moves the messages to Gmail Trash directly (`messages.trash`, never a delete). It also requires:
  - ids this run read (`not_read_in_this_run` otherwise);
  - 1-25 per call (`bad_ids`);
  - within the grant's per-run change cap, counted together with label, archive and mark_read (`change_cap_reached`);
  - the agent's gmail grant lists `trash` (`outside_scope` otherwise).

  The batch is journaled as a `kind: "agent"` record with `op: "trash"`. Each message is marked `uncertain` with its labels before the Gmail call, and nothing is retried. Undo (untrash) is in Gmail Review, the same place as other agent mail changes: "Undo this message", "Undo the whole batch" and "Undo this whole run" all go through the existing `untrash_operation` and `undo_task`, so no route change was needed.
- **Refusals that stay as today:** Mail area Off (`autonomy_off:mail`), agent paused (`paused`), stop requested (`stopped`), cancelled task. These come from `grants.use` before any Gmail call.
- **Re-check before every message:** right before each `messages.trash`, an `allowed()` callback checks again: the switch, `permissions.check(gmail, mail_change)` (the Mail area), and stop/pause/cancel. If any fails, that message is recorded `not_started` and untouched.
- **Never direct:** the fixed spam sweep and "test without acting" runs always use the card. If the switch cannot be read, the op falls back to the card (fail closed).
- **Unchanged:** `mark_spam` and `propose`, even with trash entries, stay cards.
- **No delete path:**
  - `gmail_triage.Triage.trash_agent` calls only `transport.get` and `transport.trash`.
  - `empty_trash`, `delete`, `batch_delete` and `permanent_delete` are not Gmail ops (`bad_op`).
  - `permissions.ALWAYS_GATED` still holds `permanent_delete`.
  - `gmail_api_transport.py` has no `batchDelete` or messages/threads delete call.
- **Dashboard text:** the Gmail Review history (`settings.js` `renderOperation`, the page where Undo appears) shows "Moved to Gmail Trash, not deleted. Gmail empties Trash after 30 days, so Undo works for 30 days." on any batch that holds a trash. The tool result note and the agent run report (`agents.mail_report`) say the same. The report no longer claims "nothing moved to Trash" when something did.

## Plan audit r1 L7 additions (coordinator, 2026-12-14)
- Counts toward the existing change cap: yes (`change_cap_reached`, shared with label/archive/mark_read).
- Never Starred or Important:
  - a message this run read with STARRED or IMPORTANT is refused for the whole call (`starred_or_important`);
  - a message Gmail shows Starred or Important at trash time (fresh read, inside `trash_agent`) is recorded `protected` and never trashed.
- Not used by the fixed spam sweep: with `ctx.fixed_sweep` or `ctx.sweep_preview` set, trash stays the card path.
- Refused in child or delegated runs (`ctx.parent_ctx` or `ctx.delegation_task` set): `trash_alone_not_in_child_runs`. With the switch off, the card path there is unchanged.
- Refused after web or MCP text (`ctx.untrusted_web`, which `mcp_registry.call` also sets, or the `public` tag):
  - `grants.use` already refuses the gmail tool then (`untrusted_web_cannot_authorize_action`);
  - the trash path checks it again itself.

  Mail text the agent read does not block it.

## Plan audit r2 L11 addition (coordinator, after merge at 5dcb333)
- Trash alone also skips what the spam path protects. Before each message, `Triage.trash_agent` runs `classify()` fresh on what Gmail returns, with CJ's sender rules.
- A message classified `important`, `receipt`, `reply_needed` or `keep` is recorded `protected` and never trashed. These are `gmail_triage.TRASH_PROTECTED_CLASSES`; a test asserts they equal `agent_tools.SPAM_PROTECTED`.
- A sender on CJ's allow or never-spam list classifies as `important`, so it is protected too.
- Tests: receipt and reply_needed protected alongside a trashed promo; an allow-list sender protected; a message that became a receipt after the read protected.
- Test change: the earlier tests used `m2` ("Lunch plans?", personal, a question), which is now reply_needed and protected. Those tests now use `m3`.
- Run after this change: `python -B -m unittest test_v1142_trash test_gmail_triage` -> `Ran 49 tests`, `OK` (CONFIRMED). The wider 807-test set was not re-run after L11 (UNVERIFIED for this last change).

## Builder calls (D169 scope, CJ can change)
- A direct trash counts toward the grant's existing `max_changes_per_run` (default 100), together with the other direct changes.
- `gmail_triage.AGENT_OPS` and `db.GMAIL_CHANGE_OPS` are NOT widened. Trash has its own method (`trash_agent`), so the mail rule runner (which calls `apply_agent`) still cannot trash.
- `grants.clean_scope` is unchanged: a grant whose only changing op is `trash` cannot set its own `max_changes_per_run`, so the default 100 applies. Add a label, archive or mark_read op to set a lower cap.

## Files touched
- `20_SRC/jarvis_engine/gmail_triage.py`: new `Triage.trash_agent`.
- `20_SRC/jarvis_engine/agent_tools.py`: `_trash_alone`, `_trash_still_allowed`, `TRASH_UNDO_NOTE`, `"trashed"` in `APPLIED` (before `"already"`), the direct-trash branch in `gmail()`, and a `not_started_ids` note.
- `20_SRC/jarvis_engine/agents.py`: `mail_report` wording for trash batches.
- `20_SRC/jarvis_gui/static/settings.js`: the 30-day line in the Gmail Review history.
- `20_SRC/jarvis_engine/registry.json`: repinned (`python -I -B 30_SCRIPTS/repin_services.py --write`).
- `40_TESTS/test_v1142_trash.py`: new, 32 tests (22 for the brief, 6 for L7, 4 for r2 L11).

Not touched: chat.py, trusted sends, server.py routes, control-center.js, freedoms.py, permissions.py, RESUME.md. RESUME.md was left alone because parallel builders on other branches would conflict; the coordinator should update it at merge.

## How to run the tests
From inside `40_TESTS`, with ANTHROPIC_BASE_URL removed:
```
Remove-Item Env:\ANTHROPIC_BASE_URL -ErrorAction SilentlyContinue; python -B -m unittest test_v1142_trash
```
Regression set: see "Tests run" below.

## Tests run (CONFIRMED unless marked)
- `python -B -m unittest test_v1142_trash` -> `Ran 28 tests`, `OK` (CONFIRMED, run in the clone after the L7 changes).
- Before the L7 merge, the regression set below ran `Ran 794 tests`, `OK` (CONFIRMED).
- Regression set after the L7 merge and changes (CONFIRMED). From 40_TESTS, with ANTHROPIC_BASE_URL removed:
  `python -B -m unittest test_v1142_trash test_v1142_freedoms test_agent_gmail test_agent_management test_brief_gui_answer test_chat_gmail test_d159_mail_triage test_d159_rule_runner test_gmail_triage test_gmail_workflows test_v1120_r6 test_v1120_s1_fix2 test_v1120_s2 test_v1120_s3 test_v1121_fixround test_v1122_d118_plan test_v1122_fixround test_v1123 test_v1125 test_v1126 test_v1126r2 test_v1131_claude_brain test_worker_lifecycle test_autonomy test_step2_gates test_gmail_production test_v1127 test_v1139_r2fix`
  -> `Ran 807 tests in 325.891s`, `OK`.
- The full 40_TESTS suite was not run (UNVERIFIED for modules outside this set).

## CONFIRMED vs UNVERIFIED
- CONFIRMED (fake Gmail, tests above):
  - switch off = card;
  - switch on = trashed, journaled, and undone by `untrash_operation`, by a per-message undo and by `undo_task`;
  - ids not read in the run, the per-call cap and the per-run cap are refused;
  - Mail area Off, paused and stop are refused;
  - a grant without trash is refused;
  - turning the switch off mid-batch leaves the rest `not_started`;
  - a raising trash call stays `uncertain` and is not retried;
  - mark_spam and propose stay cards;
  - fixed sweep and preview runs use the card;
  - no delete call in the fake, no delete op, `permanent_delete` gated;
  - the dashboard and report text;
  - L7: Starred/Important refused or protected, child/delegated refused, web/MCP taint refused, mail text allowed.
- UNVERIFIED:
  - Against real Gmail: settle with a live check on the dev instance. Switch on, then an agent with `search`+`trash` trashes one test message, then Undo in Gmail Review, then confirm the message is back in Gmail.
  - The rendered look of the new line in Gmail Review: not opened in a browser.
  - The Control Center switch UI belongs to another builder.

## Known limits
- Undo works only while Gmail still holds the message. After Gmail purges Trash (30 days), an Undo ends `untrash_uncertain`, not `gone`: the trash branch of `untrash_operation` does not map MessageGone.
- The fake transport's `untrash` removes TRASH but does not add INBOX back. Real Gmail restores the message's previous labels.
- Own-file trash stays deferred (BACKLOG, per D169).
