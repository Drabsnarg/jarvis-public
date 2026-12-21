# Jarvis releases

## v1.1.42 - INSTALLED and ACCEPTED (D155 / D167 / D169-D174) - 2026-12-15

Tag `v1.1.42` on docs-only `a5f28cf`; audited code `2993415`; plan audit r7 READY, code audit `60_AUDIT/AUDIT_20261215_v1142_r3.md` READY, 9 LOW (fresh Claude auditor).
Full suite: 3778 tests OK, 19 skipped (at `2993415`). Apply attempt 1 refused safely at D4 (the builder shell held ANTHROPIC_BASE_URL, so one Claude-lane test
failed; live untouched; D174). Apply attempt 2 (2026-12-15 17:01-17:38 EST): DEPLOYED, INSTALLED, STARTED, HEALTHY YES; exit 4 with acceptance pending, as before.
Step 11 twice: manifest `37AFEB5C...8CC9` and registry `B1487462...5ECF` match step 6, schema 53 live and 52 in the backup, doctor nothing wrong. Live: six
areas, CJ's switches and send counts unchanged; three new freedoms off, trusted list empty, phone access still off; nothing sent. New: trusted-list emails
held 2 minutes with Undo, trash alone with Undo, no second card for chat at the PC (all off until CJ turns them on); 10-minute phone password; Help page.
Rollback target v1.1.41 (`d2d74d3`; DATA RESTORE, schema 53 -> 52; P-10 exports `trusted_hold` first). Backup `jarvis-backup-20261215-170034.jvbk`
(RESTORE TEST PASSED). UNVERIFIED live: the phone itself; a real trusted-list send (needs CJ to fill the list and turn the freedom on).

## v1.1.41 - INSTALLED and ACCEPTED (D155 / D166 / D168) - 2026-12-14

Tag `v1.1.41` on docs-only `d2d74d3`; audited code `a1b790a`, `60_AUDIT/AUDIT_20261214_v1141_r1.md` READY, 9 LOW (fresh Claude auditor).
Full suite: 3500 tests OK, 19 skipped (at `fff19b1`). Apply attempt 1 (2026-12-14 16:24-17:00 EST): DEPLOYED, INSTALLED, STARTED, HEALTHY YES; exit 4 with
acceptance pending, as before. Step 11 twice: manifest `A6967DB0...6869` and registry match step 6, schema 52 live and in the backup, 285 files unchanged,
doctor nothing wrong. Live: areas, CJ's switches and send counts unchanged; phone access still off. New: full control from the phone with the password asked
again for anything that acts or gives more; 12-hour phone sessions; Sign out everywhere. Rollback target v1.1.40 (`021a846`; no data restore, schema 52 -> 52).
Backup `jarvis-backup-20261214-162206.jvbk` (RESTORE TEST PASSED). UNVERIFIED live: the phone itself (needs CJ to turn phone access on).

## v1.1.40 - INSTALLED and ACCEPTED (D155 / D166) - 2026-12-12

Tag `v1.1.40` on docs-only `021a846`; audited code `30c9ec2`, `60_AUDIT/AUDIT_20261211_v1140_r6.md` READY, 6 LOW (fresh Claude auditor, D166).
Full run 8: 3483 tests OK, 19 skipped. Apply attempt 1 (2026-12-11 23:17-23:46 EST): DEPLOYED, INSTALLED, STARTED, HEALTHY YES; installer exit 4 with
acceptance pending, as in earlier releases. Step 11 (2026-12-12): manifest `B5D3E04C...CA2F` and registry match step 6, schema 52 live and in the backup,
284 files unchanged, doctor "nothing wrong". Acceptance recorded. New: the Autonomy Control Center (Settings > Control Center: six areas, Stop everything,
history; phone may only turn off or stop). Rollback target v1.1.39 (`e5c9885`). Backup `jarvis-backup-20261211-223456.jvbk` (RESTORE TEST PASSED).

## v1.1.39 - INSTALLED and ACCEPTED (D159 / D162) - 2026-12-11

Tag `v1.1.39` (object `8455de0`) on docs-only `e5c9885`; audited `afb7c0b`, `60_AUDIT/AUDIT_20261211_v1139_r11.md` READY, 4 LOW (round 11, a fresh
Claude). v1.1.37 plus F2 memory (v1.1.38, never installed) plus the daily-driver set: delegate-and-report, morning brief, mail rules with a rule
runner, `/research` with checked citations, push-to-talk voice. Migrations 51 and 52 (schema 50 -> 52); rollback target v1.1.37 restores the
pre-install database. Full suite 3453 OK; Apply attempt 1; manifest `7E5C1270...17A3`. Mail rules and the morning brief ship OFF. Not yet exercised:
a live mail move, a real microphone. Evidence: `50_HANDOFF/HANDOFF_20261211_v1139_install.md`.

## v1.1.38 - tagged, never installed (2026-12-08)

Tag `v1.1.38` on `cf60752`, audited READY; its Apply was refused twice at D4. Superseded by v1.1.39.

## v1.1.37 — INSTALLED and ACCEPTED (D154 / D155) — 2026-12-03 / installed 2026-12-07

Tag `v1.1.37` (object `8950dd0`) on docs-only `78c1806`; audited `ccca774`, `60_AUDIT/AUDIT_20261203_v1137_r1.md` READY,
2 LOW (round 1). R1 MCP client ONLY: a native MCP client (initialize-based MCP over stdio and literal-loopback HTTP) and
a CJ-only registry: CJ adds servers, approves each tool's listing (digest-pinned; a change blocks it) and grants read
tools per agent with per-tool hour / day caps; send / delete / spend tools are ALWAYS_GATED, write / run-code refused;
descriptions never reach a model; results are untrusted private data; Settings > MCP servers. Migration 50 (schema 49 ->
50). Full suite 2944 OK. **Install stopped at D4** (2 page-speed medians just over 2000 ms; the v1.1.36 code is as slow
on this PC now: environmental): Attempt 1 INSTALLED NO. Evidence: `50_HANDOFF/HANDOFF_20261203_v1137_install_stop.md`.
**Installed 2026-12-07 (D155, Apply attempt 2)** after moving the leftover staging folder to `releases\_to_delete` and a
pre-Apply speed check (cold mean 606 / 603 ms): DEPLOYED, D4 Ran 2944 OK (page speed worst median 678 ms), healthz 72/72, step 11
all rows pass (schema 50, backup 49), backup `jarvis-backup-20261207-101511.jvbk` RESTORE TEST PASSED; live: MCP page ok,
unregistered server refused, 0 grants, installed code on a scratch DB made ONE granted read call; fingerprint unchanged; nothing
sent; WORKFLOW ACCEPTED. Evidence: `50_HANDOFF/HANDOFF_20261207_v1137_install.md`.

## v1.1.36 — INSTALLED and ACCEPTED (D153) — 2026-12-03

