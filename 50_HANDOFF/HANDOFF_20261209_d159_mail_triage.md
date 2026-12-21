# HANDOFF 2026-12-09: D159 mail triage (plain-English rules + rescue pass)

Branch `feat/d159-mail-triage` (stacked on `feat/d159-morning-brief`). Main untouched.
Risk class: RISKY path (it changes mail movement). Full audit before install (D159 item 3).

## What existed vs what was built
Existing (see 70_LOGS/d159/triage_inventory.md): inbox-watcher notice rules, sender allow/block lists, event-loop rules, classify/scan,
CJ-clicked `gmail_actions` cards, granted agent ops through `Triage.apply_agent`, the CJ spam-move switch (spam-filter only), the
journaled undo, Gmail drafts through chat/agents, D105/D105a taint rules. NO existing rule shape routes mail.

Built:
1. `mail_rules.py`: CJ types `/rule <sentence>` (also `/rule list`, `/rule remove rN`). A deterministic parser makes ONE structured rule
   `{when: sender|domain|subject_contains|category, do: [label JARVIS/x | archive | mark_read], text}`. Code writes the show-back
   from the structure; card kind `mail_rule`; CJ's Confirm saves exactly that structure once (digest-bound, 1h expiry). Refused:
   delete/trash/spam/forward/reply/send; unless/not/if; a sender that is not an address or @domain (the task's own "from the
   school" is refused on purpose: a display name is sender-controlled; the reply tells CJ to give an address or domain);
   non-CJ actors; any `mail_tainted` caller. No chat tool, agent tool or grant references the module (tested). A model may only
   propose through `propose_with_model(..., proposer, lane_private=True)` (injected; same validator and show-back); NO provider is wired.
2. `mail_rescue.py`: CJ types `/rescue [days]`. Candidates only from the triage journal (move_spam / label / archive by Jarvis in
   the last N days), still where Jarvis put them, with a signal: own address, CJ wrote to the sender before (Sent search), sender on
   CJ's allow / never-spam list. ONE card `mail_rescue`. Propose is read-only. CJ's Confirm calls the existing
   `Triage.untrash_operation(..., only_ids)` per operation (exact label restore, journal rows written, never trash/delete).
3. Wiring: `chat.py` (send/answer/confirm), `permissions.PATH_ACTIONS["chat_confirm"]` (+ mail_rule, mail_rescue), `jarvis_gui/runtime.py`
   (gmail access for the rescue card, messages), `static/chat.js` (`mailTriageCard`). Registry re-pinned.

## Files
20_SRC/jarvis_engine/mail_rules.py, mail_rescue.py (new); chat.py, permissions.py, registry.json; 20_SRC/jarvis_gui/runtime.py,
static/chat.js; 40_TESTS/test_d159_mail_triage.py (38 tests); 70_LOGS/d159/triage_{inventory.md,red.txt,green.txt,focused.txt}.

## Run
From inside 40_TESTS: `python -B -m unittest test_d159_mail_triage` (set ProgramFiles / ProgramFiles(x86) / ProgramW6432; ANTHROPIC_BASE_URL unset).

## CONFIRMED (ran, saw it)
38/38 new tests green on fakes; RED run before the modules existed (log). Focused run: see triage_focused.txt.

## UNVERIFIED / limits
- SAVED RULES DO NOT MOVE MAIL YET. No runner applies them (a new mail-movement path; needs its own design and audit). Top open gap.
- The "rule since removed" rescue signal is inert (tombstones are kept, but no moved mail names a rule). "Sender in contacts" is not
  used: contact records hold no email address.
- Rescue has no daily pass (not built; optional in the brief). A rescued message has no redo; CJ moves it again by hand.
- `chat.js` card renders were syntax-checked (`node --check`) only, not seen in a browser. The real Gmail path was never run (fakes only).
- Unparsed sentences: a model proposal is supported by the function but not wired to any provider.
- Rescue lines (sender, subject) sit in the chat card like the existing gmail_actions card; `/rescue` marks the chat as holding mail text.
- Test seam: my RED run moved the two new modules aside (chat.py was already edited), so two wiring tests already passed in RED.
