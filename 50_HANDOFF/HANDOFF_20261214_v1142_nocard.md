# HANDOFF 2026-12-14: v1.1.42 part C, no second card for what CJ asks in chat (D167 / D169)

Branch `feat/v1142-nocard` (from `feat/v1142-looser`, base merged again at 6edf203 after plan audits r2 and r3). Builder: Claude Code subagent (part C).

## What changed and why
CJ approved (D167) that a mail rule or agent he asks for in chat may be made without the second confirm card. The plan
audit (M1, M2, L3, relayed by the coordinator) narrowed it; this build follows the narrowed version.

1. **Origin of each CJ chat message, set by the server handler only.** `server.Handler._chat` works out
   `origin` from the handler itself: `cj_gui` gives `pc`, `cj_phone` gives `phone_verified` only when `stepped_up` is True
   for that request (a fresh password with that very message), and otherwise `phone`. Any other handler gives None.
   A `TODO(D170)` marks where fresh-versus-window will be split. It is passed as
   `runtime.chat_action(body, origin=...)` to `chat.send(..., origin=...)` / `chat.record_answered(..., origin=...)`
   and written in the INSERT of every CJ user row: the normal pending row, `/rule`, `/remember`, `/research`,
   `/agent template`, the guided agent setup, and the brief and morning rows. A body field cannot set it:
   `chat_action` already refuses any extra key with a 400, and the base branch's trigger
   `chat_message_origin_fixed` stops any later change. Rows Jarvis queues itself (the "web query" and
   "without thinking" cards) stay NULL, so they keep the card.
2. **Phone password on a chat send.** `private_access._admit_body` now checks a `step_up_password` sent with a FREE
   request the same way it checks a STEP_UP request: the same limits and the same refusals. A right password sets
   `stepped_up`. A wrong one refuses the request, so the message is not stored. Without a password, nothing changes.
   This is one line. `phone_policy.py` is not touched.
3. **Cardless path** (`chat.no_card`, `chat.no_card_after`, `chat.no_card_refusal`).
   - With `freedoms.enabled(conn, "chat_no_card")` on, ONLY these may skip the card:
     - an `agent` draft: the model's DRAFT_AGENT, the guided setup, or a template;
     - CJ's typed `/rule` (`mail_rule` with source `words`).
   - Tasks and `/research` ALWAYS keep the card.
   - All of these must hold:
     - The asking message's stored origin is `pc` or `phone_verified`.
     - EVERY user row in the conversation (the whole table since the last Clear) is `pc` or `phone_verified`.
       Any `phone` or NULL row keeps the card.
     - There is no mail or web taint (`chat_web.taint`).
     - There is no `chat:outside` mark. It is new, it is written whenever the model asks for any tool (whatever the
       outcome) and on any `/fetch`, `/websearch` or `/rescue` (even a refused one), and Clear removes it.
     - There is no task report row in the chat (`chat_task.report_id`).
     - `chat_web.memory_marked` is false.
     - For an agent, every grant is exactly one of `agents.propose_setup`'s fixed outputs (cleaned as `_proposed`
       cleans them) or `use_ai`. A template with its own limits, labels or spam operations keeps the card.
   - Plan audit r2: while the switch is on, a MODEL-drafted agent keeps its card whenever any live agent was created
     by an agent (`agent_lifecycle.created_by` not a CJ actor).
   - ONE function, `chat.confirm_cardless(conn, log, ah, reply_id)` (plan audit r2). It works in one `agents.atomic`
     write transaction:
     - It re-reads the reply and re-checks every condition above with `no_card_refusal`, which reads the switch,
       origins, taint, marks and grants directly, not through `_draft_refusal`.
     - It passes `permissions.check("chat_confirm", ...)` exactly as a click does.
     - It makes an agent through `_confirm_configuration` (agent kind only) and a typed rule through
       `_confirm_mail_rule`.
     - Its actor is `cj_gui`, and it logs `chat_no_card` with `cardless=1,kind=...,origin=...`.
   - It runs in that one transaction. Any refusal or error rolls back and leaves the card waiting
     exactly as today (logged `chat_no_card_kept`).
   - On success:
     - The reply text says "Done. ...", then the tools given (from `_tools_line`), then "You can undo it below."
     - The draft JSON gets `no_card: {made, origin, undone: false}`. The model cannot write this key, because
       `parse_draft` builds its own dict.
     - An action-log row `chat_no_card` (kind and origin) tells it apart from a click.
   - Where it is called:
     - Worker answers: from `chat.answer` after `_final` (agent drafts only).
     - Cards made at send time (`/rule`, the guided setup, templates): from `chat.send` (the runtime passes the
       agents home).
