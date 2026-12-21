# HANDOFF 2026-12-09: v1.1.39 candidate (daily-driver set, D159)

Branch `release/daily-driver`, code at `6be09a4`. v1.1.39 = v1.1.38 (tag `cf60752`, audited READY, never installed) + the D159 set
except voice. Live is v1.1.37, so the install goes v1.1.37 -> v1.1.39, schema 50 -> 52 (51 = F2 memory, 52 = `chat_task`).

## Why v1.1.38 is skipped
- Both of its Apply attempts were refused at D4. CJ allowed one retry, and it is spent.
- Attempt 2 failed on `test_idea_execution_browser`, which found a real product bug. v1.1.38 still has that bug; it is fixed here.
- The v1.1.38 tag stays where it is.

## What is in it (handoff of each part)
| Part | Handoff | Risk |
|---|---|---|
| Delegate-and-report (D156), migration 52 | `HANDOFF_20261209_d156_delegate_report.md` | risky |
| Morning brief, off by default | `HANDOFF_20261209_d159_morning_brief.md` | low |
| Mail rules and rescue cards | `HANDOFF_20261209_d159_mail_triage.md` | risky |
| Mail rule RUNNER: moves mail, off by default | `HANDOFF_20261209_d159_rule_runner.md` | **highest** |
| Chat `/research` with checked citations; old fast search is `/websearch` | `HANDOFF_20261209_d159_research.md` | risky |
| Atomic Ideas save; browser harness fixes | `HANDOFF_20261209_browser_flakes.md`, `HANDOFF_20261209_flaky_tests.md` | low |

## CONFIRMED
- Full suite on a clean clone at `6be09a4`: `Ran 3359, OK (skipped=17)`, healthz 0 missed of 204 (`70_LOGS/v1139_full_r1*.txt`).

## UNVERIFIED
- Nothing new has run against real Gmail or on the installed engine. The new dashboard cards were not seen in a browser.
- Chat research end to end. Known limit: a supported citation can still come from an out-of-date page. The date warning is the only check.

## For the auditor
- The rule runner lists the Inbox as a core job. The permission layer has no "read" action, so that read is gated by the switch, the
  pause, the inbox-watcher stop and `gmail / mail_change`. The builder added no permission. Judge whether that is enough.
- Existing tests edited: `/research` -> `/websearch` in `test_sphere_chat`, `test_v1120_s1_fix`, `test_v1120_s1_fix2`; `test_system_monitor`
  and `test_v1128_partb` (races); `test_v1138_memory` and `test_engine_db` (schema number). Judge whether any lost its meaning.
- Open product finding, not fixed: the first chat reply can take 0.5 to 1.0 s while the server's startup pass runs.
- Voice (`feat/d159-voice`) is NOT here. It adds a process-start site and waits for CJ's yes.

## Fix round 1 (audit `AUDIT_20261209_v1139_r1.md`, NOT READY at 53b71f1, run on gpt-6-luna because the account refuses gpt-6-sol)
- **HIGH 1, fixed:** `/rule` in a chat that holds mail text is refused at the proposal, and again at CJ's click. `/rule remove` still works there, because it only narrows.
- **HIGH 2, fixed:** a running pass re-reads the rules and the switch-on time before each message. Before each change it checks that the exact rule is still saved (`mail_rule_runner._still_ok`).
- **LOW 3, not fixed:** a sender rule trusts the From address, so a forged exact address would match. Moves are limited to label, archive and mark-read, and can be undone.
- Tests: `40_TESTS/test_v1139_r1fix.py`, 5 of its 7 red before the fix, all green after (`70_LOGS/v1139/r1fix_red.txt`, `r1fix_green.txt`, 306 OK).

Full suite on the fixed code (`0254a27`): see `70_LOGS/v1139_full_r2.txt`.