Tag `v1.1.36` (object `f470568`) on docs-only `28ceec4`; audited `86b7b25`, `60_AUDIT/AUDIT_20261203_v1136_r1.md` READY,
1 LOW (round 1). Hard-line lane, auto-send step 1 ONLY: Jarvis may email CJ's own Gmail address (the profile's, read at
send time) without a click, and nobody else. A narrow permission action `self_send` (exactly the profile address; CJ's
"Auto-send to me" switch, default ON) separate from the click-gated send (unchanged); other / extra / cc / bcc
recipients, display-name or case / dot / plus variants, mail- or web-tainted runs, sub-agent or delegated runs, switch OFF
and the per-run limit (default 5; no daily cap) are refused before the send call. Users: a `send_to_me` Gmail op on a
grant CJ gives (none held) and inbox-watcher's important-mail notice email. Journal `auto_send` (migration 49, schema 48
-> 49; no body); dashboard list and Settings switch. Rollback target v1.1.35 restores the pre-install database. Install:
D4 Ran 2875 OK, healthz 74/75 (the miss inside the switch), step 11 all rows pass; manifest `CCFCA952...9B61`. Live: a
different recipient refused with 0 Gmail calls; ONE auto-send to CJ's own address (Gmail `1a23d1f515603ac5`, To = the
account only); inbox-watcher 679 done / ok, no loop; fingerprint unchanged. Evidence:
`50_HANDOFF/HANDOFF_20261203_v1136_install.md`.

## v1.1.35 — INSTALLED and ACCEPTED (D152) — 2026-12-02 / 03

Tag `v1.1.35` (object `70e7215`) on docs-only `33a6192`; audited code `4c91e4a`, `60_AUDIT/AUDIT_20261202_v1135_r2.md` READY,
3 LOW (r1 NOT READY at `e1ffd56`: public_web accepted from any caller, fixed). Changes: research-helper hands one Deep
sub-question to a child `research-helper.sub-1` that uses only research-helper's own live use_ai / web_search / web_fetch
grants inside the run's caps (depth, count, token, time, AI limits; cancel / pause reach it; F1 task-record trace; its
section cites its pages); every skipped provider records a route-reason code (migration 48, schema 47 -> 48; "Why it
left" in the calls view); a public research answer's own fetched excerpts no longer push it off Claude (provenance
token); claims the support check never reached are shown "unchecked"; Brave dropped (google cse, yahoo). Rollback target
v1.1.34 restores the pre-install database. Install: D4 Ran 2822 OK, healthz 72/72, step 11 all rows pass; manifest
`8E201FF5...7536`. Live: Deep 654 child spawned and cited, claims 20/0/0 (v1.1.34: 13/0/6), 6/6 answers on Claude; cancel
653 stopped the child; fingerprint unchanged. Evidence: `50_HANDOFF/HANDOFF_20261202_v1135_install.md`.

## v1.1.34 — INSTALLED and ACCEPTED (D150 / D151) — 2026-12-02

Tag `v1.1.34` (object `8b05509`) on `c0024c9`; audited code `1fda4bf`, `60_AUDIT/AUDIT_20261202_v1134_r4.md` READY,
2 LOW (r1-r3 NOT READY, each on the ntfy builder helper; D151 moved it out of the release with an allow rule). Changes:
task-600 gmail check judged on the op chosen at the step; `#drawer=` links open after every script is ready; built-in
SearXNG asks google cse, yahoo, brave with a 3 s gap and reports per-engine counts; research runs sized to the use_ai
grant's remaining calls and a one-fact-per-claim answer prompt; activity page failed jobs for 24 h / 7 days; redaction of
a v1.1.20 handoff. No migration (schema 47); rollback target v1.1.33. Install: D4 Ran 2755 OK, healthz 69/69, step 11 all
rows pass; manifest `A45B3406...BFE5`. Live: Deep kept 13/19 claims (v1.1.33: 19/30), Quick sized to 6 calls left kept
4/4, 5/5 side tabs by link, failed windows match the database, inbox-watcher 630 ok on Claude. Known: brave refused
upstream from this PC; tag message names v1.1.33 as v1.1.34 in 3 places (wording only; the tag is unchanged and is never moved). Evidence:
`50_HANDOFF/HANDOFF_20261202_v1134_install.md`.

## v1.1.33 — INSTALLED and ACCEPTED (D147) — 2026-12-01 / accepted 2026-12-02

Tag `v1.1.33` (object `cb1a5f7`) on docs-only `cc6aff0`; audited code `9da10df`, `AUDIT_20261201_v1133_r1.md` READY (2 LOW,
logged); Tests 2725. The Claude / Codex subscription lanes answer again: the caller's cancel check runs on the caller's
thread (outbound.bounded), the worker reads a thread-safe flag; a raising check is not a cancel. Lane locks unchanged. No
migration (schema 47); rollback target v1.1.32 (code-only). ONE Apply 15:30-16:02 EST: DEPLOYED, D4 Ran 2725 OK,
INSTALLED / STARTED / HEALTHY YES; backup `jarvis-backup-20261201-152714.jvbk` RESTORE TEST PASSED; step 11 all rows pass.
Live: Claude answered chat, inbox-watcher 576 and scheduled 577 (planner), and on 2026-12-02 (after CJ raised the
research-helper cap to 200, D148) Deep research task 609 (done/ok, 6 Claude calls, 24 local support checks, 0
bad_response); step 11 all rows pass again; WORKFLOW ACCEPTED 2026-12-02 09:13 EST. Evidence:
`50_HANDOFF/HANDOFF_20261201_v1133_install.md`, `..._20261202_v1133_deep_proof_accepted.md`.

## v1.1.32 — INSTALLED and ACCEPTED (D146) — 2026-12-01

Tag `v1.1.32` (object `960ed6d`) on docs-only `151812b`; audited code `8b5da3c`, `AUDIT_20261201_v1132_r1.md` READY (4 LOW,
logged); Tests 2722. Dashboard speed fix only, nothing visual (D146): the guarded store no longer runs the full
`integrity_check` on every open (first open per process, a replaced file and every 30 min; a checkpointed same file gets
the structure check; a failure still refuses) and takes the write lock only when a migration is due; the Board's
workspace snapshot and the Situation view's Gmail brief come from background-refreshed caches; agent history is paged
(newest first, "Show older"), no result text sent twice; an agent link opens without waiting for the sphere graph. No
migration (schema 47); rollback target v1.1.31 (code-only). ONE Apply 13:20-13:53 EST: DEPLOYED, D4 Ran 2722 OK,
INSTALLED / STARTED / HEALTHY YES, healthz 69/69 = 200; backup `jarvis-backup-20261201-131656.jvbk` RESTORE TEST PASSED;
step 11 all rows pass (again after the live checks). Live: inbox-watcher page cold first view 29.6 s -> 0.9 s, loaded
47.9 s -> 1.9 s; chat "working on it" 2.8 s -> 0.1 s; settings unchanged; runs 566 / 567 done/ok. Known, not fixed: the
Claude lane answers nothing (`bad_response`, D147 = v1.1.33); cold `#drawer=` links race the page scripts. WORKFLOW
ACCEPTED recorded. Evidence: `50_HANDOFF/HANDOFF_20261201_v1132_install.md`.

## v1.1.31 — INSTALLED and ACCEPTED (D145) — 2026-11-30