4. **Undo** (`chat.undo`, runtime action `{"action": "undo", "id": <reply id>}`, Undo button in `chat.js`).
   - Accepted from CJ actors and `cj_phone`. The phone's undo acts through `cj_gui`, the actor its chat runs as.
   - Only on a reply made without a card, and only once.
   - The target comes from the stored reply, never from the request.
   - A rule is removed with `mail_rules.remove`, and nothing else happens (plan audit r3 L8). The reply says that only
     the rule was removed, that mail it already moved stays where it is, and that Undo in Gmail Review puts it back. An agent is archived with
     `agent_management.change_lifecycle(..., "archived")`, which also revokes its grants and pauses it.
5. Strings: `CHAT_REFUSED` has new entries `no_undo`, `undo_refused` and `bad_origin`, all checked against
   `plain.banned_words`.

## Files touched
- `20_SRC/jarvis_engine/chat.py`
- `20_SRC/jarvis_gui/runtime.py` (chat_action: origin, undo, Done message)
- `20_SRC/jarvis_gui/server.py` (`_chat`: origin from the handler, TODO D170)
- `20_SRC/jarvis_gui/private_access.py` (one line: a password with a FREE request is checked)
- `20_SRC/jarvis_gui/static/chat.js` (Undo on a cardless reply)
- `20_SRC/jarvis_engine/registry.json` (repin)
- `40_TESTS/test_v1142_nocard.py` (new)
- 25 existing test files: an explicit `origin=None` on each `chat.send` / `chat.record_answered` call (mechanical):
  demo_fullrun, test_a109_local_ai, test_a109c_local_ai, test_a109d_corrections, test_a109e_corrections,
  test_brief_gui_answer, test_chat_calendar, test_chat_gmail, test_d156_delegate_report, test_d159_chat_research,
  test_d159_mail_triage, test_guided_creation, test_sphere_chat, test_sphere_corrections, test_v1120_s1,
  test_v1120_s1_fix2, test_v1120_s2, test_v1120_s3, test_v1136_autosend, test_v1138_memory, test_v1138_memory_privacy,
  test_v1139_r2fix, test_v1139_r5fix, test_v1139_r6fix, test_v1139_r7fix
- `50_HANDOFF/HANDOFF_20261214_v1142_nocard.md` (this file)

## How to test
From inside `40_TESTS`:
`Remove-Item Env:\ANTHROPIC_BASE_URL -ErrorAction SilentlyContinue; python -B -m unittest test_v1142_nocard <chat modules> test_v1141_phone test_private_access`
The full list is in the result below.

## Results (CONFIRMED, 2026-12-15, after merging base 6edf203)
Run from inside `40_TESTS`, in PowerShell:
`Remove-Item Env:\ANTHROPIC_BASE_URL -ErrorAction SilentlyContinue; python -B -m unittest test_v1142_nocard test_a109_local_ai test_a109c_local_ai test_a109d_corrections test_a109e_corrections test_brief_gui_answer test_chat_calendar test_chat_gmail test_d156_delegate_report test_d159_chat_research test_d159_mail_triage test_guided_creation test_sphere_chat test_sphere_corrections test_v1120_s1 test_v1120_s1_fix test_v1120_s1_fix2 test_v1120_s2 test_v1120_s3 test_v1129c_private_research test_v1136_autosend test_v1138_memory test_v1138_memory_privacy test_v1138_r4fix test_v1139_r1fix test_v1139_r2fix test_v1139_r5fix test_v1139_r6fix test_v1139_r7fix test_v1132_chat_speed test_v1141_phone test_private_access test_v1142_freedoms test_v1142_migration test_v1142_trash`
Result: `Ran 851 tests in 409.410s` / `OK` (the log is `70_LOGS/v1142c_tests3.txt` in the build clone; it is not committed).
The full repository suite was NOT run.