## Fix round 2 (audit `AUDIT_20261210_v1139_r2.md`, NOT READY at 09b94ad, gpt-6-luna)
- **HIGH 1, fixed:** `Triage.apply_agent(allowed=...)` asks again after the journal write, right before Gmail is called. The runner's answer covers the switch, pause, permission, the exact rule, the time floor, and a fresh journal read for an undo or rescue (`Triage.undone`). On a no, or an error, the message is recorded `not_started` and Gmail is not called.
  - Stated limit: a request already handed to Gmail cannot be recalled. No database lock is held over the network call, because that would block the core.
- **HIGH 2, fixed:** a model-drafted task or agent card is refused while the chat holds mail or web text, both at the draft and at CJ's click (`chat._draft_refusal`). Cards from CJ's own typed commands (`/research`, `/agent template`, the typed agent setup) are exempt.
- **HIGH 3, fixed:** `chat_task.memory` (migration 52, never installed, so changed in place) records that the chat held memory facts. `memory_facts.used_in_task` reads it, so every run of that task is private from its first call, and its result is never quoted into chat. A memory-marked chat may not draft an agent, because its instructions would be saved.
- **LOW, fixed:** the rule's confirm time is no longer rounded down. **LOW, not fixed:** the sender is not authenticated (see round 1).
- Behaviour change for CJ: after a chat reads mail or the web, Jarvis asks him to clear the chat before drafting a task.
- Tests: `40_TESTS/test_v1139_r2fix.py` (16), red then green; wider set 544 OK (`70_LOGS/v1139/r2fix_*.txt`).

## Fix round 3 (audit `AUDIT_20261210_v1139_r3.md`, NOT READY at a7416eb, gpt-6-luna)
- **HIGH 1, fixed (local part):** the runner's last check reads the switch, pause, permission, rule and floor as one decision in a `BEGIN IMMEDIATE` transaction (`mail_rule_runner._authorized`), closed before Gmail is called. A stop CJ saves commits either before the decision (seen, so no change) or after it. The undo check reads the separate Gmail journal right after it.
  - Stated limit: one change already authorized may still be dispatched if CJ's stop commits in the instant between the decision and the Gmail call. Closing that would need a lock held across the network call, which would freeze CJ's own switch-off until Gmail answers. Every change is one label move on one message and is undoable.
- **HIGH 2, part fixed, part CJ's standing policy:**
  - Fixed: a `/research` question that repeats a saved memory fact is now private (`cited_research.classify`, reason `memory_fact`): never searched as typed, Claude subscription or local model only, never Groq.
  - Not a defect: `/websearch`, `/fetch` and the Research Desk page send what CJ typed himself. That is D100r1 ("CJ-AUTHORED: sent as typed. Only exception: BLOCK accidental secrets"), reaffirmed by CJ's acceptance D100r1-a. The memory guard in `research_desk.guard` already exempts CJ's own typing by that rule.
  - A typed `/research` card in a memory-marked chat stays unmarked on purpose: the task's text is only what CJ typed, and the check above covers a typed fact.
- **LOW, not fixed:** sender authentication (see round 1).
- Tests: `40_TESTS/test_v1139_r3fix.py` (4), red then green (`70_LOGS/v1139/r3fix_*.txt`).

## Voice added
CJ approved the voice process-start list edit (project chat 2026-12-10: "Yes" to keeping it and including voice in v1.1.39), and chose to keep auditing on the smaller model ("3 leave it"). `feat/d159-voice` is merged after this commit.

## Fix round 4 (audit `AUDIT_20261210_v1139_r4.md`, NOT READY at efec53a, gpt-6-luna)
- **CRITICAL (CJ-typed search and fetch), no code change:** a policy question, not a regression. D100r1 says CJ-authored queries are "sent as typed", D143 says "D100r1 query_privacy kept", and v1.1.37 (live) already works this way. The auditor reads D143 as overriding it. CJ answered 2026-12-10 ("yes thats good"): typed searches go out as typed, only secrets blocked. Recorded as D161 in RESUME.md.
- **LOW, fixed:** a blocked (secret) query is no longer kept in `chat:memory_queries`; a network-share voice path is refused before it is touched. Mapped drive letters are not detected.
- **LOW, not fixed:** the in-flight mail change (stated limit); the voice worker is not an OS sandbox (trusted local packages CJ approved); sender authentication.
- Tests: `40_TESTS/test_v1139_r4fix.py` (3), red then green. Full suite at efec53a: 3427 OK (18 skipped), healthz 0 of 231 missed.