Tag `v1.1.31` (object `c24191d`) on docs-only `f224209`; audited code `ef428db`, `AUDIT_20261130_v1131.md` READY (1 LOW,
logged); Tests 2697. The Claude subscription lane as main brain (D142 built; D144's v1.1.30 scope): mail text reaches
only the built-in `claude -p` lane or local on every lane and the role chain; new brain mode / agent model
`claude_first` (Claude, then the built-in Groq where a lane lists it and never mail, then local; falls back on refusal,
cap, timeout or error); spam judge local only; chat-card / delegated private research and the Research Desk on the D143
lanes; per-call queue wait / model time / fallbacks on the dashboard; effective chain per job in Settings. CJ-only
settings untouched (Claude cap 0). No migration (schema 47); rollback target v1.1.30 (code-only). ONE Apply (D145)
17:58-18:27 EST: DEPLOYED, D4 Ran 2697 OK, INSTALLED / STARTED / HEALTHY YES, healthz 61/61 = 200; backup
`jarvis-backup-20261130-175459.jvbk` RESTORE TEST PASSED; step 11 all rows pass (again after the live checks); live
proof (cap-0 branch: the fallback chain proved; scheduled runs 522 / 523 done/ok with mail never off local / Claude);
WORKFLOW ACCEPTED recorded. Evidence: `50_HANDOFF/HANDOFF_20261130_v1131_install.md`.

## v1.1.30 — INSTALLED and ACCEPTED (D145) — 2026-11-30

Tag `v1.1.30` (object `c206f65`) on docs-only `7fe9369`; audited code `ba2c2e0`, `AUDIT_20261130_v1130.md` READY (1 LOW,
logged); Tests 2667. v1.1.30 = v1.1.29's changes (never installed: D140, D141, D143, D144) + the overlay-probe fix (test
only: the v1.1.29 D4 failure was test timing under virtual time; the probe now waits on the page's real state, both
motion modes forced) + the planner op-check (a gmail step with args but no valid op is refused at plan time and
re-planned once; a deferred step keeps its planned op; a step reply without a valid op takes the planned op or is
re-asked once, then ends `no_valid_op` with no tool call; live inbox-watcher tasks 325/346/396). No migration (schema
47); rollback target v1.1.28 (code-only). Full runs 1 and 2 on clean clones: Ran 2667 OK. ONE Apply (D145) 12:59-13:29
EST: DEPLOYED, D4 Ran 2667 OK (skipped=18), INSTALLED / STARTED / HEALTHY YES, healthz 61/61 = 200; backup
`jarvis-backup-20261130-125534.jvbk` RESTORE TEST PASSED; step 11 all rows pass (again after the live checks); live
checks pass (public Quick 507, private 508 routed local only, spam-filter 506 + inbox-watcher 505 done/ok with 0 op-null);
WORKFLOW ACCEPTED recorded (`jarvis_release.py acceptance`). Settings, caps (Claude / Codex 0), brain modes, schedules,
grants and the spam switch unchanged. Evidence: `50_HANDOFF/HANDOFF_20261130_v1130_install.md`.

## v1.1.29 — tagged, NOT installed (install STOPPED at D4) — 2026-11-30

Tag `v1.1.29` (object `c4614c2`) on docs-only `e44f208`; audited code `0218c88`, `AUDIT_20261130_v1129_r3.md` READY;
Tests 2655. The ONE Apply (D144) failed at D4: Ran 2655, 1 failure, the intermittent `test_v1128_overlays_browser`
1280 px probe ("glass toast opens" timeout; the same test failed in r4 Full run 1 with a different check). Nothing was
installed; v1.1.28 stays live, healthy and ACCEPTED. `C:\Jarvis\releases\.staging-v1.1.29` remains (blocks a re-run of
this tag). CJ decides: skip v1.1.29 and ship its changes + a test fix as v1.1.30, or one more Apply of v1.1.29. Evidence:
`50_HANDOFF/HANDOFF_20261130_v1129_install_stop.md`.

## Candidate — v1.1.29 r4 (not tagged, not installed; D144 fix for AUDIT_20261129_v1129_r2 HIGH) — 2026-11-29