## CONFIRMED (ran and saw it)
- These are the new tests in `test_v1142_nocard`:
  - The origin is stored per handler: `pc` over the real PC server, `phone` and `phone_verified` over the real
    private server with the fake HTTPS proxy.
  - A body `origin` or `stepped_up` field is refused.
  - A wrong phone password refuses the send and stores nothing.
  - An unknown origin is stored as NULL.
  - The origin cannot be updated after insert.
  - The card stays when:
    - the switch is off (the default);
    - the message came from the phone without the password;
    - the origin is NULL;
    - an earlier `phone` or NULL message is in the conversation;
    - memory is marked;
    - mail text is in the chat (as today: no draft at all);
    - a later turn follows a web fetch, and also after a FAILED fetch;
    - the tool mark is set;
    - a task report is in the chat;
    - the template has other grants;
    - the grants are not in the fixed set;
    - the draft is a task;
    - the request is `/research`;
    - confirm is refused (rolled back).
  - Cardless works for the PC and for `phone_verified`.
  - The cardless path calls `_confirm_configuration` once with `cj_gui` and never `chat.confirm`; its log detail is
    `cardless=1,kind=agent,origin=pc`.
  - It makes the same spec and grants as a card click, including propose_setup research tools.
  - The guided agent setup goes cardless.
  - Undo works for a rule and an agent, from the PC and from the phone. It works once only and is refused for
    non-CJ actors, for card-confirmed replies and for bad ids.
  - The runtime `undo` action works.
  - From the phone, `undo` asks for the password (`phone_policy`: every other chat action is STEP_UP) and is
    admitted with it.
- The existing chat modules, `test_v1141_phone` and `test_private_access` pass. The exact line is below.

## Plan audit r2 items: status
- Done here, each with a test:
  - the one `confirm_cardless`;
  - agent-made agents keep the model draft's card;
  - no `INSERT OR REPLACE` / `REPLACE INTO chat_message` (grep test over 20_SRC);
  - the cardless grant set pinned (`test_cardless_grant_set_is_pinned`);
  - `send_to_trusted`, `send_to_me`, `trash` and every Gmail change op are never cardless, and neither are the
    gmail_send, gmail_actions, mail_rescue, calendar_op, web_query, no_think and task kinds;
  - the Done reply lists the tools;
  - `phone_verified` needs the password with that message, and wrong ones count toward the same `Sessions.step_up`
    limits (the third ends the session).
- **NOT done here: the phone class of `/api/chat` confirm from the STORED card kind (R2-M2).** That classification
  lives in `phone_policy.py`, which I was told not to edit. Today no password window exists (each step-up is that one
  request only), so EVERY phone chat confirm already needs a fresh password, agent and mail_rule included. A test
  covers this for a stored mail_rule card. The kind-based split (window-ok: gmail_send, gmail_actions, mail_rescue,
  calendar_op, task, web_query, no_think; fresh: agent, mail_rule, unknown) must be written with the D170 window, by
  the `phone_policy` owner. `chat.draft_kind(conn, id)` is the function to read the stored kind.

## Plan audit r3 items: status
- L4: a wrong password on a phone chat send is refused, nothing is stored, and the attempt counts toward the step-up
  limit (tested over HTTP).
- L6: `chat.send(..., *, origin, ah=None)` and `chat.record_answered(..., *, origin)` now REQUIRE `origin` as a
  keyword. Calling them without it is a TypeError (tested). The runtime passes the handler's value, and a grep test
  checks every production call passes `origin=origin`. Existing tests now pass `origin=None` explicitly: a mechanical
  edit to 25 test files (listed below).
- L8: done, see Undo above (tested: the only log rows are `mail_rule_removed` and `chat_no_card_undone`).
- `memory_marked` is read separately from `taint()`, in `no_card_refusal`.

## UNVERIFIED / known limits
- **The phone page cannot send a chat message with the password yet.** `phone_verified` is reachable over the API
  (tested), but `chat.js` and the phone banner have no "send with password" control. It only shows the password
  dialog after a `step_up_required` answer, which a free send never gets. So from the real phone page every message
  is `phone` and keeps the card. To settle it: add that control (UI owner), then send from the phone over Tailscale
  and read `chat_message.origin`.
- **Undo from the phone needs the password,** because `phone_policy` makes every chat action except send and cancel
  STEP_UP. Plan r1 L5 says Undo should be free on the phone, but that change belongs in `phone_policy.py`, which I was
  told not to edit. NOT done here.
- **The cardless actor is `cj_gui`** (as for every chat confirm today, phone included): `agents.create` and the grant
  CHECK need a CJ actor. The `chat_no_card` log row records the real origin.
- **A Clear between a send and its cardless check is not fully excluded.** In the sync path, a Clear plus a new
  message could reuse an id between `send`'s commit and `no_card_after`. Every condition is still checked again on the
  row it acts on, inside one write transaction, so it can only make a card that qualifies by itself.
- **A model-drafted agent's reply text still holds the model's own words,** followed by the Done line. The guided
  setup's reply keeps its "Review this complete configuration before confirming" sentence, followed by Done.
- **`RESUME.md` is left to the coordinator,** because three builders will merge.