## Fix round 5 (audit `AUDIT_20261210_v1139_r5.md`, NOT READY at e18aca4, gpt-6-luna)
- **HIGH, fixed:** one check, `query_privacy.typed_secret` (CJ-typed tier: passwords/keys, cards, SSNs, account numbers; read as written, percent-decoded and with URL separators as spaces). `chat.check` runs it on `/websearch`, `/fetch` and `/research` before anything is stored. `research_desk.web_fetch` runs it before the first request and before every redirect, for every caller. D161 is unchanged: other private details CJ types still go out.
- `test_v1120_s1_fix2.test_cj_typed_research_blocks_secrets` was updated: an account number is now refused at send, before it is stored; it also asserts the search guard itself still refuses.
- Wording only: the chat refusal for a secret names card and account numbers; a refused model-drafted card shows its own reason (round 2 left it as "That isn't allowed.").
- **LOW, not fixed:** in-flight mail change; sender authentication; spoken replies start on their own once CJ turns speech on (that is what the setting does); the voice worker is not an OS sandbox; mapped drives.
- Tests: `40_TESTS/test_v1139_r5fix.py` (6), red then green. Full suite at c3395ca (same code as e18aca4): 3430 OK (18 skipped), healthz 0 of 232 missed.

## Fix round 6 (audit `AUDIT_20261210_v1139_r6.md`, NOT READY at e88b581, gpt-6-luna)
- **HIGH 1, fixed:** `query_privacy.typed_secret` now also reads a password said in words, `key=` / `token=` style values, underscore and camel-case labels, a labelled or spaced SSN, a query that is only nine digits, full-width digits and invisible characters. `research_desk.guard` uses it for CJ-typed queries too. It is a heuristic: a secret with no label (other than those shapes) is not recognizable. Searches that only talk about passwords or accounts still go out (D161); the test lists examples of both.
- **HIGH 2, not a defect; the audit prompt was wrong:** the prompt's focus line (4) said "no mail text to another provider" without naming D142, so the auditor read it as local-only. D142 (CJ, built in v1.1.31 and live) allows mail text to the Claude subscription lane; the brief marks the chat as mail-tainted, so every other provider is refused. No CJ decision makes the morning brief local-only. The r7 prompt names D142, D144 and D145.
- **LOW, not fixed:** as rounds 4 and 5.
- Tests: `40_TESTS/test_v1139_r6fix.py` (3), red then green. Full suite at e88b581: 3436 OK (18 skipped).

## Fix round 7 (audit `AUDIT_20261210_v1139_r7.md`, NOT READY at 44fbecd, gpt-6-luna)
- **HIGH, fixed:** a short labelled code (PIN, passcode, password, cvv/cvc followed by 3-8 digits) counts as an accidental secret in searches and page addresses. New `query_privacy.chat_secret` refuses a labelled PIN, a password said in words or an SSN in ORDINARY chat before it is stored (`chat.check`). It is narrower than the search check on purpose: pasted code such as `key=value` and talk about an account number stay allowed in chat.
- Behaviour change for CJ: Jarvis chat refuses a message that gives a PIN, a password or a Social Security number.
- **LOW, not fixed:** as rounds 4 to 6.
- Tests: `40_TESTS/test_v1139_r7fix.py` (5), red then green. Full suite at 44fbecd: 3439 OK (18 skipped).