Code candidate **`0218c88`** (registry re-pin, 8 sha256 only; supersedes `03c033e`; the fix is `ae76c43`). **D144:** the
private-run fetch boundary is provenance-based: a fetch URL whose exact host is not a host of the run's own search
results is checked in full, hostname included (`query_privacy.private_url`, `url_words(host=True)`), before it is
requested, by `fetch_public_url` and on every `web_fetch` hop; a search result's own host may be fetched (its path,
query and fragment still checked); public runs unchanged. Full suite on clean clones of `0218c88`: run 1 Ran 2655, 2
browser-test failures (v1.1.28 UI, untouched; CJ's rule: alone 3x, perf 3/3, overlay 2/3, a pre-existing scrim race);
run 2 **Ran 2655, OK (skipped=17), EXIT CODE 0**; 48 Edge runs on the Quadro RTX 5000 (D3D11), 0 fallback; recorder
0/158 missed healthz, peak CPU 48.6 %. No 30_SCRIPTS change in r4. Evidence: `50_HANDOFF/HANDOFF_20261129_v1129_r4.md`.
Codex re-audit next (builder-launched under D144).

## Candidate — v1.1.29 r3 (not tagged, not installed; D143 fix for AUDIT_20261129_v1129 HIGH) — 2026-11-29

Code candidate **`03c033e`** (registry re-pin, 8 sha256 only; supersedes `4f622d3`). **D143:** private research is
routed, not blocked: one choke point (`cited_research.guard`, called by `agents.run` before any model call on every
entry path, and by `execute` on a direct replay) classifies the question with the existing rules; a private question's
model calls reach only the Claude subscription lane, Groq or the local model (enforced in `wrapper.call`
`private_route`; mail text, a secret or a model-drafted question: local only); the question is never searched; every
query and fetch URL of a private run passes `query_privacy.private_run`; a route record per task (codes only). Public
research unchanged. TEMPORARY per CJ (until better hardware). ONE Full suite on a clean clone: Ran 2638, OK (skipped=17), EXIT CODE
0; 48 Edge runs on the Quadro RTX 5000 (D3D11), 0 fallback; recorder 0/169 missed healthz, peak CPU 52.7 %. No
30_SCRIPTS change in r3. Evidence: `50_HANDOFF/HANDOFF_20261129_v1129_r3.md`. Codex re-audit next.

## Candidate — v1.1.29 (not tagged, not installed; D140 build + D141 fix round) — 2026-11-26

Code candidate **`4f622d3`** (registry re-pin, 8 sha256 only; supersedes `63b1bbc`). ONE Full suite on a clean clone:
Ran 2615, OK (skipped=17), EXIT CODE 0; 48 Edge runs on the Quadro RTX 5000 (D3D11), 0 fallback; recorder 0/199 missed
healthz, peak CPU 35.9 %. **D140 (build):** Functional Jarvis Section 2, the research helper with real citations (fixed
workflow: sub-queries -> agent web_search -> web_fetch of exact results -> excerpts -> claims each quoting one excerpt ->
code finds every quote on its page; Quick / Deep with per-run caps; Research Desk start / progress / cancel / cited
report); status tags Inter 600 uppercase; a retried agent task alerts only when it finally fails; Ollama 500 report;
Manrope declaration removed. **D141 (fix round):** dated prompts that prefer the newest and official sources; ONE local
yes/no support check per claim (removed when the quote does not support it; counts against the run AI cap: Quick 12,
Deep 40); white label on the light-theme red fill (`--on-failed`, contrast 0 failing); a retry of the same task is not a
new run (runaway backstop and attempt limit unchanged); a malformed model reply keeps its well-formed objects; a
v1.1.28 overlay-test timing defect fixed (test only). Live proof (repo code, scratch DB, public questions): (a) now
answers 0.40.18; the misattributed SearXNG claim is removed in a replay of the v1.1.29 inputs. 30_SCRIPTS changed (both
preflight tree pins change at install). **D142** (D105/D105a amended for the Claude subscription lane) is recorded for
v1.1.30, not built. Codex audit next. Evidence: `50_HANDOFF/HANDOFF_20261126_v1129_build.md`,
`50_HANDOFF/HANDOFF_20261126_v1129_r2.md`.

## v1.1.28 — INSTALLED, healthy, workflow ACCEPTED (D138, D139) — 2026-11-26

Tag `v1.1.28` object `e8ea9a8` on docs-only `7c425c0` (audited `7a2aa9a`, READY `AUDIT_20261126_v1128.md`, one LOW:
Manrope still declared), qualified before push, `--remote-check` ok. Installed ONCE 06:54-07:20 EST under D138:
`DEPLOYED v1.1.28 (previous: v1.1.27; database: BACKED UP ..._pre-v1.1.28.db)`, INSTALLED/STARTED/HEALTHY YES, exit 4
then ACCEPTED. D4 Ran 2547, OK (skipped=18). **Schema 47** (live), matched backup 46: a rollback to v1.1.27 restores the
database (P-10). Step 11 all rows pass (and again after the live checks). Backup `jarvis-backup-20261126-065105.jvbk`
test-restored (ok 46). Live: brand theme and fonts load locally (0 external requests), new icons and tray icon,
Centerpiece choice in Settings -> Appearance, send cards render, spam-move switch ON unchanged (CJ's). Runs on v1.1.28
code: spam-filter 276 and inbox-watcher 275 done/ok, 0 blank answers, 0 no_answer_twice, queue wait recorded; 275
needed 3 attempts (2 x Ollama HTTP 500 on the plan call, pre-existing). Evidence: `50_HANDOFF/HANDOFF_20261126_v1128_install.md`.

### Before install: candidate `7a2aa9a` (D137) — 2026-11-26

Code candidate `7a2aa9a` (registry re-pin, 8 sha256 only). ONE Full suite on a clean clone: Ran 2547, OK (skipped=17),
EXIT CODE 0; Edge on the Quadro RTX 5000 (D3D11), 0 fallback; recorder 0/145 missed healthz. **(A)** UI cleanup with
CJ's Drabsnarg brand: one overlay layer stack (visible X top right, Esc closes the top-most, focus and scroll restored),
confirm cards for the spam-move switch and Gmail undo (X / Esc / outside = cancel), send cards refresh by themselves,
brand tokens + Inter / IBM Plex Mono / Big Shoulders vendored with OFL, header marks, favicons, `jarvis.ico`, WCAG AA
in both themes (0 failing pairs), CJ's 2026-11-25 bugs, layout at 900-2560 px, Settings -> Appearance -> Centerpiece
(Sphere | Drabsnarg D). **(B)** the planner (and so the inbox-watcher) asks gpt-oss for low reasoning, retries once on a
blank answer, then `no_answer_twice` with no tool run (eval: 15/20 valid, 0 blank vs 11/20, 5 blank); every local AI
call records its queue wait (`call_log.queue_wait_ms`, schema 47). Codex audit next. Evidence:
`50_HANDOFF/HANDOFF_20261126_v1128_build.md`.

## v1.1.27 — INSTALLED, healthy, workflow ACCEPTED (D134, D135) — 2026-11-25

Tag `v1.1.27` object `8b5e87d` on docs-only `20124de` (audited `384cdd4`, READY `AUDIT_20261125_v1127.md`, one LOW:
the pre-existing hosted judge disclosure), qualified before push, `--remote-check` ok. Installed ONCE 13:14-13:52 EST
under D134: `DEPLOYED v1.1.27 (previous: v1.1.26; database: BACKED UP ..._pre-v1.1.27.db)`, INSTALLED/STARTED/HEALTHY
YES, exit 4 then ACCEPTED. D4 Ran 2522, OK (skipped=18). healthz poll 80/80 200. Step 11 all rows pass (and again after
the live checks). Backup `jarvis-backup-20261125-131149.jvbk` test-restored (ok 46). Rollback target v1.1.26 (`23b42dc`),
not used. **The spam filter runs again on live mail:** scheduled runs 248 and 250 done/ok, 0 messages unjudged, judge
answered by the local gpt-oss:20b (Groq capped), no empty answers. Spam-move switch OFF (CJ's).
Evidence: `50_HANDOFF/HANDOFF_20261125_v1127_install.md`.

### Before install: candidate `384cdd4` (D131, D132) — 2026-11-24

Round b (D132, supersedes candidate `9c0b61a`): (1) spam-judge fail-safe: a message the judge cannot answer is
"unsure" (no change, never counted by the breaker), the run continues and its report counts unjudged messages;
(2) gpt-oss always reasons (`think:false` is ignored) and used up the judge's 512-token budget: the judge now asks gpt-oss
for low reasoning with 1024 tokens and retries once on an empty answer (other models unchanged). One older test fixture
updated. Full suite on a clean clone of `384cdd4`: 2,522 tests, OK (skipped=17), exit 0; recorder 0/130 missed.
Design only (not built): `10_DOCS/PROPOSAL_brain_routing_v1.md` (D133, proposed).

Round a:

Unsubscribe-length fix (v1.1.26 live check 6): a message whose List-Unsubscribe value is over 2048 characters or not
text no longer refuses the message (the value is treated as absent); every other message check is unchanged. Before,
one such message failed the whole spam-filter classify. Tests first (9 new). Service registry re-pinned. Full suite on a
clean clone of `9c0b61a`: 2,504 tests, OK (skipped=17), exit 0; recorder 1/189 missed live healthz. Schema 46.
Known: a second live spam-filter failure (`incomplete_spam_judgement`: hosted judge capped, local judge returns a bad
response for one message) is not fixed here. Not installed, not tagged. UI cleanup moves to v1.1.28.
Evidence: `50_HANDOFF/HANDOFF_20261124_v1127_build.md`.

## v1.1.26 — INSTALLED 2026-11-22 (D130); workflow ACCEPTED 2026-11-25 (D136: its failed spam-filter check passes on v1.1.27)

Tag `v1.1.26` object `619ba8e` on docs-only `23b42dc` (audited `ba3a051`, READY r2 `AUDIT_20261122_v1126_r2.md`, three
LOW), qualified before push, `--remote-check` ok. Installed ONCE 10:29-10:52 EST under D130: `DEPLOYED v1.1.26 (previous:
v1.1.25; database: BACKED UP ..._pre-v1.1.26.db)`, INSTALLED/STARTED/HEALTHY YES, exit 4 (acceptance pending). D4 Ran
2495, OK (skipped=18). healthz poll 49/49 200 during the Apply. Step 11 all rows pass (and again after the live checks).
Backup `jarvis-backup-20261122-102609.jvbk` test-restored (ok 46). Rollback target v1.1.25 (`acf1140`), not used.
**Not accepted:** the no-action spam-judge preview failed at classify, `Invalid unsubscribe metadata` (a live inbox
message's unsubscribe value is over the 2048-character limit or not text, `gmail_triage.py:58-60`, there since `fe616cb`, 2026-11-09; which of the two is a HYPOTHESIS);
the scheduled spam-filter run at 10:30 failed the same way. No Gmail change. Spam-move switch OFF (CJ's). Fix plan in
`50_HANDOFF/HANDOFF_20261122_v1126_install.md`.

### Before install: candidate (D128 "Functional Jarvis" Section 1: mail actually moves) — 2026-11-21

**Fix round 2 (D129): code candidate `ba3a051`** (supersedes `48fb00e`, audit NOT READY). The agent Gmail journal keeps
ids, label sets and state only (no sender/subject); Gmail Review reads display details live. Undo restores exactly the
journaled labels (a pre-existing SPAM included) and reports reverted / inexact / gone; a damaged row changes nothing.
D129: Gmail Spam stays the target; CJ accepts Gmail's ~30-day purge; switch off by default. Full suite on a clean clone
of `ba3a051`: run 2 2,495 tests, OK (skipped=17), exit 0 (run 1: 1 timing failure in untouched code, 3/3 alone).
Evidence: `50_HANDOFF/HANDOFF_20261121_v1126r2_fix.md`.

Build (superseded) code candidate `48fb00e`. (1) A Gmail API 401 joins the auth-failure streak; scheduled and event-loop Gmail runs pause
until an auth check passes or CJ reconnects. (2) spam-filter may move high-confidence spam (judge: spam/not_spam/unsure
+ confidence, >= 0.9) to Gmail Spam, add SPAM + remove INBOX only, decided by the central permission check; no other
agent, label, Trash or delete; shipped off (card switch). (3) Exact undo from the journaled label set, per message,
batch and run. (4) Send-card path ready for CJ's real send test (tested up to the click). Service registry re-pinned.
Full suite on a clean clone of `48fb00e`: 2,481 tests, OK (skipped=17), exit 0; recorder 0/126 missed. Schema 46.
Evidence: `50_HANDOFF/HANDOFF_20261121_v1126_build.md`.

## v1.1.25 — INSTALLED, healthy, workflow ACCEPTED (D127, 2026-11-21 14:34 EST) — 2026-11-21

Tag `v1.1.25` object `87c7e1f` on docs-only `acf1140` (audited `6fb4226`, READY, one LOW deferred), qualified before
push and remote-checked. (1) Gmail authorization failure alert (one notice + toast per streak, "works again" notice,
refused token never re-sent, doctor + `/api/gmail` auth status). (2) gpt-oss planner adapter (plan call only;
`parse_plan` unchanged). (3) Model manager Test/switch loads follow the host keep-alive. Schema 46 (no migration).
Backup `jarvis-backup-20261121-132104.jvbk` AUTO test-restored (ok 46). ONE `-Apply` 13:23-14:00 EST: DEPLOYED,
HEALTHY YES, exit 4; D4 Ran 2435, OK (skipped=18); live healthz 75/75. Step 11 all rows pass. Live checks 11/11 pass;
ACCEPTED. Default local model qwen3:14b (unchanged). Rollback target v1.1.24 / `2c2b4e0` (code-only expected), not used.
Evidence: `50_HANDOFF/HANDOFF_20261121_v1125_install.md` (build: `HANDOFF_20261121_v1125_build.md`).
## v1.1.24 — INSTALLED, healthy, workflow ACCEPTED (D125, 2026-11-21 10:36 EST) — 2026-11-20/21

ACCEPTED after CJ reconnected Gmail (D126): spam-filter (tasks 91, 94 scheduled 10:30) and inbox-watcher (92, 93) done/ok;
step 11 rows pass after. Schedules unchanged. The install record below is unchanged.

Tag `v1.1.24` object `54d6490` on docs-only `2c2b4e0` (audited `de321a7`, r2 READY; product code = v1.1.23's
`e893129`), qualified before push and remote-checked. Backup `jarvis-backup-20261120-232341.jvbk` AUTO test-restored
(ok 46). ONE `-Apply` 2026-11-20 23:26-23:49 EST: DEPLOYED, HEALTHY YES, exit 4; D4 Ran 2402, OK (skipped=18); live
healthz 48/48. Step 11 all rows pass. Default local model qwen3:14b. Live checks 8/10 pass; spam-filter and
inbox-watcher fail on Gmail authorization (broken since 2026-11-18, before this install). Rollback target v1.1.22 /
`e3ca75b` (schema 46, code-only expected), not used. Evidence: `50_HANDOFF/HANDOFF_20261121_v1124_install.md`.

## Candidate — v1.1.24 (not tagged, not installed; replaces v1.1.23, which is skipped, D124) — 2026-11-20

Code candidate `adc54f9`. `20_SRC` and `30_SCRIPTS` identical to the v1.1.23 tag commit `e893129` (so v1.1.24 carries
every v1.1.23 change); changes are in `40_TESTS` only: browser tests draw on the real GPU (`JARVIS_TEST_RENDERER`
auto|gpu|cpu, SwiftShader only as a fallback when no hardware GPU is visible; each run logs its renderer), and a
per-process CPU recorder for full suites. Full suite on a fresh clone of `adc54f9`: 2,401 tests, OK (skipped=17), exit 0;
recorder: 0/124 healthz missed, heartbeat max 15.8 s, peak CPU 50.9 %. Rollback target v1.1.22 / `e3ca75b`, schema
46 -> 46. Codex audit pending; release docs `*v1124*` not yet written. Tag v1.1.23 stays as-is.
Evidence: `50_HANDOFF/HANDOFF_20261120_v1124_build.md`.

## v1.1.23 — tagged, install STOPPED at D4 (not installed) — 2026-11-20

Tag `v1.1.23` object `e71c96e` on `e893129` (docs-only closing commit; audited `1aac7f5`, code `6dd3392`), qualified and
remote-checked. Backup `jarvis-backup-20261120-080806.jvbk` AUTO test-restored (ok 46). STEP10 10a passed. ONE `-Apply`
(2026-11-20 08:11-08:49 EST): `DEPLOY FAILED (D4 tests)`, Ran 2375, FAILED (failures=1, skipped=18):
`test_private_access_browser...test_navigation_monitor_chat_logout_and_narrow_view`. Nothing switched; v1.1.22 remains
installed, VERIFIED and healthy. `C:\Jarvis\releases\.staging-v1.1.23` remains (blocks a re-run until CJ decides).
Fix plan: `10_DOCS/FIX_PLAN_v1123_D4_PRIVATE_BROWSER.md`. Evidence: `50_HANDOFF/HANDOFF_20261120_v1123_install.md`.

## Candidate — v1.1.23 (not tagged, not installed) — 2026-11-18

Code `6dd3392` (D121/D122, built by Claude Code; Codex audit pending). Rollback target v1.1.22 / `e3ca75b`, schema 46 -> 46
(code-only rollback expected). Adds the subscription AI lanes (`claude -p`, `codex exec`; both serve nothing until CJ
sets a runtime cap), fixes 2a-2g and the CJ-only local model manager (D122; default unchanged until the GPU swap). Full suite run 2 on 6dd3392: 2,375 tests, OK (skipped=17), exit 0 (run 1 on c6a77b1 found the cap-0 wording defect, fixed). Release docs: `10_DOCS/*v1123*`.
Evidence: `50_HANDOFF/HANDOFF_20261118_v1123_build.md`.

## Current release evidence — 2026-11-18

Installed release: **v1.1.22** (Full class, qualified tag). Tag object `a1ecdd1f` on commit `e3ca75b`;
audited `b43643b` (code `3092b0e`); [audit](../60_AUDIT/AUDIT_20261118_v1122_d118.md) verdict READY (four LOW,
non-blocking). Built by Codex under D118/D119; approved under D117/D119 (no manual signature). One `-Apply` (13:32 EST):

- **Install:** `DEPLOYED v1.1.22`, INSTALLED/STARTED/HEALTHY all YES, exit 4 (acceptance pending at Apply).
  **Workflow ACCEPTED** recorded 2026-11-18 17:12 EST (CJ chose "Accept now" with the two gaps below written into the record).
- **Tests:** clean-clone Full suite on 3092b0e: 2,329 tests, OK (skipped=17). Installer D4: 2,329 tests, OK (skipped=18).
  D4 live poll: 52/52 healthz 200, heartbeat age max 15.9 s (no hang).
- **Manifest:** SHA-256 `5B8C637E...4E2D` (514 files), VERIFIED; `registry.json` `E8F12DFC...92B0` equal to step 6.
- **Schema:** 46 -> 46 (no migration). Live `ok 46`; pre-install backup `jarvis_20261118-133258_pre-v1.1.22.db`
  `ok 46` with its `.db.manager.zip`. Independent backup `jarvis-backup-20261118-132857.jvbk` AUTO test-restored (ok 46).
- **Rollback target:** v1.1.21 / `391e931`, VERIFIED, manifest `093318BF...3B38` (expected code-only).
- **Health:** healthz 200, no failed marks, doctor nothing wrong; private access off on 8766; mutation gates never
  set; tree re-verified after the live checks (252/252 `20_SRC` files match, 0 `.pyc`).
- **Live checks:** spam-filter dry run and one real label-only sweep (12 messages, 0 flagged, no change, breaker not
  tripped; label + Undo NOT exercised: no spam in the inbox); send card for this run's own draft, expired unsent, Gmail
  Sent unchanged; inbox-watcher first-try plan, 3 notices; research-helper search + fetch + citation on the 2nd try (1st:
  off-topic search, fetch refused `site_not_allowed`); claims gate 4/4; chat first token p50 2.0 s, p90 2.1 s.
- **After ACCEPTED (CJ, audit LOW 1):** spam-filter use_ai 120/hour, 1,500/day, AI calls a day 1,500, scan 25,
  label-only, hourly schedule; inbox-watcher deliver (`live`) mode with an hourly schedule.
  Evidence: `50_HANDOFF/HANDOFF_20261118_v1122_install.md`.

## Release evidence — 2026-11-17

Installed release: **v1.1.21** (Full class, qualified tag). Tag object `83af87b9` on commit `391e931`;
audited `2284f08` (code `982e6f9`); [audit](../60_AUDIT/AUDIT_20261117_v1121_fixround.md) verdict READY (two LOW,
non-blocking). Approved under D116 (no manual signature); D116-A1 (CJ's Codex app audit counts). One `-Apply` (10:23 EST):

- **Install:** `DEPLOYED v1.1.21`, INSTALLED/STARTED/HEALTHY all YES, exit 4. **Workflow acceptance PENDING**
  (send card and spam-filter live checks FAIL; fix plan `10_DOCS/FIX_PLAN_v1122_SENDCARD_EMPTY_ARG.md`).
- **Tests:** clean-clone Full suite and installer D4 each ran 2,244 tests, OK (skipped=18). D4 live poll: 53/54
  answered 200 (the miss is the planned switch), heartbeat age <= 15 s.
- **Manifest:** SHA-256 `093318BF...3B38` (502 files), VERIFIED; `registry.json` `58E531A3...587C72` equal to step 6.
- **Schema:** 46 -> 46 (no migration). Live `ok 46`; pre-install backup `jarvis_20261117-102400_pre-v1.1.21.db`
  `ok 46` with its `.db.manager.zip`. Independent backup `jarvis-backup-20261117-101838.jvbk` test-restored (ok 46).
- **Rollback target:** v1.1.20, VERIFIED, manifest `D6B0100C...05D9` (expected code-only, `database: unchanged`).
- **Health:** healthz 200, no failed marks, doctor nothing wrong; private access off on 8766; mutation gates never
  set; tree re-verified after the live checks (249/249 `20_SRC` files match, 0 `.pyc`).
- **Live checks:** inbox-watcher PASS (first-try plan, 24 s, 1 notice); research-helper PASS (search + fetch,
  citations pass); claims gate 4/4; send card FAIL (empty `draft_id` not deferred; nothing sent); spam-filter FAIL
  (step-time model labelled all 25 messages read; refused by the 20-change cap before any effect). Schedules OFF.
- **v1.1.20:** its pending workflow acceptance is **superseded by v1.1.21** (never recorded ACCEPTED).
  Evidence: `50_HANDOFF/HANDOFF_20261117_v1121_install.md`.

## Release evidence — 2026-11-16

Installed release: **v1.1.20** (Full class, qualified tag). Tag object `b860d2e8` on commit `103d5e8`;
audited candidate `4ff1391`; [audit](../60_AUDIT/AUDIT_20261116_v1120_final_r7.md) verdict READY. Approved
under D115 (no manual signature; `SIGN_v1120.ps1` not run). The first `-Apply` (16:15) failed at D4 (two
browser tests, during a live-dashboard hang); D115-A1 allowed one more. The second `-Apply` (20:10):

- **Install:** `DEPLOYED v1.1.20`, INSTALLED/STARTED/HEALTHY all YES, exit 4. **Workflow acceptance PENDING**
  (CJ: not recorded while the spam-filter fails; see RESUME WATCH LIST 9).
- **Tests:** clean-clone gate suite and installer D4 each ran 2,210 tests, OK (skipped=18).
- **Manifest:** SHA-256 `D6B0100C...05D9`, VERIFIED; `registry.json` `FC3913E8...030A` equal to step 6.
- **Schema:** 42 -> 46. Live `ok 46`; the single pre-install backup `jarvis_20261116-201102_pre-v1.1.20.db`
  reads `ok 42`. Independent backup `jarvis-backup-20261116-160708.jvbk` test-restored (ok 42).
- **Rollback target:** v1.1.19, VERIFIED, manifest `C2682A36...B4D8` (data-restored path, ends paused).
- **Health:** healthz 200, no failed marks, doctor nothing wrong; private access off on 8766; mutation gates
  never set. Built-in SearXNG on 127.0.0.1:8891, Research Desk set to it.
- **Live checks:** inbox-watcher review and live PASS; claims gate 4/4; spam-filter and send card FAIL (planner
  defect, v1.1.21); Groq not configured (no key). Evidence: `50_HANDOFF/HANDOFF_20261116_v1120_installed.md`.

## Release evidence — 2026-11-13

Installed release: **v1.1.19** (Full class, qualified tag). Tag object `4c95682c` on commit `1ada998`;
audited candidate `ddf602f`; [audit](../60_AUDIT/AUDIT_20261112_v1119_brief_boundary.md) verdict READY.
CJ signed the request, P-10 and P-11 with `SIGN_v1119.ps1` at 2026-11-13 09:13 -05:00 (commit `60cdf4f`).
P-10 and P-11 were signed without a different-model review or a drill. CJ ran
`RELEASE_v1119_STEP10.ps1 -Apply` once. The results:

- **Install:** `DEPLOYED v1.1.19`, INSTALLED/STARTED/HEALTHY all YES, exit 0. Workflow acceptance was
  recorded.
- **Tests:** the clean-clone suite and installer D4 each ran 1,767 tests, OK (skipped=18).
- **Manifest:** SHA-256 `C2682A36...B4D8`, VERIFIED. Service pins and `registry.json` match step 6.
- **Schema:** 41 -> 42. The live database reads `ok 42`. The single pre-install backup,
  `jarvis_20261113-091639_pre-v1.1.19.db`, reads `ok 41`.
- **Rollback target:** **v1.1.18**, VERIFIED, manifest `A48F1332...55660D`. Rolling back now means the
  data-restored path, which ends paused (CJ accepted this at G1).
- **Health:** healthz 200, no failed marks, pause `running`. Private access is off on port 8766. Gmail and
  Calendar mutation gates are OFF.
- **History:** `history.json` has one `switch` entry and one `workflow_acceptance` entry. CJ ruled this the
  expected effect.
- **Backup test-restore:** `BACKUP_TESTRESTORE_v1119.ps1` with CJ's recovery key on
  `jarvis-backup-20261113-020000.jvbk` (pre-install, format 2, release v1.1.18): tag ok, 11 file hashes ok,
  database `ok 41`, scratch deleted, backup unchanged. This is the first real decrypt-and-check of a `.jvbk`.
  Live data was not touched.
- **Open:** re-run the test-restore on the first schema-42 backup. Also open: the intermittent
  `test_private_access_browser`, audit LOW 1/2, and the `pilot.py` upward import.
- **Not recorded here:** v1.1.18 (installed 2026-11-11/12) has no entry in this file. Its evidence is in
  the 2026-11-11 and 2026-11-12 handoffs.

Details: [install handoff](../50_HANDOFF/HANDOFF_20261113_v1119_install.md).

## Release evidence — 2026-11-10

Installed release: **v1.1.17**, tag commit `c6114b7`, corrected candidate
`45eeaf5`, with post-install evidence committed at `f81d275`. The complete
qualification audit is [here](../60_AUDIT/AUDIT_20261110_bcd_expedited_qualification.md).
The clean-clone suite and installer D4 each report 1,653 total, 1,635 passed,
18 skipped, 0 failures and 0 errors. Installed schema is 40, and **v1.1.15** is
the verified immediate rollback target. v1.1.16 failed staged D4 before
promotion and was never installed; see the [failure record](../60_AUDIT/AUDIT_20261110_v116_staged_d4_failure.md).

Gmail and Calendar are Setup Required; Calendar and Drive report
`consent_required`. Local Context and File Inbox have no configured roots.
Automation recipes are present and disabled by default. Voice and camera
hardware acceptance remains pending. No real Gmail mutation, Calendar/Drive
access, or microphone/camera operation occurred during qualification. The
Situation endpoint's observed 6.5–6.8 second response and SQLite read-first
nested transaction limitation remain LOW findings in the audit.

D91 lifted the D66 feature freeze. D92 is implemented in the existing local
expedited path. The [risk-based expedited local release policy](EXPEDITED_LOCAL_RELEASE_POLICY.md)
is authoritative for the Rapid, Standard, and Full classes and their evidence.
### D92 qualification record — 2026-11-11

D92 changed release machinery and completed Full checks on tooling candidate
`bb662e00e2f4b1ce43a2382950e1914e8d13c48b` (commit `bb662e0`). The uninterrupted
clean-clone suite ran 1,666 total: 1,648 passed, 18 skipped, 0 failures and
0 errors; exit code 0; duration 1,158.285 seconds. The log is
[`d92_full_bb662e0_final.txt`](../70_LOGS/d92_full_bb662e0_final.txt). Packaging
coverage was included in the suite. Focused checks passed: release-policy tests
16/16; deployment tests 9/9; deploy PowerShell tests 40 checks in each of
PowerShell 5.1 and pwsh; installer PowerShell tests 101 checks in each; recovery
tests 27 checks in each; and the real installer dry-run test (1 test, no host
changes). The focused documentation wording test passed 2/2. An independent
reviewer found no confirmed medium-or-higher findings. No D92 release tag was
created and no installation was performed; D92 changes local release tooling
and does not require a runtime install to activate it. The installed v1.1.17
evidence above remains the latest installed-release record.

The earlier superseded candidate `e98e72b` had a complete suite exit 1:
1,663 total, 18 skipped, 2 failures and 0 errors. Both failures were the
PowerShell recovery fixture treating the last switch argument as the target
after the new operation flag was appended. Error-detective traced the fixture
bug; the test double now reads the value after `--tag`, and the focused recovery
test passed 27 checks in each shell. This failed run is retained as
[`d92_full_e98e72b_20261110.txt`](../70_LOGS/d92_full_e98e72b_20261110.txt) and
is not qualification evidence.

## Current release evidence — 2026-11-07

> Historical current-state snapshot recorded 2026-11-07; superseded by the
> 2026-11-10 v1.1.17 evidence above. Original release evidence is retained.

Installed release: **v1.1.8**, tag object `309b78de`, tag commit `2e871ad`, executable source
audited at `91ff152`. Different-model audit READY:
[D90 confirm](../60_AUDIT/AUDIT_20261106_v118_d90.md). Staged D4 during Apply: 1,523 tests,
18 skipped, no failures, no M1 retry fired. Installed by CJ on 2026-11-07, approval signed at
11:06 EST. Post-release verification passed (read-only, run twice): manifest `44cd235a…`, seven
service pins, schema 22, health 200, matched pre-install backup, and **v1.1.7** verified as the
rollback target (playbook P-08). Known open defects, accepted by CJ for v1.1.11: M1 (D90 retry
stays until then) and the dashboard stall.
Record: [install handoff](../50_HANDOFF/HANDOFF_20261107_v118_install.md).

| Tag | Peeled commit | Scope / evidence |
|---|---|---|
| v1.1.8 | `2e871ad` | Shutdown and event-list fixes, hard-link handling, rollback checks the releases it leaves and reaches, installer reports an unhealthy result, bounded M1 retry (D90). No feature, schema, dependency or network-policy change. |

## Release evidence — 2026-11-06

Installed release: **v1.1.7**, tag object `0b8e0c8`, tag commit `562a62c`, executable
source audited at `2b4f0a8`. Different-model audit READY:
[confirmation](../60_AUDIT/AUDIT_20261104_claude_v117_confirm.md). Staged D4 during Apply:
1,448 tests, 18 skipped, no failures. Installed by CJ on 2026-11-06, approved at 07:22 EST.
Post-release verification passed: manifest `2b519935…`, seven service pins, schema 22,
health 200, matched pre-install backup, and **v1.1.6** verified as the rollback target.
Record: [install handoff](../50_HANDOFF/HANDOFF_20261106_v117_install.md).

| Tag | Peeled commit | Scope / evidence |
|---|---|---|
| v1.1.7 | `562a62c` | Bounded in-memory event list; database closed on the covered failures. No feature, schema, dependency or network-policy change. Known defects L1 and L2 accepted by CJ. |

## Release evidence — 2026-11-02

Latest published release: **v1.1.6**, tag commit `4e1a2d7`, executable source
audited at `f7c96bd`. The [independent installed audit](../60_AUDIT/AUDIT_20261102_remote_gui_installed.md)
records verified manifest/seven service pins, healthy local routes, schema 22,
matched recovery material and **v1.1.5** as immediate rollback target. The
[release owner report](../60_AUDIT/AUDIT_20261101_remote_gui_repair.md) additionally
records the completed fifteen-minute HTTPS real-data soak and morning recheck.
Private HTTPS was enabled at `https://jarvis-host.example.ts.net:9443/`.
Physical-phone/CJ-session and denied-device policy acceptance remain unverified.
These dated observations supersede the v1.1.1/v1.0.6 current-status paragraphs
below; this documentation pass did not reread the live host.

| Tag | Peeled commit | Scope / evidence |
|---|---|---|
| v1.1.2 | `64720e3` | Document-reader security correction; [qualification](../60_AUDIT/AUDIT_20261101_v112_qualification.md), [postinstall](../60_AUDIT/AUDIT_20261101_v112_postinstall.md) |
| v1.1.3 | `3bec88a` | Private-access activation/release; [release audit](../60_AUDIT/AUDIT_20261101_activation_release.md) |
| v1.1.4 | `8d23b90` | Explicit HTTPS port handling; [release audit](../60_AUDIT/AUDIT_20261101_https_port_release.md) |
| v1.1.5 | `1ed0633` | Native private-login Origin/form correction; [release audit](../60_AUDIT/AUDIT_20261101_native_login_release.md) |
| v1.1.6 | `4e1a2d7` | HTTP/2 asset burst repair, bounded workspace read budget, measured Git/renderer optimization; [independent source audit](../60_AUDIT/AUDIT_20261101_remote_gui_independent.md) |

Git identity was checked against local annotated tags and GitHub refs during
maintenance. v1.1.6 recorded clean-copy and staged D4: 1,443 total, 1,425 passed,
18 skipped, zero failures/errors. These are that release's recorded results, not
the current maintenance candidate's results. No tags were moved or rewritten.
This task's source/tests/root README require fresh qualification rather than
assuming the historical documentation-only audit inheritance applies.

Use the [engineering workflow](ENGINEERING_GUIDE.md#testing-and-release-workflow)
and [current README](../README.md) before any operation. D67's conditional
[expedited policy](EXPEDITED_LOCAL_RELEASE_POLICY.md) preserves mandatory safety
gates. The following no-new-release statement and task-specific full-suite,
independent-review and CJ-approval requirements are a historical 2026-11-02
maintenance note, superseded by the current v1.1.17 record and D92 policy above.

## Preserved historical status and worked examples

The dated entries below retain their original claims. Their "current" labels
apply to their recording dates, and old tag/command examples are not instructions
to operate today's host.

**Current repository evidence, 2026-11-01:** published v1.1.1 points to `541d746`; installation/health/manifest evidence is recorded in `70_LOGS/continuation_20261101_v111_postinstall_verification.md`. The staged D4 run recorded 1,376 tests with 17 skipped (unittest total includes skips). The independent audit and its fresh regression results are in `60_AUDIT/AUDIT_20261101_v111_full_system.md`. Current running-host state was not reread. D67 permits the documented expedited local exception; the older unconditional READY-audit wording below describes the standard historical qualification policy. Earlier release entries are preserved.

**Current baseline, 2026-10-30:** [RESUME](../RESUME.md) owns current status and decisions. GitHub tag v1.0.6 exists and points to 9b85adf, naming `60_AUDIT/AUDIT_20261029_a109e.md` and `Tests: 1216`. It contains A109 code fixes; it is **not** the docs-only v1.0.6 anticipated by D40 below. The later A109 handoff proposes v1.0.7 (same audited code plus release documentation) -> v1.0.6 for check (g); no such tag or operation is performed here. Installed version remains unverified. v1.0.1/v1.0.4 stay immutable history. The v1.0.0/v1.0.1 procedure below is a historical worked example: substitute current qualified releases and audit evidence; never run it verbatim now. These documentation changes include root/nested README files outside the qualifier's documentation allowlist: do not assume this new commit inherits A109E release qualification.

Jarvis's version is its release tag (`vX.Y.Z`): the deploy names the release folder after the tag and the core logs `core_start release=<tag>`. There is no separate version number in the code. A tag is deployable only when it is **qualified** (`10_DOCS/STEP4_DESIGN.md` section 7): its message names a READY audit and the test count, and nothing outside `10_DOCS/`, `50_HANDOFF/`, `60_AUDIT/`, `70_LOGS/` and `RESUME.md` changed after the audited commit.

## Release notes

(One line per release, newest last. CJ or the builder adds the line in the same commit the tag points at.)

- v1.1.1: Holosphere double-click project/Jarvis workspaces reuse the existing Board, Chat, Settings, manager, agent and worker controllers; adds the validated user-click Open in PowerShell action. Focused qualification: 147 tests passed, 1 platform symlink test skipped; 8 release wrapper tests passed. The mandatory clean staged D4 suite remains a deployment gate. Independent Claude/Codex audit deferred under CJ's local exception; see `60_AUDIT/AUDIT_20261031_holosphere_v111_qualification.md`.

## How CJ makes v1.0.1, the second release for go-live check (g) (audit S4B-05)

Go-live check (g) is a real rollback on the deployed PC, so it needs two qualified releases. v1.0.1 is a **no-op release**: the same READY-audited code as v1.0.0 plus one release-note line here. A change to code (even a version string) would need a new READY audit, so do not edit anything outside `10_DOCS`.

Do this only after v1.0.0 is tagged, pushed and deployed (checklist steps 7-10). In a normal PowerShell window:

1. `git -C T:\010_AITOOLS\JARVIS-ENGINE pull --ff-only`
2. `Add-Content -LiteralPath T:\010_AITOOLS\JARVIS-ENGINE\10_DOCS\RELEASES.md -Value "- v1.0.1: no code change; the second release for go-live check (g), the real rollback."`
3. `git -C T:\010_AITOOLS\JARVIS-ENGINE add 10_DOCS/RELEASES.md`
4. `git -C T:\010_AITOOLS\JARVIS-ENGINE commit -m "Release note: v1.0.1 (no code change, for the rollback check)"`
5. `git -C T:\010_AITOOLS\JARVIS-ENGINE push`
6. `git -C T:\010_AITOOLS\JARVIS-ENGINE tag -a v1.0.1 -m "Jarvis v1.0.1 (no code change)" -m "Audit: 60_AUDIT/<the same READY audit file as v1.0.0>.md" -m "Tests: <the same number as v1.0.0>"`
7. `git -C T:\010_AITOOLS\JARVIS-ENGINE push origin v1.0.1`

Expect: each command ends without an error and the tag `v1.0.1` shows on GitHub. If step 7 is refused, send the message; never move a tag that is already on GitHub (make v1.0.2 the same way instead).

Tested on a disposable fixture repo (`40_TESTS/test_acceptance.py`, `SecondRelease`): such a docs-only v1.0.1 qualifies under the same audit, deploys, and a rollback goes back to v1.0.0 with identical code; a tag with a code change after the audit is refused.
- v1.0.4: no code change after the A108 audit; the second release for go-live check (g), the real rollback.
- Correction (D40, 2026-10-28): tag v1.0.4 was created by mistake with placeholder Audit/Tests lines and can never qualify; it is history only, never moved or deleted. The next releases are v1.0.5 (after a READY audit of 691be35..HEAD) and v1.0.6 (docs only, for go-live check (g)).