## Fix round 8 (audit `AUDIT_20261211_v1139_r8.md`, fresh Claude under D162, NOT READY at 1df870d)
- **HIGH 1, fixed:** the accidental-secret check is now one small reader (`query_privacy._labelled`) plus a closed list, written in the comment above it: a label (password, passwd, pwd, passcode, passphrase, pin, cvv, cvc, pass; api / access / auth / secret / private key or token; key, token, secret) followed by a value, directly or after "for / to / on / of / at / in" and up to five words. It replaces the round 6 and 7 patterns; their tests still pass. **That list is the builder's definition of D161's "accidental secrets".** Anything else CJ types goes out as typed. Ordinary chat uses the same reader without the bare key / token / secret / pass labels.
- **HIGH 2, fixed:** `research_desk.guard` runs the check for every origin (CJ, chat model, agent, watchlist, pilot), before any approval; `agent_tools.fetch_public_url` runs it too. A watchlist holding one is never stored. An old stored one is refused when it runs.
- **LOW 1, fixed for the runner:** it leaves a mail batch younger than 15 minutes alone (`reconcile_pending(min_age=...)`), so it cannot overwrite the Undo record of a batch another thread is still running. The Undo page and the agent tool still settle at once, as in v1.1.37.
- **LOW 5, reduced:** more harmless sentences pass ("my password keeps failing", "my password is asking again").
- **LOW 2, 3, 4, not fixed:** as earlier rounds.
- Tests: `40_TESTS/test_v1139_r8fix.py` (8), red then green; related set 485 run, the one error a test-module name that does not exist (`test_pilot`, the builder's typo).

## Fix round 9 (audit `AUDIT_20261211_v1139_r9.md`, fresh Claude under D162, NOT READY at 6ea0f07)
- **HIGH 1, fixed:** a label and its value may now be joined by any run of ordinary connectors ("is:", "is now", "'s", "would be", "->", "..." and the rest of `_CONNECT`), and a PIN spelled in words is refused again. `test_v1139_r8fix.Shapes` checks every label with every lead-in and join (over 2,000 sentences) instead of a hand-picked few. Not read: a label with a "for ..." phrase and then a bare line break before the value.
- **LOW, fixed:** a refused secret query is no longer kept in `chat:memory_queries` (round 4's check now uses the same reader); "morning brief" inside another typed command (`/websearch ...`) no longer turns it into the brief.
- **LOW, not fixed:** over-blocking of a few harmless texts ("reset password windows11"), and the four carried over.
- Tests: red is audit r9's own probe; green `70_LOGS/v1139/r9fix_*.txt`.

## Fix round 10 (audit `AUDIT_20261211_v1139_r10.md`, NOT READY at 1e6c797)
- **HIGH 1, fixed:** a value right after "to / of / as" ("change my PIN to ..."), and a mixed letters-and-digits value after "for X", are now read. A bare comma no longer joins a label to a value, and a few harmless sentences pass again. Over-blocking of ordinary text did grow across rounds 8 and 9; it remains a known cost.
- Asked CJ in the project thread 2026-12-11 whether a wording the filter misses should stop blocking a release (best effort). CJ said yes the same day (D163).
- Tests: added to `test_v1139_r8fix.py`; green `70_LOGS/v1139/r10fix_green.txt`.

## Test speed: cause found (2026-12-11)
- Full suite r11 at 02b6cab: 3453 run, 21 failures, all wall-clock limits (20 cold-page subtests of `test_v1132_page_speed_browser`, one 0.45 s limit in `test_v1132_views`), in 4664 s against the usual 2450 s.
- CONFIRMED: Windows was running the builder's processes on the CPU's slow (efficiency) cores. `70_LOGS/v1139/core_probe.py`: unpinned 0.51 s on processors 17 and 19; pinned to the fast cores 0.216 s; pinned to the slow cores 0.486 s. This is very likely (HYPOTHESIS) the unexplained page-speed variance of v1.1.35 to v1.1.38 too.
- So test runs are started with processor affinity 0xFFFF (the fast cores), priority unchanged (NORMAL). No test, limit or gate is edited.

Full suite r12 at `afb7c0b` on the fast cores: 3453 run, OK (18 skipped) (`70_LOGS/v1139_full_r12.txt`). Audit r11 READY.
