# RESUME - JARVIS-ENGINE

## December 21 - first public release of the repository

LICENSE (MIT), public README introduction, CONTRIBUTING and a wider .gitignore added. Test and diagnostic output in `70_LOGS` is not published.
Next single action: builder, v1.1.43 (D171 important-mail digest), plan first, then a fresh plan audit.

## December 15 (17:45 EST) - v1.1.42 INSTALLED and ACCEPTED (looser rules: trusted-list sends, trash alone, no second card; 10-minute phone password; Help)

CONFIRMED: v1.1.42 live and healthy (`70_LOGS/v1142_acceptance.txt`), plan audit r7 READY, code audit r3 READY, 3778 tests OK, step 11 twice clean, live
state unchanged and nothing sent; the three new freedoms are off and the trusted list is empty. Apply attempt 1 refused at D4 by the launch environment
(D174, `50_HANDOFF/HANDOFF_20261215_v1142_install_a1_stop.md`); attempt 2 installed. Umbrella handoff `50_HANDOFF/HANDOFF_20261215_v1142_release.md`.
Audit LOWs in `10_DOCS/BACKLOG.md`. Launch rule: every suite run and Apply removes ANTHROPIC_BASE_URL in the same call.
UNVERIFIED live: the phone over Tailscale; a real trusted-list send, trash move and no-card chat (CJ turns each freedom on in Settings > Control Center).
Next single action: builder, v1.1.43 (D171 important-mail digest), plan first, then a fresh plan audit.

## December 14 (17:05 EST) - v1.1.41 INSTALLED and ACCEPTED (full control from the phone)

CONFIRMED: v1.1.41 live and healthy (`70_LOGS/v1141_acceptance.txt`), audit r1 READY, 3500 tests OK, step 11 twice clean, live state unchanged and nothing sent.
UNVERIFIED live: the phone over Tailscale (phone access is still off; CJ turns it on at Settings > Private phone access). Handoff
`50_HANDOFF/HANDOFF_20261214_v1141_phone.md`. Audit LOWs and CJ's code-mode idea are in `10_DOCS/BACKLOG.md`. D167 now reads Jarvis side only (fe77674):
builder-side loosening not approved, so D155's audit gate stands.
Next single action: builder, v1.1.42 (the D167 Jarvis-side rules: trusted-list sends with undo, trash alone, no second card for chat-asked rules and agents), plan first.

## December 12 (09:10 EST) - v1.1.40 INSTALLED and ACCEPTED (Autonomy Control Center); CJ approved the looser rules (D167)

CONFIRMED: v1.1.40 live and healthy, schema 52, step 11 all matches, doctor nothing wrong, `/api/autonomy` live with six areas on; acceptance recorded
(`70_LOGS/v1140_acceptance.txt`). The session went offline after the Apply finished; the console log shows HEALTHY YES at 23:46 EST. UNVERIFIED live:
turning an area off and on (left for CJ; covered by the browser test on a disposable copy). D167: CJ said yes to the Jarvis-side looser rules (the builder-side ones are not shown approved; D155's audit gate stands).
Next single action: builder, v1.1.41 (phone full control with a password step-up), plan first, then build.

## December 11 (09:55 EST) - v1.1.39 INSTALLED and ACCEPTED (daily-driver set, D159)

Handoff: `50_HANDOFF/HANDOFF_20261211_v1139_install.md`. CONFIRMED: v1.1.39 live, healthy, schema 52; audit r11 READY; 3453 tests OK; live research answered
with sources. UNVERIFIED until CJ tries them: a live mail move (Settings > Gmail, "Mail rules move mail", OFF) and voice (Settings > Local voice, no paths set).
The guardrails pack (D164) is done: `50_HANDOFF/HANDOFF_20261211_guardrails_pack.md`. CJ's: yes or no to the Claude Code hook; turn on mail rules; set up voice.
Next single action: builder, the Autonomy Control Center's one-page threat model and policy questions, before any code.

## December 9 (evening) - D159 voice on branch feat/d159-voice (builder helper): real Piper->Whisper path works in a venv; live install needs a design decision

Handoff: `50_HANDOFF/HANDOFF_20261209_d159_voice.md`. CONFIRMED: Piper speech -> 16 kHz -> faster-whisper transcribes the sentence exactly (3/3), models now load once, plain errors, voice.js hold/release/30 s/mic-denied checked by harness. Open: launcher.BOOT strips site-packages, so a pip install into the live Python is not visible to the dashboard service (options in the handoff). UPDATE: option A built (separate voice worker process, CJ-set interpreter path; launcher/live Python unchanged; voice.py declared as a new process-start site in the inventory); see handoff addendum 2. Next single action: Codex audits `feat/d159-voice`; CJ decides whether to merge and sets the interpreter path (`T:\010_AITOOLS\JARVIS-ENGINE\70_LOGS\voice_venv\Scripts\python.exe`) in Settings > Local voice. Owner: Codex then CJ.

## December 9 (18:10 EST) — v1.1.38 Apply attempt 3 PREPARED (steps 7-10a fresh, FINAL CHECK PASSED); NOT applied

Under D155 / D160 (builder helper). Attempt 2 refused at D4 2026-12-09 17:55 (1 browser race; `HANDOFF_20261208_v1138_install_a1_stop.md`); live v1.1.37 untouched.
Attempt 3 goes beyond D160 item 2's single retry: a builder decision under D160 item 3, not approved by CJ by name; a third failure on another
unrelated browser test ends the v1.1.38 retries.
CONFIRMED: `.staging-v1.1.38` MOVED to `C:\Jarvis\releases\_to_delete\.staging-v1.1.38-moved-20261209-175812` (0 reparse, 3757 files, same list SHA-256).
Pre-speed check passed on BOTH tags (`70_LOGS/v1138/v1138_prespeed_a3.txt`) but slower than r4 an hour earlier: v1.1.37 / v1.1.38 cold mean
1223 / 1355 ms (r4 668 / 707), worst v1.1.38 page median 1994.5 ms (limit 2000). AppData path lookups 0.39-0.74 ms at 18:07 (healthy under 0.1),
so page speed may fail D4 again (HYPOTHESIS). Tools clone `C:\Users\cdreh\AppData\Local\Temp\jx-recovery-tools-15a0f45f8525` (check 0), dry run 0,
v1.1.37 VERIFIED, schema ok 50, doctor nothing wrong, fingerprint `a897e410...` unchanged; backup `C:\JarvisBackup\jarvis-backup-20261209-180653.jvbk`
(9252488 bytes, SHA-256 `2DD74002...2A00`) **RESTORE TEST PASSED** (869, ok 50); request `10_DOCS/RELEASE_v1138_REQUEST_A3_D160.md` (void at the end
of 2026-12-09); 10a **FINAL CHECK PASSED** (`70_LOGS/v1138_a3_step10a.txt`; attempt 2's final state kept as `v1138_a2_final_state.txt`).
Next single action: builder decides on ONE `70_LOGS\v1138_apply.ps1 -Attempt 3` (10b) before midnight EST, then step 11 with the a3 backup. Owner: builder.

## December 9 (00:05 EST) — v1.1.38 Apply attempt 2 PREPARED (steps 7-10a fresh, FINAL CHECK PASSED); NOT applied: the PC is slow on BOTH tags

Under D155 / D160 (builder helper). Attempt 1 refused at D4 2026-12-08 22:26-23:09 (`HANDOFF_20261208_v1138_install_a1_stop.md`); live v1.1.37 untouched.
CONFIRMED: `.staging-v1.1.38` MOVED to `C:\Jarvis\releases\_to_delete\.staging-v1.1.38-moved-20261208-231603` (0 reparse, 3590 files, same
list SHA-256; `70_LOGS/v1138_a2_move_staging.txt`). Pre-Apply speed check (`70_LOGS/v1138/v1138_prespeed.ps1`, fresh clones of both tags):
v1.1.37 / v1.1.38 cold mean **2052 / 2127 ms** (run 1) and **2049 / 2050 ms** (run 2, `v1138_prespeed_r2.txt`), both FAILED (7-9 of 20 page
medians over 2000 ms), on an idle PC (CPU 0-3 %, GPU 4 %, MsMpEng absent); r6 Full run at ~22:00 measured 688 ms. Shell and single-request
warm times are ~3x slower too (HYPOTHESIS: per-request latency since ~22:03-22:26, cause unknown). Fresh steps: tools clone
`C:\Users\cdreh\AppData\Local\Temp\jx-recovery-tools-f6e612a42257` (check 0), dry run 0, current v1.1.37 VERIFIED, schema ok 50, doctor nothing wrong
(`v1138_a2_prep.txt`); state / route facts unchanged (fingerprint `a897e410...`, spam ON, failed 132, claude_first / 100 / 0); backup
`C:\JarvisBackup\jarvis-backup-20261208-234126.jvbk` (8936872 bytes, SHA-256 `E1BF7D58...9275`) **RESTORE TEST PASSED** (834, ok 50);
request `10_DOCS/RELEASE_v1138_REQUEST_A2_D160.md` (dated 2026-12-09, void at the end of 2026-12-09); 10a **FINAL CHECK PASSED**
(`v1138_a2_step10a.txt`; STEP10 rewrote `v1138_final_state.txt`, attempt 1's copy kept as `v1138_a1_final_state.txt`).
Next single action: builder re-runs `v1138_prespeed.ps1 -Out <new file>`; only if BOTH tags pass, ONE `70_LOGS\v1138_apply.ps1 -Attempt 2`
(10b) on 2026-12-09, then step 11 with the a2 backup. Owner: builder.

## December 8 (22:25 EST) — v1.1.38 (F2 memory) READY r6: tagged, backup test-restored, FINAL CHECK PASSED; Apply (10b) next, builder

Under D155 / D160 (builder helper, runbook steps 3-10a). Audit `60_AUDIT/AUDIT_20261208_v1138_r6.md` READY at `6f4b487` (code `4a77da2`), 1 LOW logged.
CONFIRMED: release docs `cf60752` (generator prose updated to the final code: central outbound gate, no auto-send / agent create in a
marked run); tag **v1.1.38** object `c7af8f5` on `cf60752`, qualify local + `--remote-check` exit 0, Tests 3133 (`70_LOGS/v1138_tag.txt`);
identity manifest `8B9AFA3E...944C`, 593 files, registry `50319078...BC60` (`v1138_identity.txt`); re-pin `54465c0`; tools clone
`C:\Users\cdreh\AppData\Local\Temp\jx-recovery-tools-a1c3e647b459` check exit 0; dry run qualifies; live current v1.1.37 VERIFIED, schema ok 50,
manifest `07E530C5...000C` (`v1138_prep.txt`); fingerprint `a897e410...` unchanged, spam switch ON, route facts claude_first / 100 / 0;
backup `C:\JarvisBackup\jarvis-backup-20261208-222000.jvbk` (8918328 bytes, SHA-256 `5A07472C...208A`) **RESTORE TEST PASSED** (832 hashes, ok 50);
request + P-10 / P-11 filled (`05ca8d7`; the first fill had a control character, moved to `70_LOGS/_to_delete/v1138_fill1_vt_20261208/`, refilled);
step 10a **FINAL CHECK PASSED** (`v1138_step10a.txt`, `4f0cbfe`).
Next single action: builder runs ONE `70_LOGS\v1138_apply.ps1 -Attempt 1` (step 10b), then step 11 / 11b. Owner: builder.

## December 8 (evening, EST) — v1.1.38 audit r4 NOT READY after the D157 extra round: STOP (no tag, no install); v1.1.37 live and healthy

Handoff: `50_HANDOFF/HANDOFF_20261207_d155_run.md` ("Fix round 3"). Decisions D157, D158 (installs: free open-source allowed), D159 (daily-driver focus).
CONFIRMED: fix round 3 `d820e72` + re-pin `e5a8027` (agent fetch tools guard every URL / hop in a memory-marked run; retrieval has no
2,000 window); RED 7 -> GREEN 9; focused 697 OK. Full runs on `e5a8027` never exited 0: r4 = env (`ANTHROPIC_BASE_URL` in the
builder's session) + page speed under a game; r4c / r4d and an A/B on `5d7ab10` each failed ONE different unrelated GUI / browser
test (each passes alone) = intermittents on this PC since the 15:44 reboot. Codex r4 at `5eef50a` (`60_AUDIT/AUDIT_20261208_v1138_r4.md`,
Codex commits `33459a7`, `30d6efc` fast-forwarded unchanged): **NOT READY**: HIGH chat `web_fetch` does not check saved search-result
URLs or redirect hops; HIGH a memory-marked agent can put fact text in a send-to-self email (`_gmail_send_to_me`); LOW local
notification text; LOW `_guard_key` strips a final "e" (false positives).
Open issues: the r4 findings; flaky GUI / browser tests in Full runs on this PC.
Next single action: CJ decides whether to approve one more fix round (recommended: ONE central outbound gate for memory-marked runs
instead of per-channel patches) (owner: CJ).

## December 8 (EST) — v1.1.38 (F2 memory) STOPPED before install: audit r3 NOT READY after the 2 allowed fix rounds (D155 STOP); v1.1.37 live and healthy; D156 recorded, not started

Handoffs: `50_HANDOFF/HANDOFF_20261208_v1138_stop_audit.md` (options + next prompt), run handoff `..._20261207_d155_run.md` ("2026-12-08").
CONFIRMED: Codex r2 at `994075a` NOT READY (closed fact / 2,000-row window passed the search guard) -> fix round 2 `96de84b`
(+ re-pin `5d7ab10`; guard covers every accepted or closed fact with hardened matching; chat locks / joins searches; test-first)
-> Full suite on a clean clone of `5d7ab10`: Ran 3100 OK (skipped=17), exit 0, 0/190 healthz missed -> Codex r3 at `6a01e2c`
NOT READY: HIGH = a memory-marked agent run's exact-granted fetch URL is not checked by `memory_facts.leaks()`
(`agent_tools.py` web_fetch / fetch_public_url); LOW = retrieval keeps the newest-2,000 window. Codex commits `9dd97a1`,
`2f5782d` merged unchanged. No tag, no install; live v1.1.37 untouched (healthz 200). D156 recorded `4daa7ef`.
UNVERIFIED: the v1.1.38 install tooling (dry runs only); `v1138_memory_check.py` on final code; `v1138_live_reads.py` never run.
Open issues: the r3 HIGH + LOW; a stray file written outside the project (moved to the scratchpad, reported in the handoff).
Open assumption: none new.
Next single action: CJ picks an option in the stop handoff (recommended A: ONE more fix round for the r3 HIGH, fresh audit r4;
the next prompt is in the handoff). Owner: CJ.

## December 7 (15:10 EST) — D155 run PAUSED at a clean point (weekly usage limit): v1.1.38 F2 memory built, audit r1 NOT READY, fix round 1 done, Full suite 3085 OK; live v1.1.37 ACCEPTED and healthy

Handoffs: `50_HANDOFF/HANDOFF_20261207_d155_run.md` (Phase 0 table, resume point, next prompt), `..._v1138_build.md`.
CONFIRMED: v1.1.38 built test-first (migration 51, memory_facts, privacy routing, chat / planner retrieval, Memory facts
page); review sub-agent 3 BLOCKERs + 4 LOWs fixed; Full suite 3079 OK; Codex r1 NOT READY (1 HIGH: one-word fact in a search
query) -> fix round 1 `842b338` (guard covers one-word facts and every AI-authored origin) -> Full suite 3085 OK.
Embeddings: the 3 installed models refuse /api/embed (HTTP 501) -> keyword search + hook; CJ CHECK: pull an embedding model.
UNVERIFIED: unfinished, unreviewed v1.1.38 install tooling in 70_LOGS (not committed).
Next single action: after the usage limit resets, CJ pastes the next prompt in the run handoff (Codex audit r2, then install).
Owner: CJ (to restart the session).

## December 7 (11:00 EST) — v1.1.37 (R1 MCP client) INSTALLED and WORKFLOW ACCEPTED (D155, Apply attempt 2); v1.1.38 (F2 memory) next

Handoff: `50_HANDOFF/HANDOFF_20261207_v1137_install.md`; run handoff `..._d155_run.md` (Phase 0 table).
CONFIRMED:
- Phase 0 (read-only, 4 sub-agents): item 1 PARTIAL, 2 OPEN, 3 PARTIAL, 4 PARTIAL ((a) DONE), 5 OPEN, 6 no Herdr findings -> skipped,
  7 PARTIAL, 8 PARTIAL ((a), (c) DONE; heartbeat-stall cause OPEN), 9 OPEN (not defined in the repo). Notes `70_LOGS/d155/phase0_*.md`.
- `.staging-v1.1.37` MOVED (never deleted) to `C:\Jarvis\releases\_to_delete\.staging-v1.1.37-moved-20261207-100938` (0 reparse).
- Pre-Apply speed check: v1.1.36 / v1.1.37 cold mean 606 / 603 ms (12-03 evening 1356-1461 ms), same GPU memory state.
- Fresh steps 7-10a (dry run qualifies 2944; backup `jarvis-backup-20261207-101511.jvbk` RESTORE TEST PASSED; FINAL CHECK PASSED).
- ONE Apply (attempt 2): DEPLOYED v1.1.37, INSTALLED / STARTED / HEALTHY YES; D4 **2944 OK**; healthz 72/72; step 11 all pass
  (schema 50, backup 49), again after the live checks; live MCP checks pass (installed code on a scratch DB: ONE granted read
  call ok; live: unregistered server refused, 0 grants); settings + fingerprint `a897e410...` unchanged; nothing sent.
  **WORKFLOW ACCEPTED v1.1.37** (history.json 15:56:37 UTC).
UNVERIFIED / HYPOTHESIS: the 12-03 slowdown cause (GPU-memory idea weakened); MCP page in a real browser.
Open issues: audit LOWs and build limitations (v1.1.37); `_to_delete` staging + u4 scratch folders on C: for CJ.
Builder's reading (open for CJ): D154 says cleanup "add / update / no-op", D155 "add / update / delete": the card shows all four,
"delete" CLOSES a fact (valid_to), never removes a row.
Next single action: build v1.1.38 F2 memory (D155 item 2; design `70_LOGS/d155/v1138_design.md`). Owner: builder.

## December 6 (14:26 EST, recorded 2026-12-07) — D155 recorded: the whole remaining plan, unattended, one release at a time

D155 (row in the decisions table). CJ, via chat 2026-12-06 14:26 EST: "do everything we have planned in one shot". Items 1-9 in order, each its own release gated on the previous ACCEPTED; CJ approves the lanes / overflow build; D4 speed rule (A/B, record GPU / CPU / models, retry the Apply up to 3 times, then STOP). Item 1 = finish v1.1.37 (staging moved to _to_delete, never deleted).

## December 3 (19:10 EST) — v1.1.37 (D154, R1 MCP client) BUILT, AUDITED READY (r1), TAGGED; INSTALL STOPPED at D4 (page-speed limit, not caused by v1.1.37); v1.1.36 live and healthy

Handoffs: `50_HANDOFF/HANDOFF_20261203_v1137_build.md` (A1, build, refusal table, review, suite),
`..._v1137_install_stop.md` (install steps, the D4 stop, A/B, options). A1 report: `70_LOGS/v1137/v1137_A1_report.md`.
CONFIRMED:
- A1: MCP servers on this PC only in Codex's config (node_repl, cua_repl disabled, mcp-searxng); Jarvis's own
  local-context MCP needs no install. Newest MCP spec (2026-07-28) drops initialize; built the initialize-based versions.
- Build (test-first, RED 50/50): native `mcp_client.py` (stdio + literal-loopback HTTP) and CJ-only `mcp_registry.py`
  (tools pinned by digest; send/delete/spend -> ALWAYS_GATED; write/code refused; one `mcp` grant per agent with
  per-tool caps; results untrusted + private data; after mail text no MCP call; children refused); migration 50;
  Settings > MCP servers page. Review sub-agent: 1 BLOCKER (MCP result tagged public) + LOWs, fixed test-first.
  Real servers on a scratch DB (repo code): local-context MCP listed 10 tools, ONE granted read call ok, ungranted and
  unregistered refused; mcp-searxng listed 4 tools (list only).
- Full suite run 2 at `1f9c53a`: 2944 OK (run 1: 7 source-gate failures, fixed). Audit r1 **READY** at `ccca774`
  (2 LOW); Codex commit `92e9ea7` ff-merged unchanged.
- Install: tag v1.1.37 `8950dd0` on `78c1806`, qualified, pushed; identity manifest `07E530C5...000C`; backup
  `jarvis-backup-20261203-175125.jvbk` RESTORE TEST PASSED; FINAL CHECK PASSED; ONE Apply: **DEPLOY FAILED (D4)**:
  2944 run, 2 failures, both page-speed medians over 2000 ms (2113.7, 2011.3). **INSTALLED NO**; v1.1.36 stayed live.
- A/B right after: the v1.1.36 tag is as slow now (cold mean 1461 / 1356 ms, failed once) as v1.1.37 (1389 / 1346):
  the slowdown is the PC's current state, not v1.1.37 (midday v1.1.36 runs about 650 ms).
UNVERIFIED / HYPOTHESIS: why the PC is slower now (GPU memory nearly full with gpt-oss loaded: HYPOTHESIS); the MCP page
in a real browser; the D1 live proof (not reached).
Open issues: `C:\Jarvis\releases\.staging-v1.1.37` and `C:\Jarvis\scratch\u4-v1.1.37-20261203-175412` left by the failed
deploy (CJ's to remove); audit LOWs (HTTP error after dispatch not counted; outputSchema / annotations not shown);
review LOWs (job object assigned just after start; approved_by has no DB CHECK; long MCP tool lists cut at 1000
characters); v1.1.38 not started (gated on v1.1.37 ACCEPTED); earlier open items unchanged.
Next single action: CJ picks an option in the stop handoff (recommended: approve ONE retry of the same v1.1.37 install
after removing `.staging-v1.1.37`; the next prompt is in the handoff). Owner: CJ.

## December 3 (14:15 EST) — D154 recorded: unattended run of v1.1.37 (R1 MCP client) then v1.1.38 (F2 memory)

D154 (row in the decisions table). CJ, via chat 2026-12-03 13:55 EST: "full send it through steps 1 and 2". Each release gets its own
build, fresh Codex audit and install; v1.1.38 starts only after v1.1.37 is ACCEPTED. Auto-send step 2 comes later.

## December 3 (13:30 EST) — v1.1.36 (D153) BUILT, AUDITED READY (r1), INSTALLED and WORKFLOW ACCEPTED: auto-send step 1, CJ's own address only

Handoffs: `50_HANDOFF/HANDOFF_20261203_v1136_build.md` (Phase 0, Phase A, build, refusal table, review),
`..._v1136_install.md` (install + live proof). Phase A map: `70_LOGS/v1136/v1136_A_send_paths.md`.
CONFIRMED:
- Phase 0: CJ's own real send is in the journal (send card `bc045c5e`, task 262, `cj_gui`, 2026-11-26 02:26 UTC); no test
  card was needed; re-checked before Phase D.
- Phase A: one Gmail send call site existed (`confirm_send`, behind CJ's click); incoming mail can reach draft
  recipients (reply / reply_all / model args) but only behind that click; `_address_of` takes display-name addresses.
- Build (test-first, RED 46/48): permission action `self_send` (exact profile address, CJ switch), `GmailWorkflows.
  self_message` / `send_to_self`, `self_send.py` (settings, argument rules, per-run limit, journal), agent op
  `send_to_me`, inbox-watcher notice email + loop guard, migration 49 (`auto_send`), dashboard list + Settings switch.
  Security-review sub-agent: 0 blockers; LOWs fixed test-first (53 tests). ONE Full suite on a clean clone of `f22fe65`:
  2875 OK (GPU, 0 healthz missed).
- Audit r1 **READY** at `86b7b25` (1 LOW). Codex commit `ebcebde` merged unchanged (`253ad26`).
- Install: tag v1.1.36 `f470568` on `28ceec4`; backup `jarvis-backup-20261203-123435.jvbk` RESTORE TEST PASSED; FINAL
  CHECK PASSED; ONE Apply DEPLOYED (previous v1.1.35), D4 **2875 OK**, healthz 74/75 (the miss inside the switch); step 11
  all rows pass (schema live 49, backup 48), again after the live checks.
- Live proof: a different recipient refused before any Gmail call (0 opens); ONE email to CJ's own address with no click
  (Gmail `1a23d1f515603ac5`, To = the account only, Message-Id `<...@mail.gmail.com>`); inbox-watcher 679 done /
  ok, no loop; settings + fingerprint `a897e410...` unchanged. **WORKFLOW ACCEPTED v1.1.36** (history.json).
UNVERIFIED: a live inbox-watcher notice email for a NEW important mail (tests only; it goes out on the next new notice);
an agent using `send_to_me` live (no agent holds the op).
Open issues: the journal's Message-ID is Jarvis's header, not the one Gmail assigned (Gmail id is right); audit r1 LOW
(per-run limit vs a parallel same-task send, HYPOTHESIS); build known limitations (task-record args hold a planned send
body; the notice body quotes the incoming sender / subject; first connected account; `account_unknown` if the stored
address is cleared by a reconnect until Test Connection); CJ's two optional grant changes still not made;
`70_LOGS/_to_delete/20261202_gmail_scan/` waits for CJ.
Next single action: CJ checks his inbox for "Jarvis auto-send live check (v1.1.36)" and picks the next step (auto-send
step 2: allowlisted recipients with an undo delay). Owner: CJ.

## December 3 (11:15 EST) — D153 recorded: v1.1.36 started (unattended): auto-send step 1, CJ's own address only

D153 (row in the decisions table). The v1.1.35 CJ CHECK is answered: both D152 builder readings approved; the
password-hash console print accepted as a slip, with a new hard line (never select password / hash / token / key
columns, even read-only); if private access is re-enabled, CJ sets a new password first.

## December 2 (23:29 EST) — v1.1.35 (D152) BUILT, AUDITED READY (r2), INSTALLED and WORKFLOW ACCEPTED: sub-agents proven live

Handoffs: `50_HANDOFF/HANDOFF_20261202_v1135_build.md` (Phase A, build, review fixes, fix round 1),
`..._v1135_install.md` (install + live proof). Phase A report: `70_LOGS/v1135/v1135_A_subagents_report.md`.
CONFIRMED:
- Phase A: sub-agents had never run live (0 links / policies / delegations / manage_agents steps). Task 627's 2 local
  answers = `subscription_lanes.admit`'s AI-authored privacy tiers reading public page excerpts (code elimination +
  offline reproduction; which rule: HYPOTHESIS).
- Build (test-first, RED 49/67): research child `research-helper.sub-1` inside research-helper's Deep run (its own live
  use_ai / web_search / web_fetch grants, never wider; inside the run caps; by_child rows; daily AI cap counts children;
  depth 1, 1 child, parent tokens, 240 s, AI share; cancel / pause reach it; F1 trace); route-reason codes
  (`call_log.route_reason`, **migration 48**) + "Why it left"; public-web provenance token (only from
  `cited_research.ask`); unchecked claims shown; Brave dropped. Review sub-agent: 0 blockers, LOWs fixed. Full suite run 2
  at `62fd9f6`: 2814 OK (run 1: 1 comment-word failure).
- Audit r1 NOT READY (`e1ffd56`: public_web from any caller, HIGH) -> fix round 1 `06723f7` -> fresh r2 **READY** at
  `4c91e4a` (3 LOW). Codex commits pushed unchanged.
- Install: tag v1.1.35 `70e7215` on `33a6192`; backup `jarvis-backup-20261202-224316.jvbk` RESTORE TEST PASSED; FINAL CHECK
  PASSED; ONE Apply DEPLOYED (previous v1.1.34), D4 **2822 OK** on the shipped code, healthz 72/72; step 11 all rows pass
  (schema live 48, backup 47), again after the live checks.
- Live proof: task 654 parent spawned the child; its section cites its pages; claims 20 verified / 0 unchecked / 0 removed
  (627: 13 / 0 / 6); 6/6 answers on Claude; child grants = research-helper's three, budgets inside the run; cancel test
  653 stopped the child (0 uses after the cancel); route codes: brain_mode only; Brave gone; settings + fingerprint
  `a897e410...` unchanged; nothing sent. **WORKFLOW ACCEPTED v1.1.35** (history.json).
UNVERIFIED: a live non-null "Why it left"; a live child time-limit stop; the next inbox-watcher run on v1.1.35.
Open issues: audit r2 LOWs (child limit vs a request in flight; revoke vs an admitted call; Desk citations heading);
builder-review LOWs (record-only step ceiling; no separate off switch for the research child); task-627 rule HYPOTHESIS;
a console print of the private-access `password_hash` during step 9 (no file; reported in the install handoff); CJ's two
optional grant changes still not made; `70_LOGS/_to_delete/20261202_gmail_scan/` waits for CJ.
Open assumptions (D152 builder readings, CJ to confirm): the research child needs no manage_agents grant / link / policy;
"children count against the parent's AI budgets" includes research-helper's AI-calls-a-day.
Next single action: CJ reads the install handoff's "Known issues" (the password_hash note) and picks / pastes the next
build (v1.1.36 = auto-send step 1, own address, per D150). Owner: CJ.

## December 2 (20:25 EST) — D152 recorded: v1.1.35 started (unattended): sub-agents proven live, route-reason codes, "unchecked" claims, Brave dropped

D152 (row in the decisions table). CJ's two optional grant changes from the v1.1.34 install handoff are NOT made yet (read only: research-helper use_ai 30/h, 200/day; send-card-check Gmail grant 20 active). Sub-agents have never run live (0 links, 0 policies, 0 delegations). The v1.1.34 tag message wording slip is noted in RELEASES (tag unchanged).

## December 2 (evening) — v1.1.34 INSTALLED and WORKFLOW ACCEPTED (D150 / D151)

Handoff: `50_HANDOFF/HANDOFF_20261202_v1134_install.md` (build: `..._v1134_build.md`, fix round 3 inside).
CONFIRMED:
- D151 option B: `ntfy.ps1` + its test moved to builder-only `70_LOGS/tools/` with an allow rule (`1fda4bf`, RED 24 ->
  GREEN 7); 30_SCRIPTS at the tag = the v1.1.33 tree; no 20_SRC / product-test change. Fresh Codex audit r4 **READY**
  at 1fda4bf (2 LOW), commit `3d45d7b` pushed unchanged.
- Install: tag v1.1.34 `8b05509` on `c0024c9` (qualified, remote-checked, Tests 2755); identity manifest `A45B3406...BFE5`,
  569 files; backup `jarvis-backup-20261202-140523.jvbk` RESTORE TEST PASSED; FINAL CHECK PASSED; ONE Apply: DEPLOYED
  v1.1.34 (previous v1.1.33), D4 Ran 2755 OK (skipped=18) on the Quadro, healthz 69/69 = 200; step 11 all rows pass,
  again after live checks; **WORKFLOW ACCEPTED v1.1.34** (history.json).
- Live: Deep task 627 kept 13/19 claims (task 609: 19/30; 4 claims per section under the 30/h grant); Quick 628 sized to
  the 6 calls left, 4/4 kept (task 554's shape now works); 4 + 2 plan/answer calls on Claude, 2 Deep answers kept local by
  the unchanged privacy check; google cse 20 + yahoo 7 results per query, no dropped engine asked; 5/5 side tabs open by
  direct link (GPU); page failed counts 130 / 1 (24 h) / 6 (7 d) = database; inbox-watcher 630 done/ok, planner on
  Claude; settings, route facts and fingerprint `a897e410...` unchanged; nothing sent.
UNVERIFIED: whether brave recovers by itself; a 45/h Deep run (after CJ's change).
Open issues: brave refused upstream ("too many requests") even with the 3 s gap; the v1.1.34 tag message names v1.1.33
as v1.1.34 in 3 places (wording only, tag not moved); the 2 audit LOWs; unchecked claims still removed (D151: show them
"unchecked" later); `C:\Jarvis\current\70_LOGS\tools\ntfy.ps1` exists on disk in the installed checkout (outside the
manifest, never run); `70_LOGS/_to_delete/20261202_gmail_scan/` waits for CJ.
Open assumption: none new.
Next single action: CJ, optionally, makes the two changes listed in the install handoff ("For CJ after ACCEPTED":
research-helper Use AI 30 -> 45 an hour; revoke send-card-check's Gmail grant id 20), then picks the next build
(v1.1.35 sub-agents proven live, per D150). Owner: CJ.

## December 2 (13:46 EST) — D151 recorded: ONE more v1.1.34 fix round, option B (ntfy.ps1 leaves the release)

D151 (row in the decisions table): move `30_SCRIPTS/ntfy.ps1` to builder-only `70_LOGS/tools/`, add the allow rule,
no 20_SRC / product-test change, then fresh Codex audit r4; READY -> Phase D as D150; NOT READY -> STOP. CJ's answers:
Phase A's 11 public SearXNG requests were fine under D149; unchecked claims to be shown "unchecked" in a future release.

## December 2 (afternoon) — v1.1.34 (D150) BUILT, then STOPPED before install: audit NOT READY after the 2 allowed fix rounds (one builder-helper gap each time); v1.1.33 live and healthy

Handoffs: `50_HANDOFF/HANDOFF_20261202_v1134_build.md`, `..._v1134_stop_audit.md` (resume point + next prompt).
CONFIRMED:
- Phase A (read-only; `70_LOGS/v1134_A_*_report.md`): task 600 = NEW shape (Claude chose a valid `search` for a
  deferred step whose planned check was `has_field subject`; the tool succeeded, the check failed it); task 554 =
  research-helper's use_ai grant 30 per rolling HOUR used by a Deep run minutes earlier; SearXNG: wikipedia never loads
  (needs `general.contact_url`), mojeek / startpage inactive upstream, duckduckgo CAPTCHA-suspended, brave suspended
  after bursts; task 609's 11 removed claims: 6 correctly removed by the checker, 5 never checked (the hourly grant ran
  out; Deep's cap 40 > grant 30); send-card-check paused and the 5 stopped services are intended (rows cited).
- Phase B (test-first, RED logs `v1134_red_1/2/3`): items 1-7 built (`2cbfba7`, `70b3d19`, `2ee1841`, `33bad3b`,
  `0b821a4`), re-pin `1f3ffad`; focused 969 OK; **ONE Full suite at 1f3ffad: Ran 2761, OK (skipped=17), exit 0**, 0/181
  healthz missed.
- Phase C: fresh Codex audits r1 (1f3ffad), r2 (fcbcbaa), r3 (368ba71) all **NOT READY**, each for ONE HIGH in
  `30_SCRIPTS/ntfy.ps1`'s secret filter (JWT; `glpat-`; bare 32-char lower-case hex); same 2 LOWs each time (logged).
  Product items CONFIRMED by every round. Codex commits `8270d35`, `1bf06b7`, `024afd2` pushed unchanged by the builder.
  STOP per D150 (max 2 fix rounds). No tag, no install, C:\Jarvis untouched; live v1.1.33, healthz 200, 0 open alerts.
UNVERIFIED: everything live for v1.1.34 (claims kept vs 19/30, Brave with the 3 s gap, drawer links, failed windows).
Open issues: the ntfy.ps1 blocker (fix = an allow rule, or move the helper out of 30_SCRIPTS); 2 audit LOWs; research-
helper use_ai 30/h means Deep now runs 4 claims per section (45/h would allow 6; CJ-only); wikipedia needs a
non-personal `general.contact_url` (CJ picks); send-card-check's gmail grant 20 still active (agent paused; CJ's call).
Open assumption: querying the live SearXNG (11 public requests) in Phase A is a read-only diagnosis of the installed
engine, not a D149 scratch run.
Next single action: CJ chooses option A (one more fix round with an allow rule) or B (move ntfy.ps1 out of 30_SCRIPTS)
and pastes the next prompt in the stop handoff. Owner: CJ.

## December 2 (~10:20 EST) — D150 recorded: v1.1.34 fix-up release started (unattended)

D150 (row in the decisions table): v1.1.34 = task-600 planner fix, `#drawer=` link readiness, SearXNG engines, research
claims quality, redaction of `HANDOFF_20261115_v1120_s3.md` lines 197-208 (no history rewrite), `30_SCRIPTS/ntfy.ps1`.
Next releases: v1.1.35 sub-agents proven live, v1.1.36 auto-send step 1 (own address). D144-D148 terms carry.

## December 2 (morning, 09:15 EST) — v1.1.33 WORKFLOW ACCEPTED (D147 complete): Claude answered a live Deep research question

Handoff: `50_HANDOFF/HANDOFF_20261202_v1133_deep_proof_accepted.md`.
CONFIRMED:
- D148 cap saved by CJ: research-helper spec version 7 (09:08 EST), `ai_calls_per_day` 200, grant 30/h, 200/day. Before
  the run: 60 ok `use_ai` uses in the rolling 24 h (all from 12-01), 0 in the last hour (`70_LOGS/v1133_deep_precheck.txt`).
- Deep proof: ONE public Research Desk Deep question through the dashboard POST, task 609 done/ok in 131 s; 10 sources,
  14 citations, claims check 19/30 verified; plan / answer calls 6 x `claude` (claude-cli-subscription) ok, 4.3-14.0 s
  model time; support checks 24 x local ollama ok; 0 `bad_response`; no `ai_daily_budget` stop
  (`70_LOGS/v1133_live_8_research_deep.txt`, `v1133_live_calls_3.txt`).
- Step 11 again after the live checks: all rows pass (v1.1.33 / v1.1.32 VERIFIED, manifest + registry = step 6, 269/269,
  0 pyc, schema ok 47, failed_marks [], doctor nothing wrong) (`70_LOGS/v1133_postinstall_state_after_live.txt`).
- `v1133_acceptance.ps1`: **WORKFLOW ACCEPTED v1.1.33** (exit 0; history.json 1 switch + 1 workflow_acceptance; healthz 200).
UNVERIFIED: none new.
Open issues: inbox-watcher task 600 `step_check_failed` (not looked into); tracked `HANDOFF_20261115_v1120_s3.md` lines
197-208 hold real senders / subjects (CJ decides on a history rewrite); `70_LOGS/_to_delete/20261202_gmail_scan/` waits
for CJ; Deep report claims check passes 63% (11 unsupported claims removed); cold `#drawer=` link race; audit LOWs.
Open assumption: D149's scope reading (row D149) awaits CJ's confirmation.
Next single action: CJ picks the next build (D140 / D145 visuals are deferred; no build is queued). Owner: CJ.

## December 2 (morning) — privacy scan DONE (2 live-data copies moved to _to_delete); D148 + D149 recorded; Deep proof STOPPED: the research-helper cap still reads 60 in the engine

Handoff: `50_HANDOFF/HANDOFF_20261202_v1133_privacy_scan_cap_stop.md`. Report: `70_LOGS/v1133_privacy_scan_report.md`.
CONFIRMED:
- Scan of every v1.1.32 / v1.1.33 scratch folder, log and handoff (36,653 files; values never printed): the only mail
  hits are two full copies of `C:\Jarvis\home` (`70_LOGS/v1132_scratch/live_copy`, `.../server_profile/data`: DB with
  ~9,400 subjects / ~8,100 senders each, agent digests). Both MOVED to `70_LOGS/_to_delete/20261202_gmail_scan/`
  (counts and bytes equal; never tracked by git; nothing deleted). No token in any file outside source / test fixtures.
  The profiling helper's own outputs hold no subject, sender or token.
- Outside the asked scope: tracked `50_HANDOFF/HANDOFF_20261115_v1120_s3.md` (on GitHub since `7878e64`) lists about 5
  real senders + subjects (lines 197-208). Reported, not moved: CJ decides.
- 08:04 EST: research-helper active spec is still version 6 (`ai_calls_per_day` 60, saved 2026-12-01 13:22 UTC); no
  version 7, no `agent_changed` row today. Accepted `use_ai` in the last 24 h: 60 (oldest 15:04 UTC, newest 19:28 UTC
  12-01). So a Deep run now stops at `ai_daily_budget`; the Deep proof was NOT run.
UNVERIFIED: the Deep-research proof (fourth D147 item); v1.1.33 acceptance.
Open issues: inbox-watcher task 600 (06:30 EST) refused `step_check_failed` (not looked into); the v1.1.20 handoff
above; carried items from December 1.
Next single action: CJ opens the research-helper agent -> Limits, sets "AI calls a day" to 200 and clicks that
panel's Save (a save makes version 7). Then the builder confirms it and runs the Deep proof. Owner: CJ.

## December 1 (evening) — v1.1.33 (D147, Claude lanes fixed) INSTALLED and healthy; Claude answers live; ACCEPTANCE PENDING the Deep-research proof

Handoffs: `50_HANDOFF/HANDOFF_20261201_v1133_build.md`, `..._v1133_install.md` (exact resume point).
CONFIRMED:
- Cause of the live `bad_response`: the caller's cancel check ran on the outbound worker thread against a thread-bound
  SQLite connection. Fix (`b831348`, re-pin `9da10df`): `outbound.bounded` asks the check on the caller's thread; the
  worker reads a thread-safe flag; a raising check is not a cancel. Test-first (RED: the exact ProgrammingError), Full
  suite Ran 2725 OK, fresh Codex audit READY (`AUDIT_20261201_v1133_r1.md`, 2 LOW; Codex commit `c80a6e4` pushed unchanged).
- Tag `v1.1.33` (`cb1a5f7` on `cc6aff0`); backup `jarvis-backup-20261201-152714.jvbk` RESTORE TEST PASSED; FINAL CHECK
  PASSED; ONE Apply DEPLOYED, D4 2725 OK, healthz 68/69 (1 miss at the switch restart); step 11 all rows pass.
- D147 live proof: chat answered by Claude (3.85 s, no fallback); inbox-watcher task 576 and scheduled run 577 done/ok with
  every planner call answered by Claude (3.9-6.2 s); 0 bad_response since the install; settings unchanged.
UNVERIFIED: the Deep-research proof (fourth D147 item).
Open issues: research-helper `ai_calls_per_day` 60 per rolling 24 h is used up by today's scorecard runs (CJ-only cap);
cold `#drawer=` link race; audit LOWs (v1.1.32: 4; v1.1.33: 2); SearXNG engines; voice not set up.
Next single action: after ~14:30 EST 2026-12-02, builder runs ONE Research Desk Deep question, confirms Claude answered,
step 11 again, records v1.1.33 acceptance (resume point in the install handoff). Owner: builder.

## December 1 (afternoon) — D146 run COMPLETE: v1.1.32 (speed fix) INSTALLED and WORKFLOW ACCEPTED; D147 (v1.1.33) next

Handoffs: `50_HANDOFF/HANDOFF_20261201_v1132_build.md`, `..._v1132_stop_before_install.md`, `..._v1132_install.md`.
CONFIRMED:
- D146 recorded (`0afd1ad`), D147 recorded (`9a877a5`).
- Phase A (`70_LOGS/v1132_speed_before.md`): cold agent pages 22-30 s to first view; cause: every GET opened the store with
  `PRAGMA integrity_check` (~0.63 s, serialized) + migrate's write lock. Phase B (`v1132_scorecard_before.md`): 84 WORKS,
  4 PARTLY, 6 BROKEN (incl. the Claude lane: cancel check on the outbound thread reads a thread-bound SQLite connection ->
  `bad_response`; scratch repro), 8 CJ CHECK, 12 NOT BUILT.
- Phase C: C1-C5 test-first (RED on 0afd1ad / 1638270), re-pin `8b5da3c`; Full run 1: 1 real failure -> C5; **Full run 2:
  Ran 2722 OK**. Phase D: fresh Codex audit **READY** at `8b5da3c` (`AUDIT_20261201_v1132_r1.md`, 4 LOW; Codex commit
  `ec1845e` pushed unchanged). Usage-limit stop and resume (stop handoff).
- Phase E: tag `v1.1.32` (`960ed6d` on `151812b`); backup `jarvis-backup-20261201-131656.jvbk` RESTORE TEST PASSED; FINAL
  CHECK PASSED; ONE Apply DEPLOYED, D4 2722 OK, healthz 69/69; step 11 all pass (twice); **WORKFLOW ACCEPTED v1.1.32**.
- Phase F: live inbox-watcher page cold first view 29.6 s -> 0.9 s, loaded 47.9 -> 1.9 s; warm pages tens-hundreds of
  ms; chat "working on it" 2.8 -> 0.1 s, replies 9-12 -> 4-8 s (`v1132_speed_before_after_pages.md`, `v1132_chat_after.json`).
  Scorecard after (`v1132_scorecard_after.md`): **no regression**; 85 WORKS.
UNVERIFIED: none new beyond the findings below.
Open issues: the Claude lane (D147); cold `#drawer=` link race (pre-existing; side tab never fetches its data); cold agent
first view ~0.9 s / loaded ~1.9 s on live (thin margin); Gmail-backed tabs wait on live Gmail (3-6 s); 4 audit LOWs;
research-helper caps (Deep can exhaust 30/hour, 60/day); SearXNG duckduckgo / brave / mojeek / startpage / wikipedia;
voice not set up; sub-agents never run live.
Open assumptions (builder's readings, for CJ): the integrity check is kept but no longer per open (first open per process,
a replaced file, every 30 min; structure check after a checkpoint); the Phase A profiling deviation (a scratch helper read
Gmail read-only with the stored sign-in before network was blocked in all threads) is recorded, nothing sent or changed.
Next single action: builder starts v1.1.33 under D147 (Claude-lane fix test-first + small safe BROKEN items). Owner: builder.

## November 30 (evening) — D145 run COMPLETE: v1.1.30 and v1.1.31 INSTALLED and ACCEPTED; v1.1.31 (Claude-first brain) live; Claude cap 0 until CJ sets it

Handoffs: `50_HANDOFF/HANDOFF_20261130_v1130_build.md`, `..._v1130_install.md`, `..._v1131_build.md`, `..._v1131_install.md`.
CONFIRMED:
- D145 recorded first (`7222aed`). v1.1.29 skipped (tag kept, never moved).
- v1.1.30 (A-C): the v1.1.29 D4 failure was TEST timing (the overlay probe judged open/closed by paint progress under
  virtual time; Windows animations are off on this PC, so Edge reported reduced motion); fixed in the test (waits on the
  page's real state, both motion modes forced), alone 10/10, 2 Full runs OK, D4 OK. Planner op-check (tasks 325/346/396
  shape). Audit READY (`AUDIT_20261130_v1130.md`, 1 LOW). Tag `v1.1.30` (c206f65 on 7fe9369); ONE Apply DEPLOYED, D4 2667
  OK; step 11 + live checks pass; WORKFLOW ACCEPTED.
- v1.1.31 (D-F): mail to the Claude subscription lane or local only (every other provider refuses it); brain mode / agent
  model `claude_first`; spam judge local; private entry paths on the D143 lanes (Desk accepts private questions); per-call
  timing + effective chain per job. Test-first (RED 20/30, GREEN 30/30); Full suite Ran 2697 OK; audit READY first round
  (`AUDIT_20261130_v1131.md`, 1 LOW). Tag `v1.1.31` (c24191d on f224209); ONE Apply DEPLOYED, D4 2697 OK; step 11 passes
  (again after live checks); cap-0 fallback chain proved; runs 522 / 523 done/ok with no attempt off local / Claude;
  WORKFLOW ACCEPTED. Live now: v1.1.31, healthz 200, failed_marks [], failed 128, 0 open alerts.
- Codex audits ran builder-launched with `--sandbox workspace-write` (gpt-6-sol, medium); Codex committed each audit in a
  local clone (18ba372, dedfb59) and the builder pushed them unchanged (blob-checked).
UNVERIFIED: a real `claude -p` call on CJ's subscription (cap 0, CJ-only); the Deep-research comparison with v1.1.29 local
results (needs the cap); the op-check's effect over days of runs.
Open issues: audit LOWs (v1.1.30: mixed invalid-op/unreadable reply reason; v1.1.31: timing row blank when every provider
fails) — logged, not fixed; HYPOTHESIS UI race in `showPanel` (never observed); research quality (public Quick 507 kept 0
claims; private Quick 508 could not search: its generic queries were refused, fail closed); the 900 px overlay test still
takes motion from Windows; carried: support-check strictness, Ollama update, the 4 legacy-row scrub.
Open assumptions (builder's readings, for CJ): `"args": null` stays a valid gmail plan step (op checked at the step); the
Claude lane's only privacy rule for mail is an accidental secret; free cloud may still serve sensitive non-mail work where
a lane lists it (existing ALLOWED_KINDS; the shipped chat / agents lanes do not list Groq); `claude_first` is not a forced
mode (no alert on fallback); the cap-0 proof used a scratch data root with `claude_first` set there only.
Next single action: CJ makes the Settings clicks in `50_HANDOFF/HANDOFF_20261130_v1131_build.md` (first: AI brain ->
Advanced settings -> Claude's daily limit 100 -> Save). Owner: CJ. Then v1.1.32 (visuals, D142) when CJ starts it.

## November 30 (night) — UNATTENDED run (D144) STOPPED at the v1.1.29 install's D4 (one intermittent browser test); v1.1.28 live and healthy; v1.1.30 not started

Handoff: `50_HANDOFF/HANDOFF_20261130_v1129_install_stop.md`.
CONFIRMED:
- Phase A done (`0218c88`, Full run 2 Ran 2655 OK). Phase B: Codex audit **READY** at `0218c88`, no finding
  (`60_AUDIT/AUDIT_20261130_v1129_r3.md`; Codex committed `47c0da7` in its local clone, builder pushed it unchanged).
- Phase C: tag `v1.1.29` object `c4614c2` on docs-only `e44f208` (qualified before push, remote-checked); release docs
  (no migration: code-only rollback, schema 47); backup `jarvis-backup-20261130-001706.jvbk` RESTORE TEST PASSED; FINAL
  CHECK PASSED; ONE Apply 00:20-00:48 EST: **DEPLOY FAILED (D4 tests)**: Ran 2655, 1 failure =
  `test_v1128_overlays_browser` 1280 px ("glass toast opens" timeout); INSTALLED NO, STARTED NO. healthz 59/59 = 200.
- v1.1.28 never stopped: current v1.1.28, healthz 200, failed_marks [], failed tasks 128, 0 open alerts. Left untouched:
  `C:\Jarvis\releases\.staging-v1.1.29`, `C:\Jarvis\scratch\u4-v1.1.29-20261130-002036`.
- The same overlay test failed in two full runs (r4 run 1: `#scrim` left after close; D4: glass toast timeout) and 1 of 3
  alone: a FINDING under CJ's rule (probe timing-fragile; HYPOTHESIS for the scrim: 240 ms close timer vs 200 ms fade).
- Phase G (read-only): 128 failed tasks, 125 before the v1.1.28 install (defects fixed in v1.1.27 / v1.1.28); since
  v1.1.28 3 of 206 tasks failed: inbox-watcher 325, 346, 396 = the local planner wrote a `gmail` step with no op,
  refused `bad_op`, `step_check_failed` (fix plan in the stop handoff: plan validation refuses it, or a fixed workflow).
UNVERIFIED: whether the real UI ever shows the wrong state; v1.1.29 on the installed engine.
Open (CJ decides): option 1 = fix the overlay probe test-first and ship v1.1.29's changes + the fix as v1.1.30 (the
Claude-main-brain build moves to v1.1.31); option 2 = approve once: remove only `.staging-v1.1.29` + one more Apply of
v1.1.29. D144's v1.1.30 scope and its "CJ to confirm" item (Claude lane for model-written private questions and the
Desk) wait.
Next single action: CJ chooses option 1 or 2 (one line in chat). Owner: CJ.

## November 29 (night) — UNATTENDED run (D144) in progress: Phase A (v1.1.29 r4) DONE; code 0218c88; Full suite CLEAN (run 2: 2655 OK); Codex re-audit next; v1.1.28 live

Handoff: `50_HANDOFF/HANDOFF_20261129_v1129_r4.md` (supersedes r3's audited HEAD). Audited HEAD **`0218c88`** (scope
`03c033e..0218c88`: `ae76c43` the fix + tests, `0218c88` the re-pin). D144 recorded first (`fab6662`).
CONFIRMED:
- Resolves `AUDIT_20261129_v1129_r2.md` HIGH under D144's provenance rule: `query_privacy.private_url` checks a fetch
  URL in full, hostname included, unless its exact host is a host of the run's own search results; used by
  `fetch_public_url` (before anything), every `web_fetch` hop (before the request) and the fixed workflow's result
  filter. Public runs unchanged.
- RED: 17 new tests on `fab6662`: 4 failures (the private hostname / redirect target was requested) + 6 errors (missing
  functions). GREEN 17 + r3's 23 = 40 OK. Focused 62 modules: Ran 944, 22 failures = stale pin only; 95 OK after re-pin.
- Full run 1 (clean clone `0218c88`): Ran 2655, 2 browser failures (v1.1.28 UI untouched). CJ's rule: alone 3x: perf
  3/3 OK, overlay 2/3 (pre-existing `#scrim` race, also in r2's 900 px log). Full run 2: **Ran 2655, OK (skipped=17),
  exit 0**; 48 Edge runs Quadro D3D11, 0 fallback; 0/158 healthz missed. Live health before = after (128 failed, 0 alerts).
UNVERIFIED: the rule on the installed engine (install follows in this run after a READY audit); real web hosts.
Open (CJ): the intermittent overlay scrim race (LOW, not fixed); everything carried from r3 below.
Next single action: the builder launches the Codex re-audit of `0218c88` (D144, `--sandbox workspace-write`). Owner:
builder, then Codex.

## November 29 (evening) — v1.1.29 r3 DONE (D143): private research ROUTED, not blocked; code 03c033e; Full suite CLEAN (2638 OK); Codex re-audit next; v1.1.28 live

Handoff: `50_HANDOFF/HANDOFF_20261129_v1129_r3.md` (supersedes r2's audited HEAD). Audited HEAD **`03c033e`** (scope
`4f622d3..03c033e`: `8b58466` the fix, `03c033e` the re-pin). No install, no tag. D143 recorded first (`52539e8`).
CONFIRMED:
- Resolves `AUDIT_20261129_v1129.md` HIGH by routing (D143): ONE choke point `cited_research.guard`, called by
  `agents.run` before any model call on every entry path (Agents task_create, schedule, chat card, retry, resumed
  checkpoint, sub-agent child, delegation) and by `execute` on a direct replay; existing rules classify (no model).
  Private -> every model call of the run is restricted in `wrapper.call` (`private_route`) to Claude subscription ->
  Groq -> local (runtime role chain skipped; mail / secret / model-drafted question -> local only); the question is
  never searched; plan asks for generic public queries; every query and fetch URL passes `query_privacy.private_run`;
  route record `research:route:<task>` (codes only); no question text in action log / call log / record. Public:
  unchanged (tested).
- RED: the final 23 tests on a clean clone of `52539e8`: 21 fail/error (private question reached rt-gemini, Cerebras,
  OpenRouter; contact name searched; address URL fetched). GREEN 23 OK.
- Focused 102 modules: Ran 1603, 22 failures = stale registry pin only; after re-pin (8 sha256) the 8 modules: 95 OK.
- ONE Full suite, clean clone of `03c033e`: **Ran 2638, OK (skipped=17), exit 0**, 1926 s; 48 Edge runs on the Quadro
  (D3D11), 0 fallback; recorder 169 samples, peak CPU 52.7 %, heartbeat 18.0 s, 0/169 healthz missed.
- Live read-only only: health before = after the suite (healthz 200, failed_marks [], failed 128, 0 open alerts);
  live research-helper `model local`, Claude and Codex lane caps 0.
UNVERIFIED: D143 on the installed engine (needs a READY re-audit + CJ's go); a real Claude-subscription or Groq call
with private content (none made: $0, caps 0); how well the existing heuristic catches real private questions.
Open (CJ decides): Research Desk still refuses a question with a personal detail at start (entry check kept, D143);
live research-helper is local-only by its own `model local` setting (private research would use Claude/Groq only if
CJ sets `auto` and a Claude cap); support-check strictness (audit LOW, unchanged); a local-model privacy classifier
(allowed by D143, not built); 3 live inbox-watcher `step_check_failed` failures on 2026-11-27/28 (tasks 325, 346, 396,
v1.1.28 code; observed read-only, not investigated); carried: D142 = v1.1.30 (Claude main brain, mail to Claude lane),
Claude lane cap (v1.1.30), Ollama update, D133, confirms, the 4 legacy-row scrub.
Open assumptions (D143 builder's readings, in the D143 row): (a) agent model / brain mode only narrow the private chain;
(b) private chain = the D143 providers in the lane's own chain; (c) chat-card / delegated questions and mail-holding
runs stay local; (d) secretscan secret -> local; card/SSN numbers are private content (may reach Claude/Groq, never
searched); (e) Desk entry check kept; (f) refused, not rewritten; (g) route record kept, not pruned.
Next single action: Codex re-audits v1.1.29 at `03c033e` (CJ starts it with the prompt in this session's reply).
Owner: CJ, then Codex.

## November 26 (afternoon) — v1.1.29 FIX ROUND DONE (D141; D142 recorded only); code 4f622d3; Full suite CLEAN (2615 OK); Codex audit next; v1.1.28 live

Handoff: `50_HANDOFF/HANDOFF_20261126_v1129_r2.md` (supersedes the audited HEAD of the build handoff). Audited HEAD
**`4f622d3`**. No install, no tag. D141 and D142 recorded first (`67c8948`).
CONFIRMED (each test-first, RED logs `70_LOGS/v1129b_red_*`):
- (1) Freshness: research prompts carry today's date; answer prefers the newest dated and official / primary sources,
  states the newest with its date and may add a `conflict` claim quoting the older source; excerpts name their address.
- (2) Support check: ONE local yes/no AI call per claim after the quote check ("Does this quote, from this page, support
  this exact claim (same subject/product)?"); no -> "quote does not support claim", cannot run -> "support could not be
  checked"; both removed and listed; checks count against the run AI cap (Quick 3 -> 12, Deep 8 -> 40); Desk shows them.
- (3) `--on-failed` token: white label on the light-theme red fill (rail counter, sphere failed badge, critical alert
  badge); contrast recheck 0 failing (light 4.62:1, was 3.87:1); Edge computed colours pass in both themes.
- (4) A retry of the same queued task is not a new run (`agent_run_tasks:<agent>`, 7 days); runaway backstop and the
  6-attempt limit still apply; test: a day of hourly inbox-watcher runs, each retried once = 24 runs, 0 refused.
- Found on the way, test-first: (5) a malformed gpt-oss plan / claims reply keeps its well-formed objects (live run 1:
  Deep (b) had no sub-queries); (6) pre-existing v1.1.28 overlay-test defect (banner reopened with the same text; passed
  only when a 30 s refresh landed in the wait; failed on `a60df1b` too): one text per opening + a dismissed-text check.
- Focused 43 modules: 891 run, 2 failures = the registry pin (expected) + (6); re-pin `4f622d3` (8 sha256 only).
- ONE Full suite, clean clone of `4f622d3`: **Ran 2615, OK (skipped=17), exit 0**; 48 Edge runs on the Quadro RTX 5000
  (D3D11), 0 fallback; recorder 199 samples, peak CPU 35.9 %, heartbeat 18.5 s, 0/199 healthz missed.
- Live proof (repo code, scratch DB, live SearXNG + gpt-oss:20b, public questions): (a) now **0.40.18, Nov 24 2026**
  (stale v0.40.5 page in its excerpts); (b) 16 claims, 12 verified, 1 + 3 removed, correct (30 days); (c) 20, 8, 6 + 6,
  one false claim removed by the support check. Replay of the v1.1.29 inputs: (c)'s misattributed [14] **removed**;
  (a)'s old excerpts answer 0.40.18 3/3. Total 38 claims, 21 verified (55.3 %, was 85.7 %), re-check 16/16.
- Live engine read-only only: health after the proof and after the suite = before (healthz 200, failed_marks [],
  failed 125, 0 open alerts, 0 pyc).
UNVERIFIED: v1.1.29 on the installed engine (needs a READY audit + CJ's go); item 4 over a live day; the support check's
error rate beyond 3 questions + replay; the conflict note in a live run; the white counters on CJ's screen.
Open (CJ decides): the support check's strictness (fewer, safer claims); gpt-oss never sets the `conflict` flag (notes
the older source in text, 2/3); a Deep run uses about 20-40 AI calls vs the live research-helper's 60/day; D142 = the
v1.1.30 scope (Claude subscription lane may get mail; Claude main brain, local gpt-oss fallback; spam judge local),
visual follow-up -> v1.1.31; carried: Ollama update, D133, confirms for Don't send / Approve-Reject / Accept-Decline /
Pause every agent, the 4 legacy-row scrub. Live inbox-watcher counter 28/28 (v1.1.28 code; refused `cap` until the UTC
day turns; nothing changed live).
Open assumptions (D141 builder's readings): support check forced local; a check that cannot run removes the claim;
"today" = the PC's local date; the run marker kept 7 days.
Next single action: Codex audits v1.1.29 at `4f622d3` (CJ starts it). Owner: CJ, then Codex.

## November 26 (midday) — v1.1.29 BUILD DONE (D140): Functional Jarvis Section 2 (research with real citations) + fixes A-D; code 63b1bbc; Full suite CLEAN (2585 OK); Codex audit next; v1.1.28 live

Handoff: `50_HANDOFF/HANDOFF_20261126_v1129_build.md`. Audited HEAD `63b1bbc`. No install, no tag. D140 recorded first.
CONFIRMED:
- Audit before building: `10_DOCS/AUDIT_research_before_v1129.md` (`5d3038c`): Research Desk saved snippets only (no AI,
  no page read); research-helper was planner-driven with a URL-only check.
- Section 2 (test-first): `cited_research.py`, the research-helper's fixed workflow: AI sub-queries -> agent
  web_search (origin agent; a refused query is never sent or stored) -> web_fetch of exact results -> chunks -> excerpts
  -> claims with one quoted passage each -> code finds every quote on its page; failures = "unsupported", removed and
  listed. Quick 3 searches / 4 pages / 3 AI calls; Deep 5 / 10 / 8 with sections; clean stop at caps; cancel before
  every step. Saved reports carry citations, fetch time per source, the AI that answered and the check counts.
  Research Desk: Quick / Deep buttons, progress, Cancel, cited report view.
- Fix A: status tags Inter 600 uppercase 14.5 px, same tokens, no Stencil < 20 px; contrast recheck: every tag pair
  passes, 2 PRE-EXISTING light-theme fails (counter / critical badge 3.87:1), colours not changed.
- Fix B: a retried agent task alerts only when it finally fails (wrapper.defer_forced_alerts + agent_work._final_alert);
  every failure stays in history; other callers unchanged.
- Fix C: Ollama 0.40.16 installed, 0.40.18 latest stable; no release note claims a fix for the harmony "no reverse
  mapping" 500s (`10_DOCS/OLLAMA_500_REPORT_v1129.md`); nothing installed.
- Fix D: Manrope @font-face removed (audit LOW).
- ONE Full suite (clean clone of `63b1bbc`): Ran 2585, OK (skipped=17), exit 0; Quadro D3D11, 0 fallback; 0/146 healthz missed.
- Live proof after the suite (repo code on the live SearXNG + live gpt-oss:20b, scratch DB, public questions): 49 claims,
  42 verified (85.7 %), 7 unsupported (removed; one was false), independent re-check 35/35 citations on their pages.
  (a) Quick Ollama: 2/2 verified but OUT OF DATE (model picked a stale page; no date in the prompt). (b) Deep Gmail
  spam retention: 19/22, correct. (c) Deep SearXNG vs Brave: 21/25, one misattributed claim.
- Live engine read-only only: health after = before (healthz 200, failed_marks [], failed 125, 0 open alerts).
UNVERIFIED: v1.1.29 on the installed engine (needs a READY audit + CJ's go); fix B on a real live 500; the Desk on CJ's
screen; factual accuracy beyond 3 questions.
Open (CJ decides): today's date + newest/official-source rule in the answer prompt (fixes (a); not built: code after the
clean suite); the light-theme counter contrast; inbox-watcher hits its own 24 runs/day cap (counter 28; retries count as
runs; refused 10:30 and 11:30 EST, read-only observation); Ollama update (no fix claimed); D133 routing; confirms for
Don't send / Approve-Reject / Accept-Decline / Pause every agent; the 4 legacy-row scrub.
Next single action: Codex audits v1.1.29 at `63b1bbc` (CJ starts it). Owner: CJ, then Codex.

## November 26 — v1.1.28 INSTALLED, healthy, workflow ACCEPTED (D138, D139); schema 47; brand UI live; planner runs clean on live mail

Handoff: `50_HANDOFF/HANDOFF_20261126_v1128_install.md`. D138 recorded first (`daa6d9a`).
CONFIRMED:
- READY gate: `audit_facts(AUDIT_20261126_v1128.md)` = READY / `7a2aa9a` (the audit header has a stray 41st hex
  character; the parser reads the first 40 = the real commit); no code commit after it. Tag `v1.1.28` object `e8ea9a8`
  on docs-only `7c425c0`, qualified before push, remote-checked. Rollback target v1.1.27 / `20124de` VERIFIED (not used).
- Release docs from the v1.1.27 set: both preflight tree pins changed (seven new `v1128_*` scripts in 30_SCRIPTS, no
  install/recovery tool changed); P-10 rewritten: schema 47 means a rollback restores the pre-install DB and ends paused.
- Backup `jarvis-backup-20261126-065105.jvbk` AUTO test-restore PASSED (ok 46, 193 hashes), self-test 7/7. STEP10 FINAL
  CHECK PASSED. ONE Apply 06:54-07:20 EST: DEPLOYED v1.1.28, INSTALLED/STARTED/HEALTHY YES, exit 4; D4 Ran 2547 OK
  (skipped=18), Quadro D3D11, 0 fallback. healthz poll 55/56 200 (the miss = the restart, 07:20:10); recorder 0/149.
- Step 11 all rows pass, again after the live checks (manifest `F54EDD15` = step 6; 268/268 files; 0 pyc; gates 0;
  live schema ok 47, matched backup ok 46).
- Live: v1.1.28; healthz 200; doctor nothing wrong; Gmail test passed; brand fonts load from 127.0.0.1 only (100 requests,
  0 external); 6/6 icons = v1.1.28 files, tray restarted with the new jarvis.ico; Settings -> Appearance shows Sphere |
  Drabsnarg D (throwaway profile; CJ's own value not touched); send cards render, nothing sent; spam-move switch ON and
  schedules + grants unchanged (fingerprint `5da86aaa`).
- Runs on v1.1.28 code: spam-filter task 276 done/ok (25 classified, 0 unjudged, nothing moved; local gpt-oss:20b 24/24,
  Groq capped; 0 blank; queue_wait_ms 0/7.5/16). inbox-watcher task 275 done/ok on attempt 3 (0 blank answers, 0
  no_answer_twice; queue_wait_ms 0/0/0); attempts 1-2 failed `all_failed` = Ollama HTTP 500 (gpt-oss output parser) on
  the plan call; alert 43 emailed 07:30:14 EST, closed. Failed tasks 125 before = 125 after.
- `jarvis_release.py acceptance` -> WORKFLOW ACCEPTED v1.1.28 (history.json 12:43:11 UTC).
UNVERIFIED: the blank-answer fix over a day of inbox-watcher runs (one run so far); whether low reasoning changes the
Ollama 500 rate (pre-existing: 4 all_failed + 18 empty_thinking in the 24 h before); the brand and tray icon in CJ's own
window; the D's GPU cost on a quiet PC; a 47 -> 46 rollback (never drilled).
Open (CJ decides): D133 routing (Groq capped); confirms for Don't send / Approve-Reject / Accept-Decline / Pause every agent;
the 4 legacy-row scrub; Manrope cleanup (audit LOW); the centerpiece choice. New %TEMP% tools clones (aecc4d3ac254,
2280833c3bbf, cec6fda63c79) and the installer's u4-v1.1.28 scratch folder left; `.staging-v1.1.23` and u4-v1.1.23 untouched.
Nothing left running (Apply, poller, recorder, monitor, waiter exited).
Next single action: CJ opens the Jarvis window and looks at the new brand and tray icon (and switches the centerpiece
himself if he wants the D). Owner: CJ.

## November 26 — v1.1.28 BUILD DONE (D137): UI cleanup + Drabsnarg brand + readability; planner/inbox-watcher blank-answer fix; code 7a2aa9a; Full suite CLEAN (2547 OK); Codex audit next; v1.1.27 live

Handoff: `50_HANDOFF/HANDOFF_20261126_v1128_build.md`. Audited HEAD `7a2aa9a`. No install, no tag. D137 recorded first.
CJ (chat, 2026-11-25): `move_spam` ON for spam-filter, every 30 min (~21:30 EST); live send-card test passed (~21:26 EST).
CONFIRMED:
- Part B (test-first, red on `3341330`): every planner call asks gpt-oss for `reasoning="low"`; one retry on a blank
  answer (stop / budget / grant checked again; refusals and caps not retried); then `no_answer_twice`, no tool runs.
  Planning eval on live gpt-oss:20b (public prompts): default 11/20 valid, 5 blank; low 15/20 valid, 0 blank (max 292
  of 1024 tokens). `call_log.queue_wait_ms` (migration 47) + `trace.queue_wait`; live rolling samples: agents 0/0/16 ms,
  chat 0/0/3,453 ms (min/median/max).
- Part A: overlays 23/23 (red on `6f3c60f`: 19/23), confirm cards cancel on X / Esc / outside (send card, spam-move
  switch, Gmail undo), send cards self-refresh, CJ's 5 bugs fixed, brand tokens, fonts with OFL, marks, contrast AA
  0 failing, layout probe 0 issues at 900-2560, centerpiece Sphere | Drabsnarg D (A109 self-test passes in D mode;
  frames and draw calls equal to the sphere). Inventory `10_DOCS/UI_INVENTORY_v1128.md`; screens
  `70_LOGS/v1128_ui/compare.html` (51 before, 58 after).
- Focused run 1 found 3 real regressions of this build (Calendar preview, Large text, rail hit size), fixed `893aa71`;
  focused run 2: 785 OK. Re-pin `7a2aa9a` (8 sha256). ONE Full suite (clean clone of `7a2aa9a`): Ran 2547, OK
  (skipped=17), exit 0; Quadro D3D11, 0 fallback; recorder 0/145 missed healthz, heartbeat worst 16.8 s.
- Live after (read-only): healthz 200, no failed mark active; failed agent tasks 124 -> 125 (task 264, inbox-watcher
  `empty_thinking`, 21:58 EST, after the eval ended): the v1.1.27 bug Part B fixes. Spam-filter runs done/ok.
UNVERIFIED: both parts on the live install (needs a READY audit and CJ's go); the D's GPU cost on a quiet PC.
Open (CJ decides): confirms for Don't send / Approve-Reject / Accept-Decline / Pause every agent (not in D137); D133
routing; the 4 legacy-row scrub; removing unreferenced Manrope and the old icon.svg.
Next single action: Codex audits v1.1.28 at `7a2aa9a` (CJ starts it). Owner: CJ, then Codex.

## November 25 — v1.1.27 INSTALLED, healthy, workflow ACCEPTED (D134, D135); v1.1.26 ACCEPTED (D136); spam filter clean on live mail

Handoff: `50_HANDOFF/HANDOFF_20261125_v1127_install.md`. D134 recorded first (`beb195b`).
CONFIRMED:
- READY gate: `audit_facts(AUDIT_20261125_v1127.md)` = READY / `384cdd4`; no code commit after it. Tag `v1.1.27` object
  `8b5e87d` on docs-only `20124de`, qualified before push, remote-checked. Rollback target v1.1.26 / `23b42dc` VERIFIED (not used).
- Backup `jarvis-backup-20261125-131149.jvbk` AUTO test-restore PASSED (ok 46), self-test 7/7. STEP10 FINAL CHECK PASSED.
  ONE Apply 13:14-13:52 EST: DEPLOYED v1.1.27, INSTALLED/STARTED/HEALTHY YES, exit 4; D4 Ran 2522 OK (skipped=18).
  healthz poll 80/80 200; recorder 0/188 missed, beat 35.6 s, peak CPU 38.4 %.
- Step 11 all rows pass, again after the live checks (manifest `48F57ECC` = step 6; 256/256 files; 0 pyc; gates 0).
- Live: version v1.1.27; healthz 200; doctor nothing wrong; Gmail test passed; spam-move switch OFF with the 30-day
  text (not changed); send card API renders 1 card (expired), nothing sent.
- Spam filter on live mail: scheduled tasks 248 (14:30) and 250 (15:30) done/ok; 25 messages each; flagged (labelled
  only) 2 and 1; 0 could not be judged; no tool_error / incomplete_spam_judgement. Judge: Groq `refused_cap` on every
  call, local gpt-oss:20b answered 25/25 and 23/23; 0 empty answers, 0 retries. Failed tasks 124 before = 124 after.
- `jarvis_release.py acceptance` -> WORKFLOW ACCEPTED v1.1.27 (history.json 20:33:32 UTC). D136: v1.1.26 ACCEPTED by
  CJ's rule (its open item was the spam-filter run); the clean runs ran on v1.1.27 code; no history.json entry (the
  tool records acceptance for the current release only; not worked around).
UNVERIFIED: the spam / not_spam / unsure split (the code stores no per-message verdict); why run 2 made 23 judge calls
for 25 messages (HYPOTHESIS: two decided without AI); the send card on screen and CJ's send click.
Open (CJ decides): D133 routing (Groq capped all day; hosted disclosure when not capped); planner low reasoning
(inbox-watcher empty_thinking); the 4 legacy-row scrub; the spam-move switch; the UI pass (v1.1.28). 62 tools clones in
%TEMP%; `.staging-v1.1.23` and u4 scratch folders untouched.
Nothing left running (Apply, poller, recorder, watchers exited).
Next single action: CJ reads the install handoff and decides the next build's scope. Owner: CJ.

## November 24 (afternoon) — v1.1.27 round b DONE (D132): judge fail-safe + gpt-oss low reasoning; code 384cdd4; Full run b2 CLEAN (2522 OK); Codex audit next; D133 routing PROPOSED

Handoff (updated): `50_HANDOFF/HANDOFF_20261124_v1127_build.md`. Audited HEAD `384cdd4` (supersedes `9c0b61a`). No install, no tag.
CONFIRMED:
- Part 1: a message the spam judge cannot answer is "unsure": never flagged (not even by blocklist), never labelled,
  moved or counted by the breaker; the run continues; the report says "N message(s) could not be judged". A stop still stops.
- Part 2 (live gpt-oss:20b, NON-mail prompts): gpt-oss ignores `think:false` (thinking in 100 % of replies); reasoning
  that reaches num_predict gives an empty answer (budget 256: 8/40 empty with think:false, 0/40 with think:"low");
  low reasoning max 102 tokens. Fix: the judge asks for `reasoning="low"` (sent to gpt-oss only), 1024 tokens, one
  retry on an empty answer. Alert 18 = `brain_forced_failed` 11-22 06:30:34 EST from a planner call to gpt-oss:20b
  (think false, num_predict 1024) answering empty: same cause, planner NOT changed (CJ decides).
- Missed health check 10:11 (round a suite): no test traffic 10:09:50-10:11:49, no engine activity; cause UNVERIFIED
  (HYPOTHESIS: brief machine contention; Defender busy, GPU memory ~95 %). Run b2: 0/130 missed.
- Full run b1 (`76dd665`): 1 failure, a d118 restart test built on the old "no answer fails the run" behavior (3/3
  alone); fixture updated (`384cdd4`, test only). Full run b2 (`384cdd4`): Ran 2522, OK (skipped=17), exit 0; Edge
  on the Quadro (D3D11). Live after: healthy; failed tasks 109 (206, 208 = the same live judge failure, v1.1.26 code).
- Part 3: `10_DOCS/PROPOSAL_brain_routing_v1.md` (D133, PROPOSED NOT APPROVED). It records that the judge already sends
  sender, subject and a 200-character snippet to Groq whenever Groq is not capped.
UNVERIFIED: both fixes on live mail (need install); the live ~17 % empty rate at 512 was not reproduced with non-mail prompts.
Open (CJ decides): the proposal's questions (mail privacy rank, providers, chat, deferral); low reasoning for the planner;
the 4 legacy-row scrub; the spam-move switch; the UI pass (v1.1.28).
Next single action: Codex audits v1.1.27 at `384cdd4` (CJ starts it). Owner: CJ, then Codex.

## November 24 — v1.1.27 BUILD DONE (D131: unsubscribe-length fix); code 9c0b61a; Full suite CLEAN (2504 OK); Codex audit next; v1.1.26 live, acceptance still PENDING

Handoff: `50_HANDOFF/HANDOFF_20261124_v1127_build.md`. No install, no tag. UI-cleanup pass moves to v1.1.28 (D131).
CONFIRMED:
- Fix: `gmail_triage._snapshot` treats an over-long (>2048) or non-string unsubscribe value as absent instead of refusing
  the message; every other check still refuses. Tests first (`63a3e88`, red on v1.1.26 code: `70_LOGS/v1127_red.txt`).
- ONE Full suite on a clean clone of `9c0b61a`: Ran 2504, OK (skipped=17), EXIT CODE 0; Edge on the Quadro (D3D11, no
  fallback); recorder 189 samples, peak CPU 38.8 %, worst heartbeat 28.7 s, missed live healthz 1/189 (new; was 0).
- Registry re-pin: 8 sha256 values only. Live after the suite: healthz 200, failed_marks [], doctor nothing wrong.
- Live failed tasks 67 -> 107: 17 = this bug (stopped after task 166, 11-23 09:30); **15 = a second failure,
  `incomplete_spam_judgement`, every spam-filter run since 11-23 13:30**: Groq judge `refused_cap`, local gpt-oss:20b
  answers `bad_response` for one message, and the whole sweep aborts. NOT fixed (agent logic, outside D131).
  8 = inbox-watcher `empty_thinking` (known).
UNVERIFIED: the fix on live mail (needs install). v1.1.27 alone probably will not pass live check 6 while the second
failure persists.
Open (CJ decides): fix the judge-abort (an unanswered message = unsure, run continues) in v1.1.27 before the audit, or
separately; Groq cap; the 4 legacy-row scrub; the spam-move switch.
Next single action: CJ decides whether the judge-abort fix joins v1.1.27 before the Codex audit. Owner: CJ.

## November 22 — v1.1.27 UI-cleanup build STOPPED at its gate (v1.1.26 not ACCEPTED)

CONFIRMED: CJ's v1.1.27 UI-cleanup prompt (graphics, overlays, close-out buttons) requires RESUME to show v1.1.26
ACCEPTED first. RESUME shows ACCEPTANCE PENDING (live check 6: spam-filter preview `Invalid unsubscribe metadata`).
Nothing built, no 20_SRC change, no tests run, C:\Jarvis not touched. Note: the open plan below also names "v1.1.27"
for the unsubscribe-length fix, so the UI pass and that fix compete for the version number. CJ decides the order.
Next single action: CJ picks one: (a) approve the unsubscribe fix first (it would bring v1.1.26 to ACCEPTED or become
v1.1.27), or (b) waive the gate for the UI pass. Owner: CJ.
Re-check November 23: the same v1.1.27 UI prompt was sent again. Gate still fails, and no new handoff or audit has
appeared since `HANDOFF_20261122_v1126_install.md`. Nothing built, no tests run, C:\Jarvis not touched. Same next action.

## November 22 — v1.1.26 INSTALLED, healthy (D130); step 11 all pass; ACCEPTANCE PENDING (spam-filter preview fails); v1.1.25 kept as rollback target

Handoff: `50_HANDOFF/HANDOFF_20261122_v1126_install.md`. D130 recorded first (`8bc2428`).
CONFIRMED:
- Tag `v1.1.26` object `619ba8e` on docs-only `23b42dc` (audit_facts READY at `ba3a051`, last line VERDICT: READY);
  qualified before push; remote-check ok. Backup `jarvis-backup-20261122-102609.jvbk` RESTORE TEST PASSED (ok 46);
  self-test 7/7. STEP10 FINAL CHECK PASSED; ONE Apply 10:29-10:52 EST: DEPLOYED v1.1.26, INSTALLED/STARTED/HEALTHY YES,
  exit 4 (acceptance pending); D4 Ran 2495 OK (skipped=18); healthz poll 49/49 200; recorder D4 0/121 missed, beat 16.0 s.
- Step 11 all rows pass, again after the live checks (manifest 200B2C7D = step 6; 256/256 files; 0 pyc; gates 0).
- Live: healthz 200; doctor nothing wrong; Gmail test passed; spam-move switch OFF with the 30-day text (not changed);
  Gmail Review history 2.81 s; send card API renders 1 card (expired), nothing sent; version v1.1.26.
- **FAIL: live check 6.** The no-action preview (task 132) fails at classify: `Invalid unsubscribe metadata`
  (`gmail_triage.py:58-60`, since `fe616cb` 2026-11-09, not new). The scheduled 10:30 spam-filter run (131) failed the
  same way. No Gmail change. Not a rollback trigger (healthy, step 11 passes).
- Failed tasks 64 -> 65 = task 116, inbox-watcher scheduled 21:30 on 11-21, `empty_thinking` (114 at 20:30 was the 64th);
  total now 67 with 131 and 132.
HYPOTHESIS: an inbox message's List-Unsubscribe header is over 2048 characters (code read; message not read).
UNVERIFIED: real move/undo, real 404, judge on real mail, real 401, send card on screen, CJ's send click.
Open (CJ decides): a v1.1.27 fix for the unsubscribe-length refusal (plan in the handoff); the 4 legacy-row scrub; the
spam-move switch; header retention in task_step.evidence. Three tools clones left in %TEMP%.
Next single action: CJ approves (or not) the v1.1.27 fix build for the unsubscribe refusal. Owner: CJ.

## November 21 (late evening) — v1.1.26 FIX ROUND 2 DONE (D128, D129); code ba3a051; Full suite CLEAN (run 2: 2495 OK); Codex r2 audit next; v1.1.25 live

Handoff: `50_HANDOFF/HANDOFF_20261121_v1126r2_fix.md`. Audit fixed: `60_AUDIT/AUDIT_20261121_v1126.md` (NOT READY, 2 HIGH).
D129 recorded first (`2f4e17d`): CJ keeps Gmail Spam as the move target, accepts Gmail's ~30-day purge; switch stays off.
CONFIRMED:
- HIGH 1: agent journal rows (move_spam and label/unlabel/archive/mark_read) keep only id, action, status, label_id,
  labels_before (+ undo diff ids): no sender/subject/snippet/body (raw sqlite payloads checked). Gmail Review reads
  sender/subject live from Gmail metadata (up to 50 per view), never stored; older rows' stored text is not shown.
  The run report takes them from the run's own headers (in memory).
- HIGH 2: undo restores exactly the journaled set incl. a pre-existing SPAM (Codex case INBOX,SPAM,UNREAD,Label_9 passes);
  read-back -> `reverted` / `inexact` (label-name diff, retryable) / `gone` (HTTP 404, never success); a damaged row
  -> `undo_refused`, no Gmail call.
- Tests first: `test_v1126r2.py` 14 (13 red on the old code, 1 by design). One old assertion changed to fail-closed.
- Focused 27 modules: Ran 753 OK. Registry re-pinned (`ba3a051`, 8 sha256 only).
- Full run 1 (`ba3a051`): 2495, 1 failure (test_private_activation notification-sync timing, untouched code); alone 3/3
  OK. Full run 2: Ran 2495, OK (skipped=17), exit 0; recorder 0/126 missed, heartbeat 16.2 s, peak 50.3 %; browser 36
  runs Quadro RTX 5000 ANGLE D3D11, 0 fallback.
- Live v1.1.25 after: healthz 200, failed_marks [], doctor nothing wrong, Gmail auth works. Live agent tasks failed 65
  (was 64 at ~21:09): one live run failed meanwhile, not investigated.
- Live journal count (read-only, counts only): 1 agent operation record (1 message row) holds sender/subject; 0
  move_spam rows; 2 proposal rows + 1 scan row (CJ preview path) hold them. Nothing rewritten.
UNVERIFIED: SPAM+INBOX on real Gmail; real 404 for a purged message; Gmail Review live-detail speed on the real account;
plus the v1.1.26 build list (real move/undo, judge prompt live, real 401, buttons on screen).
Open (CJ decides): scrub of that 1 live operation row (and the 2 proposals + 1 scan row?) as a separate approved step;
`task_step.evidence` keeps read-message headers by v1.1.20 design (not changed). Exact restore + read-back for the
other agent ops: suggestion, not built. Carried: v1.1.23 audit LOW 1; gpt-oss errors; `lc_sched.py` notification key;
staging folder + u4 scratch left for CJ; WATCH LIST. HYPOTHESIS until 2026-11-28: token survives past 7 days.
Nothing left running (suites, recorders exited; tools clone removed; run clones kept in 70_LOGS/jx-v1126r2-full-*).
Next action: Codex r2 audits `ba3a051` from the handoff (owner: CJ starts the Codex audit).

## November 21 (evening) — v1.1.26 BUILD DONE (D128, "Functional Jarvis" Section 1: mail actually moves); code 48fb00e; Full suite CLEAN (2481 OK); Codex audit next; v1.1.25 live

Handoff: `50_HANDOFF/HANDOFF_20261121_v1126_build.md`. D128 recorded first (`6abac38`). No install, no tag.
CONFIRMED:
- Item 1 (v1.1.25 audit LOW): an API 401 is recorded as `api_401` in the existing streak; every failure sets a pause;
  the agent schedule and the event loop start no run for a Gmail agent while paused; Settings Test (or any working CJ
  Gmail call) or a reconnect lifts it. Alert/clear unchanged.
- Items 2/5: new op `move_spam` (spam-filter only, add SPAM + remove INBOX only) decided in `permissions.check`
  (`SPAM_MOVE_AGENTS`, `SPAM_MOVE_CHANGE`), checked again in `grants.give`, `agent_tools.gmail` (fixed sweep only) and
  `Triage.apply_agent`. The judge had no unsure/confidence (KEEP/JUNK): now spam/not_spam/unsure + confidence; only
  spam >= 0.9 is flagged, moved and counted by the breaker. Shipped OFF: one switch on the spam-filter card.
- Item 3: full label set journaled before each agent change; undo of a move restores exactly that set (never adds
  TRASH/SPAM), per message, per batch, and per run (`undo_run`, "Undo this whole run"); report names the move.
- Item 4: send-card path to CJ's own address tested end to end up to the click (provider send replaced; nothing sent).
- Tests first: `test_v1126.py` 46 (39 red on the v1.1.25 code, 7 pass by design). Fixtures: fake judge format only.
- Full run 1 (`3053b66`): 2481, 22 fail, all the stale registry pin; re-pinned (`48fb00e`, 8 sha256 values only).
  Full run 2, clean clone of `48fb00e`, Normal priority: Ran 2481, OK (skipped=17), exit 0. Recorder 0/126 missed,
  heartbeat max 17.6 s, peak CPU 51.4 %. Browser tests: 36 runs on the Quadro RTX 5000 (ANGLE D3D11), 0 fallback.
- Live v1.1.25 after: healthz 200, failed_marks [], doctor nothing wrong, Gmail auth works.
UNVERIFIED: a real Gmail move + undo; the new judge prompt on the live model; a real Google 401; the buttons on screen.
Open (CJ should know): Gmail deletes mail left in Spam after about 30 days without Trash (Google community answer; the
code comment in db.py says the same), so a move is undoable only within that window. API move vs "Report spam"
training: UNVERIFIED. Carried: v1.1.23 audit LOW 1; gpt-oss errors; renderer fallback no-GPU; `lc_sched.py`
notification key; staging folder + u4 scratch left for CJ; WATCH LIST.
HYPOTHESIS until 2026-11-28: the Google token survives past 7 days (OAuth app In production).
Open assumptions: the move ships OFF and is turned on per install by CJ's card switch (builder choice, as D117 archive).
Nothing left running (suites, recorders exited; tools clones removed; run clones kept in 70_LOGS/jx-v1126-full-*).
Next action: Codex audits `48fb00e` from the handoff (owner: CJ starts the Codex audit).

## November 21 (afternoon) — v1.1.25 INSTALLED, healthy, workflow ACCEPTED (D127); code 6fb4226; tag v1.1.25 on acf1140

Handoff: `50_HANDOFF/HANDOFF_20261121_v1125_install.md`. D127 recorded first (`9585129`).
CONFIRMED:
- READY gate: `audit_facts(AUDIT_20261121_v1125.md)` = READY / `6fb4226`; no code commit after it. Tag `v1.1.25` object
  `87c7e1f` on docs-only `acf1140`, qualified before push, remote-checked. Preflight tree pins changed (new code
  trees), blob pins unchanged. Rollback target v1.1.24 / `2c2b4e0` VERIFIED (not used).
- Steps 6-10a pass (manifest `32EF447B...`, 524 files; backup `jarvis-backup-20261121-132104.jvbk` AUTO
  test-restored, ok 46). ONE Apply: DEPLOYED, INSTALLED/STARTED/HEALTHY YES, exit 4; D4 Ran 2435 OK (skipped=18).
  Live dashboard during the Apply 75/75 healthz 200. CPU recorder beside D4: 0/183 missed, beat max 19.6 s, peak 33.5 %
  (v1.1.24 D4: 0/121, 15.8 s, 54.1 %).
- Step 11 all rows pass, again after the live checks (256/256 files, 0 pyc). Live checks 11/11 pass: chat qwen3:14b
  (24 h expiry), chat priority, spam-filter 14:30 label-only (no archive grant, no change), inbox-watcher 14:30 (2
  notices), Gmail auth ok in doctor and on the card, Test load keeps 24 h, search 4/4, non-CJ switch 80/80 refused,
  ONE claude + ONE codex call ok (caps 1 -> 0, no API key anywhere). ACCEPTED recorded 14:34 EST. Schedules unchanged.
- Failed tasks 53 -> 63 since v1.1.24 = tasks 81-90, the Gmail outage before CJ's 10:09 reconnect; all runs since are done.
UNVERIFIED: subscription billing; item 1 against a real Google refusal; toast on screen; gpt-oss in a whole live run.
HYPOTHESIS until 2026-11-28: the Google token survives past 7 days (OAuth app In production).
Open: audit LOW (Gmail API 401 not suppressing the next attempt) deferred to the next build (D127); v1.1.23 audit LOW 1;
gpt-oss budget/tool-call errors; renderer fallback no-GPU; `lc_sched.py` notification key; staging folder + u4 scratch
left for CJ; WATCH LIST.
Open assumptions: none new.
Nothing left running (Apply, poller, recorder, waits exited; qwen3:14b loaded with the host 24 h).
Next action: CJ reads the install handoff and decides the next build's scope (the deferred LOW first) (owner: CJ).
## November 21 (midday) — v1.1.24 ACCEPTED (D125); v1.1.25 BUILD DONE (D126); code 6fb4226; Full suite CLEAN (2435 OK); Codex audit next

Handoff: `50_HANDOFF/HANDOFF_20261121_v1125_build.md`. D126 recorded first (`5497a00`). No install, no tag.
CONFIRMED:
- v1.1.24 ACCEPTED 15:36 UTC after CJ's Gmail reconnect: read-only Gmail test ok; spam-filter 91 + scheduled 94 and
  inbox-watcher 92 + scheduled 93 done/ok (label-only, nothing flagged, no archive); step 11 rows pass; schedules unchanged.
- Item 1 Gmail auth alert: `OAuthAuthFailed` (token 400/401/error body, no token, API 401), one notice + one tray toast
  per streak naming "Reconnect Gmail in Settings", cleared + "works again"; refused token never re-sent; `auth_failed`
  state; doctor + `/api/gmail` status. Item 2 gpt-oss adapter (plan call only, parse_plan unchanged, hash pinned).
  Item 3 manager loads follow the host keep-alive (live: 24.00 h expiry).
- `test_v1125.py` 33 tests: 30 red on de321a7 (2 by design). Bench (10 prompts): gpt-oss:20b 6/10, 68.9 tok/s;
  qwen3:14b 10/10, 31.7; qwen3:8b 9/10, 53.8; all 100% GPU. Default not changed.
- Full suite once, clean clone of `6fb4226`, Normal priority: Ran 2435, OK (skipped=17), exit 0; recorder 0/120 missed,
  heartbeat max 15.8 s, peak CPU 48.6 % (Defender 8.4 %). Live install healthy after (doctor, healthz, failed_marks []).
UNVERIFIED: item 1 against a real Google refusal (fake 400/401 only); card/toast on screen; gpt-oss in a whole live run.
HYPOTHESIS until 2026-11-28: the Google token survives past 7 days (OAuth app In production).
Open: gpt-oss reasons inside the 1024-token budget (empty_thinking) and Ollama 500 "error parsing tool call" (not
Jarvis-side); v1.1.23 audit LOW 1; renderer fallback no-GPU; staging folder + u4 scratch left for CJ; WATCH LIST.
Nothing left running (suite, recorder, bench exited; bench models unloaded; qwen3:14b loaded with the host 24 h).
Next action: Codex audits `6fb4226` from the handoff (owner: CJ starts the Codex audit).

## November 21 (night) — v1.1.24 INSTALLED and healthy (D125); qwen3:14b default; acceptance PENDING (Gmail authorization, broken since 11-18)

Handoff: `50_HANDOFF/HANDOFF_20261121_v1124_install.md`. Fix plan: `10_DOCS/FIX_PLAN_v1124_GMAIL_AUTH.md`. D125 recorded first.
CONFIRMED:
- READY gate: `audit_facts(AUDIT_20261120_v1124_r2.md)` = READY / `de321a7`; no code commit after it. Tests 2402 by
  discovery count. Tag `v1.1.24` object `54d6490` on docs-only `2c2b4e0`, qualified before push, remote-checked.
- Steps 6-10a passed (manifest `F1964B66...`, 521 files; backup `jarvis-backup-20261120-232341.jvbk` AUTO
  test-restored, ok 46). ONE Apply: DEPLOYED, INSTALLED/STARTED/HEALTHY YES, exit 4; D4 Ran 2402 OK (skipped=18).
  Live dashboard during the Apply 48/48 healthz 200, beat max 15.8 s. CPU recorder beside D4: 0/121 missed, peak 54.1 %
  (Defender 8.3 %, suite python 5.6 %), same picture as the build run (50.9 %), v1.1.23 D4 was 5/75 and 135 s.
- Step 11 all rows pass, again after the live checks (tree 255/255, 0 pyc). Rollback target v1.1.22 VERIFIED (not used).
- Default local model **qwen3:14b** via `jarvis brain model-switch` (100% GPU, ctx 24576, PLAN valid); fit qwen3:14b
  24576, gpt-oss:20b 32768, qwen3:8b 32768. NUM_PARALLEL 1, KEEP_ALIVE 24h unchanged.
- Live checks pass: chat on qwen3:14b with host keep-alive (24 h after a fresh load), chat priority (3.45 s queue wait
  with a run going), search 4/4, non-CJ switch refused 80/80, ONE real claude + codex call through the installed
  wrapper (caps 1 then back to 0; no API-key variable anywhere; billing UNVERIFIED), health after each.
- FAIL (pre-existing): spam-filter and inbox-watcher fail every run since 2026-11-18 at `gmail search` ("Google
  authorization could not be completed"), also on v1.1.24; no Gmail change; no notice to CJ. No scheduled run
  23:00-05:30 is the default quiet hours (by design).
ACCEPTED not recorded; no rollback, no second Apply; v1.1.22 schedules unchanged. Lane paths set, caps 0.
UNVERIFIED: subscription billing; cause of the Google HTTPError (HYPOTHESIS: refresh token expired/revoked).
Open: fix plan gaps (silent Gmail failure, "connected" shown, manager 30 min keep-alive LOW); v1.1.23 audit LOW 1;
gpt-oss:20b PLAN; renderer fallback no-GPU; staging folder + u4 scratch left for CJ; WATCH LIST.
Nothing left running (Apply, poller, recorder and background waits exited).
Next action: CJ reconnects Gmail (dashboard -> Settings -> Accounts & Connectors -> Gmail -> Reconnect) (owner: CJ);
then the builder re-runs checks 5-6 and records ACCEPTED under D125.

## November 20 (evening) — v1.1.24 audit LOWs fixed (D124-A1); code de321a7; focused 131 OK; v1.1.22 live

Handoff: addendum at the end of `50_HANDOFF/HANDOFF_20261120_v1124_build.md`. Audit `AUDIT_20261120_v1124.md` READY
at `adc54f9`, 3 LOW; CJ (16:03) had them fixed before install (D124-A1, recorded first in `5de2b69`).
CONFIRMED:
- LOW-1: wording now "one renderer selection per process, up to two probes (D3D11, then SwiftShader)"; behavior kept;
  the fallback test asserts both probe calls. LOW-2: per-run field is `renderer_selected=` (EDGE RUN line, jsonl key,
  report). LOW-3: `suite_cpu_recorder.py record --live-db <path>` (default `C:/Jarvis/home/data/jarvis.db`, mode=ro),
  test first (red then green); default still reads the live heartbeat.
- `git diff adc54f9 de321a7 -- 20_SRC 30_SCRIPTS` empty. 40_TESTS 4 files +82/-30; tests 2401 -> 2402.
- Focused set (audit's): Ran 131, OK, 138 s, Normal priority; 36 Edge runs on the Quadro, 0 fallback; healthz 200 after.
UNVERIFIED: Full suite at `de321a7` (not run by instruction; install D4 runs it, expect 2402); fallback on a no-GPU
machine; D4 with this change. Open items from the build entry below still stand (recorder not in D4, v1.1.24 release
docs not written, screenshot helpers, v1.1.23 carry-overs, staging folder left for CJ).
Nothing left running.
Next action: Codex re-checks the LOW fixes at `de321a7` (owner: CJ starts it); then the v1.1.24 release docs + install
session pinned to the audited commit.

## November 20 (afternoon) — v1.1.24 BUILD DONE (D124); code adc54f9; Full suite CLEAN (2401 OK); Codex audit next; v1.1.22 live

Handoff: `50_HANDOFF/HANDOFF_20261120_v1124_build.md`. D124 recorded first (`0d1f813`). v1.1.23 skipped; tag untouched.
CONFIRMED:
- Browser tests draw on the real GPU: renderer selected once per process, up to two probes (`JARVIS_TEST_RENDERER`
  auto|gpu|cpu, default auto = WebGL probe with `--use-angle=d3d11`, then a SwiftShader probe only when no hardware GPU
  is visible); tests may not pass
  renderer flags; every Edge run logs its renderer. Test browser renderer = **Quadro RTX 5000 (D3D11)**, not the iGPU.
  `20_SRC`/`30_SCRIPTS` identical to v1.1.23's `e893129`; changes in `40_TESTS` only.
- Tests first: renderer 15 (red `v1124_red_renderer.txt`), recorder 11 (red `v1124_red_recorder.txt`), then green.
- Gate G on a fresh clone: private-access 3/3 at 7-8 s (was 0/3, 129-141 s); every_node 3/3 at 8 s (185 s this morning,
  10-12 s on 11-16). All 78 Edge tests OK in 106 s, 0 fallbacks. No sphere re-baseline needed. Step 5 not needed.
- Full suite once (fresh clone of `adc54f9`, Normal priority, recorder on): Ran 2401, OK (skipped=17), exit 0, 1323 s.
  Recorder (`70_LOGS/v1124_suite_cpu.csv`): 0/124 healthz missed, heartbeat max 15.8 s (v1.1.23 D4: 5/75, 135 s); peak
  CPU 50.9 % at 13:52:44 (Defender MsMpEng 8.2 %, suite python 5.6 %); GPU max 43 %, VRAM max 6.5 GB.
UNVERIFIED: auto fallback on a machine with no GPU (unit-tested only); D4 with this change (no install).
Open (CJ decides): the recorder does not run inside the installer's D4 (a gate the builder may not edit); v1.1.24
release docs (runbook/STEP10/AUTO test-restore/P-10/P-11) not written yet; screenshot helpers in 30_SCRIPTS still
SwiftShader; v1.1.23 carry-overs (audit LOW 1, gpt-oss:20b planning, WATCH LIST 8, qwen3:14b switch after install).
Left for CJ, untouched: `C:\Jarvis\releases\.staging-v1.1.23`, `C:\Jarvis\scratch\u4-v1.1.23-20261120-081116`.
Nothing left running (suite and recorder exited).
Next action: Codex audits `adc54f9` from the handoff (owner: CJ starts the Codex audit).

## November 20 — v1.1.23 tagged; ONE Apply STOPPED at D4 (1 browser test); v1.1.22 stays live and healthy; acceptance pending

Handoff: `50_HANDOFF/HANDOFF_20261120_v1123_install.md`. Fix plan: `10_DOCS/FIX_PLAN_v1123_D4_PRIVATE_BROWSER.md`. D123 recorded.
CONFIRMED:
- Tag v1.1.23 (object `e71c96e` on docs-only closing commit `e893129`, audited `1aac7f5`; a tag on `1aac7f5` itself
  would be refused: the audit file is not in it), qualified before push, remote-checked. Steps 6-10a passed; backup
  `jarvis-backup-20261120-080806.jvbk` AUTO test-restored (ok 46).
- ONE Apply: `DEPLOY FAILED (D4 tests)`, INSTALLED/STARTED NO; D4 Ran 2375, 1 failure
  (`test_private_access_browser...narrow_view`, "Failed to fetch"). Nothing switched: live v1.1.22 VERIFIED, ok 46,
  healthz 200, doctor nothing wrong. No rollback needed. Live dashboard during D4: 5/75 healthz no answer, beat 135 s.
- The failed test alone on fresh tag clones: 2/3 then 0/3 (idle machine). Other Edge tests pass but ~15x slower than
  2026-11-16 (185 s vs 12 s). Only change since the clean 11-18 run: the GPU + driver. Cause = HYPOTHESIS.
- GPU (Quadro RTX 5000, driver 621.24): OLLAMA_NUM_PARALLEL **1** (not 2), KEEP_ALIVE 24h, unchanged. Fit (release
  rule): qwen3:14b 24576, gpt-oss:20b 32768, qwen3:8b 32768. qwen3:14b 31.5 tok/s, plan valid; gpt-oss:20b 66.5 tok/s,
  plan NOT valid; qwen3:8b 54 tok/s, plan valid.
NOT DONE (needs v1.1.23 installed): default switch to qwen3:14b (meets CJ's condition), every D123 live check, lane calls
(caps never raised). ACCEPTED not recorded. v1.1.22 schedules unchanged.
Left for CJ: `C:\Jarvis\releases\.staging-v1.1.23` (blocks a re-run; 0 reparse points) and the D4 scratch folder.
D123-A1 step 1 (same day, read-only, no setting changed; fix plan "Step 1 results"): CPU not throttling (turbo under
load, High performance plan); firmware-limit events routine since October; HVCI unchanged since 2025; Vulkan layers ruled
out (A/B); the time is SwiftShader in Edge's GPU process (~420 CPU-s per run). **RAM runs 2666, rated 4000 (XMP off)**;
BIOS possibly reset at the rebuild (before-state unknown). CPU core temperature UNVERIFIED (not exposed).
Staging removal and the second Apply are HELD (gate G not passed).
Next action: CJ enables XMP in the BIOS and reads the CPU temperature there (owner: CJ); then the builder re-times the
browser tests and runs gate G; 3/3 -> staging removal + ONE Apply (D123-A1); else fix plan step 3 (v1.1.24).

## November 18 (night) — v1.1.23 BUILD DONE (D121, D122); code 6dd3392; Full suite CLEAN (run 2: 2375 OK); Codex audit READY (c084917, audited 1aac7f5); not tagged; v1.1.22 live

Handoff: `50_HANDOFF/HANDOFF_20261118_v1123_build.md`. D120 (OpenClaw Option B) and D121 recorded docs-only (`73e29d6`).
The prompt's `claude/NEXT_RUNS_QUEUE_20261118.md` does not exist (searched); the prompt's scope list (D121) was used.
CONFIRMED:
- Subscription lanes `claude -p` and `codex exec`: every CLI tool off, empty temp folder, subscription sign-in checked
  before each call (API key refused), job-object runner (timeout/cancel end the tree), central permission check
  (`model_lane`), CJ-only runtime caps default 0, never mail-tainted (unknown = tainted), query privacy by origin, no
  fallback to an API-key provider. One real locked-down call per lane OK (`70_LOGS/v1123_lane_smoke.txt`).
- Fixes 2a keep_alive host, 2b older-draft refused, 2c skip already-labelled + card text, 2d schedule fits run cap,
  2e search routed without bing (2 -> 4 of 4 questions on topic), 2g r1 LOW 3. 2f: no Python 3.10 on the PC; writer unknown.
- Item 3 (D122): CJ-only local model manager (add with disk check + pull + digest pin, remove, re-approve, switch with
  load/answer/unload and logged digests, Test, re-check fit, per-model context), qwen3:8b fallback; CLI + dashboard card.
  qwen3:14b and gpt-oss:20b pulled. 3060 results (`70_LOGS/model_bench_20261118/RESULTS.md`): qwen3:14b 100% GPU at 8192,
  plans 20/20, spam 1.00/1.00, send 5/5; gpt-oss:20b answers but overflows 25% and fails the PLAN check (native tool call).
  Default NOT changed (D121-A2): re-bench on the 16 GB card, then CJ switches.
- `test_v1123.py` 46 tests: 43 fail on e3ca75b, 46 pass on 6dd3392; focused 465 OK. Release docs pinned to 6dd3392.
- Codex audit (CLI launched by the builder with its sandbox ON, `--sandbox workspace-write`; worked after CJ's
  2026-11-18 ownership fix): `60_AUDIT/AUDIT_20261118_v1123.md` **READY**, one LOW NON-BLOCKING (a changed local model
  digest can be used until the next `models_job` snapshot); `jarvis_release.audit_facts` = ('READY', 1aac7f5...). Codex
  could not write the main `.git`, so it committed and pushed from its clone (c084917); the main checkout was
  fast-forwarded after an identical-blob check.
UNVERIFIED: live behaviour (runbook step 11b), the dashboard Codex limit field and Local models card in a browser.
Open: audit LOW 1 (digest refresh before a local call, or state the interval) -> v1.1.24 list; gpt-oss:20b planner
compatibility (native tool calls) -> v1.1.24; re-bench on the Quadro RTX 5000, then CJ picks the default (D121-A2);
CJ sets lane caps/paths only when he wants the lanes (`jarvis brain claude-cap N`, `codex-cap N`, `lane-exe`).
Nothing left running by this session (no suite, bench, pull or model load; Ollama unloaded).
Next action: after the GPU swap, start the v1.1.23 install session (tag on a closing commit, backup + AUTO test-restore,
STEP10, ONE -Apply, step 11 + 11b incl. `nvidia-smi` and re-check fit) under D121 (owner: builder, started by CJ).

## November 18 (evening) — v1.1.22 INSTALLED, healthy, workflow ACCEPTED; spam-filter (label-only) + inbox-watcher hourly

Handoff: `50_HANDOFF/HANDOFF_20261118_v1122_install.md`.
CONFIRMED:
- Tag v1.1.22 (`a1ecdd1f` on `e3ca75b`), qualified before push and remote-checked. Backup
  `jarvis-backup-20261118-132857.jvbk` AUTO test-restored (ok 46). STEP10 10a passed; ONE -Apply: DEPLOYED,
  HEALTHY YES, exit 4; D4 Ran 2329 OK (skipped=18); 52/52 healthz 200 during D4. Step 11 all rows pass; tree
  re-verified after the live checks (252/252, 0 `.pyc`). Rollback target v1.1.21 VERIFIED (not used).
- Live: spam dry run + one real label-only sweep (0 of 12 flagged, no change); send card for this run's draft
  expired unsent, Gmail Sent unchanged; inbox-watcher first try (3 notices); research-helper PASS on the 2nd try;
  claims gate 4/4; chat first token p50 2.0 s.
- ACCEPTED recorded after CJ chose "Accept now" with both gaps named. Then spam-filter use_ai 120/h, 1,500/d,
  ai_calls 1,500, scan 25, archive OFF, every 60 min; inbox-watcher deliver (`live`), every 60 min.
UNVERIFIED: spam label + Undo on real mail (nothing flagged yet); the first scheduled runs.
Open (v1.1.23 list): audit LOW 1 card text + skip already-labelled; LOW 4; chat keep_alive 30 min override;
research-helper search quality (off-topic SearXNG results); inbox-watcher 24 runs/day cap vs hourly schedule.
Next action: CJ reviews the first spam-filter report that labels anything and undoes one label in Gmail Review (owner CJ).

## November 18 — v1.1.22 D118 build DONE (Codex, D119); audit READY (bd9391d, audited b43643b); install next; v1.1.21 live

Handoff: `50_HANDOFF/HANDOFF_20261118_v1122_d118.md`. Audit: `60_AUDIT/AUDIT_20261118_v1122_d118.md`.
CONFIRMED:
- D118 built by Codex under D119: fixed spam sweep (full-set breaker before any change, journal-backed report, dry run,
  fresh restart), fixed single-draft send-card check, planned/legacy/child Gmail changes and change proposals refused,
  child outcomes propagate, real Full exit captured, Ollama host settings (24h keep-alive, 1 parallel) active.
- Code candidate `3092b0e` (only `registry.json` re-pins over the build); 3092b0e..b43643b changes docs only.
- One Full suite on a clean clone of 3092b0e at Normal priority: Ran 2329, OK (skipped=17), exit 0, 72/72 healthz 200
  (`70_LOGS/d118_full_clean.txt`, SHA-256 98BB1212...70154). Real qwen3:8b: 60/60 spam, 0 real/newsletter, 0 trips
  (10 runs); send card 5/5 from the run's own draft, 0 sends.
- Audit (fresh Claude Code session): **READY**, eleven prior cases reproduced fixed; `jarvis_release.audit_facts()` =
  `('READY', 'b43643b3e2a05d5e6e124b62c00b1e0667fdda4e')`.
- Audit LOW 2 fixed docs-only: the cited D118 logs are force-added (`git add -f`). LOW 3: this entry.
Open (audit LOWs, NON-BLOCKING):
- LOW 1: per-message judging vs use_ai 60/hour, 600/day allows about 2 full sweeps an hour. CJ decision for this
  install: after ACCEPTED, set spam-filter AI limits 120/hour and 1,500/day via Limits, schedule hourly, label-only.
  The card text/comment ("96 runs a day") and skip-already-labelled -> v1.1.23 list.
- LOW 4: a planned draft delete naming an older draft is retargeted to this run's draft -> v1.1.23 list.
- Jarvis's own chat requests send the Brain keep_alive 30 min, overriding the host 24h residency -> v1.1.23 list.
Next action: builder installs v1.1.22 under D117/D119 (tag, backup + AUTO test-restore, STEP10, ONE -Apply, step 11,
live checks, ACCEPTED).

## November 17 (evening) — v1.1.22 FIX ROUND 2 DONE (audit 11822f1 NOT READY -> six BLOCKING fixed); code d47bea4; Full suite CLEAN (run 2); Codex re-audit next; v1.1.21 live

Handoff: `50_HANDOFF/HANDOFF_20261117_v1122_r2.md`. Codex prompt: `C:\Users\cdreh\_investigations\V1120_S4\CODEX_REAUDIT_PROMPT_v1122_R2.md`.
CONFIRMED:
- The six BLOCKING findings fixed test-first (`40_TESTS/test_v1122_r2.py`, 21 tests; 19 fail on f8c5d6b,
  `70_LOGS/v1122_r2_red_on_f8c5d6b.txt`): draft binding to this run's draft; breaker settles every later step before the
  first change + classify sealed after a change + truthful trip notice; delegated breaker limits = stricter; protected ids
  sticky; resumed / classify-less change step never a success; uncertain Gmail effects -> step uncertain, task not done.
- Real qwen3:8b on fake Gmail: precision 1.00 / recall 1.00, 0 real or newsletter labelled, 0 trips (10 runs); send card
  5/5 from this run's draft, 0 sends.
- Full suite run 2, clean clone of d47bea4: Ran 2303, OK (skipped=18). Run 1: 1 failure in
  test_private_activation (threaded SQLite race; alone 3/3 OK; passed in run 2) -> WATCH, not a finding.
- Services re-pinned (8 sha256); release docs re-pinned docs-only to d47bea4 (20_SRC tree ceb2ab14..., preflight blob dac35839...).
Not fixed (audit LOW, NON-BLOCKING): empty judge snippet; unreadable spec skips per-agent AI limit; Spam-proposal refusal order.
Open: Codex re-audit READY gate; then tag v1.1.22, backup + AUTO test-restore, one Apply, step 11, live checks, ACCEPTED (D117).

## November 17 (afternoon) — v1.1.22 FIX ROUND DONE (D117); code f8c5d6b; Full suite CLEAN; Codex audit next; v1.1.21 live

Handoff: `50_HANDOFF/HANDOFF_20261117_v1122_fixround.md`. Codex prompt: `C:\Users\cdreh\_investigations\V1120_S4\CODEX_AUDIT_PROMPT_v1122.md`.
CONFIRMED:
- D117 items 1-6 test-first: `40_TESTS/test_v1122_fixround.py` 38 tests; the final file on a clean clone of 391e931: 31 fail
  (`70_LOGS/v1122_red_on_391e931.txt`).
- Real model (qwen3:8b, fake Gmail): spam precision 1.00 / recall 1.00, 0 real or newsletter mail labelled (10 runs); send card
  5/5 from step 1's draft, 0 sends; inbox-watcher plans first try.
- Full suite run 2, clean clone of f8c5d6b: Ran 2282, OK (skipped=18). Run 1 failed on my test-ceiling defect + one browser
  test (alone 3/3 OK, passed in run 2).
- No schema change (46). Release docs `10_DOCS/*v1122*` pinned to f8c5d6b, rollback target v1.1.21 (code-only expected).
- Finding: the APPROVED v1.1.21 P-10 rollback playbook's matched-backup regex says `pre-v1\.1\.20` (my v1.1.21 doc generator
  missed escaped versions); a v1.1.21 rollback would stop at that check. Fixed in the v1.1.22 docs; CJ decides on v1.1.21's.
Open: Codex audit READY gate; then tag v1.1.22, backup + AUTO test-restore, one Apply, step 11, live checks, ACCEPTED (D117).

## November 17 (midday) — D117-A1 Groq on live v1.1.21: enabled, but it cannot serve (agents lane cap 0 is shipped config)

Log: `70_LOGS/v1121_groq_1_setup.txt` .. `v1121_groq_4_final.txt`.
- CONFIRMED key present without reading it: provider `f6a566ab...` (custom OpenAI-compatible, api.groq.com, `openai/gpt-oss-120b`),
  `vault: saved`, CJ's test ok; Credential Manager target `Jarvis/provider/f6a566ab...` exists (name only).
- Done via the console API: provider enabled; `budget_day` 200 -> **1000** (Groq free tier for gpt-oss-120b: 30 RPM,
  1,000 RPD, 8,000 TPM, 200,000 TPD; Jarvis can only enforce calls/day, so TPM/TPD are left to Groq's 429 -> fallback);
  role `agents` chain [Groq, ollama], hosted_allowed true (D106); brain mode `agents` and `agents_public` local -> **auto**.
- Routing check: **Groq did NOT serve.** Two blocks found, both CONFIRMED in code: (1) each agent's spec `model: local` is
  passed as a forced mode (`agents.py:972`, `planner.py:167`) and drops every hosted provider; (2) with research-helper set
  to `model: auto` (experiment, reverted to local, v5), every Groq attempt is `refused_cap`: the agents lanes' D94 cap binds
  runtime providers (`wrapper.py:258-259`) and is `cap_per_day: 0` in the shipped `default_config.json` with no runtime
  setting. **Local fallback works:** every refused Groq attempt fell through to ollama and the tasks finished (tasks 17-21).
- Orphan credential, left for CJ: `Jarvis/provider/f5c231d6e4724f24b35442cbd0209bf2` (no registry entry).
- v1.1.22 (inside D117 items 2d and 3): agents-lane daily cap as a runtime setting (D94 100/day; D110 "CJ sets the cap at
  runtime"), and a classify path that can use the agents role chain while the agent's own model stays local.

## November 17 — v1.1.21 INSTALLED and healthy; acceptance PENDING (send card + spam-filter FAIL); schedules OFF

Handoff: `50_HANDOFF/HANDOFF_20261117_v1121_install.md`. Fix plan: `10_DOCS/FIX_PLAN_v1122_SENDCARD_EMPTY_ARG.md`.

CONFIRMED:
- Tag v1.1.21 (`83af87b9` on `391e931`), qualified + remote-checked. One `-Apply`: DEPLOYED, HEALTHY YES, exit 4;
  D4 Ran 2244 OK (skipped=18); no dashboard hang during D4 (beat <= 15 s). Step 11 all rows pass.
- Backup `jarvis-backup-20261117-101838.jvbk` AUTO test-restored (ok 46). Rollback target v1.1.20 VERIFIED.
- Live: inbox-watcher PASS (first try, 24 s), research-helper PASS (search+fetch, citations), claims gate 4/4.
- Send card FAIL: `propose_send` planned with `"draft_id": ""` (empty string not deferred by Fix 1); nothing sent.
- spam-filter FAIL (after D116-A2 caps 50/200): step-time model labelled all 25 messages read; the 20-change cap
  refused it before any effect. Do NOT schedule spam-filter on v1.1.21. Agent paused.
- Tree re-verified after the live checks: 249/249 files match, 0 `.pyc`. v1.1.20 acceptance superseded.

Open: v1.1.22 per the fix plan (CJ decides scope). Schedules stay OFF until spam-filter passes on a fixed release.
Next action: CJ decides v1.1.22 scope (owner CJ); then builder runs the fix round test-first.

## November 17 — v1.1.21 audit READY (e8dae98, audited 2284f08); D116-A1 recorded; tag and install next

- CONFIRMED: `60_AUDIT/AUDIT_20261117_v1121_fixround.md` (Codex, CJ's Codex app session), Audited HEAD
  `2284f08f0fcde620a08e23167adff996f84c0f35`, verdict **READY**, two LOW non-blocking findings (below).
- D116-A1 (CJ clarification, recorded docs-only): see the decision table.
- v1.1.22 list (CJ decides): (1) audit LOW: a non-string PLAN `tool` (object/list) raises TypeError in
  `task_record.parse_plan` (`task_record.py:128-130`, caller `planner.py:196-201`) so the task ends `failed`
  (`error_TypeError`) instead of a PlanRefused re-prompt; no tool runs. (2) audit LOW: `30_SCRIPTS/v1121_fix3_harness.py`
  scratch home and load churn use `tempfile.mkdtemp()` outside `70_LOGS`. (3) stale held_approval row shown as
  "Waiting for your OK". (4) WATCH LIST 8 cause: instrument self-check vs SQLite beat-write latency under load.
  (5) F2 full build (D116 scope).
- Runbook docs fixes before the tag: step 8b expected schema `ok 46` (was a stale `ok 42`); step 11 matched-backup
  filter now matches `pre-v1.1.21` (it filtered `pre-v1.1.20`, which would have counted 0).

## November 17 — v1.1.21 FIX ROUND DONE (D116); code 982e6f9; Full suite CLEAN; Codex audit next; v1.1.20 live

Handoff: `50_HANDOFF/HANDOFF_20261117_v1121_fixround.md`.

CONFIRMED:
- Fix 1 (planner placeholders) + Fix 2 (refused plans: no runs_per_day use; stop after 2 identical refusals) test-first:
  `40_TESTS/test_v1121_fixround.py`, 12 red on 103d5e8 code, 34 green. Real qwen3:8b on the live specs (read-only):
  first-attempt plans spam-filter 5/5, inbox-watcher 5/5, send-card 5/5, research-helper 3/5 (5/5 within two; now
  search + fetch). E2E replay on fake Gmail: spam-filter search/label/archive/propose 3/3.
- Fix 3 (WATCH LIST 8): one bounded harness reproduced the live beat stall under 24-spinner + disk load (beat age 83 s;
  guard stopped load; HTTP still answered). Cause not shown -> no code change, STALE_S unchanged. Full run 1 also
  stalled the live beat twice (106 s max), no restart. WATCH LIST 8 stays open (next: instrument beat-write latency).
- Service registry re-pinned (sha256 only). Full suite run 2, clean clone (code = 982e6f9): Ran 2244, OK (skipped=18),
  EXIT 0 (`70_LOGS/v1121_full_clean2.txt`). Run 1 failed on my own defect (runner in 30_SCRIPTS, fixed) + the known
  private_access intermittent (alone 3/3 OK).
- Release docs `10_DOCS/*v1121*` (runbook, STEP10, preflight, P-10, P-11, AUTO test-restore + selftest), pinned to
  982e6f9. Schema 46 -> 46: rollback expected code-only (`database: unchanged`). v1.1.20 AUTO test-restore did not exist
  at 103d5e8, so CJ's reuse condition failed; a v1121 copy is audited with this release.
- Codex CLI sandbox: repo owner is an orphaned SID; CJ's account has Modify only (no WRITE_DAC). One-time fix in the handoff.
- Live v1.1.20 healthy after every load (same dashboard pid, healthz 200, 0 .pyc in C:\Jarvis\current).

Open: Codex audit (READY gate); then tag, steps 5-12, live checks, ACCEPTED under D116. Display defect (stale held row)
and Fix 3 cause -> v1.1.22 candidates (CJ decides). v1.1.20's pending acceptance will be recorded as superseded by v1.1.21.

## November 17 (early) — v1.1.21 step 0: "dashboard held" diagnosed (stale 2026-11-09 row); builder .pyc removed

CJ saw (05:37) the live dashboard "Waiting for your OK: its program changed" (1 held runtime request). Read-only
diagnosis under CJ's step-0 authorization (`70_LOGS/v1121_step0_held_manifest_diff.txt`, `v1121_step0_pyc_removal.txt`):
- CONFIRMED: the only refuse/held for the dashboard is **2026-11-09 12:08:25 UTC** (07:08 EST): core started on
  release v1.1.10, `refuse` code `changed` actor core `at=load`, `held_approval` id 1 (fingerprint 20172a33...).
  3 min later core started v1.1.9 and the dashboard ran; v1.1.11 (07:12) added the missing psutil extension.
  Row id 1 was never closed. `control.py:210` counts every held_approval row (state and fingerprint ignored), so
  the GUI/digest have said "Waiting for your OK" since. Today's dashboard fingerprint 553775bd... != the row's.
- CONFIRMED live: dashboard **running** (runtime_status running pid 54252 since 01:33 UTC; healthz 200);
  `registry.verify` on the dashboard entry -> None (approved program); `jarvis_release verify --dir C:\Jarvis\current`
  VERIFIED. No resume is needed (it is not held by the supervisor). Nothing approved through the queue.
- CONFIRMED: the builder's own step-0 planner capture (`python -I`, no `-B`) wrote **20 .pyc** files into
  `C:\Jarvis\current\20_SRC\jarvis_engine\__pycache__` at 05:36:34-05:37:00 EST. They did not cause the hold
  and are not pinned (registry.py:212-229 skips __pycache__). File diff vs MANIFEST.json: 20_SRC extra = only
  those 20, missing 0, changed 0. Removed exactly those 20 under CJ's pre-authorization (each: regular file, no
  reparse point, not in MANIFEST, mtime in 05:36-05:37); re-verify VERIFIED; 20_SRC diff now 0/0/0; 0 .pyc left.
  The empty `__pycache__` folder was left in place.
- **New rule for v1.1.21 checks (CJ):** every Python run against C:\Jarvis uses `-B`; step 11 re-verifies the
  tree (`jarvis_release verify` + 20_SRC manifest diff) after the live checks.
- Open (display defect, outside D116 scope): a held_approval row that no longer matches the current program
  still shows as "Waiting for your OK". Proposed for v1.1.22; CJ decides.

## November 16 (night) — v1.1.20 INSTALLED and healthy; workflow acceptance PENDING

Handoff: `50_HANDOFF/HANDOFF_20261116_v1120_installed.md`.

CJ decisions this evening (docs-only record): "2" = use the one D115-A1 Apply with conditions (nothing heavy,
gate G re-run, healthz poll in D4); "codex isnt doing anything on this" = idle Codex waived; then, overriding
"any real fail -> P-10": **do not roll back, v1.1.20 stays installed, acceptance stays PENDING while the
spam-filter fails**; pause spam-filter; Research Desk -> built-in SearXNG 8891 (else 8888); Groq only if a key
exists; send card created and expired is the evidence; test agent paused with draft/propose_send revoked.

CONFIRMED: D4 Ran 2210 OK; DEPLOYED v1.1.20, INSTALLED/STARTED/HEALTHY YES; D4 healthz poll clean (48 polls: 47 x 200, 1 planned switch);
step 11 all rows pass (ok 46 live, backup ok 42); inbox-watcher review and live runs done (3 notices);
claims gate 4/4; Research Desk ready on 8891; health green after every run.
FAIL: spam-filter (planner `no_valid_plan`, WATCH LIST 9); send card (same defect, no card; 2 local test drafts
in Jarvis's store, none in Gmail; nothing sent); research-helper cited report refused (one-step plan, no fetch).
NOT MET: Groq (no key Jarvis can use). Schedules left on_demand. P-10 not applicable (its section 3 lists
"a wrong task, plan or draft by an agent" as not a trigger).

NEXT ACTION: CJ chooses how to start v1.1.21 (fix plan + Codex prompt in
`C:\Users\cdreh\_investigations\V1120_S4\`); builder runs the fix round test-first.

## November 16 (late) — dashboard resumed; every dashboard hang was during test activity -> STOP before Apply

Handoff: `50_HANDOFF/HANDOFF_20261116_v1120_hang_correlation.md`.

CONFIRMED: CJ resumed the dashboard 19:08:52 EST; 19:21 health: v1.1.19 VERIFIED, ok 42, healthz 200,
failed_marks [], doctor nothing wrong. All 5 live-dashboard hang windows (10-29 12:09 EDT, 11-06 12:29,
11-12 08:24, 11-13 18:47, 11-16 16:46) started while tests ran on this PC (targeted runs, M1 load test, two
full suites, installer D4); TeamViewer active 4 of 5; no power/sleep/network events. Per CJ's rule the
second Apply was NOT run (its D4 is the same condition). D115-A1's Apply remains unused; staging folder kept.

HYPOTHESIS: heavy test load stalls the live dashboard's loopback self-check past 90 s. Not proven.

NEXT ACTION: CJ chooses: investigate/fix the dashboard hang under suite load (code -> new audit -> v1.1.21),
or run the one Apply anyway with healthz polled every 30 s during D4 (owner CJ).

## November 16 (night) — second Apply NOT run: gate G tests passed, health leg red (live dashboard failed)

Handoff: `50_HANDOFF/HANDOFF_20261116_v1120_gate_g_stop.md`. D115-A1 recorded (CJ 18:26 EST).

CONFIRMED: gate G tests on a fresh clean clone of 103d5e8: system_monitor 3/3, private_access 3/3, no
retries (`70_LOGS/v1120_gate_g.txt`). D90 retry does not cover private_access's "Failed to fetch" (code read).
**Correction:** the 17:35 report's "v1.1.19 healthy" was a 17:03 point read. The live dashboard stopped
beating at ~16:46:34 EST (4 s before D4's first stalled system_monitor attempt), restart-looped, and hit
`max_restarts` at 17:18:21 EST; it is marked failed (durable until CJ resumes). Live now: v1.1.19 VERIFIED,
ok 42, task Running, healthz null, failed_marks [dashboard], doctor 1 problem.

HYPOTHESIS: one machine-level condition stalls loopback answers in Python servers (live dashboard and test
server) for minutes; the M1 Edge stalls are the same thing (dashboard also hung 10-29, 11-06, 11-12, 11-13).
Cause UNKNOWN. Not run: staging-folder removal, STEP10, Apply (an Apply now would end HEALTHY: NO -> P-10).

NEXT ACTION: CJ runs `C:\Jarvis\bin\jarvis.cmd resume --service dashboard` (owner CJ); then the builder
checks beats/healthz, re-runs gate G with the dashboard up, and continues D115-A1.

## November 16 (evening) — v1.1.20 tagged; Apply STOPPED at D4 (2 browser tests); v1.1.19 live and healthy

Handoff: `50_HANDOFF/HANDOFF_20261116_v1120_apply_stopped.md`.

CONFIRMED: tag v1.1.20 (b860d2e -> 103d5e8) qualified and pushed; steps 5-8 passed (dry run, 8b reads,
backup + automated test restore PASSED ok 42, doctor); request/P-10/P-11 filled and approved under D115;
step 10a FINAL CHECK PASSED. Step 10b Apply (run once): `DEPLOY FAILED (D4 tests)`, Ran 2210, failures=2
(test_private_access_browser navigation "Failed to fetch" = known intermittent; test_system_monitor_browser
every_node: Edge timeout, empty DOM). INSTALLED/STARTED/HEALTHY NO. Live v1.1.19 unchanged: VERIFIED,
ok 42, healthz 200, no failed marks, doctor nothing wrong.

Untested / open: Part D (schedules, live checks, acceptance) not started. Re-run alone x3:
private_access 1 fail / 2 OK (known intermittent); **system_monitor every_node FAILS 3 of 3** although it
passed in the 12:46 gate run on identical code and Edge is unchanged: cause UNKNOWN (machine state). A second Apply needs CJ's authorization
and removal of `C:\Jarvis\releases\.staging-v1.1.20` (stage refuses while it exists).

NEXT ACTION: CJ decides whether to authorize one more Apply (after the standing-rule full re-run alone),
and approves removing the leftover staging folder (owner CJ).

## November 16 — v1.1.20 audit READY; closing commit for the tag (Part B under D115)

Handoff: `50_HANDOFF/HANDOFF_20261116_v1120_closing.md`.

CONFIRMED: Codex re-audit `60_AUDIT/AUDIT_20261116_v1120_final_r7.md` READY, audited 4ff1391 (parser read);
code diff 6556551..4ff1391 and 6556551..origin/main empty; gate suite Ran 2210, OK (skipped=18) on 6556551
(`70_LOGS/v1120_r7_full3.txt`, SHA-256 679972EB...46F6).

NEXT ACTION: builder tags v1.1.20 on this closing commit and continues runbook steps 4-12 under D115.

## November 16 — v1.1.20 FIX ROUND 7 DONE; Codex re-audit NOT launched (sandbox cannot run on T:); v1.1.19 still live

Handoff: `50_HANDOFF/HANDOFF_20261116_v1120_r7.md`.

CONFIRMED:
- **D115 recorded** (CJ standing approval for v1.1.20 on the qualified path), 1a507bf.
- **MEDIUM claims gate fixed** (c2b90a9; dabb9eb and 312dbb9 fix three false passes found in my own first
  versions by probes, before any audit): every named target needs its own evidence; 16 tests red first;
  per-family differential vs a9ab6c3 (30345 cases): no lost check except id-less claims next to another verb's id.
- **LOW P15-F1 fixed** (89de29c): METADATA stored as the CRLF bytes RECORD pins; fresh clone `RECORD OK 17 files`.
- **Final code commit 6556551. Full suite CLEAN on it:** Ran 2210, OK (skipped=18), EXIT 0,
  `70_LOGS/v1120_r7_full3.txt`. Scripts pinned at 6556551; preflight Clone/Check exit 0.
- `codex exec` cannot run sandboxed here: its setup gets Access denied (WRITE_DAC) on the T: repo folder;
  details in the handoff. Not run unsandboxed.

Untested / open: the re-audit; then Part B-D (tag, backup test-restore, install, live checks) under D115.
After READY, step 10's `$pin` needs one docs-only re-pin to the tag commit (see handoff).

NEXT ACTION: CJ starts the Codex re-audit in his Codex app with
`C:\Users\cdreh\_investigations\V1120_S4\CODEX_REAUDIT_PROMPT_v1120_R7.md` (owner CJ, then Codex). After READY
the builder continues with Part B under D115.

## November 16 — v1.1.20 OVERNIGHT: fix round 6 DONE; unqualified install STOPPED before E (code gate); v1.1.19 still live

Handoff: `50_HANDOFF/HANDOFF_20261116_v1120_install.md` (full details, finding table, builder defaults).

CONFIRMED:
- **D114 recorded** (CJ's waiver for an overnight unqualified install), c029b84.
- **Fix round 6** (8175a38..ab55692), each fix test-first in `40_TESTS/test_v1120_r6.py`: s4 HIGH ceiling,
  s4 MEDIUM x2 claims, s4 LOW audit batch; ultrareview #4-#10 fixed; #1-#3 artifacts of the partial review
  branch; full-codebase audit P13-F1 fixed (test fixture), P15-F1 explained (git LF normalization).
  Builder self-review (Sonnet, read-only) found 3 more issues, fixed in ab55692. Full suite run 1 found one
  real regression (082ab89) and stale registry pins (re-pinned, 10fd941). Final code commit
  `10fd9410f1c2c788c2793152789c9d18ab4876e5`.
- **Full suite CLEAN on 10fd941:** `Ran 2194`, `OK (skipped=18)`, EXIT CODE 0, `70_LOGS/v1120_r6_full2.txt`.
- **Install scripts** pinned at 10fd941: preflight v1120 Clone/Check exit 0; step 10 read-only run stops
  fail-closed at qualify (no annotated tag yet), current v1.1.19 VERIFIED.
- **Live v1.1.19 healthy** after the suites: healthz 200, integrity ok, schema 42, task Running.
- **The install did NOT happen.** `jarvis-install-lib.ps1:282-289` refuses Full on the expedited path and
  limits `-ScopedFullDeferral` to the D93 v1.1.18/v1.1.17 case. Editing that gate was forbidden, so the run
  stopped before E. No signing; no schedules turned on; nothing changed in C:\Jarvis.

Untested / open:
- Every r6 fix is CONFIRMED on fake models only; nothing ran on real models or the real account.
- SIGN_v1120.ps1 and the runbook/playbooks still carry placeholders (filled on the qualified path).
- Builder defaults 1-8 in the handoff wait for CJ (top one: D114 does not extend to editing the release tool).

NEXT ACTION: CJ runs the Codex re-audit with
`C:\Users\cdreh\_investigations\V1120_S4\CODEX_REAUDIT_PROMPT_v1120_FINAL.md` (owner CJ). If READY, the
qualified install path (tag, then `10_DOCS/RELEASE_v1120_STEP10.ps1`).

## November 15 — v1.1.20 SESSION 4 DONE: claims gate, console budgets, 4(a)/4(b), pre-check fixes, Full suite CLEAN, release drafts (UNAUDITED)

CONFIRMED:
- **Step 2, claims gate + state block** (slice 10; the F1 record is the source of truth, D108). New
  `20_SRC/jarvis_engine/claims.py`; hooks in `agents.write_report` (both loops) and `chat.answer` (chat facts
  gain a `tasks` state block). Unbacked DOING claims get plain "Not done:" lines; send/delete claims name
  CJ's click; a child's steps back only the child's claims (parent gets a clarifying line naming the child).
- **Step 3, console budget fields:** Limits tab sets `caps.steps` (1-50, default 20) and `caps.run_steps`
  (1-200, empty = automatic; null now clears it in `clean_spec`). One validator for console and CLI; plain
  `bad_caps` text names the rules.
- **Step 4(a) prepared (dry, no key):** tools pin equals `1ada998`; latest backup
  `jarvis-backup-20261115-020000.jvbk` present; synthetic schema-42 end-to-end under PS 5.1:
  RESTORE TEST PASSED, exit 0. CJ's command is in the s4 handoff.
- **Step 4(b): the "3 need fixing" count was under-counting.** It counts projects whose newest audit says
  NEEDS CORRECTIONS/NOT READY. The 3 were AITOOLS-PROTOCOL, CUTROOM and JARVIS-ENGINE's own Nov-15 batch;
  the same-day READY r4 audit (committed ~30 s last) masked the NOT READY d106 one, so the header dropped to
  2 while the re-audit was still owed. Fixed in the repo (`collect.audit_batch`/`_batch_worst`, same-day
  batch counts by its worst verdict) with a real-repo reproduction test. The live v1.1.19 install keeps the
  old behaviour until v1.1.20 installs.
- **Step 5 pre-check (Sonnet) fixed test-first:** negation-window claim matching, risky verbs
  (deleted/trashed, moved, scheduled, notified, wrote; replied/forwarded = send family), 7-day/8-record chat
  evidence horizon, tighter labelled/queued/pending matching.
- **Step 6, release gate: Full suite on a clean clone of `8200d83`, NORMAL, run alone: Ran 2119, OK
  (skipped=18), EXIT 0** (1379 s). Log `70_LOGS/v1120_s4_full.txt`. 2086 -> 2119 = the 33 new s4 tests.
- **Step 7 drafts** in 10_DOCS (all DRAFT, unsigned): RELEASE_v1120_INSTALL_RUNBOOK, P-10, P-11,
  SIGN_v1120.ps1. Schema 42->46 with the mandatory tested backup; rollback = data restore (WATCH LIST 1).
- **Step 8:** Codex prompt at `C:\Users\cdreh\_investigations\V1120_S4\CODEX_AUDIT_PROMPT_v1120_S4.md`
  (one verdict: S3 + D106 + r5 + s4). **Final code commit `673eb9f`.**
- Focused 29-module set on `673eb9f`: Ran 668, OK (skipped=1), log `70_LOGS/v1120_s4_focused_2.txt`.
  (The `673eb9f` commit MESSAGE wrongly says 679; the log is right. Not amended.)
- Registry re-pinned three times in this range (after each code/GUI change).

Builder defaults this session, CJ to confirm:
1. Child attribution reading of "nested child steps count only under their own records" (above).
2. Chat claim evidence horizon: last 8 task records within 7 days.
3. 4(b) same-day batch rule may keep a project red for the rest of the day after a genuine same-day
   re-audit: fail-visible chosen over fail-silent.

Open / untested:
- The two new console fields and all r5 browser items: not clicked in a real browser.
- Release-prep prerequisites NOT written: `RECOVERY_TOOLS_PREFLIGHT_v1120.ps1`, `RELEASE_v1120_STEP10.ps1`
  (30_SCRIPTS changed since `1ada998`; the pinned v1119 scripts will refuse). Write + audit before install.
- `jarvis backup-now` invocation for the release backup: UNVERIFIED (runbook 8c).
- Stale `RUN_WHY["too_many_steps"]` text ("more than 6 tool steps") still unchanged.
- Checkpoint B steps (b) and (d) stay blocked until the final audit is READY.

NEXT ACTION: CJ runs /ultrareview on this branch; after fixes (if any), CJ runs the Codex final audit with
`C:\Users\cdreh\_investigations\V1120_S4\CODEX_AUDIT_PROMPT_v1120_S4.md` (owner CJ).

## November 15 — v1.1.20 fix round 5 DONE: independent child budgets (D112), S3 LOWs, D106 test, providers form (UNAUDITED)

CONFIRMED:
- **D112 built.** Each child has its own step budget, shown in the task record. The run-wide ceiling
  (`run_step_ceiling`) stops a runaway. Depth, child-count, rate and daily AI caps still hold.
- **S3 LOW 1 and LOW 2 fixed:** the chat thread uses the 2000-character excerpt, and the step metric
  excludes model time.
- **D106 failure:** it was a STALE TEST, now updated (D113). The code is unchanged.
- **Providers form:** the role dropdown offers Claude (CLI), and a saved key no longer logs `invalid`.
- **Stash:** `git stash list` is empty.
- **Focused:** Ran 478, OK. **Full suite** on a clean clone of `697a000`: Ran 2086, **OK** (skipped=18).
  Logs: `70_LOGS/v1120_r5_focused.txt` and `70_LOGS/v1120_r5_full.txt`.
- **Handoff:** `50_HANDOFF/HANDOFF_20261115_v1120_r5.md`.

Open:
- `caps.run_steps` has no console field yet (builder default, CJ to confirm).
- The dropdown has not been checked in a real browser.
- Checkpoint B steps (b) and (d) stay blocked until this re-audit is READY.

NEXT ACTION: CJ runs the Codex re-audit with
`C:\Users\cdreh\_investigations\V1120_R5\CODEX_AUDIT_PROMPT_v1120_R5.md` (owner CJ). One verdict covers
S3, D106 and r5.

## November 15 — v1.1.20 session 3 DONE (unattended): F0, F1, sub-agents, drafts, send cards, F2 skeleton (UNAUDITED)

CONFIRMED:
- **Items 1-9 are built.** Item 10 is a report; item 11 ran live and read-only.
  - Handoff: `50_HANDOFF/HANDOFF_20261115_v1120_s3.md`. Log: `70_LOGS/V1120_S3_ITERATION_LOG.md`.
  - Final code commit: `5f45033`. Decisions D107-D111 are below.
- **F0** `permissions.py`: one check on every action path. Send, permanent delete and spend are always gated by
  CJ's click Approval. Profiles `live` (shipped) and `dev`.
- **F1** `task_record.py` + `planner.py` (schema 43): plan first, the record is the source of truth, resume after a
  crash, 429, cap or fallback.
- **Sub-agents** `subagents.py`: nested, intersected grants, shared budgets, taint up and down.
- **Drafts** (own, journaled). **Send cards** (schema 44): propose only, sent once by CJ's click. No live send.
- **F2 skeleton** (schema 45): personal memory (read grant, card-only writes) and the event loop (local sources, CJ
  rules, inbox-watcher consumer).
- **SearXNG** drops inherited `PYTHON*` variables.
- **Perf** numbers are in `70_LOGS/v1120_s3_perf.txt`; all are within thresholds.
- **Live read-only on CJ's Gmail** (dev scratch, blocked writes 0):
  - (a): `done`, search plus 3 reads; three real senders (names left out). Groq 429 fell through to qwen.
  - (c) review mode: `done`; 3 review notices (2 Google Security alert, 1 Microsoft billing). None delivered.
- **Full suite #3** on a clean clone of `5f45033` (the final code; schema 46), normal priority: Ran 2070, FAILED
  (failures=1, skipped=18).
  - The one failure is `test_a109_local_ai` routine model. Bisect: OK on `83cd090`, FAILED on `f355e8e`, so D106
    broke it.
  - Suite #2 (`a2e604e`) gave the same result. Suite #1 (`811517a`) found 4 of my own failures; they are fixed in `a2e604e`.
- **Resume tasks** JARVIS_S3_RESUME_1/2 were deleted at the end.

Untested:
- Send cards, "Open result" and grant-editor text in a real browser.
- A real SearXNG process start time.
- The first live send (checkpoint C, CJ's).

Open:
- **Codex audits:** D106 (`f355e8e`) and this range. The prompt is
  `C:\Users\cdreh\_investigations\V1120_S3\CODEX_AUDIT_PROMPT_v1120_S3.md`.
- **Pre-existing failures:**
  - `test_a109_local_ai` routine model: a D106 (`f355e8e`) regression, CONFIRMED by bisect, not fixed. It blocks a clean full suite;
  - `test_calendar_connector` between 22:00 and midnight;
  - an intermittent `test_sphere_grants` API test.
- **Providers form:** no Claude (CLI) in the role dropdown; key-save log detail reads `invalid`.
- **Groq free-tier 429s:** the qwen fallback covers them; pacing is not built.
- **Builder defaults 1-13** in the handoff: CJ-approved 2026-11-15 with a watch flag (see WATCH LIST).

NEXT ACTION: CJ runs the Codex audit with
`C:\Users\cdreh\_investigations\V1120_S3\CODEX_AUDIT_PROMPT_v1120_S3.md` (owner CJ).

### WATCH LIST (CJ-approved 2026-11-15, watch flag)
CJ accepted every session-3 builder default and decision. Each item stays on watch: if the symptom shows, reopen it.
The numbers in brackets are the builder-default numbers in `50_HANDOFF/HANDOFF_20261115_v1120_s3.md`.

1. **Schemas 43-46 [9].**
   - Decided: four new schemas; rolling back to v1.1.19 needs a data restore.
   - Wrong if: a rollback is needed and v1.1.19 refuses the newer DB, or the restore loses task, send-card or
     memory rows.
   - Look first: `20_SRC/jarvis_engine/db.py` `MIGRATIONS` 43-46 and the pre-install DB backup.
2. **Event-loop tasks queued as `schedule` tasks [7].**
   - Decided: source `schedule` plus an `event_task` mark, no `agent_task` rebuild; the `event_loop` source waits
     for v1.1.21.
   - Wrong if: a loop task runs twice or on the cron timer, shows as a schedule in the GUI, or a real schedule is
     skipped.
   - Look first: `agent_work.py` `_due`, `event_loop.py` `tick`, the `event_task` table.
3. **A child agent's text counts as untrusted web text [6].**
   - Decided: a child's output sets the parent's web taint; `manage_agents run` stays allowed after web taint;
     children cannot propose sends.
   - Wrong if: a parent using children gets refused on tools it should keep, or a child's text reaches a
     send, memory or notify path untainted.
   - Look first: `subagents.py` `run_child`, `grants.py` taint handling.
4. **Excerpt sizes [4].**
   - Decided: 600 characters for agents (`MAIL_EXCERPT_CHARS`), 2000 for chat.
   - Wrong if: agent answers miss facts that sit past 600 characters, or chat replies get slow or overflow the
     model context.
   - Look first: `agent_tools.py` `_for_model`/`_rows_for_model`, the chat Gmail read path.
5. **The other 9 builder defaults:**
   - **Approval actor and calendar [1].** Decided: an F0 Approval names a CJ actor; a calendar cancel is a
     `permanent_delete`; undo of a Jarvis-created event is not gated. Wrong if: a cancel goes through without
     CJ's click, or undo deletes a non-Jarvis event. Look first: `permissions.py`, `calendar_connector.py` confirm.
   - **The `dev` profile [2].** Decided: relaxes only rate caps and agent daily caps. Wrong if: anything else is
     ungated under `dev`, or `dev` shows up in a live config. Look first: `permissions.py` `relaxed`, config
     `permissions_profile`.
   - **"Send" means leaving Jarvis through a provider [3].** Decided: `notify_cj` to CJ is not a send. Wrong if:
     a notify path reaches anyone other than CJ. Look first: `permissions.py` ALWAYS_GATED, `notify_cj` in
     `agent_tools.py`.
   - **A failed step check ends a planned run [5].** Decided: no re-plan; a watcher's null-arg `notify_cj` is
     settled by code. Wrong if: many planned runs end `step_check_failed` on reasonable work, or a watcher misses
     a notice. Look first: `planner.py` checks, `task_step` rows.
   - **Sub-agent taint details [6].** Decided as in item 3 above. Wrong if: as in item 3. Look first: as in item 3.
   - **Mail-derived events are not notified through the loop [8].** Decided: the inbox-watcher's own path owns
     them. Wrong if: a mail event produces no notice, or two. Look first: `event_loop.py`, `agent_work.py`
     `_mail_watch`.
   - **Perf thresholds [10].** Decided: as in the handoff table. Wrong if: the GUI or agents feel slow while
     the checks still pass. Look first: `40_TESTS/test_v1120_s3_perf.py`, `70_LOGS/v1120_s3_perf.txt`.
   - **Item 11 scratch-DB changes [11].** Decided: `mail-reader` narrowed to 6 read ops, `inbox-watcher` on
     `model: auto`, a `plan-smoke` agent, all in the dev scratch home only. Wrong if: any of these appear in
     the live install. Look first: the scratch DB under `C:\Users\cdreh\_investigations\V1120_CPB\scratch`.
   - **D110 static `groq` provider [12].** Decided: stays `llama-3.1-8b-instant`, disabled, cap 0; the runtime
     Custom provider is the one in use. Wrong if: the static one is picked for a lane, or CJ expects
     `gpt-oss-120b` from it. Look first: `default_config.json` providers, Settings > AI providers.
   - **Re-pins [13].** Decided: the service registry was re-pinned (`322a8f7`, `811517a`, and after later code).
     Wrong if: `test_v1120_s2_searxng` or the registry tests fail on pins. Look first: `registry.json`,
     `30_SCRIPTS/repin_services.py`.
6. **D106 routine-model regression (`test_a109_local_ai`).**
   - Decided: fixed in the combined fix round after the Codex audits. **Done in r5** (D113, stale test).
   - Wrong if: the fix round starts without it, or another full suite is called clean while it still fails.
   - Look first: `git diff 83cd090..f355e8e`, the routine-lane model choice in `agents.py`.
7. **Providers-form bugs.**
   - Decided (**done in r5**): both are fixed in that same fix round: the role dropdown cannot pick Claude (CLI), and saving a
     key logs `detail=invalid`.
   - Wrong if: the fix round closes with either still showing.
   - Look first: the providers form in `jarvis_gui/static` and its save route in `jarvis_gui/server.py`.
8. **Live dashboard hangs under test load (v1.1.21 item; CJ 2026-11-16).**
   - Seen: the live dashboard's loopback self-check stops for more than STALE_S (90 s); the core ends it, the
     restarts keep hanging, and it can reach `max_restarts` (failed, durable until `jarvis resume --service dashboard`).
     All 5 windows (10-29, 11-06, 11-12, 11-13, 11-16) started during test activity on this PC (suites, D4, M1 load
     runs); TeamViewer 4 of 5; no power/network events. Cause UNKNOWN (load starving the self-check: HYPOTHESIS).
   - Fix in v1.1.21: root cause from the D4 healthz poll log and `50_HANDOFF/HANDOFF_20261116_v1120_hang_correlation.md`;
     failing test first. v1.1.20 never moves.
   - Look first: `jarvis_engine/dashboard.py` (STALE_S, apply), `jarvis_services/dashboard.py` (self_check, beat_loop),
     the browser tests that coincided (system_monitor, private_access).
   - 2026-11-16 20:10-20:34: the second Apply's D4 ran with healthz polled every 30 s: 49/49 200, no hang.
9. **F1 planner refuses the local model's plans (v1.1.21 fix; CJ 2026-11-16).**
   - Seen: spam-filter task 5 "Filter spam from my inbox": 4 x `no_valid_plan` then `cap`, 0 steps. qwen3:8b
     writes `"expect": {"messages": [...]}`; `[...]` is not JSON (`task_record.py:49-52`); the prompt shows
     `{...}` placeholders (`planner.py:27`); one re-prompt (`planner.py:102-114`; its reply not captured). First reply reproduced 3/3 with the pure
     template (`70_LOGS/v1120_partd_planner_repro.txt`). inbox-watcher needed 4-5 refused attempts (cause UNVERIFIED: repro 1/3);
     the send-card agent planned `"draft_id": "..."`, which the planner ran as a real argument.
   - Also: each refused attempt uses one of runs_per_day (`agents.py:906`, `agent_work.py:150-160`).
   - Fix test-first from the captured line: `C:\Users\cdreh\_investigations\V1120_S4\V1121_FIX_PLAN.md`.

## November 14 — v1.1.20 Checkpoint B PARTIAL, D106 built (UNAUDITED) (2026-11-14 22:15 EST)

CONFIRMED:
- Dev instance on scratch (port 8791), Gmail connected (new cred account 24beea0e…; old 5d7ceaeb… unchanged).
- Step (a): plumbing ok (steps=2, 2 gmail tool_ok, 0 changes), but qwen3:8b's answer FAILED (no senders/subjects).
- D106 (sensitive may use free cloud; auto-mode capped cloud falls through to local) in `f355e8e`; 12 focused
  modules OK; no full suite. Every rewritten test is listed in `50_HANDOFF/HANDOFF_20261114_v1120_cpB_d106.md`.
- Deviation: `git stash` used twice; nothing lost (verified).
- Stash check (fix round 5, 2026-11-15, read-only `git stash list`): **empty**. No stash entry is left from
  the D106 build; nothing was popped, applied or dropped in this round.

Open: r4 READY not yet in 60_AUDIT; D106 audit not run; (b)/(d) blocked on both; (c) not run.

NEXT ACTION: CJ runs the Codex audit of D106 at `f355e8e` (and the r4 re-audit if not finished), using the
handoff's test list (owner CJ).

## November 14 — v1.1.20 fix round 4 DONE: mail taint refuses task and approval cards and free-text notify_cj (2026-11-14 21:37 EST)

CONFIRMED:
- **D105a** (CJ) is recorded in `0f91470`:
  - after mail, `notify_cj` is allowed only through the `mail_notices` path;
  - Gmail Spam/Trash proposal cards are kept.
- **The fix is `6369684`, the final code commit.**
  - `grants.use` refuses free-text `notify_cj` after mail, on any grant and any channel.
  - Nothing is delivered: no card, no notification, no alert.
  - The inbox-watcher notice path still works under taint.
- **Tests:**
  - `test_v1120_s2`: 51 OK;
  - 22 focused modules: Ran 377, OK;
  - **full suite on a clean clone of 6369684: Ran 1980, OK (skipped=18), EXIT 0.**

  It is the only full suite after D105a, per CJ. The release-gate suite is session 4, before install.
- **Earlier in this round:**
  - D105 (`eda681e`) and its fix `2796042`: `MAIL_TAINT_ALLOWED` is now `gmail, use_ai, write_output, notify_cj`.
- The r3 audit's LOW finding is reproduced and then fixed. After a mail read, both card tools are refused
  with `untrusted_mail_cannot_authorize_action`, and no card is created.
- **Tests:**
  - `test_v1120_s2`: 50 OK, including both template fixtures;
  - 22 focused modules: Ran 376, OK;
  - **full suite on a clean clone of 2796042: Ran 1979, OK (skipped=18), EXIT 0.**
- **Handoff** `50_HANDOFF/HANDOFF_20261114_v1120_r4.md`, with the allowlist keep/refuse table.

Open:
- Free-text `notify_cj` after mail taint: closed by D105a.
- The other open items are carried over from the r3 entry below.

NEXT ACTION: CJ runs the Codex re-audit with
`C:\Users\cdreh\_investigations\V1120_S2\CODEX_REAUDIT_PROMPT_v1120_R4.md` (owner CJ).

## November 14 — v1.1.20 fix round 3 DONE: all five audit findings fixed, plan copied into the repo (2026-11-14 18:00 EST)

CONFIRMED:
- **Fixed** (`60_AUDIT/AUDIT_20261114_v1120_s1fix2_s2a.md`):
  - HIGH: the SearXNG pin now covers every startup file (`4654a34`).
  - MEDIUM: the Gmail cap is rebuilt from the journal on resume (`89155d5`).
  - LOW: empty results no longer taint the run.
  - LOW: archive names are matched exactly.
  - LOW: `verify()` checks the lock digest.
- **Handoff** `50_HANDOFF/HANDOFF_20261114_v1120_r3.md`. **Log** `70_LOGS/V1120_S2_ITERATION_LOG.md`, rows R1-R9.
- **Final code commit `c8627f3`:** the pins also record directory links, from the advisor's final review.
- **Connection plan, in the repo now:** `10_DOCS/CONNECTION_PLAN_v1120.md`. The body equals the source,
  sha256 `b7ae66d1...`.
- **Tests:** every new test failed first.
  - 22 focused modules on `c8627f3`: Ran 375, OK.
  - Full suite #1 (953c8bc): 2 failures. One was mine, a docstring escape, fixed in `3f4b328`. The other,
    `test_outbound_cap`, is untouched code and passed alone 3/3.
  - Full suite #2 (`3f4b328`): Ran 1977, OK (skipped=18), EXIT 0.
  - Full suite #3 (`c8627f3`): 1 failure in `test_idea_execution_browser`. It is untouched code and passed
    alone 3/3.
  - **Full suite #4 on a clean clone of the final code `c8627f3`: Ran 1978, OK (skipped=18), EXIT 0.**
  - Installed Jarvis after all four suites: healthz 200, dashboard 200, the JarvisEngine task Running.
    Failed marks were not read (that needs CJ's authorization to read C:\Jarvis).
- **Rule slip:** I listed `C:\Jarvis\current` and `releases\v1.1.19` and read `RELEASE.json` without CJ's
  authorization. This was read-only, to check the release layout for the lock check. Nothing was written.

Untested:
- **A service start under the new `verify()` on a real install.** Existing installs fail `verify()` until
  `install-searxng.ps1` re-provisions them, which happens on its own.
- Carried over: real Gmail, qwen3:8b judgement, the UI in a real browser and tray, the service under the
  real supervisor.

Open:
- `spawn()` passes inherited `PYTHON*` variables (suggestion: drop them).
- The base interpreter is trusted, not pinned.
- After a resume, the run report lists only the changes made since the resume.
- `propose` is not limited to read IDs.
- inbox-watcher needs more than 60 calls a day.
- `test_calendar_connector` fails between 22:00 and midnight.
- `test_a109_sphere_browser` fails intermittently.

NEXT ACTION: CJ runs the Codex re-audit with `C:\Users\cdreh\_investigations\V1120_S2\CODEX_REAUDIT_PROMPT_v1120_R3.md`
(owner CJ). After `VERDICT: READY`: install v1.1.20, then Checkpoint B.

## November 14 — v1.1.20 session 2 part A DONE: built-in search, Gmail slices 4-6, inbox-watcher (2026-11-14 14:05 EST)

CONFIRMED:
- Decisions:
  - D100r1-a: CJ accepted readings 1-5.
  - D101: qwen3:8b only; the agents lane caps are back to 0.
  - D102: 60 calls a day; research-helper gets 4096 tokens.
  - D103: inbox-watcher notifies only through Jarvis notifications and the tray.
  - D104: D-C, D-D and D-E are D96-D98.
- Handoff `50_HANDOFF/HANDOFF_20261114_v1120_s2a.md`. Log `70_LOGS/V1120_S2_ITERATION_LOG.md`, rows S1-S17.
  Last code commit `8364c3c`.
- A1 took the native Windows path. Jarvis's own SearXNG runs as the registered service `searxng` on 127.0.0.1:8891.
  - It verifies the pinned tree, shim, settings and environment before every start.
  - It waits, with a reason, when it is not installed, has changed, finds the port taken, or the profile is offline-only.
  - Its installer (`install-searxng.ps1` / `searxng_provision.py`) is hash-locked and pinned.
    `install-jarvis` runs it best-effort.
  - Live, in a scratch data root, on the final code: 50/50 searches returned results through `research_desk.web_search`
    and the real loopback transport. Stop was clean and freed the port, restart worked, and no process was left.
    CJ's 8888 was never contacted.
- A2:
  - `untrusted_mail` taint (row 5): an allowlist, and it survives a checkpoint resume.
  - Granted label and unlabel (JARVIS/* only), archive and mark_read work only on IDs the run read. They are
    capped per run, journaled, reconciled after a crash, and undoable per batch or per message.
  - mark_spam and trash are propose-only.
  - The hard gate is gone from CJ's click path for action batches; sends stay off.
  - Templates spam-filter and inbox-watcher, both with schedules off. Run reports are written by code.
  - Gmail Review and the grant editor are updated.
- Tests: `test_v1120_s2` 40 OK, `test_v1120_s2_searxng` 21 OK.
- Full suites on clean clones:
  - #1 (fc78980): 3 failures, all mine, fixed in 8364c3c;
  - #2 (8364c3c): 1 sphere browser test failed, untouched code; it passed 3/3 alone;
  - #3 (8364c3c): Ran 1962, OK (skipped=18), EXIT 0.

Untested:
- Real Gmail.
- qwen3:8b's judgement with the new tools.
- The Gmail Review, grant editor and tray UI in a real browser or tray.
- The searxng service under the real supervisor.
- The two UNVERIFIED Google console lines in `10_DOCS/GOOGLE_CLOUD_SETUP_v1120.md`.

Open:
- `propose` is not limited to read IDs.
- (Fixed in round 3: the per-run cap reset on resume; `pyvenv.cfg` was outside the environment pin.)
- inbox-watcher needs more than 60 calls a day on a 30-minute schedule.
- `test_calendar_connector` fails between 22:00 and midnight.
- The intermittent `test_a109_sphere_browser` failure (suite #2).

NEXT ACTION: CJ runs ONE combined Codex audit with
`C:\Users\cdreh\_investigations\V1120_S2\CODEX_AUDIT_PROMPT_v1120_S1FIX2_S2A.md` (owner CJ). After `VERDICT: READY`,
install v1.1.20, then do Checkpoint B with CJ using `10_DOCS/GOOGLE_CLOUD_SETUP_v1120.md` and
`10_DOCS/LIVE_TEST_PLAN_v1120_CHECKPOINT_B.md`.

## November 14 00:55 — v1.1.20 s1 fix round 2 DONE: privacy by query origin (D100r1) (2026-11-14 00:55 EST)

CONFIRMED:
- Commits: D100r1 policy 9c38e4d (CJ-approved), code 71ba6c0 and 9ede737 (advisor final-review fixes). Handoff `50_HANDOFF/HANDOFF_20261113_v1120_s1_fix2.md`.
  Log `70_LOGS/V1120_S1_ITERATION_LOG.md`, rows G1-G17.
- Origins are `cj_typed | ai_chat | agent | watchlist | pilot`.
  - `cj_typed` is set only by the Desk handler (a literal) and by a `/research` that `chat.send` marked. The AST pin
    plus behaviour tests show tool args, model text and request fields cannot obtain it.
- Re-audit HIGH 1 fixed: `Jane Doerling diabetes Albany` from the model asks; from the Desk it is sent.
- HIGH 2 is moot: the Desk `confirm_query` is removed (400).
- MEDIUM pilot: it now goes through the guard (`origin=pilot`), and the new detector flags the old code.
- LOW: `2026 Honda Civic Road Test` is ALLOW.
- Advisor final review caught a street-name regression I introduced in 71ba6c0. Second/Bay/Day street names
  were hidden, and it is fixed in 9ede737 with the probes as tests. Place-name given names are dropped.
- Focused modules: 215 OK. Full suite #3 on a clean clone of 9ede737: Ran 1901, OK (skipped=18), EXIT 0.

Untested:
- The model's web_query card in a real browser after this change.
- Live search after an approval.

Open:
- D100r1 builder's readings 1-5: accepted by CJ on 2026-11-14 (D100r1-a).
- `test_calendar_connector` fails between 22:00 and midnight (pre-existing; fixture event at now+2h).
- The tests listed in handoff G8 changed by policy; Codex must not treat them as weakened.

NEXT ACTION (superseded by the November 14 section above): the combined Codex audit prompt is now written. The fix-round-2-only prompt is `C:\Users\cdreh\_investigations\V1120_S1\CODEX_REAUDIT_PROMPT_v1120_S1_FIX2.md`.

## November 13 evening — v1.1.20 s1 fix pass DONE: chat web privacy (Codex NOT READY findings) (2026-11-13 21:05 EST)

CONFIRMED:
- Code commits c8d181d (choke point and tiers) and 97fb480 (tiers tightened after the advisor's review;
  Confirm-button route fixed). Handoff: `50_HANDOFF/HANDOFF_20261113_v1120_s1_fix.md`. Log:
  `70_LOGS/V1120_S1_ITERATION_LOG.md`, rows F1-F12.
- HIGH fixed: the audit's address reproduction is refused as `private_query`, with no request made.
- MEDIUM fixed: the audit's `/research` reproduction gives `search_called= []`.
- Both reproductions failed on 8d1c9fa exactly as reported. Both are fixed on 97fb480.
- One choke point (`research_desk.guard`) with D100 tiers; `origin=` is required. `EveryCaller` pins the 6 call sites.
- The over-block set (49 ordinary queries) all classify ALLOW, with and without a synthetic contact list.
- `test_v1120_s1_fix` 44/44. 12 focused modules: 166 OK.
- Full suite #6 on a clean clone of 97fb480: Ran 1855, OK (skipped=18), EXIT 0 (`70_LOGS/v1120_s1_fix_full_6.txt`).
  Runs #1-#3 and #5 failed for reasons outside this change; each failed test passed alone 3 times (log F7-F13).

Untested:
- The chat `web_query` card and the Research Desk confirm dialog in a real browser.
- Live search after an approval.

Open:
- CJ decisions (handoff "Decisions for CJ"):
  1. A bare street address (landmarks included) asks for confirmation instead of being blocked. Only a home
     address is BLOCKED.
  2. ALLOW queries from a private chat go out without a click.
  3. The Research Desk sits outside chat taint.
- `test_dashboard_service` hung-dashboard test race (HYPOTHESIS; it errored once).
- Claude Code's shell lacks the ProgramFiles variables: set them before a suite run, or Edge tests error.

NEXT ACTION: CJ runs the Codex re-audit with `C:\Users\cdreh\_investigations\V1120_S1\CODEX_REAUDIT_PROMPT_v1120_S1_FIX.md`
(owner CJ). Session 2 (Gmail) starts only after `VERDICT: READY`.

## November 13 afternoon — v1.1.20 build session 1 DONE: agent runtime, web tools, research-helper (2026-11-13 15:20 EST)

CONFIRMED:
- Slices 1-3 are built (0b6c5eb, c1a5bd7, 7963fa9, bb893ff; docs after). Handoff: `50_HANDOFF/HANDOFF_20261113_v1120_s1.md`.
- Full suite on a clean clone of bb893ff: Ran 1811, OK (skipped=18), EXIT 0. The baseline on ad4de2a was 1767 OK.
- The acceptance file `test_v1120_s1` passes 44/44.
- Model reliability on 20 scripted tool tasks: qwen3:8b 19/20 then 18/20 (native tool calls); Claude (`claude -p`) 17/20 (text protocol).
- Claude calls used: 43 of D94's 100/day.
- Checkpoint A, live on a scratch home against CJ's SearXNG at 127.0.0.1:8888 (already running in WSL): PASS.
  - steps 3, with real web_search plus 2 web_fetch;
  - report citations equal the agent_job_source rows exactly.
  - Report: `C:\Users\cdreh\_investigations\V1120_S1\checkpointA_research_helper_report.md`.
- Installed v1.1.19 is untouched and healthy (healthz 200). Gmail and Calendar gates are unchanged.

Untested: native tools against the real Anthropic API (needs CJ's Anthropic provider routed to the new `agents`
role); chat web tools with a real model in the UI; the chat.js card in a browser.
Open:
- qwen3:8b report quality is weak (drift, an invented link that was flagged, cut off at 2048 tokens).
- Claude for agents needs CJ to enable a provider.
- New agents default to 20 AI calls/day.
- Sub-agents (fake child results, plan row 26) and the claims gate are slices 9-10.
NEXT ACTION: CJ runs the Codex diff audit with `C:\Users\cdreh\_investigations\V1120_S1\CODEX_AUDIT_PROMPT_v1120_S1.md`
(owner CJ). Session 2 (Gmail) starts only after its verdict.

## D94-D99 — CJ's v1.1.20 connection decisions, 2026-11-13

Source: CJ's answers to the run-1 plan
(repo copy `10_DOCS/CONNECTION_PLAN_v1120.md`; original `C:\Users\cdreh\_investigations\V1120_CONNECTIONS_20261113\CONNECTION_PLAN.md`, section 5, D-A to D-F),
given in the v1.1.20 build session 1 prompt.

| ID | Plan ref | Decision |
|---|---|---|
| D94 | D-A | Claude may run the `agents` and `agents_public` lanes with a daily call cap of **100/day**; CJ can change it. Chat stays local-first. CJ accepts that mail content reaches Claude through these lanes. Amends the shipped `cap_per_day: 0` for those two lanes only (D8/D77 otherwise unchanged). |
| D95 | D-B | The search provider is a SearXNG instance on this PC (loopback), **search only** (guardrail row 22). It uses a separate provider transport; the `public_fetch` transport is unchanged and still refuses loopback for page fetches. |
| D96 | D-C | spam-filter may label `JARVIS/Spam` and archive without a per-batch preview. Moves to Gmail Spam and Trash stay behind a preview (both auto-purge). Scopes D91's preview-before-Trash rule. Applies in session 2. |
| D97 | D-D | The Google Cloud app stays in **Testing** during the build and goes to **In production** before spam-filter is scheduled. Session 2. |
| D98 | D-E | D61's "No real sign-in/send this build" is lifted for v1.1.20. Exact per-message send approval on the local PC stays (D61, D81). Sessions 2-3. |
| D99 | D-F | The guardrail calibration table (run-1 plan section 3) is accepted as written. ESSENTIAL rows stay unchanged. Capability is granted per agent by CJ (D49), not refused across the board. |
| D100 | Fix-pass prompt, 2026-11-13 | **CJ's direction:** private detail in search queries is handled in tiers at ONE choke point (`research_desk.guard`) for every caller (chat tool, /research, Research Desk search and report, watchlists, agents). (a) BLOCK clear secrets and identifiers (credentials, card/account numbers, email, phone, street address); never sent, no approval passes it. (b) CONFIRM borderline personal detail (names with private context, health, money, family): CJ sees the exact query and approves it once; agents and watchlists refuse and log. (c) ALLOW everything else, untouched; public companies and people pass. Mail taint is unchanged and now enforced on every chat path, /research included. **Builder's readings, pending CJ:** (1) only an address tied to a home marker ("my home at", "I live at") is BLOCKED; a bare written address, landmarks included, is CONFIRM, because a pattern cannot tell a home from a business; (2) ALLOW queries from a private chat go out without a click, which answers the audit's "confirmation or public sub-lane" with tiers; (3) the Research Desk page is CJ's own and sits outside chat taint; (4) names are matched only as full saved contacts. Residual: a bare name that is not a contact, or a paraphrased detail, can still read as ALLOW. |
| D100r1 | Fix round 2 prompt, 2026-11-13 (CJ-approved policy; revises D100) | **The check depends on who wrote the query.** The risk guarded is Jarvis composing a search that carries CJ's private details without CJ knowing; CJ searching for things himself is not a risk to guard. **CJ-AUTHORED** (`cj_typed`: text CJ typed himself in an authenticated session: Research Desk search/report, a `/research` CJ types in chat): sent as typed. Only exception: BLOCK accidental secrets (passwords, API keys/tokens, card/account numbers). No CONFIRM tier, no approval card. Mail taint does not apply to text CJ typed himself. **AI-AUTHORED** (`ai_chat`, `agent`, `watchlist`, `pilot`: any query the chat model, an agent, a watchlist or any automated path composes): full D100 tiers. BLOCK clear identifiers (credentials, card/account numbers, email, phone, "my home at / I live at" addresses, text copied from mail or private files). CONFIRM personal details: a bare street address; a person-name-like pattern (two or more capitalized words reading as a personal name, or any saved contact name) combined with private context (health, medication, diagnosis, money/debt/salary, legal trouble, family relation words), whether or not the name is a saved contact. ALLOW everything else with no click. Mail taint refuses AI-authored search entirely, unchanged. Unattended paths (agents, watchlists, pilot) treat CONFIRM as refuse and log the reason. **Origin is decided by the code path, never by model text; a model cannot claim CJ authorship.** Resolves the audit's "bare address should be BLOCK" finding: AI-authored bare address = CONFIRM; CJ-authored = sent. The Research Desk approval card and `confirm_query` are removed. **Builder's readings, pending CJ:** (1) first-person words with a health/money/family/legal term stay CONFIRM for AI-authored queries (D100(b) names health, money, family); (2) a saved contact name with no private context is ALLOW (supersedes D100 reading 4); (3) the CJ-typed secret check also blocks a US SSN pattern (an accidental secret, not on CJ's list); (4) "reading as a personal name" = a first word from a common given-name list, or a saved contact name, followed by a capitalized word, so public figures with common first names plus private context ("Donald Trump lawsuit") now ask for AI-authored queries; (5) a year-like number (1900-2099) counts as a house number only when the street suffix ends the phrase (comma, end, or lower-case word), so "2026 Honda Civic Road Test" is ALLOW. |
| D100r1-a | CJ, 2026-11-14 (session 2 part A prompt reply) | CJ **accepted all five D100r1 builder's readings** (1)-(5) above as written. They are policy now, no longer pending. |
| D101 | Session 2 part A prompt, 2026-11-14 | **Model: qwen3:8b for everything; no Anthropic API provider and no other cloud provider.** Revises D94: the `agents` and `agents_public` lanes go back to `cap_per_day: 0` (local only), and the root `jarvis` cap returns to 0. Mail content therefore never reaches a cloud model through the agent lanes. Templates use `model: local`. |
| D102 | Session 2 part A prompt, 2026-11-14 | **Agent defaults:** 60 AI calls/day for new agents (was 20). research-helper answer limit 4096 tokens (session 1 shipped 2048). |
| D103 | Session 2 part A prompt, 2026-11-14 | **inbox-watcher notifies through Jarvis notifications only** (the PC tray and the dashboard's notification center). No email, no phone push; phone push is backlog. |
| D105 | Fix round 4 prompt, 2026-11-14 (CJ decision; reverses session-2 builder default #5) | **After mail text enters a run (`untrusted_mail`), `create_task` and `create_approval` are refused**, the same as after web text. Reason: an email must not be able to put an approval request in front of CJ, or queue work for other agents, through Jarvis. `notify_cj` through the code-checked inbox-watcher `mail_notices` path stays allowed. Resolves `60_AUDIT/AUDIT_20261114_v1120_r3.md` LOW (plan row 5). |
| D105a | CJ, fix round 4 decisions, 2026-11-14 (amends D105) | (1) **After `untrusted_mail`, `notify_cj` is allowed only through the code-checked `mail_notices` path** (`{message_id, rule}`). Any free-text `notify_cj` is refused with `untrusted_mail_cannot_authorize_action`, and nothing is delivered on any channel. (2) **Gmail Spam/Trash proposal cards stay allowed after mail.** They are code-written from an exact preview, and nothing changes until CJ clicks. |
| D106 | CJ, Checkpoint B session, 2026-11-14 (revises D8/lanes.py's sensitive rule and D101's local-only model choice) | After step (a) showed qwen3:8b losing the task on real mail, CJ: "we are changing that constraint". Answers: provider **"any that can handle them, also we can talk about upgrading qwen to a better model"**; scope **"All sensitive data"**; timing **"Now, then re-run (a)"**. So the **sensitive class may use `free_cloud` providers** as well as local and claude, for all sensitive data (AITOOLS, work, memory, mail). The $0 spend policy (D25 #4) is NOT changed by this row, so `paid_cloud` (for example OpenAI) stays refused. Shipped provider and lane caps are unchanged (still off/0); CJ enables a provider and sets caps at runtime. Steps (b) and (d) wait for a Codex audit of this change as well as the r4 READY. |
| D107 | CJ, v1.1.20 session 3 prompt, 2026-11-14 (item 2) | **F0, capability-first behind ONE permission layer.** Every action path (chat tools, agent tools, Research Desk, watchlists, pilot, scheduler, sub-agents, GUI actions) goes through a single central check (grants plus approvals); a test fails if any path bypasses it. Two profiles in config: `dev` (permissive, for the dev instance and fakes) and `live` (the current tightened defaults). Switching profile is config, not code. **Always gated in every profile: send, permanent delete, spending money.** Shipped default profile = `live`. |
| D108 | CJ, v1.1.20 session 3 prompt, 2026-11-14 (items 3 and 7) | **F1, task planner plus a persistent task record:** every multi-step agent run writes a plan (numbered steps, each with an expected output and a check) to the DB before executing; each step's check result (pass/fail plus evidence) is recorded; the record, not model context, is the source of truth; resume from the first unfinished step after a crash, quota cap, 429 or D106 auto fallback. The record is the later source of truth for session 4's claims gate. **F2, memory plus event loop:** design and skeleton in v1.1.20, full build in v1.1.21. |
| D109 | CJ, v1.1.20 session 3 prompt, 2026-11-14 (item 9) | **Test suites run at NORMAL priority** (not BelowNormal). Add perf and lag checks with thresholds. |
| D110 | CJ, v1.1.20 session 3 prompt, 2026-11-14 | **Groq for the agents lane:** Custom OpenAI-compatible, `https://api.groq.com/openai/v1`, model `openai/gpt-oss-120b`. Shipped disabled with cap 0 in the default config; CJ enables it and sets the cap at runtime. No local model upgrade now. |
| D111 | CJ, v1.1.20 session 3 prompt, 2026-11-14 | **Keep the dev Gmail tokens** (Credential Manager account `24beea0e…`) until checkpoint B finishes. |
| D112 | CJ, 2026-11-15 10:54 (fix round 5 prompt; reverses the s3 shared step budget) | **Each child agent gets its OWN step budget**, independent of the parent's: the child's own `caps.steps` (default = the agent default, 20), enforced by the child's run loop and recorded on the parent's step in the F1 task record (`child`, `child_budget`, `child_steps`). The S3 audit HIGH "a child can exceed the root's shared step budget" is a **policy flip, not a defect**. Structural limits kept: depth <= 2, <= 3 child runs (counted per root run, as built). **Run-wide hard ceiling** (runaway backstop): the parent's optional `caps.run_steps` if CJ sets one, otherwise parent budget + the budgets of the children started; never above `subagents.MAX_RUN_STEPS` = 200 (= 50 x (1 + 3)). Hitting it stops the whole tree with reason `run_step_ceiling` (plain text in `agents.RUN_WHY`). Per-agent rate caps (also counted against every ancestor) and daily AI-call caps still apply; provider caps stay in the wrapper. **Builder default, CJ to confirm:** the optional `run_steps` cap is settable by edit/CLI only; the agent console has no field for it yet. |
| D113 | Fix round 5 prompt, 2026-11-15 (the prompt names it "ADR-112 policy flip"; D112 was already taken by the budget row) | **D106 test policy flip.** `test_a109_local_ai.Agents.test_agents_use_the_routine_model` still encoded the pre-D106 rule that an AUTO agents-lane call must reach local. Stale test, not a code bug (the D106 audit agrees). Old: `wrapper.call("agents", ...)` in auto mode, then `self.local.calls[-1]` model == `qwen3:8b`. New: the control call is forced with `mode="local"` and must add exactly one local call with `qwen3:8b`; a second AUTO call must be served by `groq` with no local call (D106: enabled free cloud may serve; fallback to local on cap/429/down stays covered in `test_local_lane`). |
| D104 | Session 2 part A prompt, 2026-11-14 | Re-stated in the prompt and already recorded: D-C = D96 (JARVIS/Spam label plus archive with no per-batch preview; Gmail Spam and Trash behind a preview; never permanent delete), D-D = D97 (Testing during the build, In production before any scheduled agent run), D-E = D98 (D61's no-sign-in/send lifted for v1.1.20; per-message send approval stays; sends are session 3). No new rows for them. |
| D114 | CJ, overnight install prompt, 2026-11-15 (overrides D92 for this one install; modeled on D93) | CJ waives Full qualification and the independent Codex re-audit for an unqualified local install of v1.1.20 on 2026-11-15/16, overriding D92 for this install only. Codex re-audits the installed commit on the morning of 2026-11-16; the v1.1.20 tag is created only after that audit is READY. Same status as the v1.1.18 D93 install. Conditions carried in the same prompt: the combined fix round (s4 audit findings + verified ultrareview findings) lands first; ONE clean Full suite on a clean copy of the final code commit at NORMAL priority before install; no audit file is created or edited and READY is never written for this commit by the builder; no code-enforced check is bypassed or weakened (if the only way to install is bypassing one, the install stops); acceptance is left blank (pending) for CJ to test and type ACCEPTED in the morning. |
| D115 | CJ, 2026-11-16 09:19 EST (v1.1.20 audit-to-ACCEPTED prompt) | CJ's words: "we were supposed to remove my signing and any of my physical interactions with the install; it should be self iterative." **Standing approval for v1.1.20 on the qualified path.** It replaces CJ's signature, CJ running Apply, CJ typing ACCEPTED, the key test-restore by CJ, and the per-step C:\Jarvis read authorizations. It pre-authorizes ONE Apply and, if step 11 or the automated live checks fail, the P-10 rollback (CJ accepts that a rollback loses data written after install). CJ also accepts all 8 builder defaults in `50_HANDOFF/HANDOFF_20261116_v1120_install.md`. **Unchanged hard lines:** a READY Codex audit and every code-enforced check (the release tool and installer are never edited or bypassed); no email send without CJ's click; no permanent delete; no `--force`; a tag is never moved or deleted; a secret is never printed or logged; no `git stash`/`git reset`. Signature lines in the runbook/playbooks read "Approved under D115 (CJ standing approval, 2026-11-16 09:19 EST; no manual signature)"; `SIGN_v1120.ps1` is not run. |
| D115-A1 | CJ, "approved via chat 2026-11-16 18:26 EST" (after the failed D4 at 16:15) | Amendment to D115, ONCE: (a) removal of ONLY `C:\Jarvis\releases\.staging-v1.1.20`, after a reparse-point check finds none; (b) ONE more `RELEASE_v1120_STEP10.ps1 -Apply` of the same tag v1.1.20, only if gate G passes (fresh clean clone of the tag commit: system_monitor every_node browser test alone 3 of 3 and private_access browser test alone 3 of 3; live v1.1.19 health checked after). No separate Full suite: the second Apply's D4 is the Full run. D4 fails again -> STOP, no third Apply. Everything else in D115 and its hard lines unchanged. |
| D116 | CJ, via chat 2026-11-17 05:32 EST (v1.1.21 fix-round-to-ACCEPTED prompt) | **D115's standing approval carries to v1.1.21 on the qualified path, same terms:** no manual signature; the builder runs backup-now + the AUTO test-restore, STEP10 and ONE `-Apply`, and records ACCEPTED after the automated live checks. The P-10 rollback is pre-authorized ONLY for an unhealthy install or a failed step 11 (not for an agent/plan failure). **Same hard lines:** a READY Codex audit and every code-enforced check; no send without CJ's click; no permanent delete; no `--force`; never move/delete a tag; no secret printed; no `git stash`/`git reset`; no Codex with its sandbox off. **Scope:** v1.1.21 = v1.1.20 + Fix 1 (planner placeholders), Fix 2 (refused plans and runs_per_day), Fix 3 (dashboard hang reproduction harness) only; the F2 full build moves to v1.1.22. **Fix 2 policy (CJ):** a refused plan (`no_valid_plan`) does not consume `runs_per_day`; the task stops retrying after 2 identical `no_valid_plan` reasons with a plain-language reason on the task; `ai_calls_per_day` still counts every model call (runaway backstop). Signature lines read "Approved under D116". |
| D116-A1 | CJ, via chat 2026-11-17 (after the READY audit) | Clarifies D116: **"no Codex with its sandbox off" binds the builder launching the Codex CLI only; audits CJ runs in his own Codex app session count.** The v1.1.21 fix-round audit (`60_AUDIT/AUDIT_20261117_v1121_fixround.md`, run in CJ's Codex app with filesystem sandboxing disabled) therefore satisfies the READY gate. The builder still never runs the Codex CLI with its sandbox off. |
| D116-A2 | CJ, via chat 2026-11-17 11:27 EST | Raise spam-filter caps now through the normal agent edit path (console/CLI, not the DB): `runs_per_day` 50 (current code max), `ai_calls_per_day` 200 (code max). Do not reset or edit any counter rows. Run the spam-filter live check now (plans first try, label JARVIS/Spam + archive within the 20 cap, undo one move, answer passes the claims gate, health green after). If it passes, turn ON the schedules (spam-filter label + archive max 20/run; inbox-watcher deliver mode); acceptance stays PENDING for the send card. v1.1.22 plan: raise the `runs_per_day` ceiling to 200 (CJ wants at least 60), keep `ai_calls_per_day` max 200, make both easy to change from the agent card. Cancel the 19:00 background wait once the check has run. |
| D117 | CJ, via chat 2026-11-17 11:44 EST | **D116's standing approval carries to v1.1.22 on the same terms and hard lines.** v1.1.22 = v1.1.21 + exactly, each test-first (fail on the v1.1.21 tag commit `391e931`, then fix): (1) send card: empty and whitespace-only args are "not known yet", deferred like null; propose_send uses the draft_id step 1 returned. (2) spam safety on the Gmail change path: (a) label/archive/mark_spam may only use ids a classify step in the SAME run flagged, any other id refused (read-ids rule stays); (b) circuit breaker: flagged > 30% of messages scanned in the run, or > 10 in one run -> NO change, pause the agent, one notice to CJ with the counts; both thresholds editable on the agent card; (c) label-only mode: spam-filter ships with archive OFF (label JARVIS/Spam only), one toggle on the agent card turns archive on, undo unchanged; (d) classify with Groq `openai/gpt-oss-120b` when a Groq key is present and enabled (D106), fallback qwen3:8b, no key -> local only; (e) precision test on a fake mixed inbox (clear spam, newsletters, real personal/work mail): no real mail labelled; report precision/recall on the local model. (3) caps: hard maximums move out of code into settings: runs_per_day max 1000, ai_calls_per_day max 5000; defaults spam-filter 96 runs/day, inbox-watcher 288; per-run change cap 20 unchanged; editable "Limits" box on the agent card showing use vs limit; runaway alarm: an agent using > 3x its 7-day daily average (min 50 runs) is paused and CJ notified. (4) responsiveness: (a) latency stopwatch: chat first-token time, model queue wait, model-busy time, on the dashboard, covered by a perf test with thresholds; (b) hard timeouts + cancel on every model and tool call, visible "busy with X - cancel"; (c) CJ's chat jumps the local-model queue; background agents run one at a time and yield to chat. (5) stale "Waiting for your OK": control.py counts only open held rows for the current fingerprint; close the 2026-11-09 row as superseded (logged, not deleted). (6) the 2 LOW items of `AUDIT_20261117_v1121_fixround.md`. **Out of scope (v1.1.23):** F2 full build, WATCH LIST 8 cause, auto-send step 1, the D117-two-lane release-tool change. Then ONE Full suite on a clean clone, release docs (rollback target v1.1.21), Codex audit prompt in `C:\Users\cdreh\_investigations\V1120_S4\` (CLI once, else CJ). After READY: tag, backup + AUTO test-restore, ONE -Apply with healthz poll, step 11, live checks (send card created and expired unsent; spam-filter label-only on the real inbox: small flagged set, breaker not tripped, undo one label; inbox-watcher; claims gate; latency numbers). All pass: ACCEPTED for v1.1.22, schedules ON (spam-filter label-only, inbox-watcher deliver). Any fail: no rollback unless unhealthy; schedules off; fix plan. |
| D117-A1 | CJ, via chat 2026-11-17 (before the fix round) | CJ saved a Groq key in Providers (Test Connection done by CJ). On live v1.1.21: confirm the key exists (never read or print it), enable the gpt-oss-120b provider for the agents lane with Groq's free-tier limits as the cap (report the values), run the routing check (Groq serves, local fallback works), and leave the orphan unlabelled provider credential for CJ to remove later (list it). |
| D118 | CJ, via chat 2026-11-17 20:40 EST | Gmail changes leave the planner. Use a fixed spam sweep with full-set breaker before changes, journal-backed reporting, dry run and fresh restart. Use a fixed single-draft send-card workflow. Refuse Gmail change steps and change proposals in planned, legacy and child runs. D117 approval terms and hard lines continue, including zero spend and 20 changes per run. |
| D119 | CJ, via chat 2026-11-18 07:49 EST | Codex builds v1.1.22. A fresh Claude Code session audits. If Codex stops mid-build, Claude Code finishes from the builder handoff and a different fresh session audits. Do not tag, install or audit during this build. |
| D120 | CJ, via chat 2026-11-18 (v1.1.23 build prompt) | **OpenClaw decision: Option B.** JARVIS continues independently and adopts selected OpenClaw patterns as native code (`C:\Users\cdreh\_investigations\JARVIS_VS_OPENCLAW_20261111\REPORT.md` + `CODEX_AUDIT.md`). No fork, no dependency, never ClawHub or third-party OpenClaw skills/plugins. The isolated trial is not pursued. Already built: R2 search, R4 central permission check, R5 sub-agent limits. R1 MCP client is roadmap. |
| D121 | CJ, via chat 2026-11-18 (v1.1.23 build prompt) | **The standing hands-off approval (D117 terms) carries to v1.1.23, same hard lines.** v1.1.23 = v1.1.22 + (1) subscription AI lanes: `claude -p` (signed-in subscription, ANTHROPIC_API_KEY unset in the child or refuse, all CLI tools disabled, empty temp folder) and `codex exec` (ChatGPT sign-in, refuse an OpenAI API key, read-only sandbox, empty temp folder); both behind the central permission check, runtime caps default 0 set by CJ only, never for mail-tainted content (D105/D105a), query privacy by origin (D100r1), hard timeout + cancel, fall back per lane policy and never to a paid API; one real call per lane after install confirming subscription billing; (2) small fixes (a)-(g): chat keep_alive follows the host setting; audit LOW 4 refuse an older-draft delete; audit LOW 1 card limits + skip already-labelled; inbox-watcher runs_per_day fits hourly; research search quality; stray Python 3.10 cache writer; v1.1.22 r1 LOWs. Each test-first (fail on the v1.1.22 tag commit, then fix). **Out of scope:** model switch and research-helper rebuild (v1.1.24, after CJ's Quadro swap), MCP client, F2, auto-send, mail improvements, two-lane release change. This session: no tag, no install. |
| D121-A1 | CJ, via chat 2026-11-18 (updated v1.1.23 build prompt) | **Scope adds item 3, the local model manager + switch (D122)**, and the model switch is no longer out of scope; still out: research-helper rebuild (v1.1.24), MCP client, F2, auto-send, mail improvements, two-lane release change. The install happens after CJ's GPU swap (RTX 3060 -> Quadro RTX 5000, 16 GB): step 8b/11 re-record `nvidia-smi` and press "re-check fit". Leave nothing running at session end (CJ powers the PC down). |
| D121-A2 | CJ, via chat 2026-11-18 (mid-session) | "can we just make sure they work not actually bench them, I don't have my new gpu in yet": item 3f is reduced to a works check for the new models (qwen3:14b had already finished its full bench; kept). The default-model choice (3f's last sentence) waits for a bench on the Quadro RTX 5000; the shipped default and the live selection are not changed in v1.1.23. |
| D122 | CJ, via chat 2026-11-18 (changes D71) | **Jarvis's local model becomes CJ-switchable.** CJ may add ANY Ollama model by name; each added model is digest-pinned when added and can be selected only while its digest still matches. qwen3:8b stays the fallback. Agents, plans, tools and chat can never add, remove or switch models. Seed list: qwen3:8b, qwen3:14b, gpt-oss:20b. The default is the best benchmarked model that fits 100% on GPU on the current card and is at least as good as qwen3:8b on plans, spam precision and send-card binding. |
| D123 | CJ, via chat 2026-11-20 07:55 EST (v1.1.23 install prompt) | **D121's standing approval carries to the v1.1.23 install on the qualified path, same terms as D117:** no manual signature; the builder runs backup-now + the AUTO test-restore, STEP10 and ONE `-Apply`, and records ACCEPTED after the automated live checks; P-10 rollback pre-authorized ONLY for an unhealthy install or a failed step 11. **Hardware (CJ's statement):** Quadro RTX 5000 16 GB replaced the RTX 3060 12 GB; driver 621.24; Ollama confirmed 100% GPU (CUDA0 buffers in server.log) on 2026-11-20. **CJ's choice under D121-A2:** default local model `qwen3:14b` (from the yay/nay list), applied in this run through the model manager's documented path, only if it runs 100% on the GPU at the current OLLAMA_NUM_PARALLEL and plans validly on the first try; otherwise qwen3:8b stays and the reason is recorded. OLLAMA_NUM_PARALLEL and OLLAMA_KEEP_ALIVE are recorded, not changed. Subscription lanes: ONE real call each, the cap raised to 1 for the call and back to 0 after. Hard lines unchanged: READY audit + every code check, no send without CJ's click, no permanent delete, $0 spend, no ANTHROPIC_API_KEY, no `--force`, never move/delete a tag, no secrets printed, no `git stash`/`reset`, no Codex CLI with its sandbox off, never edit/bypass the release tool or installer gates. |
| D123-A1 | CJ, via chat 2026-11-20 (after the D4 stop) | **Fix plan steps 1-2 approved, once:** (1) diagnose the Edge slowdown; step 1 also checks the whole machine read-only: CPU clock and temperature under sustained load (the failed test running), the active Windows power plan, RAM speed vs rated (XMP), to rule out CPU/thermal throttling or a BIOS reset from the rebuild before blaming the GPU driver; report findings; any BIOS change or physical fix is CJ's (builder gives exact steps). (2) Any Windows/driver setting changed: before/after values recorded in 70_LOGS, reversible; no driver install, downgrade or uninstall. If the failed test then passes 3 of 3 alone: removal of ONLY `C:\Jarvis\releases\.staging-v1.1.23` after a reparse-point check, and ONE more `RELEASE_v1123_STEP10.ps1 -Apply` of the same tag v1.1.23. D4 fails again -> STOP, no third Apply. D123 terms and hard lines otherwise unchanged. |
| D124 | CJ, via chat 2026-11-20 13:30 EST (v1.1.24 build prompt; fix plan step 3) | **v1.1.23 is skipped; v1.1.24 carries all v1.1.23 changes plus the browser-test renderer fix.** Tag v1.1.23 stays as-is (never moved or deleted). **Browser tests draw on the real GPU.** The Quadro RTX 5000 is fixed hardware; if the GPU ever changes, the browser tests are re-baselined then. CPU software drawing (SwiftShader) is a fallback only when no hardware GPU is visible (e.g. a sandbox). No new load/stress test. **Every full suite records CPU use per process** (total CPU %, top 5 processes, GPU util/VRAM, live healthz and heartbeat age, every 10 s) so we learn what maxes out the machine. Scope of this session: build up to a clean full suite and a handoff ready for the Codex audit (no tag, no install). Hard lines unchanged: READY audit + every code check before install, no send without CJ's click, no permanent delete, $0 spend, no ANTHROPIC_API_KEY, no --force, never move/delete a tag, no secrets printed, no git stash/reset, no Codex CLI with sandbox off, never edit/bypass release tool or installer gates. `C:\Jarvis\releases\.staging-v1.1.23` and the u4 scratch folder stay untouched (listed for CJ). |
| D124-A1 | CJ, via chat 2026-11-20 16:03 EST (v1.1.24 small fix round, under D124) | **Fix the 3 LOW findings of `60_AUDIT/AUDIT_20261120_v1124.md` before install.** (1) Every docstring/comment/handoff line that says "one probe" is corrected: one renderer selection per process, up to two probes (D3D11, then SwiftShader); behavior kept. (2) The per-run log field is renamed so it reads as the selected renderer (`renderer_selected=`); no per-browser re-measurement; tests that read it updated. (3) `40_TESTS/suite_cpu_recorder.py` gets an optional `--live-db` path (default `C:/Jarvis/home/data/jarvis.db`), still opened `mode=ro`; test first. `20_SRC`/`30_SCRIPTS` unchanged (`git diff adc54f9 HEAD -- 20_SRC 30_SCRIPTS` empty). Focused set only (expect 131 OK); no full suite (install D4 runs it). No install, no tag; D124 hard lines unchanged. |
| D125 | CJ, via chat 2026-11-20 23:12 EST (v1.1.24 install prompt) | **The standing hands-off approval carries to the v1.1.24 install on the qualified path, same terms as D117/D123:** no manual signature; the builder runs backup-now + the AUTO test-restore, STEP10 and ONE `-Apply`, and records ACCEPTED after the automated live checks; P-10 rollback pre-authorized ONLY for an unhealthy install or a failed step 11. **Default local model qwen3:14b applies at install** through the model manager's documented path (CJ's D123 condition already met on the Quadro RTX 5000: 100% GPU at OLLAMA_NUM_PARALLEL 1, valid plan first try); NUM_PARALLEL and KEEP_ALIVE recorded, not changed. Beside the Apply, as a separate process (no installer change), `40_TESTS/suite_cpu_recorder.py record` writes `70_LOGS/v1124_d4_cpu.csv`; healthz polled every 30 s during D4; expect D4 2402 tests. Subscription lanes: ONE real call each, cap raised to 1 for the call and back to 0 after. All live checks pass -> ACCEPTED for v1.1.24, v1.1.22 schedules kept as they are; a real fail -> no rollback unless unhealthy, no second Apply, acceptance pending, fix plan. Hard lines unchanged: READY audit + every code check, no send without CJ's click, no permanent delete, $0 spend, no ANTHROPIC_API_KEY, no `--force`, never move/delete a tag, no secrets printed, no `git stash`/`reset`, no Codex CLI with its sandbox off, never edit/bypass the release tool or installer gates. `C:\Jarvis\releases\.staging-v1.1.23` and the u4 scratch folder stay untouched. Signature lines read "Approved under D125". |
| D126 | CJ, via chat 2026-11-21 10:09 EST (v1.1.24 acceptance + v1.1.25 build prompt) | **v1.1.25 scope = three items:** (1) Gmail authorization failure alert: any Gmail call failing authorization (expired/revoked token, invalid_grant) tells CJ once per failure streak through existing notice channels (dashboard notification and any inbox-watcher channel that does not need Gmail), naming the fix ("Reconnect Gmail in Settings"); doctor/health shows Gmail auth status; a cleared notice when auth works again; no email sent, no retries that hammer Google. (2) gpt-oss planner adapter: accept gpt-oss:20b's native tool-call replies (Ollama `tool_calls` / its built-in format) and convert them to the normal plan; every existing parse_plan check unchanged (grants, tool allowlist, step limits, refusals), no path lets a plan skip grants; test-first with captured replies (no mail text); bench 10 standard planner prompts on gpt-oss:20b, qwen3:14b, qwen3:8b (first-try valid-plan rate, tok/s, VRAM, % GPU); default model NOT changed (CJ switches in the model manager). (3) Model manager LOW: after a "Test load" the model's keep-alive follows the host setting (24h), not 30 min; test-first. Build up to a clean full suite (recorder beside it, `70_LOGS/v1125_suite_cpu.csv`) and a handoff for the Codex audit; no install, no tag. **Google OAuth (CJ's statement):** CJ moved the Google OAuth app from Testing to **In production** (unverified, personal, 1 of 100 users; verification deliberately not requested) and reconnected Gmail at 10:09 EST ("Gmail is connected to Jarvis"). Whether tokens now survive past 7 days is HYPOTHESIS until 2026-11-28. v1.1.24 acceptance (D125) continues first: read-only Gmail auth check, then spam sweep (label-only) + inbox-watcher live checks; pass -> ACCEPTED under D125, schedules unchanged. D125 hard lines unchanged; `.staging-v1.1.23` and the u4 scratch folder stay untouched. |
| D127 | CJ, via chat 2026-11-21 13:11 EST (v1.1.25 install prompt) | **The standing hands-off approval carries to the v1.1.25 install on the qualified path, same terms as D117/D123/D125:** no manual signature; the builder runs backup-now + the AUTO test-restore, STEP10 and ONE `-Apply`, and records ACCEPTED after the automated live checks; P-10 rollback pre-authorized ONLY for an unhealthy install or a failed step 11. **The audit LOW of `60_AUDIT/AUDIT_20261121_v1125.md` (a Gmail API 401 does not suppress the next scheduled attempt) is deferred to the next build.** Default local model stays qwen3:14b. Beside the Apply, as a separate process (no installer change), `40_TESTS/suite_cpu_recorder.py record` writes `70_LOGS/v1125_d4_cpu.csv`; healthz polled every 30 s during D4; expect D4 2435 tests. Subscription lanes: ONE real call each, cap raised to 1 for the call and back to 0 after. All live checks pass -> ACCEPTED for v1.1.25, schedules kept as they are; a real fail -> no rollback unless unhealthy, no second Apply, acceptance pending, fix plan. Hard lines unchanged: READY audit + every code check, no send without CJ's click, no permanent delete, $0 spend, no ANTHROPIC_API_KEY, no `--force`, never move/delete a tag, no secrets printed, no `git stash`/`reset`, no Codex CLI with its sandbox off, never edit/bypass the release tool or installer gates. `C:\Jarvis\releases\.staging-v1.1.23` and the u4 scratch folder stay untouched. Signature lines read "Approved under D127". |
| D128 | CJ, via chat 2026-11-21 18:19 EST (v1.1.26 build prompt) | **"Functional Jarvis" = 4 sections, in this order:** (1) mail actually moves, (2) research helper with real citations, (3) sub-agents proven live, (4) auto-send step 1. **v1.1.26 is Section 1.** **New, narrow grant (approved, not a finding):** the spam-filter agent may move high-confidence spam to Gmail Spam (add `SPAM`, remove `INBOX`). Reversible, journaled, undoable. No Trash, no delete, no other label moves, and no other agent gets it. Auditors check that the grant is exactly this scope. v1.1.26 build items, each test-first: (1) the deferred v1.1.25 audit LOW: a Gmail API 401 joins the auth-failure streak and scheduled Gmail attempts pause until an auth check passes, with the existing alert/clear behavior unchanged; (2) spam-filter moves only high-confidence spam to Spam through the D118 fixed workflow path, "unsure" is never touched, and the per-run cap and breaker stay (the breaker counts only high-confidence spam); (3) exact undo: each message's full label set is journaled BEFORE the move, Undo restores exactly that set, per message and per run from the dashboard, and the report reads from the journal; (4) send-card readiness for CJ's real send test after install, tested end to end up to the click, nothing sent; (5) the grant lives in the central permission check, and tests prove that other agents and other labels are refused and that Trash/delete cannot happen through this path. Full suite once on a clean clone with the CPU recorder (`70_LOGS/v1126_suite_cpu.csv`), browser renderer recorded. No install, no tag. Hard lines unchanged: READY audit before install, no send without CJ's click, no permanent delete, $0 spend, no ANTHROPIC_API_KEY, no `--force`, never move/delete a tag, no secrets printed, no `git stash`/`reset`, no Codex CLI with its sandbox off, never edit/bypass the release tool or installer gates. `C:\Jarvis\releases\.staging-v1.1.23`, the u4 scratch folder and the pre-existing uncommitted files stay untouched. |
| D129 | CJ, via chat 2026-11-21 21:45 EST (v1.1.26 fix-round prompt, after Codex NOT READY `82fe0f6`) | **Under D128: CJ keeps Gmail's real Spam label (`SPAM`) as the move target and accepts that Gmail permanently deletes messages left in Spam after about 30 days** (Google help: support.google.com/mail/answer/7015314). This is CJ's accepted consequence of the D128 grant, not a builder-made delete. The move switch stays OFF by default and keeps its warning text. Fix round scope: the two HIGH findings of `60_AUDIT/AUDIT_20261121_v1126.md` (journal keeps no mail text; undo restores exactly the journaled set and reports reverted / inexact / gone, a damaged row fails closed), test-first; existing live `C:\Jarvis` rows are NOT rewritten (count only; a scrub is a separate CJ-approved step). D128 hard lines unchanged. |
| D130 | CJ, via chat 2026-11-22 (received 10:19 EST; v1.1.26 install prompt, after Codex READY `AUDIT_20261122_v1126_r2.md` at `ba3a051`, committed `d9b8d09`) | **The standing hands-off approval carries to the v1.1.26 install (Functional Jarvis Section 1) on the qualified path, same terms as D117/D123/D125/D127:** no manual signature; the builder tags v1.1.26 on the docs-only closing commit that contains the r2 audit (d9b8d09 or a docs-only commit after it; `audit_facts()` must pass: Audited HEAD `ba3a051`, READY, last-line VERDICT), qualifies before push, runs backup-now + the AUTO test-restore (both must pass), STEP10 and ONE `-Apply` with healthz polled every 30 s during D4, then step 11; if the tool refuses: stop and report, no workaround. Live checks: healthz 200; doctor nothing wrong; Gmail auth test passes; spam-move switch shows OFF with the 30-day text; Gmail Review loads (load time recorded); ONE no-action spam-judge preview on live mail (counts spam/not_spam/unsure only, no mail text); send card renders (not sent); version v1.1.26. Read-only: why live failed agent tasks went 64 -> 65 (task id, agent, error class; no mail text; change nothing). All pass -> ACCEPTED (RESUME + RELEASES) and an install handoff; unhealthy -> P-10 rollback per procedure. **CJ's, not done here:** the scrub of the 4 legacy live rows and turning on the spam-move switch. Hard lines unchanged: READY audit before install, no send without CJ's click, no permanent delete, $0 spend, no ANTHROPIC_API_KEY, no `--force`, never move/delete a tag, no secrets printed, no `git stash`/`reset`, no Codex CLI with its sandbox off, never edit/bypass the release tool or installer gates. `C:\Jarvis
eleases\.staging-v1.1.23`, the u4 scratch folder and the pre-existing uncommitted files stay untouched. Signature lines read "Approved under D130". |
| D131 | CJ, via chat 2026-11-24 ("fix first", answering the 2026-11-23 gate stop) | **Build the unsubscribe-length fix before the UI pass.** It is a code change after v1.1.26 was installed, so it ships as **v1.1.27**, and the UI cleanup pass moves to **v1.1.28**. Scope = the fix plan in `50_HANDOFF/HANDOFF_20261122_v1126_install.md` ("Live check 6 failure"), test-first: a message whose unsubscribe value is over-long or not a string no longer refuses the message (so the whole classify / sweep no longer fails), and every other validation is kept. No change to what any action does, no permission or agent logic changes. Build + focused tests + ONE Full suite on a clean clone with the CPU recorder + handoff for Codex. **No install, no tag** (an install needs a READY audit and CJ's go). D128 hard lines unchanged. |
| D132 | CJ, via chat 2026-11-24 11:25 EST ("add judge fix") | **Into v1.1.27, test-first: (1) judge fail-safe:** a message the spam judge cannot answer (empty, malformed, refused, every provider capped) becomes "unsure": no label change, never moves mail, never counts toward the breaker; the run continues and the report counts "unjudged". **(2) Diagnose why gpt-oss:20b (CJ's chosen main brain) returns blank answers** with NON-mail test prompts only; record the judge's model settings; test the HYPOTHESIS that its reasoning uses up a small token budget. If it is configuration: fix test-first (e.g. low reasoning for classification, enough tokens, one retry on empty content, then "unsure") and show the before/after empty rate on N test prompts; if not configuration, report only. Also report what was running at the 1/189 missed health check (report only). **(3) Routing proposal, design only** (see D133). Then re-pin if needed, ONE Full suite on a clean clone with the CPU recorder (`70_LOGS/v1127b_suite_cpu.csv`), update the v1.1.27 Codex handoff. Hard lines unchanged ($0 spend, no ANTHROPIC_API_KEY, no secrets printed, no send without CJ's click, etc.). |
| D133 | CJ, via chat 2026-11-24 11:25 EST | **PROPOSED, NOT APPROVED.** CJ wants free cloud APIs as the primary brain for heavy work and the local model (gpt-oss:20b) for quick, decision-level work; cap handling = rotate providers, then local, then unsure/defer, never a failed run; keys only in Credential Manager; model swap stays (gpt-oss, qwen3:14b, qwen3:8b); the mail-privacy rule is CJ's choice. Design only: `10_DOCS/PROPOSAL_brain_routing_v1.md`. No code until CJ approves. |
| D134 | CJ, via chat 2026-11-25 (received 13:00 EST; v1.1.27 install prompt, after Codex READY `AUDIT_20261125_v1127.md` at `384cdd4`, committed `bfca6ec`) | **The standing hands-off approval carries to the v1.1.27 install on the qualified path, same terms as D117/D123/D125/D127/D130:** no manual signature; the builder tags v1.1.27 on the docs-only closing commit that contains the audit (bfca6ec or a docs-only commit after it; `audit_facts()` must pass), qualifies before push, runs backup-now + the AUTO test-restore (both must pass), STEP10 and ONE `-Apply` with healthz polled every 30 s during D4, then step 11; if the tool refuses: stop and report, no workaround. Live checks: version v1.1.27; healthz 200; doctor nothing wrong; Gmail auth test passes; spam-move switch OFF with the 30-day text; send card renders (not sent). **Live spam filter:** let the next scheduled spam-filter run complete (or trigger one normal run with the move switch OFF); record run status, counts of spam / not_spam / unsure / unjudged, which lane answered (Groq vs local gpt-oss), any blank-then-retry, no mail text; pass = the run completes with no `tool_error` / `incomplete_spam_judgement`; watch one more scheduled run if the first is clean. All pass -> ACCEPTED for v1.1.27 and, if its open item was the spam-filter run, v1.1.26 too (next free D numbers), RELEASES, install handoff. Unhealthy -> P-10 rollback per procedure. **Not done here (CJ's):** the spam-move switch stays OFF, the legacy rows are not scrubbed, provider routing is not changed (D133 stays a proposal). Hard lines unchanged: READY audit before install, no send without CJ's click, no permanent delete, $0 spend, no ANTHROPIC_API_KEY, no `--force`, never move/delete a tag, no secrets printed, no `git stash`/`reset`, no Codex CLI with its sandbox off, never edit/bypass the release tool or installer gates, `-B` on every Python run against C:\Jarvis. `C:\Jarvis\releases\.staging-v1.1.23`, the u4 scratch folder and the pre-existing uncommitted files stay untouched. Signature lines read "Approved under D134". |
| D135 | Claude Code (builder) under D134, 2026-11-25 15:33 EST | **v1.1.27 workflow ACCEPTED.** Every D134 check passed: tag qualified, backup + AUTO test-restore passed, ONE Apply healthy (D4 2522 OK), step 11 all rows pass (again after live checks), live checks pass, two scheduled spam-filter runs on live mail (tasks 248, 250) done/ok with 0 unjudged and no tool_error / incomplete_spam_judgement. Recorded with `jarvis_release.py acceptance` (history.json 20:33:32 UTC). Schedules kept as they are. |
| D136 | Claude Code (builder) under D134, 2026-11-25 15:33 EST | **v1.1.26 workflow ACCEPTED** under CJ's D134 rule: its one open item (D130 live check 6, the spam-filter run) now passes. The passing runs ran on v1.1.27 code (v1.1.26 is the rollback target). Recorded in RESUME and RELEASES only: the release tool records acceptance for the installed current release only. |
| D137 | CJ, via chat 2026-11-25 (v1.1.28 build prompt) | **v1.1.28 scope = (A) UI cleanup + Drabsnarg brand + readability and (B) blank-answer fix for the agent planner and inbox-watcher.** (A) UI only, no change to what any action does and no permission/agent logic: overlay inventory + close-out rules (X, Esc, focus return; confirm cards cancel on X/Esc/click-outside, Send needs the explicit button), brand tokens from CJ's brand pack, Inter / IBM Plex Mono / Big Shoulders fonts vendored locally with OFL licences, WCAG AA contrast both themes, marks (favicon, app/tray icon, header mark), copy voice (humour only in empty/idle states, never in alerts/errors/send cards/confirms/permissions/mail), CJ's 2026-11-25 live-test UI bugs, layout at 900/1280/1920/2560, before/after screenshots, and a Settings -> Appearance "Centerpiece: Sphere / Drabsnarg D (3D)" switch (default Sphere, live, D mode not heavier than the sphere). (B) test-first: the v1.1.27 judge pattern (gpt-oss low reasoning where output holds, adequate num_predict, one retry on blank, then a safe outcome) for planner and inbox-watcher; planning eval at old vs new settings; record local AI queue-wait time per call (measurement only, no routing change). Build + focused tests + ONE Full suite on a clean clone with the CPU recorder + Codex handoff. **No install, no tag.** Facts from CJ the same day: CJ turned **on** `move_spam` for spam-filter and set it to every 30 min (~21:30 EST 2026-11-25); the live send-card test **passed** (email received ~21:26 EST). The builder does not change the spam-move switch state. Hard lines unchanged (D134 list); CJ's brand folder is read-only (copy from it); no routing change (D133 stays a proposal). |
| D138 | CJ, via chat 2026-11-26 (received 06:34 EST; v1.1.28 install prompt, after Codex READY `AUDIT_20261126_v1128.md` at `7a2aa9a`, committed `d85df01`) | **The standing hands-off approval carries to the v1.1.28 install on the qualified path, same terms as D117/D123/D125/D127/D130/D134:** no manual signature; the builder tags v1.1.28 on the docs-only closing commit that contains the audit (d85df01 or a docs-only commit after it; `audit_facts()` must pass), qualifies before push, runs backup-now + the AUTO test-restore (both must pass; this is the schema-46 backup a P-10 would restore), STEP10 and ONE `-Apply` with healthz polled every 30 s during D4, then step 11 (expect schema 47). Live checks: version v1.1.28; healthz 200; doctor nothing wrong; Gmail auth test passes; the new brand theme and fonts load with no external requests; favicon / tray icon updated; Settings -> Appearance shows Sphere | Drabsnarg D (left on CJ's current value); send card renders (not sent); spam-move switch state unchanged from before the install. **Live runs:** watch the next scheduled spam-filter run and the next inbox-watcher run complete; record status, unjudged count, lane, blank answers / retries, `no_answer_twice`, `queue_wait_ms` (min / median / max), no mail text; pass = both complete without `tool_error` / `incomplete_spam_judgement` / blank-answer failure. All pass -> ACCEPTED (next free D), RELEASES, install handoff. Unhealthy -> P-10 rollback per procedure (restoring the schema-46 backup) and report. **Not done here (CJ's):** the spam-move switch, schedules, grants and routing are not changed; the centerpiece setting is not changed (CJ switches it himself). Hard lines unchanged: READY audit before install, no send without CJ's click, no permanent delete, $0 spend, no ANTHROPIC_API_KEY, no `--force`, never move/delete a tag, no secrets printed, no `git stash`/`reset`, no Codex CLI with its sandbox off, never edit/bypass the release tool or installer gates, `-B` on every Python run against C:\Jarvis, never estimate time. `C:\Jarvis\releases\.staging-v1.1.23`, the u4 scratch folder, %TEMP% copies, CJ's brand folder and the pre-existing uncommitted files stay untouched. Signature lines read "Approved under D138". CJ uses the PC during the install. |
| D139 | Claude Code (builder) under D138, 2026-11-26 07:43 EST | **v1.1.28 workflow ACCEPTED.** Every D138 check passed: tag qualified, backup + AUTO test-restore passed, ONE Apply healthy (D4 2547 OK), step 11 all rows pass (again after live checks; live schema 47, backup 46), live checks pass (brand fonts local only, icons, Appearance radios, send card, switch ON unchanged), the next scheduled spam-filter (276) and inbox-watcher (275) runs on v1.1.28 code done/ok with no tool_error / incomplete_spam_judgement / blank-answer failure. Recorded with `jarvis_release.py acceptance` (history.json 12:43:11 UTC). Noted, not a D138 failure class: task 275 needed 3 attempts (2 x Ollama HTTP 500 on the gpt-oss plan call, pre-existing). Schedules, grants and the switch kept as they are. |
| D140 | CJ, via chat 2026-11-26 10:21 EST (v1.1.29 build prompt) | **v1.1.29 = "Functional Jarvis" Section 2 (research helper with real citations) + four fixes; v1.1.30 = the visual follow-up** (Jarvis core node -> 3D Drabsnarg mark, keeping the sphere layout; per-agent 3D icon library + picker). CJ is content with the v1.1.28 rebrand. **Section 2, test-first:** audit what exists first (research_desk, research-helper agent, SearXNG paths) and build only what is missing; method = sub-queries -> existing SearXNG path -> full-page fetch (public_fetch, text only, untrusted) -> chunks -> answer with inline numbered citations to the exact page and quoted passage; a claim without a source is removed or marked "unsupported"; each citation verified (the quoted passage appears in the fetched page). Quick (few sources, short answer) and Deep (more sub-queries/sources, sectioned report) modes with per-run caps on searches, fetches and AI calls (clean stop at a cap). Report saved in Research Desk "Saved reports" with sources, fetch time per source and which AI answered; dashboard start Quick/Deep, progress, cancel. Live proof AFTER the suite, public questions only, read-only otherwise: (a) current stable Ollama version and what changed (quick), (b) Gmail spam-folder retention (deep), (c) SearXNG vs Brave Search API for a self-hosted assistant (deep); record citation-check pass rate and unsupported claims; save the reports. **Fixes, test-first:** (A) status tags Inter 600 uppercase, larger, same token colours, Big Shoulders Stencil only at >= 20 px, contrast table rechecked; (B) a task that fails an attempt but succeeds on retry does not alert; alert only when attempts are exhausted; the failure stays in history; (C) report installed Ollama version vs current stable and cite release notes for the gpt-oss output-parser HTTP 500 (recommend only, install nothing); (D) remove the unused Manrope declaration (audit LOW). **No install, no tag.** Research is public data only (never mail, memory, contacts or other private data in a query or URL). No routing change (D133 stays a proposal). Do not install or update Ollama or any software. Hard lines unchanged (D138 list); tests at NORMAL priority, browser tests GPU-first, `-B` on every Python run against C:\Jarvis, never estimate time; CJ uses the PC meanwhile. Note: the pasted prompt ended mid-word ("TH"); anything after it was not received. |
| D141 | CJ, via chat 2026-11-26 14:09-14:14 EST (v1.1.29 fix round prompt, before the Codex audit; two copies received in this session, the second (complete, with the exact question texts) is the one followed; the first also says the D140 prompt's lost tail after "TH" was the standard THEN/FINISH block) | **v1.1.29 fix round, test-first, no install, no tag; the Codex audit follows on the new HEAD.** (1) **Research freshness:** the research prompts get today's date; prefer the newest dated source and official/primary sources (vendor docs, release notes, gov sites) over aggregators; when sources disagree on a "current"/"latest" fact, state the newest with its date and note the conflict. Proof: re-run question (a); it must answer 0.40.18 (or whatever the newest fetched source says). (2) **Claim support check:** after the quote-on-page check, one local yes/no AI check per claim: "Does this quote, from this page, support this exact claim (same subject/product)?" Fail -> removed and listed as "quote does not support claim". The checks count against the run's AI caps. Proof: re-run (c); the misattributed SearXNG claim must be removed. (3) **Light-theme counter and critical badges:** white text on the red fill; contrast rechecked, all pairs pass. (4) **Runs-per-day cap:** retries of the same task do not count as new runs; the runaway backstop and the per-task attempt limit still apply; tested with inbox-watcher's hourly schedule + retries. Then the three live-proof questions again on a scratch DB (public only; (a) Quick "What is the current stable Ollama version and what changed in it?", (b) Deep "How does Gmail's spam folder retention work?", (c) Deep "Compare SearXNG and Brave Search API for a self-hosted assistant."), the new table next to the old (verified, removed by the quote check, removed by the support check, correctness). Focused tests, re-pin if needed (hashes-only diff), ONE Full suite on a clean clone with `suite_cpu_recorder.py` beside it (`70_LOGS/v1129b_suite_cpu.csv`), renderer recorded; commit + push; handoff with the new audited HEAD and each fix -> test; RESUME and RELEASES. Hard lines unchanged (D138 list). Research is public data only; no routing change; nothing installed or updated (Ollama included); `-B` on every Python run against C:\Jarvis; tests at NORMAL priority; browser tests GPU-first; never estimate time; CJ uses the PC meanwhile. **Builder's readings (open for CJ):** (a) the support check is forced to the local model (`mode="local"`) whatever the agent's model setting; (b) a claim whose support check cannot run (AI cap reached, blank or unreadable twice, refused) is removed too, listed as "support could not be checked" (fail closed, the D132 "unsure" rule); (c) the per-run AI cap now covers the checks: Quick 3 -> 12, Deep 8 -> 40 (every other cap unchanged); the agent's daily AI budget is not changed; (d) "today" is the PC's local date; (e) a task counts one run, on its first counted attempt; the marker is kept 7 days. |
| D142 | CJ, via chat 2026-11-26 14:09-14:14 EST (same prompt, item 5) | **RECORDED ONLY, NOT BUILT in v1.1.29.** CJ amends **D105/D105a**: mail content may go to the **Claude subscription lane only** (the `claude -p` lane of D121); Codex, Groq and every other provider keep the no-mail rule. **Claude becomes the main brain, with local gpt-oss as the fallback; the spam judge stays local.** This is the **v1.1.30 scope**. The visual follow-up D140 had put in v1.1.30 (Jarvis core node -> 3D Drabsnarg mark keeping the sphere layout; per-agent 3D icon library + picker) **moves to v1.1.31**. Until v1.1.30 is built and installed, D105/D105a, D121's no-mail rule for subscription lanes and the current routing apply unchanged (D133 stays a proposal). |
| D143 | CJ, via chat 2026-11-29 19:26-19:27 EST (v1.1.29 r3 fix prompt; resolves `60_AUDIT/AUDIT_20261129_v1129.md` HIGH by routing, not blocking) | **CJ supersedes research's public-only rule** (D140's and D141's "Research is public data only"). **Private questions may be researched.** Private content may go to the **Claude subscription lane** (the `claude -p` lane of D121), the **Groq lane** (CJ's own free key) and the **local model only**; **never to any other provider** (Cerebras, OpenRouter, Codex, and every runtime API provider: Anthropic API, OpenAI, xAI, Gemini, custom). **TEMPORARY compromise** (CJ: "until I have better hardware for models"): revisit when the host GPU / hardware is upgraded. **Web search queries and fetch URLs stay public:** private details never go into SearXNG queries or URLs (D100r1 query_privacy kept). Build, test-first: (1) the auditor's path as a test (a directly queued private research question reaches only Claude subscription, Groq or local); (2) ONE choke point inside the research engine before the first model call of any kind (plan, search-query writing, answer, support check) for every entry path (chat, direct queue, schedule, retry/resume, replay, sub-agent child); classify private vs public with the existing rules (a model classifier, if any, local only); private -> chain Claude subscription, Groq, local, no other provider; public -> unchanged; (3) search boundary: every outgoing search query and fetch URL passes query_privacy, the brain is told to write generic public queries, a query with private details is rewritten or refused, never sent; (4) the lane used per private task recorded in the task record, no question text in logs; (5) tests per entry path (private: only the three lanes and clean queries; public: unchanged); existing entry checks kept (defense in depth). **Not changed:** the Claude lane cap (v1.1.30), D142 (mail to Claude, v1.1.30), D105/D105a, every routing rule outside research. No install, no tag. **Builder's readings (open for CJ):** (a) the agent's own model setting (D44) and CJ's brain mode only NARROW the private chain, never widen it (the live research-helper is `model local`, so private research stays local until CJ sets `auto` and a Claude cap); (b) the private chain is the D143 providers present in the lane's own chain (agents_public: claude, groq, ollama), CJ's runtime role chain is skipped; (c) a question a model wrote (task source chat or delegation) and a run holding mail text stay on the local model while D142 is unbuilt; (d) an accidental secret (secretscan) keeps a private call local; a card / SSN / account number is private content and may reach Claude or Groq (never searched); (e) Research Desk keeps refusing a question with a personal detail at start ("keep existing entry checks"); (f) a private run's query or URL with a private detail is refused, not rewritten; (g) the route record is kept, not pruned. |
| D144 | CJ, via chat 2026-11-29 22:26-22:27 EST ("have it do the next build, I'm going to bed"; unattended overnight prompt) | **Unattended run approved:** v1.1.29 r4 fix -> Codex audit -> v1.1.29 install -> v1.1.30 build -> Codex audit -> v1.1.30 install. **Standing approval on the qualified path, same terms as D117:** no manual signature; the builder runs backup-now + the AUTO test-restore, STEP10 and ONE `-Apply`, and records ACCEPTED after the automated live checks; the P-10 rollback is pre-authorized ONLY for an unhealthy install or a failed step 11. **Audits:** the builder may launch the Codex CLI with `--sandbox workspace-write` only, same model as `AUDIT_20261129_v1129_r2.md` (that session: `gpt-6-sol`, reasoning effort medium; the audit header names no model); Codex writes, commits and pushes its own audit file; lean body-only prompt; verdict exactly READY or NOT READY. CJ's severity policy: blocks READY only for a send, a delete, spending, secret exposure / data loss, a widened grant, or a broken core function; everything else LOW and non-blocking. On NOT READY: fix blockers test-first, focused tests, commit + push, re-audit; at most 2 fix rounds per release, still NOT READY -> STOP and report; LOWs logged in the handoff, not fixed. **Private-run fetch boundary is provenance-based, like D100r1:** a host taken from this run's own search results may be fetched; any other URL (model-built, from the question or from memory) has its full URL checked, hostname included, and is refused if it carries a private detail; every redirect hop is checked the same way. **v1.1.30 scope (D142 built):** mail-taint allowed only for the Claude subscription lane (Codex and every other provider still refuse mail; Groq keeps D143's research-only allowance); brain chain for chat, planner (inbox-watcher included) and research = Claude first, then Groq where D143 allows, then local gpt-oss on refusal / cap / timeout / error; spam judge stays local only; research support checks stay local, only planning and answer writing use Claude; the effective chain shown per job; private entry paths (chat cards, delegated tasks, Research Desk) may run private research on the D143 lanes, the Desk no longer refuses private questions, search / fetch boundaries unchanged; Settings defaults Claude lane cap 100/day, brain mode Claude-first, research-helper lane Claude-first, set through the CJ-actor documented path only if the builder may; if only CJ may, the builder does not bypass and lists the exact Settings clicks; prompt-injection tests with hostile mail text prove plans stay bound by grants, the fixed workflows and CJ's send click; per-call timing (queue wait vs model time, lane) recorded and shown on the dashboard. **Taken unattended on the planning chat's recommendation, CJ to confirm:** in v1.1.30, model-written private questions (chat cards, delegated tasks) and the Research Desk may use the Claude lane for private research like the other entry paths (supersedes D143 builder's readings (c) and (e) for v1.1.30). **Hard lines:** READY audit before any install; no send without CJ's click; no permanent delete; $0 spend; no ANTHROPIC_API_KEY; no `--force`; never move/delete a tag; no secrets printed; no `git stash`/`reset`; no Codex CLI with its sandbox off; never edit/bypass the release tool or installer gates; never edit any 60_AUDIT file or influence a verdict; no software installed or updated. `-B` on every Python run against C:\Jarvis; tests at NORMAL priority; browser tests GPU-first; never estimate time; scratch files in the repo scratch folder, not on C:. Stop rules: a hard line at risk, an audit still NOT READY after 2 fix rounds, an unhealthy install, or usage running out -> stop at a clean point, handoff with the resume point and next prompt, push, ntfy. |
| D145 | CJ, via chat 2026-11-30 11:16 EST (reply to the v1.1.29 install-stop handoff; unattended prompt) | **CJ chose "fix first" (option 1).** v1.1.29 (tag `v1.1.29` on `e44f208`, never installed) is skipped; the tag stays where it is. **v1.1.30 = v1.1.29's changes + the browser-test fix + the planner op-check.** (1) `test_v1128_overlays_browser` at 1280 px: find the real cause (test timing vs product); a product bug is fixed in the product; a timing cause is fixed by waiting on the actual state (overlay removed, toast present), never fixed sleeps; proof: that test alone 10x and 2 Full runs, 0 failures. (2) Planner op-check: a plan step with a tool but no valid op (e.g. `gmail` with `op: null`, tasks 325/346/396) is rejected at plan time; the planner is retried once with the reason; still invalid -> the task ends with a plain reason and no tool call; tests use the recorded failing plan shapes. **Claude-as-main-brain (D142 / D144's v1.1.30 scope) becomes v1.1.31; the visuals become v1.1.32.** **All D144 unattended terms carry to v1.1.30 and v1.1.31** (standing approval on the qualified path like D117: backup-now + AUTO test-restore, STEP10, ONE -Apply, ACCEPTED after the automated live checks, P-10 rollback only for an unhealthy install or a failed step 11; the builder launches Codex audits with `--sandbox workspace-write`, same model as `AUDIT_20261130_v1129_r3.md`; if Codex cannot push, the builder pushes Codex's commit unchanged and says so; CJ's severity policy; max 2 fix rounds per release; D144's hard lines). **Only if `C:\Jarvis\releases\.staging-v1.1.29` blocks the v1.1.30 install:** move it (never delete) to `C:\Jarvis\releases\_to_delete\` and record the move. v1.1.31 phase D items 1-6 = D144's v1.1.30 scope as written (including the "CJ to confirm" item: model-written private questions and the Desk use the D143 lanes), gated on v1.1.30 ACCEPTED. NTFY after each phase and at any stop (no secrets, tokens or mail text). |

| D146 | CJ, via chat 2026-12-01 08:22-08:25 EST (v1.1.32 unattended prompt) | **v1.1.32 = speed fix only.** CJ: opening the inbox-watcher agent page took about 20 s ("really too long"). Fix only speed for now, **nothing graphical / visual**; the 3D icon work (D140 / D142 / D145's "visuals") stays **deferred**. Plus a **one-by-one live check that every feature actually works** (report-only scorecard before and after the install; BROKEN / PARTLY items get a cause + fix plan, not fixed unless a speed cause). **Heavy run approved:** subagents at any tier (Haiku / Sonnet / Opus), in parallel where independent; Codex CLI (`--sandbox workspace-write` only) may be used for second opinions, investigation and reviewing measurements or test plans; **Codex never writes or commits product code or tests**; every release audit is a fresh Codex run that took no part in the build. ntfy messages in plain English (what finished and found, what's next, why). **CJ's settings now (set by CJ):** Claude daily cap 100; brain Claude first, then Groq, then local; chat and research on the main choice; research-helper and inbox-watcher Claude first. **D144 / D145 unattended terms carry to v1.1.32** (standing approval on the qualified path like D117: backup-now + AUTO test-restore, STEP10, ONE -Apply, ACCEPTED after the automated live checks, P-10 rollback only for an unhealthy install or a failed step 11; CJ's severity policy; max 2 fix rounds; if Codex cannot push its audit, the builder pushes Codex's commit unchanged and says so). Speed targets: every page first view <= 1 s and fully loaded <= 2 s on this PC with realistic data, enforced by a performance test; no model call on page open; history paginated; heavy stats cached / background; DB indexes where slow; chat never waits behind agent runs and shows "thinking" at once; a warm `claude -p` only if it keeps every D121 / D142 lane lock (no tools, subscription only, no API key). |
| D147 | CJ, via chat 2026-12-01 10:31 EST (queued during the D146 run; "do NOT interrupt the current phase") | **After D146's Phase F finishes and v1.1.32 is ACCEPTED, continue in the same session: v1.1.33 = fix the Claude-lane bug from the Phase B scorecard** (`70_LOGS/v1132_scorecard_before.md` ranked item 1: the cancel check runs on the outbound worker thread against a thread-bound SQLite connection -> `bad_response`), **plus any other BROKEN items that are small and safe**; test-first; same hard lines; same audit loop (fresh Codex run that took no part in the build, CJ's severity policy, max 2 fix rounds); same install path (D144 / D145 / D146 unattended terms: backup-now + AUTO test-restore, STEP10, ONE -Apply, ACCEPTED after the automated live checks, P-10 rollback only for an unhealthy install or a failed step 11). **Live proof after install:** one chat question, one planner run, one inbox-watcher run and one Deep research question that **Claude actually answers**, with lane and timing recorded. Same ntfy style (plain English: what finished and found, "Next:", why). If v1.1.32 is not ACCEPTED, v1.1.33 does not start. |
| D148 | CJ, via chat 2026-12-02 (CJ: raised at about 07:50 EST) | **research-helper "AI calls a day" = 200** (was 60, the template default), so the D147 Deep-research proof no longer waits for yesterday's calls to age out (the "after 14:30 EST" wait is dropped). The cap stays CJ-only: the builder never changes it. Status at 08:04 EST: the engine still had version 6 / 60 (no save recorded); the builder stopped and asked CJ to save it again. **Saved by CJ as version 7 at 09:08 EST** (training_run 14:08:29 UTC; 7.json differs from 6.json only in `ai_calls_per_day` 60 -> 200; `use_ai` grant per_hour/per_day 30 / 200). |
| D149 | CJ, via chat 2026-12-02 | **Scratch, profiling and test runs never use CJ's live sign-ins or live services: fake Gmail and network off only.** Builder's reading (open assumption for CJ): applies to every scratch server, profiling helper, repro and test run (no copy of `C:\Jarvis\home` with a working sign-in, no stored token, no live SearXNG / Ollama / Claude / Gmail from a scratch run). The installed engine's own live proofs that CJ orders (D147-style acceptance checks through the dashboard) are not scratch runs. Follows the v1.1.32 Phase A deviation (a scratch helper read Gmail with the stored sign-in); the scratch copies of live data from that run were moved to `70_LOGS/_to_delete/20261202_gmail_scan/`. |
| D150 | CJ, via chat 2026-12-02 (~10:20 EST; unattended v1.1.34 prompt) | **v1.1.34 = fix-up release:** (1) fix the cause of inbox-watcher task 600 `step_check_failed` so plans do not fail that way again; (2) direct `#drawer=` links open the side tab only once its script is ready (Automation, Backup, Gmail, Search, File Inbox); (3) search engines: fix what is fixable in Jarvis's SearXNG config / requests, drop or demote engines that cannot work; no paid engines, no new services; (4) research quality: if the claims checker wrongly removes claims fix the checker, if it is right improve quote selection in the plan / answer prompts; re-run task 609's question and report claims kept vs before; (5) redact the real senders / subjects in `50_HANDOFF/HANDOFF_20261115_v1120_s3.md` lines 197-208 in a normal commit (replace with counts); **no history rewrite** (the repo is private; redact going forward); (6) `30_SCRIPTS/ntfy.ps1` (title + message args) used for every phase message. **Next releases:** v1.1.35 = sub-agents proven live; v1.1.36 = auto-send step 1 (own address only). **D144-D148 unattended terms carry to v1.1.34** (standing approval on the qualified path like D117: READY audit first, backup-now + AUTO test-restore, STEP10, ONE -Apply with healthz every 30 s during D4, step 11, ACCEPTED after the automated live checks; P-10 rollback only for an unhealthy install; a failed live check -> STOP, no rollback; fresh Codex audit with `--sandbox workspace-write`, CJ's severity policy, max 2 fix rounds; if Codex cannot push its audit, the builder pushes its commit unchanged and says so). Codex never writes or commits product code or tests. D149 applies (scratch / test runs: fake Gmail, network off). **Added by CJ mid-run (same chat, 2026-12-02):** Phase A also explains research-helper task 554's failure and says whether send-card-check being paused and the stopped services (prospecting-manager, site-finder, sample-maker, research-agent, acceptance-fixture) are intended, citing the RESUME row; (7) the activity page shows failed jobs for the last 24 h and 7 days next to the lifetime total. |
| D151 | CJ, via chat 2026-12-02 13:46 EST (unattended prompt, option B) | **ONE more fix round for v1.1.34, option B:** `ntfy.ps1` is a builder tool, not part of Jarvis. Move it out of `30_SCRIPTS` to a builder-only folder outside the release (`70_LOGS/tools/`), update its test and the docs generator so the release contains no ntfy helper, keep using it for phase messages. Also apply the **allow rule** as a builder safeguard: plain words only; any word of 16+ characters refused unless an ISO date/time; commit ids only as 7-char short shas. **Do not change 20_SRC or product tests in this round; the 2 audit LOWs stay logged.** Then a fresh Codex audit r4 (same terms as D150, scope v1.1.33 tag..HEAD): READY -> Phase D exactly as D150 (tag, backup-now + AUTO test-restore, STEP10, ONE -Apply with healthz every 30 s during D4, step 11, live checks: public Quick + Deep research on Claude with claims kept vs task 609's 19/30, per-engine search counts, each side tab by direct link, failed-job 24 h / 7 d windows on the live page, the next inbox-watcher run, schedules-and-grants fingerprint); pass -> ACCEPTED; NOT READY -> STOP. After ACCEPTED, list for CJ the exact clicks to raise research-helper's hourly AI calls 30 -> 45 and to revoke send-card-check's Gmail grant (id 20); the builder makes neither change. **CJ's answers recorded:** the 11 public SearXNG requests in v1.1.34 Phase A were a read-only diagnosis and fine under D149 (closes that open assumption); unchecked research claims should later be shown marked "unchecked" instead of removed (a future release, not v1.1.34). |
| D152 | CJ, via chat 2026-12-02 20:16 EST (unattended v1.1.35 prompt) | **v1.1.35 = (1) sub-agents proven live:** research-helper may split a Deep question and hand ONE sub-question to a child agent; the child's grants are equal or narrower than the parent's, never wider; depth, count, token, time and AI-call limits enforce; cancel and pause reach the child; the task record shows parent -> child -> result; the parent's answer uses the child's cited result; children count against the parent's AI budgets. **(2) route-reason codes:** every call that leaves the chosen lane records a reason code (never prompt text), shown in the per-call timing view; if task 627's 2 local answers come from a false positive on public web text in a public run, fix it test-first without weakening private routing (D143). **(3) unchecked claims:** a claim the support check never reached is shown marked "unchecked" (not removed, not counted as verified); verified claims stay first. **(4) drop Brave** from the built-in SearXNG engine list; keep google cse and yahoo. Phases: A read-only map of the sub-agent path + the task-627 cause; B build test-first, re-pin, ONE Full suite on a clean clone (`70_LOGS/v1135_suite_cpu.csv`), handoff; C fresh Codex audit loop (lean body-only prompt, scope v1.1.34 tag..HEAD, READY / NOT READY, `60_AUDIT/AUDIT_<date>_v1135_rN.md`, push only that file; CJ's severity policy; max 2 fix rounds, then STOP); D install exactly as D150 (audit_facts READY at the audited HEAD, tag, backup-now + AUTO test-restore, STEP10, ONE -Apply with healthz every 30 s during D4, step 11) and live proof on a PUBLIC question, no sends: one Deep run where the parent spawns a child that answers a sub-question with citations used in the parent's report (trace, both agents' grants, budgets used), one cancel test on a second run proving the child stops; claims verified / unchecked / removed vs task 627; every route-reason code seen; schedules-and-grants fingerprint. Pass -> ACCEPTED; fail -> no rollback unless unhealthy, STOP. **D144-D151 unattended terms carry to v1.1.35** (standing approval on the qualified path like D117; if Codex cannot push its audit, the builder pushes its commit unchanged and says so). Same hard lines (D144 list, plus: never change CJ-only settings or grants; Codex never writes or commits product code or tests; every release audit is a fresh Codex run that took no part in the build). **CJ's grant changes (read only, never made by the builder), read 2026-12-02 20:2x EST from the live DB (`70_LOGS/v1135/v1135_grants_read.txt`): NOT done yet:** research-helper `use_ai` is still grant 1 at 30 an hour / 200 a day (target 45 / 200); send-card-check's Gmail grant 20 is still active. Also read: 0 agent links, 0 management policies, 0 delegations, 0 `manage_agents` steps ever (sub-agents have never run live). |
| D153 | CJ, via chat 2026-12-03 08:02 EST (unattended v1.1.36 prompt) | **v1.1.36 = auto-send step 1 ONLY (hard-line lane; nothing else rides along).** Jarvis may send email to **CJ's own address without a click**. "Own address" = the signed-in Gmail account's own address, **read from the Gmail profile at send time**; not configurable by any agent, plan, prompt or mail. Any other recipient (to / cc / bcc), any extra recipient, or any address taken from incoming mail is **refused before the API call**. Every other send still needs CJ's click. **No daily cap** (CJ); a **per-run sanity limit** (default 5 sends per run, CJ-changeable). Every auto-send journaled (time, agent, task, subject, size; **no body text in logs**). A **CJ-only switch "Auto-send to me"** (default ON, for this own-address path only) turns it off. Allowlist + undo delay = a later release. Project plan for the step: "Jarvis may email CJ's own address without asking; later allowlisted recipients with an undo-send delay; never to addresses from incoming mail; NO daily cap; hard-line lane, audit before install; CJ's own real send test (click Send on a card to himself) comes first." Phases: 0 gate = a real send CJ clicked himself in the journal (else ONE draft-only send card to CJ's own address, subject "Jarvis send test", one plain line, ntfy the clicks; re-check before Phase D, none -> STOP before install); A read-only map of every send path and recipient source (where incoming-mail text could reach a recipient field); B build test-first (own-address path in the central permission layer + the Gmail send tool; refusals: other recipient, cc / bcc, extra recipient, display-name tricks, case / dots / plus variants not exactly the account address, addresses copied from incoming mail, prompt-injection mail, a sub-agent asking for a send, switch OFF, per-run limit reached; journal + dashboard list + the Settings switch (CJ-only); one real use: inbox-watcher may email CJ an "important mail" notice (own address only) in addition to the tray / dashboard notice, behind the same switch), re-pin, ONE Full suite on a clean clone (`70_LOGS/v1136_suite_cpu.csv`), handoff; C fresh Codex audit loop (lean body-only prompt, scope v1.1.35 tag..HEAD, judged against this row and every Phase A send / recipient path; READY / NOT READY; `60_AUDIT/AUDIT_<date>_v1136_rN.md`, push only that file; any way to send to anyone other than CJ's own address without his click is a blocker; max 2 fix rounds, then STOP); D install as D152 (Phase 0 passed; audit_facts READY at the audited HEAD; tag, backup-now + AUTO test-restore, STEP10, ONE -Apply with healthz every 30 s during D4, step 11) + live proof: ONE real message to CJ's own address sent by Jarvis on its own (journaled, Message-Id recorded), one live refusal of a different recipient (refused before any API call, nothing sent), the next inbox-watcher run OK, schedules-and-grants fingerprint. Pass -> ACCEPTED; fail -> no rollback unless unhealthy, STOP. **Answers to the v1.1.35 CJ CHECK:** both D152 builder readings **approved** (the research child needs no manage_agents grant / link / policy; child AI calls count against the parent's daily cap too). The password-hash console print is **accepted as a slip**; **new hard line: never select password, hash, token or key columns, even read-only**; if private access is re-enabled, CJ sets a new password first. **Hard lines** (D144 list as amended): READY audit before install; no send without CJ's click EXCEPT this own-address path; no permanent delete; $0 spend; no ANTHROPIC_API_KEY; no --force; never move / delete a tag; no history rewrite; no secrets printed; no git stash / reset; no Codex CLI with the sandbox off; never edit / bypass release gates; never edit a 60_AUDIT file; never change CJ-only settings or grants; no software installed or updated. **D144-D152 unattended terms carry to v1.1.36** (standing approval on the qualified path like D117; if Codex cannot push its audit, the builder pushes its commit unchanged and says so). |
| D154 | CJ, via chat 2026-12-03 13:55 EST ("full send it through steps 1 and 2"; unattended prompt) | **Unattended run of TWO releases in order, each its own build, fresh Codex audit and install: v1.1.37 = R1 MCP client (queue item 5), then v1.1.38 = F2 memory (queue item 6); v1.1.38 is gated on v1.1.37 ACCEPTED.** Auto-send step 2 (allowlist + undo delay) comes later. **v1.1.37:** A1 read-only inventory of MCP servers already on this PC that need no install (configs only, no secrets printed) + the MCP client spec (initialize, tools/list, tools/call; stdio and local streamable HTTP); B1 test-first native client (no SDK): stdio + localhost-only HTTP servers, added by CJ only (CJ-only setting, never an agent, plan or mail); every MCP tool a separate grantable tool, default deny, per-server per-tool grants with hour/day caps through the central permission check; a tool whose name or description implies send / delete / spend / write-outside-Jarvis maps to the matching gated action or is refused; descriptions and results untrusted (tainted like web text, never instructions, size-capped); tool-list changes after first approval shown to CJ and blocked until re-approved; private data (mail, memory) to an MCP tool only if CJ marks the server private-OK; timeouts, cancel, crash/restart, per-call timing + lane/route codes; dashboard page (servers, tools, grants, recent calls); fake in-repo MCP server tests (stdio + HTTP). C1 fresh Codex audit (scope v1.1.36 tag..HEAD; focus grant bypass, tool poisoning / injection via descriptions or results, gated actions via MCP, private data leaving via MCP; `60_AUDIT/AUDIT_<date>_v1137_rN.md`; max 2 fix rounds). D1 install as D153; live proof: a real no-install server only on a scratch copy of the engine (list tools, ONE read-only call through a test grant, refusal of an ungranted tool); on the live engine the MCP page loads and a call to an unregistered server is refused; no usable server -> real-server proof UNVERIFIED + options for CJ. **v1.1.38 (approved 2026-11-18):** A2 read-only map of the F2 skeleton and every memory read/write; B2 test-first: facts with text, source (chat/agent/CJ), valid_from, valid_to, status (proposed/approved/rejected/closed), never deleted (a change closes the old fact and adds the new one); proposals from CJ's chat statements and agent findings marked as such become approval cards, only approved facts used, CJ can edit/reject/close; Mem0-style cleanup decision add / update / no-op shown on the card; hybrid search FTS5 keyword + meaning (installed Ollama embeddings only if good enough on a small labelled set, else keyword-only + meaning hook + the exact model to pull as a CJ CHECK, never pulled); chat and planner retrieve a few relevant approved facts and show which were used; memory is private: Claude subscription lane and local only (D142/D143), never Groq or other providers, never MCP unless private-OK, never in search queries or URLs; Memory page (approved, pending, history with dates, search). C2 fresh Codex audit (scope v1.1.37 tag..HEAD; focus memory leaving allowed lanes, unapproved facts used, deletes, injection via mail/web text creating memories without CJ's approval; max 2 fix rounds). D2 install as D153; live proof: one proposal card from a test chat statement shown pending and not used, cleanup decision shown, keyword (and meaning if shipped) search finds it, route record shows only allowed lanes; card left pending for CJ; no sends, no live mail text stored as memory. **D144-D153 unattended terms carry to both** (standing approval on the qualified path like D117; if Codex cannot push its audit, the builder pushes its commit unchanged and says so). Hard lines: D153's list, plus: no new third-party dependencies (native code); never ClawHub or OpenClaw skills/plugins (D120); do not install or update software, packages or Ollama models. Stop rules and ntfy as D144. |
| D155 | CJ, via chat 2026-12-06 14:26 EST ("do everything we have planned in one shot"; unattended prompt) | **Standing approval to run the whole remaining plan unattended, one release at a time, each its own release (build -> fresh Codex audit -> install -> ACCEPTED), each gated on the previous one ACCEPTED; any STOP ends the run.** Order: (1) finish v1.1.37 R1 MCP client: move (never delete) `C:\Jarvis\releases\.staging-v1.1.37` to `C:\Jarvis\releases\_to_delete\` after a reparse-point check, a pre-Apply page-speed check, ONE more STEP10 `-Apply` of tag v1.1.37 (new marker), the D1 live proof; (2) F2 memory exactly as D154 (approval cards; Mem0-style add / update / delete cleanup; valid_from / valid_to, old facts closed never deleted; R6 hybrid keyword + meaning search; embeddings from installed models only, else keyword search + the hook and the model pull listed for CJ); (3) **lanes / busy overflow (CJ approves this build):** chat lane reserved; Claude lane 1-2 concurrent within its daily cap; Groq lane for public overflow only (D143 unchanged); local GPU lane for spam judge, triage and fallback with one resident model; a parent never waits on its child in the same queue; sized from measured queue-wait vs model-time logs, re-measured after install; (4) mail-path improvements (queue item 9) not already done: decision-schema spam judge, Gmail-first signals + read-only rescue pass over Spam / Promotions (notify only), plain-English rules, newsletter unsubscribe as a proposal card CJ clicks, cold-email blocker (label / move only, reversible, journaled); (5) auto-send step 2 (hard-line release alone): allowlisted recipients with a local undo-send hold and cancel; allowlist CJ-only and ships EMPTY; never to addresses from incoming mail; no daily cap; per-run sanity limit; (6) Herdr review (queue item 8) only if Codex findings exist in the repo, else recorded "no findings" and skipped; (7) visuals if not done (3D Drabsnarg core node keeping the sphere layout; per-agent 3D icon library, in-repo, no new deps, + picker); (8) small items (queue item 11): v1.1.22 r1 LOWs, dashboard heartbeat stall cause, intermittent private_access browser test, folded into a release touching the same code or one final fix-up release; (9) D117 two-lane release process: design + exact release-tool diff on a branch, Codex-reviewed, NOT merged or used (left for CJ). **D4 speed rule:** a failed speed test is never passed, loosened or skipped; when one fails, A/B it against the previous release in the same run; if the old code is equally slow, record GPU memory, CPU load and loaded Ollama models, pause, and retry the Apply up to 3 times; still failing -> STOP. **D144-D154 unattended terms carry to every release** (standing approval on the qualified path like D117; audit_facts READY at the audited HEAD; tag qualified before push; backup-now + AUTO test-restore; STEP10; ONE -Apply with healthz every 30 s during D4; step 11; read-only live proof; fail -> no rollback unless unhealthy, STOP; lean body-only Codex audit, scope previous tag..HEAD, READY / NOT READY, CJ's severity policy, max 2 fix rounds; if Codex cannot push its audit, the builder pushes its commit unchanged and says so). Heavy run: sub-agents at any tier in parallel where independent; Codex CLI (`--sandbox workspace-write` only) for help; Codex never writes or commits product code or tests; every release audit is a fresh Codex run that took no part in the build. **Hard lines:** READY audit before install; no send without CJ's click except D153's own-address path (and item 5's allowlist path once ACCEPTED); no permanent delete (move to _to_delete); $0 spend; no ANTHROPIC_API_KEY; no --force; never move / delete a tag; no history rewrite; no secrets printed (never select password / hash / token / key columns); no git stash / reset; no Codex CLI with the sandbox off; never edit / bypass release gates or the installer; never edit a 60_AUDIT file; never change CJ-only settings or grants; no software, package or Ollama model installed or updated; no new third-party dependencies; never ClawHub or OpenClaw skills / plugins (D120). `-B` on every Python run against C:\Jarvis; tests at NORMAL priority; browser tests GPU-first; never estimate time; scratch in the repo scratch folder; D149 for scratch / test runs. ntfy after each phase and at any stop (70_LOGS/tools/ntfy.ps1). |
| D156 | CJ, via chat 2026-12-08 (D155 resume prompt, Part B) | **"Delegate-and-report loop": ONE more release after the last D155 release is ACCEPTED** (D155 item 9 is a design branch only, so D156 follows the last INSTALLED D155 release). Source: the Claude projects / Claude Duet comparison, 2026-12-08 (claude.ai artifact DksANiiC9yU5NSS1qkHXkn). Audit what exists first and build only what is missing; test-first (each item's tests fail on the previous release's tag, then pass). **B1** report-back into chat: when a task started from chat ends (done / failed / stopped / held), ONE template chat reply (outcome first, then a link to the task record; no model call, like digest.py), a writer separate from chat's answer path (which still writes, sends and starts nothing); mail-derived results never quote mail text (D105; the inbox-watcher notice path keeps that); exactly one report per task, survives a restart, never repeats. **B2** chat as dispatcher: DRAFT_TASK keeps CJ's confirm click (D51, D76); the confirmed task carries the chat question's id; a read-only chat tool answers "how is that going" from the task record (plan steps, current step, children); no path lets chat start a task without CJ's click; create_task stays refused after mail or web text. **B3** wake the parent, do not block it (builds on D155 item 3(e)): a parent may queue a child and end its step; a new event-loop source "task_finished" (local rows only) wakes the parent at its next step with the child's result as untrusted data; keep depth <= 2, <= 3 children per root run across wakes and resumes, own step budget per child (D112), run-wide ceiling, grants = intersection with every ancestor, taints flow up, pause / kill / cancel reach queued and running children, loop-started tasks cannot feed themselves, a child wakes only its own parent. **B4** notice budget per task: at most one start and one end notice per task in the tray and notification centre; progress on the dashboard only; floods fold into one notice (D58); quiet hours unchanged (D57, D70); alerts, Gmail-auth notices and send cards exempt. **B5** decision cards for choices that are not actions: one question, 2-4 options, one recommended, in the notification centre, CJ-only answer, logged; an agent may continue on the recommended option ONLY when every step is reversible and inside its existing grants; never for send, permanent delete, spend, grant changes, CJ-only settings or any approval-queue item (those stay gated and expire to held, never forward: D107, approval_queue.py); no mail, web or MCP text can create a card (D105 rule). **B6** live checklist per task: the dashboard task view shows the F1 plan steps with running / pass / fail and children nested under the parent step, updating while it runs (check v1.1.35 first); UI only. **B7** "Waiting on CJ" says what to do: every task held on CJ (approval, sign-in, decision card, cap reached) shows one line: where to act and what happens after (D126 Gmail reconnect pattern). **B8** calendar as an event-loop source: event_loop._src_calendar returns [] today; a read-only calendar pass writes local rows (no event text beyond title and times; no guests' addresses in notices); the source reads those rows only; rules stay CJ-only data, none shipped on; calendar write scope not used. **Release terms = D155's** (D144-D154 unattended terms, standing approval on the qualified path, audit READY before install, backup-now + AUTO test-restore, STEP10, ONE -Apply with healthz every 30 s during D4, step 11, read-only live proof, fail -> no rollback unless unhealthy, STOP; D4 speed rule; max 2 fix rounds). **Live proof:** one chat-started public research task that reports back into chat exactly once; one parent / child run where the parent is woken, not blocked (task record shows queue, wake, result); one decision card left PENDING for CJ, never answered by the builder; no send, no grant change. Hard lines: D155's, unchanged. Also in the same prompt: "use sub-agents in all appropriate places". |
| D157 | CJ, via project chat 2026-12-08 14:12 EST, in reply to the D155 STOP summary ("lets do tha fix but also list out all the features we havent done yet.") | **ONE more v1.1.38 fix round (round 3) for `60_AUDIT/AUDIT_20261208_v1138_r3.md`**, then a fresh Codex audit r4, then REPORT to CJ. Builder reading (stated to CJ): scope = the r3 HIGH (both agent fetch tools check `memory_facts.leaks()` on the requested URL and every redirect hop whenever the run, or any run above it, holds memory facts; exact-URL grants are checked too) + the r3 LOW (prompt retrieval no longer limited to the newest 2,000 current facts) + any other outbound path a memory-marked run can reach that the channel inventory finds unguarded. Test-first, re-pin, Full suite on a clean clone, fresh Codex audit r4. **No tag and no install on READY without asking CJ first** (the reply named only the fix); NOT READY at r4 -> STOP. D155 terms and hard lines otherwise unchanged. |
| D158 | CJ, via project chat 2026-12-08 14:38 EST, after D157 ("okay with that lets send it on one long build to get this all done, steal ideas and use mcps whereever possible. from things like claude duet or grokbot or cursor. all my friends use a paid thing im trying to build my own but its been months of non functioning like it.") | **One long unattended build through the master list in its recommended order** (Claude Doc "Jarvis master feature list", https://claude.ai/artifact/RySgxFS9PbHBjdZwWYP7Us, section "Recommended build order"): finish v1.1.38 (D157 fix round, audit r4; **READY -> install and live proof under D155 terms; this message is CJ's go-ahead for the install that D157 held back**), then the rest of D155 (items 3, 4, 5, 7 + 8(b), 9), then D156 B1-B8, then the "next, not yet approved" items in that order (offsite encrypted backup, meaning search, voice, phone, Autonomy Control Center, Project Execution Engine slice, prospecting, watchdog / installer / site embed, Work Mode). Each release keeps D155's terms: its own build, fresh Codex audit (max 2 fix rounds), install, live proof, ACCEPTED before the next; any STOP ends the run. Prefer adopting existing open-source patterns and MCP servers (ideas from Claude Duet, Cursor, Grok-style assistants) over building from scratch; favour live-proven function over polish. **Installs (CJ, project chat 2026-12-08 14:46 EST: "i dont want to be using no dependencies and open source to burn through 80% of my usage when we can just reuse working free open things"):** D155's "no software / package / Ollama model installed; no new third-party dependencies" line is LIFTED for FREE, OPEN-SOURCE software from its official source (MCP servers, Python packages, Ollama models) when an item needs it; each install is listed in that release's handoff with source, version and how to remove it; nothing paid, no API keys. No paid API dependency. Hard lines of D155 otherwise unchanged (no send without CJ's click except D153; no permanent delete; $0 spend; no secrets; never move / delete a tag; no history rewrite). Items that need CJ himself (Google Drive sign-in for offsite backup, Tailscale Serve, a model pull) are queued as ONE action each. |
| D159 | CJ, via project chat 2026-12-08 14:47 EST, approving the coordinator's proposed D159 ("voice in, saftey if fine you do good with that on your on, and yes to everything") | **Daily-driver focus, adopt first; supersedes D158's master-list order (D158's install answer stands).** (1) **Adopt first:** use free, open-source tools and MCP servers wherever they work; build our own only when nothing free fits; no paid APIs, no secrets in code. (2) **Daily-driver set, built before anything else:** mail triage that actually moves mail, with drafts; a morning brief over mail, calendar and tasks; research with citations; delegate-and-report (ask in chat, get the result back); push-to-talk voice. (3) **Two release paths:** risky changes (sends, deletes, money, permissions / grants, memory privacy) keep the full D155 path (fresh Codex audit READY before install, backup + test-restore, STEP10, live proof); low-risk changes (UI, visuals, docs, read-only features) get tests plus ONE batched Codex review over several changes before install. The builder classifies each change and says which path in its D-row; when unsure, the risky path. (4) **Everything else on the master list waits** until the daily-driver set is ACCEPTED. v1.1.38 (memory privacy) finishes first on the risky path (D157). |
| D160 | CJ, via project chat 2026-12-08 20:05 EST ("yes and then dont stop for any more decisions needed by me please"; same evening: "make sure claude code spawns subagents as appropriate") | **(1) One more v1.1.38 fix round (round 4) for `60_AUDIT/AUDIT_20261208_v1138_r4.md`, built as ONE central outbound gate for memory-marked runs** (every tool call that can carry text off the PC is checked in one place), then a fresh Codex audit r5. **(2) Install v1.1.38 once audit READY even though unrelated GUI / browser tests are intermittent on this PC**; if the installer's D4 suite trips on one, it refuses safely (live untouched) and the builder retries the Apply once; the flaky tests are fixed in the next low-risk batch. **(3) No more stops for CJ decisions:** the builder makes the judgment calls itself (further fix rounds included, when a finding is fixable) and records each one in RESUME / the handoff; a hard line (send without CJ's click outside D153, permanent delete, spend, secrets, tag move or delete, history rewrite, release-gate bypass) is not a decision: an item it blocks is skipped, logged, and the run moves on. **(4) Sub-agents** for independent work wherever appropriate. Otherwise D155 / D158 / D159 terms. |
| D161 | CJ, via project chat 2026-12-10 09:30 EST (resolves `60_AUDIT/AUDIT_20261210_v1139_r4.md` CRITICAL as policy; confirms D100r1 and D100r1-a against D143) | **Searches CJ types himself go out as typed, with only accidental secrets (passwords, card numbers) blocked.** Asked: "When you type your own search in Jarvis, should it go out exactly as you typed it, with only passwords and card numbers blocked? ... If you say no, Jarvis will refuse typed searches that include private details, like your address." CJ: "yes thats good". So D143's "private details never go into SearXNG queries or URLs" binds queries and URLs Jarvis composes (the research engine, agents, the chat model), not text CJ types into `/websearch` or the Research Desk. **Builder's reading:** an address CJ types himself into `/fetch` or Research Desk fetch follows the same rule (D100r1 turns on who wrote the text). |
| D162 | CJ, via project chat 2026-12-11 06:01 EST ("Option 1", to: "Codex hit its usage limit and won't reset until January 8 ... Who should do the audit? 1. A fresh Claude that didn't build it (recommended). It costs nothing extra, and your rules allow a role swap during an outage.") | **The final v1.1.39 audit is done by a fresh Claude that did not build it** (role swap for the Codex outage; supersedes D155's "fresh Codex audit" for this release only). Everything else in D155 stands: READY before install. Seven Codex rounds came first (`60_AUDIT/AUDIT_20261209_v1139_r1.md` to `AUDIT_20261210_v1139_r7.md`). |
| D163 | CJ, via project chat 2026-12-11 07:30 EST ("yes thats fine", to: "can the password filter count as best effort, so a missed wording no longer blocks the release? Yes (recommended). The build fixes the wordings the audit found, reruns the tests, gets one last audit, and installs on READY. No word filter catches every phrasing, and this one already catches far more than v1.1.37.") | **The check for accidental passwords, PINs and the like in text (D161) is best effort: a wording it misses is LOW and does not block a release.** Still blocking: the check not running at all on a path it should cover, or a secret Jarvis holds (Credential Manager keys) leaving the PC. |
| D164 | CJ, via a project chat decision card, 2026-12-10 ("Before ACC", relayed by the coordinator; the option as written in the plan it came from: https://claude.ai/artifact/LcrrG1WfCTAN4rgeprfaDB) | **A builder-only guardrails pack before the Autonomy Control Center:** protected safety files with a commit check, hooks against resets and forced pushes, the PC check, one install runbook, stray files moved (never deleted). No Jarvis feature code. New folder `80_GUARDRAILS` (builder's call: `30_SCRIPTS` is pinned by the recovery tools). The Claude Code hook stays off until CJ has seen it. |
| D165 | CJ, via a project chat decision card, 2026-12-11 10:46 EST ("Yes, as recommended", relayed by the coordinator; the card itself was not seen by the builder) | **What the version numbers mean.** Tags stay 1.1.x until **1.2.0**, which is tagged only when all of: (a) v1.1.39 (the five D159 features) installed and ACCEPTED; (b) the v1.1.38 memory fix live; (c) the guardrails pack done (CI and git hooks, safety-file change control, flaky GUI / browser tests fixed); (d) `STATUS.md`, `BACKLOG.md` and `FEEDBACK.md` exist; (e) two installs in a row pass on the first Apply. **2.0.0** = Autonomy Control Center (security policy page first) + phone access + semantic memory (quality test set first); releases in between are 1.2.x. Builder's reading on 2026-12-11: (a), (b) met; (c) partly (no CI yet; several browser-test flakes have no proven cause); (d) not started; (e) one of two (v1.1.39). |
| D166 | CJ, via project chat 2026-12-11 14:33 EST ("yes", to the builder's 11:42 proposal "Should I make these the new rules?" after CJ's "i think these rulkes are a little tight and so are my original ones lets rework"; the coordinator read the same "yes" as also turning on the Claude Code safety check, which the builder had asked about at 11:41) | **APPROVED: the Claude Code safety check on, and the Autonomy Control Center built with full control from CJ's phone (password asked again for more freedom). PROPOSED, NOT APPROVED (the "yes" was posted in the project chat, where the coordinator had restated the two earlier questions; it is not shown that CJ saw the table): the looser rules, for Jarvis and for the builder. Jarvis (built through the Autonomy Control Center, not yet in code):** email people on CJ's trusted list on its own with time to undo, anyone else asks; move to trash on its own, deleting forever asks; new mail rules and agents when CJ asks in chat, without a second confirm card; run code only in a throwaway copy of a project; full control from CJ's phone with one sign-in per session. Still always asks: spending money, posting publicly, passwords and keys, Jarvis raising its own limits, and any send in a run that has just read outside mail or web text. **Builder:** a full audit only for changes to sending, deleting, money, permissions or privacy, at most two rounds, and minor findings do not block; after a failed install the builder fixes and retries once on its own; the builder changes one of CJ's Jarvis settings when CJ tells it to in chat. Until CJ approves the proposal, D155 stands as written. The ACC_POLICY draft is superseded by `10_DOCS/ACC_PLAN.md`. The hook lives OUTSIDE the project folder, in `T:\\010_AITOOLS\\.claude\\settings.json` (it covers every Claude Code session started in T:\\010_AITOOLS); remove that file to turn it off. CJ, same day: plan the Control Center well before building. **Builder's call under D160 (recorded 2026-12-11, audit v1.1.40 r1 note):** while Codex is out (to 2027-01-08), v1.1.40 and later releases are audited by a fresh Claude subagent that took no part in the build, as D162 did for v1.1.39; blocking = HIGH / MEDIUM. CJ can overrule this. |
| D167 | CJ, via project chat 2026-12-12 08:46 EST ("Yes and its open", replying to the coordinator's restatement of the looser-rules question with its own recommendation of yes) | **APPROVED (Jarvis side only, as the coordinator listed it): email people on CJ's trusted list with time to undo; move to trash on its own; mail rules and agents CJ asks for in chat without a second card.** Spending, posting publicly, passwords, deleting forever and Jarvis raising its own limits still ask. NOT shown approved (not in the message CJ answered): the builder-side loosening (audits only for risky changes, two rounds, minor findings not blocking, retry, changing CJ's settings) and running code in a throwaway copy; D155's audit gate stands for every release. Corrected 2026-12-14 (first written 2026-12-12 as covering both sides). Ships as v1.1.42. |
| D168 | Builder, 2026-12-14 under D160 (CJ: "dont stop for any more decisions") | **v1.1.41 phone design calls (`10_DOCS/ACC_PLAN.md` section 7):** step-up = the password on each raising request (no time window); 3 wrong step-ups end the session; phone sessions 12 hours; PC-only from the phone: private-access settings, provider keys, providers, backup center, open terminal, account connections, MCP, voice, file inbox, and every Gmail action except the rule switch, watch rules and scans (`phone_policy.py` is the list); `cj_phone` stays outside `CJ_ACTORS`, phone actions are logged as `phone_action`. Audit by a fresh Claude subagent (Codex out). CJ can change any of these. |
| D169 | Builder, 2026-12-14 under D160 | **v1.1.42 design calls (`10_DOCS/ACC_PLAN.md` section 8):** every D167 freedom ships OFF behind its own CJ-only switch (installing changes nothing); trusted list up to 25 exact addresses, To only, per-run 3, held 2 minutes with Undo in a new table (migration 53), re-checked at release, a crash mid-send is never retried, a restore never replays; trash alone only for ids read in that run, undoable for Gmail's 30 days; the cardless chat path only for CJ-typed PC or password-verified phone messages in a conversation with no mail or web text and no grant CJ did not type; own-file trash deferred; two v1.1.41 audit LOWs fixed in the same release. Full audit. CJ can change any of these. |
| D170 | CJ via project chat 2026-12-14 17:13 EST ("maybe the login last 10 mins for a risky action? I dont want to be repeatedly having to enter my log secure password", relayed by the coordinator) + builder's call | **APPROVED (CJ): the phone password, once entered for a risky action, lasts 10 minutes for that phone session.** Builder's calls (`ACC_PLAN.md` section 8 part E): fixed 10 minutes from entry, per session token, ends on sign-out / sign-out-all / settings revision / Forget now; still asked every time even inside the window: turning an area ON, turning a new freedom ON, adding a trusted address (SUPERSEDED by plan audits r1 M6 / r2 M2: everything that widens what Jarvis may do asks every time; see ACC_PLAN section 8). 12-hour sessions and Sign out everywhere stay. Ships in v1.1.42. |
| D171 | CJ via project chat 2026-12-15 09:56 EST ("getting a single important mail email is kinda redundant. Maybe make it so it sends 8 or 10 important mails at once or something", relayed by the coordinator) + builder's calls | **APPROVED (CJ): important-mail emails become a digest.** Builder's calls (`ACC_PLAN.md` section 9): up to 10 per email, flushed at 10 or 60 minutes after the oldest, quiet hours hold, dashboard notices stay immediate, a stop drops the queued email, setting Every message / Digest (default Digest). Ships in v1.1.43 after v1.1.42, with plan audit then code audit. |
| D172 | Builder's call, v1.1.42 design review r1 L4 (CJ 2026-12-14: menus and buttons "cohesive and not too confusing") | **Undo never asks first, anywhere** (replaces D137's Undo-is-a-confirm-card rule for Gmail Review): Undo only reverses Jarvis's own recorded change, so one click; every Undo button has the same style, and Help states the rule. Turning a freedom ON now asks first (Turn off stays one click). Stop everything is red and asks first; Start again asks first. "Jarvis password" is the one name for the phone secret. |
| D173 | Builder's call, v1.1.42 design review r2 M-new-4 (Help and the phone page promise "Turning things off, Stop, Undo and chat work at once") | **Make the promise true rather than reword it:** from the phone, actions that only take power away are FREE (no password): pausing or stopping an agent, Pause every agent, an agent's kill switch ON, cancelling a task, turning the mail-rules switch OFF, and Calendar Undo (Undo rule, D172). Turning any of these back ON / resuming still needs a fresh password. File-inbox Undo stays PC-only (the File inbox is PC-only, D168) and Help says so. |
| D174 | Builder, under D160 item 3 (2026-12-15) | **v1.1.42 Apply attempt 2.** Attempt 1 was refused at D4 by one test that failed only because the Apply was launched with ANTHROPIC_BASE_URL in the environment (claude_cli refuses the Claude lane then: correct). One retry with the variable removed in the same command; the gate, tag and suite are unchanged; staging moved aside, prep, backup with restore test and STEP10 redone. A second failure stops v1.1.42. D155's speed-rule retry is not used. | `50_HANDOFF/HANDOFF_20261215_v1142_install_a1_stop.md` |
| D176 | Maintainer, 2026-12-22 | **A clean stop, short handoffs, a suite anyone can run.** `stop` asks the running core to end and never ends a process itself; new handoffs follow `10_DOCS/HANDOFF_TEMPLATE.md`; the suite passes in any time zone. Protected files this allows: `30_SCRIPTS/jarvis-deploy-lib.ps1`, `30_SCRIPTS/jarvis-stop-lib.ps1` (new), `registry.json` (pins). |
**Next-run plan (planning only, the current run is unchanged; CJ via project chat 2026-12-09 18:30-18:33 EST):** after the five D159 daily-driver features ship, the next run should be "big considerable upgrades". CJ likes phone access, smarter memory (embeddings) and the Autonomy Control Center, "especially" the Control Center. Order: Control Center first (CJ); phone access, then embeddings (the coordinator's order).

Housekeeping in the same commit: the stale D66 row in the supersession table now reads Superseded (D91), and
the stale grant-catalog line in `50_HANDOFF/HANDOFF_20261111_gmail_slice1_checkpoint.md` carries a correction.

## November 13 — v1.1.19 INSTALLED and healthy; step 11 checked; 5b waits for CJ's key (2026-11-13)

CONFIRMED:
- CJ signed (60cdf4f) and ran step 10 -Apply once: DEPLOYED v1.1.19, INSTALLED/STARTED/HEALTHY YES, exit 0,
  acceptance recorded. D4 1767 OK (skipped=18). Tag unchanged.
- Step 11: current v1.1.19 VERIFIED (manifest C2682A36...), pins and registry = step 6, previous v1.1.18
  VERIFIED, live schema ok 42, matched backup ok 41 (one), healthz 200, task running, no failed marks, pause
  running, private access false/8766, mutation gates OFF in installed code.
- Both state scripts run fine on schema 42.
- `10_DOCS/BACKUP_TESTRESTORE_v1119.ps1`: scratch-only test-restore; synthetic tests pass and refuse
  correctly.

Open:
- CJ ruling: `history.json` has two new v1.1.19 entries (switch + workflow_acceptance), and the runbook says
  "exactly one". HYPOTHESIS: a wording gap (the acceptance record is newer than that wording).
- 5b on the real backup needs CJ's recovery key.
- RELEASES.md v1.1.19 entry is held until both are done.

Handoff: 50_HANDOFF/HANDOFF_20261113_v1119_install.md.
Update 10:10 EST: CJ ruled the history row PASS (one switch entry plus one workflow_acceptance entry is the
expected effect). Runbook step 11 row reworded to match. The test-restore result arrived as an unfilled
placeholder, so 5b is still UNVERIFIED and the RELEASES.md entry is still held.
Carry-forward (CJ): re-run BACKUP_TESTRESTORE_v1119.ps1 against the first schema-42 backup
(`jarvis-backup-20261114-020000.jvbk`, expect `ok 42`).
Update 10:40 EST: 5b PASSED (CONFIRMED from CJ's table: tag ok, 11 hashes ok, `ok 41`, cleanup ok, backup
unchanged; I re-checked the `.jvbk` SHA-256 7d76a251... and found no leftover scratch folder). Step 12 done:
v1.1.19 entry in 10_DOCS/RELEASES.md. v1.1.19 install is CLOSED.
NEXT ACTION: after 02:00 on 2026-11-14, CJ re-runs BACKUP_TESTRESTORE_v1119.ps1 (newest backup, expect
`ok 42`) (owner CJ). Then v1.1.20 (chat grounding / claims gate; scripted signing by default).

## November 12 evening — v1.1.19 at Gate 2: preflight swapped, dry run clean, playbooks fixed; NOT installed (2026-11-12 20:57 EST)

CONFIRMED:
- Preflight replaced with Codex-reviewed content (35e876a, blob d3acd65a). Codex's negative cases were run
  (its session log), not just reasoned about. Tag v1.1.19 unchanged (4c95682c on 1ada998).
- Step 7 Clone/Check exit 0; T: clear and ScanT OK; dry run exit 0 (qualifies, Tests 1767, current v1.1.18).
- Installed v1.1.18 VERIFIED, schema ok 41, healthz 200, no failed marks. Rollback target v1.1.18, manifest
  A48F1332...55660D. Mutation gates OFF by construction.
- P-10/P-11 Check path defect fixed (84ead4b): it pointed at a file absent from the 1ada998 clone.
- Step 10 block as `10_DOCS/RELEASE_v1119_STEP10.ps1` (6230f3c); 10a builder test FINAL CHECK PASSED.
- v1.1.17 and v1.1.18 never ran the recovery-tools preflight.

Open: install; step 11; state scripts on schema 42; `.jvbk` test-restore (needs the key, so CJ is involved);
`-Apply` path of the step 10 script UNVERIFIED and unreviewed. Rule slip: `jarvis doctor` ran once under the
agent (status only). Carry-forward unchanged (test_private_access_browser, LOW 1/2, pilot.py upward import).

Handoff: 50_HANDOFF/HANDOFF_20261112_v1119_gate2_ready.md.
Update 21:10 EST: CJ reported step 10a FINAL CHECK PASSED. The recovery-key answer arrived as the literal
`<YES/NO>`. `10_DOCS/SIGN_v1119.ps1` (37b6016) signs the request, P-10 and P-11. CJ runs it. The release tool
reads no signatures (CONFIRMED). Scratch tests pass. The elevated-refusal branch is UNVERIFIED (cannot run
elevated here). After CJ's -Apply, a builder commits the three signed files.
Carry-forward for v1.1.20 (CJ): scripted signing in this pattern replaces manual signing by default.
NEXT ACTION: CJ runs SIGN_v1119.ps1 (preview, then -Apply), then RELEASE_v1119_STEP10.ps1 -Apply once (owner CJ).

## November 12 install session — v1.1.19 tagged and qualified; install stopped at the tools preflight (2026-11-12 17:10)

CONFIRMED:
- Audit committed (1ada998). Tag v1.1.19 (object 4c95682c, commit 1ada998, `Tests: 1767`) pushed.
  `qualify --remote-check` exit 0.
- Clean-copy suite at 1ada998: 1767 tests, OK (skipped=18), exit 0 (`70_LOGS/v1119_pretag_clean.txt`).
- Identity: staged and VERIFIED, manifest SHA-256 C2682A36...B4D8 (`70_LOGS/v1119_identity.txt`).
- Installed is unchanged: v1.1.18 (previous v1.1.17), VERIFIED, DB ok 41. The v1.1.18 `RELEASE.json`
  `"current": "v1.1.17"` field is the rollback target recorded at plan time (explained, not a defect).
- CJ G1: tag yes; data-restored rollback (paused) accepted; preflight without independent review OK.

Open:
- BLOCKER: `RECOVERY_TOOLS_PREFLIGHT_v1119.ps1` (blob 99b7b21c) stops on the tracked
  `20_SRC/psutil/_psutil_windows.pyd`. Draft fix `..._v1119_PROPOSED.ps1` (blob d3acd65a) exempts only
  that path and blob. UNREVIEWED. Both preflight files lack independent review.
- Not started: dry run, install, post-install checks. C:\Jarvis was not written.
- Intermittent test_private_access_browser (UNRESOLVED); audit LOW 1 (backlog test temp dir) and LOW 2
  (chat.send wording); pilot.py:80,104,126 upward import.

Handoff: 50_HANDOFF/HANDOFF_20261112_v1119_tag_preflight_stop.md.
NEXT ACTION: CJ runs Codex with
`C:\Users\cdreh\_investigations\V1119_INSTALL_20261112\CODEX_REVIEW_PREFLIGHT_v1119.md` (owner CJ).

## November 12 Session B — Option B built; v1.1.19 candidate 3a3b01b awaits the Codex audit (2026-11-12 12:33)

CONFIRMED:
- The dashboard answers /brief when it is sent (c0be7f0). The engine no longer imports the GUI.
  test_step2_gates is unchanged and passes.
- The brief text matches golden text captured from the old engine path.
- No model or provider request is made, and no mailbox subject reaches one.
- The GuiServer listen backlog went from 5 to 64 (7654c20). Before the fix, a burst reproduction reset
  connections at backlog 5.
- Full suite on a clean clone of 3a3b01b: 1767 tests, OK (skipped=18), exit 0. Log:
  70_LOGS/daytime_20261112_full_3a3b01b.txt.

Open:
- test_private_access_browser passed in that run but stays an UNRESOLVED intermittent. That the backlog
  fix cures it is a HYPOTHESIS.
- v1.1.19 is a proposed version (no v1.1.18 tag; D93). The schema goes from 41 to 42, so a rollback
  would be the data-restored path.
- No v1.1.19 recovery-tools preflight exists yet.
- pilot.py:80,104,126 import jarvis_services (an upward import, recorded only).

Drafted (PREPARED ONLY): RELEASE_v1119_INSTALL_RUNBOOK.md, P10 rollback and P11 failed-apply playbooks.
Handoff: 50_HANDOFF/HANDOFF_20261112_v1119_brief_boundary.md.
NEXT ACTION: CJ runs the Codex audit with
`C:\Users\cdreh\_investigations\V1118_COMPLETE_20261112\CODEX_AUDIT_PROMPT_v1119.md` (owner CJ).
Nothing was tagged, dry-run or installed. C:\Jarvis was not touched.

## November 12 Session A — boundary refactor stopped at the size gate (2026-11-12 10:06)

No source changed. Moving Situation into the engine (the requested direction) is size class L: about
450-520 lines across Gmail connector construction, Calendar access, GUI telemetry and RuntimeRefused.
Nothing was built. The smaller alternative (the GUI answers `/brief` when it is sent; same content and
same production Gmail/Calendar access; the reply becomes synchronous) needs CJ's choice. Plan:
`C:\Users\cdreh\_investigations\V1118_COMPLETE_20261112\BOUNDARY_PLAN_SESSION_A.md`.
Failure accounting for the dfbb554 Full: 10 fixed, 1 remaining (the boundary), 1 intermittent
(private_access_browser: the backend closed connections without a response under suite load; 0/10 in the
ordering repro). The f61fe71 product bugs are NOT in installed fe30a54 (all introduced in 04ecd3d).
NEXT ACTION: CJ picks Option A or Option B (owner CJ).

## November 12 takeover — Full failures fixed except one; NOT installed (2026-11-12 09:15)

Claude (D35 outage takeover) found Codex's clean-clone Full on dfbb554 complete: 1755 tests,
**12 failures**. 11 are fixed in `f61fe71` (pushed). Clean-clone Full on f61fe71: 1755 tests,
**1 failure**, 18 skipped (log `70_LOGS/daytime_20261112_full_f61fe71.txt`, gitignored).
The remaining failure, `test_step2_gates` engine→GUI import (`jarvis_engine/chat.py:464` `/brief`
imports `jarvis_gui.runtime.RuntimeView`), is **pre-existing in installed v1.1.18** and was hidden by the
D93 Full deferral. It was not fixed and not allowlisted. **CJ decision:** refactor the Situation read
model into the engine, or record an exception. f61fe71 also needs a diff-only Codex audit.
Installed v1.1.18 (fe30a54, unqualified D93) is unchanged and healthy: healthz ok, doctor "nothing wrong".
Details: `50_HANDOFF/HANDOFF_20261112_v118_takeover_qualification.md`.
NEXT ACTION: CJ chooses how to fix the engine→GUI import (owner CJ). Then the builder fixes it,
Codex audits dfbb554..HEAD, and a clean Full runs on the audited HEAD before any install.

## November 12 daytime build — candidate in progress

CJ directed a daytime implementation and qualification run, with no intermediate
visual-approval pause. D86 resident-model digest pinning is explicitly deferred
for this build and remains open; it is not claimed fixed. The source checkout
adds human-readable Settings and Appearance sizes, shared navigation/readability
variables, a native read-only Research Desk with public SearXNG search and safe
page fetching, local cited reports, opt-in watchlists, Chat and agent access,
and suggestion-only Situation/Daily Brief links. Development uses synthetic
network responses; no Gmail or Calendar mutation or microphone/camera test is
authorized. This section records a source candidate only; clean-candidate D92
Full qualification and exact installation require separate evidence in the
November 12 daytime handoff. The previously installed v1.1.18/schema 41 remains
the baseline until an installation record proves a healthy switch.

## Installed D93 Daily Operations Brief — 2026-11-11

v1.1.18 is installed healthy from exact source commit
`fe30a54a2d889548516da664d222f6cddcab1e96`. This is **UNQUALIFIED LOCAL DEVELOPMENT
INSTALL — FULL SUITE PENDING** under the one-time D93 timing exception; D92 remains Full.
Installed database schema is 41 with integrity `ok`; doctor reports nothing wrong. The exact
Full-suite command, focused gate totals, backup, verified v1.1.17 rollback target and complete
install evidence are in `50_HANDOFF/HANDOFF_20261111_daily_brief_d93_installed.md`.
The complete Full suite is due 2026-11-12 against the installed source, and Google consent and
real-account acceptance are still pending. Do not call this release qualified.

## D93 Daily Operations Brief candidate — 2026-11-11

The current source candidate extends the prior Gmail, AI-provider and Calendar slices with a
read-only Daily Operations Brief, Chat `/brief`, palette navigation, global rail readability,
the project-owned tray icon and focused tests. The stale Calendar fixture and missing
`/providers.js` static route were corrected. Situation reads now skip notification sync and
task/notification maintenance writes; repeated-read SQLite data-version coverage passes.
See `50_HANDOFF/HANDOFF_20261111_daily_brief_d93.md` for source paths and focused evidence.

This candidate remains D92 **Full**. CJ's one-time D93 authorization defers only the complete
Full suite until 2026-11-12; `10_DOCS/D93_SCOPED_FULL_DEFERRAL.md` records the exact scope.
The result, if installed, must read **UNQUALIFIED LOCAL DEVELOPMENT INSTALL — FULL SUITE
PENDING**. Do not describe it as qualified. v1.1.17/schema 40 remains the installed baseline
until a later post-install evidence record confirms a healthy switch. Older entries below are
historical build checkpoints.

## Feature build in progress — slices 1-3 complete, 2026-11-11

Gmail-through-chat-and-agents, AI Brains & Providers (runtime registry, Anthropic API brain,
role routing, vault keys, settings page) and the Google Calendar connection (incremental
calendar.events consent, separate tokens, real agenda/search, previewed gated mutations, chat
proposals) are built, focused-tested on fakes and pushed: HEAD = origin/main = `410d1ae`
(slice commits `73a4518`, `a6d5e76`, `46c297c`, `3137dcc`, `b3e9f4c`, `410d1ae`). Schema is now
**41** (migration 41 adds the `gmail` grant tool; upgrade from 40 verified in-session on a
simulated database). Fixed en route (CONFIRMED by tests): confirmed triage batches executed
TRASH for archive/label entries, and action-previews could never pass confirmation. Real Gmail
and Calendar mutations stay behind the off-by-default `_gmail_mutations_enabled` /
`_calendar_mutations_enabled` gates. No installation, no real Google/hosted-provider call, no
real key this session; the complete suite and staged D4 were deliberately NOT run. Under D92
this combined work touches OAuth/credential/email boundaries → the candidate requires **Full**
qualification later. Details, test tally and remaining work (slice 4 Daily Operations Brief,
tray icon, candidate freeze):
[`50_HANDOFF/HANDOFF_20261111_slices123_gmail_providers_calendar.md`](50_HANDOFF/HANDOFF_20261111_slices123_gmail_providers_calendar.md).
NEXT ACTION: a fresh builder session starts slice 4 from `410d1ae`; no CJ action until
qualification. The v1.1.17 installed status below is unchanged.

## D92 — CJ adopts risk-based release qualification, 2026-11-10

D92 replaces automatic full-suite and independent-audit gates for every change
with **Rapid**, **Standard**, and **Full** release classes. Rapid covers isolated,
reversible mapped changes; Standard covers bounded mapped features; Full is
required for major/public releases, protected security/data/release boundaries,
unmapped or uncertain impact, unexplained cross-component behavior, and the
cumulative checkpoint. Class details, exact mappings, focused-test counts,
installer requirements, Plan ID, evidence fields, acceptance recording, and the
configurable threshold are authoritative in
[`10_DOCS/EXPEDITED_LOCAL_RELEASE_POLICY.md`](10_DOCS/EXPEDITED_LOCAL_RELEASE_POLICY.md).

The qualified-tag path remains Full for compatibility. The expedited local path
allows only Rapid/Standard after classification, a matching dry-run Plan ID,
focused checks, backup/rollback readiness, install health, and post-install
workflow acceptance. Missing/invalid classifications, protected changes,
pending acceptance, or unmapped impact resolve to Full or stop the expedited
path. Suite and audit deferrals are recorded explicitly. Existing integrity,
backup, rollback, containment, credential, Gmail-preview, and recovery
protections remain mandatory. D92 supersedes earlier blanket full-suite and
independent-audit requirements for each change, including D91's per-release
checkpoint sentence, except when the selected risk class or cumulative policy
requires Full. D91 remains active for authorization, installation approval, and
privacy/security limits; it also lifted D66's feature freeze.

## Current installed and release status — 2026-11-10

**v1.1.17 is installed and healthy.** Corrected candidate `45eeaf5`; immutable
tag commit `c6114b7`; post-install evidence commit `f81d275`. The clean-clone
complete suite and installer D4 each completed with 1,653 total, 1,635 passed,
18 skipped, 0 failures and 0 errors. Installed schema: **40**. Verified immediate
rollback target: **v1.1.15**. v1.1.16 failed staged D4 before promotion and was
never installed. See [qualification audit](60_AUDIT/AUDIT_20261110_bcd_expedited_qualification.md)
and [release history](10_DOCS/RELEASES.md).

Gmail and Calendar are **Setup Required**; Calendar and Drive report
`consent_required`. Local Context/Knowledge Library and File Inbox have no
configured roots. Automation recipes are present and disabled by default. Voice
and camera hardware acceptance is pending. Qualification performed no real Gmail
mutation, Calendar/Drive access, or microphone/camera operation. The Situation
endpoint's measured 6.5–6.8 second response and the SQLite read-first nested
transaction limitation remain LOW findings.

D91 lifted the D66 feature freeze; freeze language in dated entries below is
historical. D92 is implemented in the existing local expedited release path;
the risk-based policy above defines the current behavior. Full checks completed
2026-11-11 on tooling candidate `bb662e0`: clean-clone suite 1,666 total, 1,648 passed,
18 skipped, 0 failures/errors, exit 0; log
[`70_LOGS/d92_full_bb662e0_final.txt`](70_LOGS/d92_full_bb662e0_final.txt).
Focused recovery and real installer dry-run checks passed. Independent review
found no confirmed medium-or-higher findings. No runtime installation was
needed or performed.

## D91 — CJ lifts D66 and adopts rapid development, 2026-11-08

CJ explicitly lifts the D66 feature freeze effective immediately. D91 supersedes D74 and D80(b)'s requirement that K9 complete before D66 may be lifted; D66, D74 and D80 remain historical records. K9 remains required as deferred release evidence, but does not block feature design, implementation, testing, commits, pushes or a local release candidate.

Codex or Claude may design and implement approved JARVIS capabilities without approval for each file, commit, dependency decision, test rerun or reversible development step. Builders may change in-scope source, tests, documentation, development configuration, dependency locks, handoffs and RESUME; diagnose and fix in-scope defects; run targeted and affected-area tests; commit coherent checkpoints; and push. A complete regression suite is not required after every work package. Combine compatible completed work into one release candidate, run the complete required suite once against that exact combined candidate, obtain one different-model independent audit, and present CJ one concise installation decision with the exact commit and candidate identity, completed capabilities, test and audit results, known limitations, and rollback target and procedure. CJ gives one approval immediately before installation. If the candidate and material state remain unchanged, repeated signatures are unnecessary. After approval, installation, health verification and preauthorized rollback may proceed without additional ceremonial approvals. Documentation must describe evidence honestly and blocks release only when it affects operation, recovery or informed approval.

D91 does not authorize permanent email deletion or emptying Gmail Trash; forging CJ's identity or approval; silently activating microphones or cameras; exposing unauthenticated services publicly; committing credentials or tokens; force-pushing or rewriting history; destructive operations without a recoverable checkpoint; or installing a materially different candidate from the one CJ approved. Gmail triage source development and fake-account tests need no further approval. OAuth login requires CJ's participation. Preview every proposed batch of real messages before moving them to Trash, with untrash rollback available. Microphone and webcam development and fixture tests need no further approval; hardware permission may be requested when CJ is present, and sensors remain visibly user-initiated and off by default. Record D91 first, verify and commit it separately, then continue the Gmail and feature-improvement build. Do not run K9 concurrently with a heavy test suite or build.

## Development checkpoint — 2026-11-08

D91 is active; the older status below is the 2026-11-07 installation record and its D66 wording is historical. Five offline feature slices are committed: Gmail triage MCP with fake official API and crash reconciliation; read-only context MCP; opt-in local push-to-talk; deterministic Useful Now cards; and a one-frame local camera UI with fake lifecycle tests. Complete suite passed on code commit `f8178e2538cb347a0135f65b638be4ca1b674024`: 1,543 tests, 18 skipped, 0 failed; log `70_LOGS/d91_combined_full_f8178e25.txt`. The preceding `8f44dcd` run's 18 service-pin failures and targeted diagnosis are recorded in the handoff. Different-model audit, K9, OAuth and hardware acceptance, and exact-candidate installation approval remain open. Production Gmail and context MCP launchers remain unwired. No `C:\Jarvis` change or live Gmail/hardware action occurred. Next action: independent different-model audit of `f8178e2`; owner: independent auditor. CJ action is deferred until live acceptance or the installation decision.

## Historical status snapshot — recorded 2026-11-07 (superseded)

The following v1.1.8 installation record, D66 freeze status, and next-action
statements were current when recorded on 2026-11-07. They are retained as
historical evidence; current status is stated at the top of this file.

Updated: 2026-11-07 - **v1.1.8 INSTALLED AND VERIFIED (CONFIRMED).** CJ signed the runbook at 11:06 EST and ran step 10b: `INSTALLED/STARTED/HEALTHY` all YES, APPLY EXIT 0, log `C:\Jarvis\logs\install_20261107-112251.txt`, SHA-256 `e4b382874dd0b968a31d3608d215642880bb9fdfc1b28a24fd11f961117e12a5`. D4 inside the installer: 1,523 tests, 18 skipped, 0 failed, 922 s, no M1 retry fired. Step 11 ran twice read-only from the tools clone (13:40 by the previous session, 15:25 by this one at CJ's authorization): rows 1-17 all PASS with v1.1.8 values (tag `v1.1.8`, commit `2e871ad`, audited `91ff152`, tests 1523, manifest `44cd235a…`, 7 of 7 pins, schema 22, integrity `ok`, healthz 200, `previous` = v1.1.7, no restore marker); one matched backup `jarvis_20261107-110719_pre-v1.1.8.db` with its `.manager.zip`, `schema` `ok 22`; v1.1.7 `VERIFIED` as the rollback target; installed `core.py` shows `RECORDED_EVENT_LIMIT = 1024` and `class RecentEvents`, SHA-256 `df17d673…`; dashboard running, no failed marks, healthz 200; `.staging-v1.1.8` gone. `research-helper` is still paused by CJ's own setting. Repo unchanged by the re-run (HEAD = origin/main, 16 tags). **Open in the record:** `core_start_after_t0` read False in the re-run because its `--t0` (`16:22:51`) is about 1.2 s after the core start (`16:22:49.824`); the 13:40 run printed True for the same script text and I cannot explain that. A re-read with `--t0 2026-11-07T16:07:19` (Apply start) printed True. Window closed: `70_LOGS/v118_window_close_20261107.txt`. **Handoff: `50_HANDOFF/HANDOFF_20261107_v118_install.md`.** Earlier, 2026-11-06 21:40 EST - **v1.1.8 is tagged: object `309b78de6003cdebe2f01a242a59eeba514a2da1` on `2e871ad233ff4a12090c4e40f855dab685275977`, tree `60b76adc0c41f114fb5710afb1b6a6e18ad5dd09`, manifest `44cd235a66ba1232ea2fd7ecc766e05ca68ffac2470d98d3dbe5a797e05a002f`, 364 files. Remote tag matches, `qualify --remote-check` exit 0. Handoff: `50_HANDOFF/HANDOFF_20261106_v118_tag.md`.** **CJ signed P-08 draft 5 and P-09 draft 4 on 2026-11-06. Codex's D90 confirm said READY with no findings (`60_AUDIT/AUDIT_20261106_v118_d90.md`). Signed files: P-08 blob `af383f2a05164fc0742a1d6ed051920751353d58`, P-09 blob `96af8a67e5a6ef8d0a3f1f8fa20532baa51a07d7`. Text CJ signed: blobs `99b310831f7edad52ff9b49290b51dcf203d8c2b` and `776d294ad5f1a45e3ff0bbe9ed581a5f83ad7f42`. Handoff: `50_HANDOFF/HANDOFF_20261106_v118_signed.md`. CJ's brief of 21:26 EST takes v1.1.8 to CJ's signature.** Earlier, 20:49 EST - **D90 is built at `91ff152`: a bounded retry for the six tests M1 has hit. Full suite there, BelowNormal, Developer Mode off: 1,523 total, 1,505 passed, 18 skipped, 0 failed, `EXIT CODE: 0`, no retry fired. P-08 draft 5 and P-09 draft 4 are ready for CJ's signature. The tag qualifier needs an exact READY, so Codex's targeted confirm of D90 comes first.** Tools pin and candidate: `91ff152318d13a5e5ef7d354b1a915a48289dc4e`. Text CJ signs: P-08 blob `99b310831f7edad52ff9b49290b51dcf203d8c2b`, P-09 blob `776d294ad5f1a45e3ff0bbe9ed581a5f83ad7f42`, SHA-256s in `50_HANDOFF/HANDOFF_20261106_v118_d90.md`. Earlier: Gate run at `a938d64`, BelowNormal: 1,510 total, 1,495 passed, 15 skipped (Developer Mode on), 0 failed, `EXIT CODE: 0`, 922 s, log SHA-256 `0595979e495c4f99683223cedbb6dd3ed145300d6a6d3541ffa593c1571b9923`. The two full runs before it failed on M1 (5 and 2 browser tests). CJ's A/B of launch and priority was clean in all 20 runs, so it could not separate them, and M1's cause is still unknown. `20_SRC` and `30_SCRIPTS` did not change, so the service pins stand. Schema stays 22. P-08 is at draft 3 with the D8 branch, its drill passed 121 of 121 checks on disposable roots with PowerShell 7's module folders first and again with a native-only path, and P-09 is at draft 2. Nothing is tagged or installed. **v1.1.7 stays installed and verified.** CJ signed the approval at 07:22 EST and ran step 10b: `INSTALLED: YES`, `STARTED: YES`, `HEALTHY: YES`. Step 11 passed read-only with no STOP. The maintenance window ran 06:54 to 07:52 and is closed. Tag object `0b8e0c87b78b126aa22713ac90b12ebfeda74199` on `562a62c15b376543211185c55317de1ec206fb97`, manifest `2b519935e6e65e5c14c00438e51b16f3e8b0c5319b5f51588851a07a8421bac9`. Signed runbook blob `d10f2a052f833ebdce3b0e0a4c977070be98e744`, at `294b517`; post-install corrections were added after it.

Historical plain summary, recorded 2026-11-07: v1.1.7 was reported installed with v1.1.6 as rollback; v1.1.8 was the proposed release; D66 was still active at that time.

Historical stage, recorded 2026-11-07: v1.1.8 was installed and verified under the then-active D66 decision. P-08 and P-09 status and the open M1/dashboard items describe that window only.
LAST COMPLETED STEP: 2026-11-07: v1.1.8 install record finished: step 11 re-run, signed runbook committed (`4be2594`), window close, handoff. Handoff: `50_HANDOFF/HANDOFF_20261107_v118_install.md`.
Historical next action, recorded 2026-11-07: Claude cross-audit of the v1.1.x backlog (K9, roadmap 1-4), followed by CJ's then-pending decision about lifting D66. This is superseded by D91 and current D92 status.

Historical NEEDS FROM CJ list, recorded 2026-11-07 (superseded by later decisions):
- Authorize the Claude cross-audit backlog below to start (it is the next action).
- Untested after the v1.1.8 install: P-08 and its D8 branch on a real install, a restart or reboot on v1.1.8, the next 02:00 backup under v1.1.8, and the dashboard past a long engine stall (known defect, v1.1.11).
- Optional, for v1.1.9: say go for one full-suite run with the timing probe, which would show which layer stalls (`10_DOCS/DESIGN_v119.md` section 1.1).
- Note, no action needed now: signed P-03, P-07 and the v1.1.7 runbook keep `Get-FileHash` in their pasted blocks, unchanged as ruled. This PC's persistent module path is native only, so a normally opened window should be fine (a real Start-menu window was not tested). See section 3 of the new handoff.
- Authorize the different-model audit of the v1.1.x backlog (K9, roadmap 1-4). The v1.1.7 audit covered `v1.1.6..2b4f0a8` only, so this stays open and stays a D80 gate.
- Correct "Windows 11 Pro" to "Home" in `T:\010_AITOOLS\00_SHARED\AITOOLS_SYSTEM.md:22` (K21; outside this project).

**CJ's STANDING RULING, 2026-11-06 21:35 EST, for this and future maintenance windows:** the Codex desktop app (ChatGPT.exe and its children) may stay open; it is not writing. It is ACCEPTED under the JARVIS-scoped tripwire: Codex/ChatGPT activity that does not involve `T:\010_AITOOLS\JARVIS-ENGINE` or `C:\Jarvis` is logged, not a stop. STOP only if a Codex/ChatGPT process has a working directory or command line under the repo or `C:\Jarvis`, a new Codex session file appears with the repo or `C:\Jarvis` as its folder, or the repo or `C:\Jarvis` changes in a way the current step does not explain. If you cannot tell, treat it as a STOP. This replaces the runbook's "CJ quits the Codex desktop app" for the window.

**CJ's STANDING TRIPWIRE RULE, 2026-11-07 (covers the Codex app's self-update, new sandbox PID and session-file compression, CJ's clearance of today; it extends the 10:55 EST ruling on session-file rewrites):** a Codex app self-update or restart, a new `CodexSandboxService` PID with an unreadable working folder, and the app compressing or rotating old session files are logged, not a stop, ONLY when HEAD, origin/main, tags, `.git` (apart from the agent's own git operations), the working tree, untracked files and `C:\Jarvis` show no unexplained change. Also standing since 10:55 EST: the app's periodic session-file rewrites (about every 12 hours from app start) are logged only when every new file was written within the same few seconds and has no tool calls, and the repo and `C:\Jarvis` show no unexplained change. Any file with a tool call, any change they could explain, or any doubt is a STOP. Evidence for today: the app self-updated to 26.1103.4239.0 and restarted at 12:29:56, sandbox service pid 40196, and 56 old session files were compressed at 12:32; none touched a repo, `.git`, tag or `C:\Jarvis` file (CONFIRMED by the step 11 re-run: HEAD, origin/main and tags equal before and after).

**CJ's STANDING RULE, 2026-11-06 21:47 EST:** after any agent load or stress test, check the installed engine's health (healthz, dashboard state, failed marks) before finishing, and report it in the handoff.

**CJ's decisions, 2026-11-06 21:26 and 21:29 EST:**

- **Clear and scan** is authorized at steps 3a, 6 and 10b.
- **The whole-test D90 retry** is accepted.
- **D4-failure retry path, pre-authorized.** After a `DEPLOY FAILED (D4 tests)`, the agent may remove ONLY `C:\Jarvis\releases\.staging-v1.1.8`, after a reparse check. A second Apply needs a fresh CJ approval.
- **The tag's audit** is Codex's D90 READY: `60_AUDIT/AUDIT_20261106_v118_d90.md`, commit `34e7e57`.
- **L1 LOW accepted.** This is the single LOW finding in `60_AUDIT/AUDIT_20261106_v118_confirm2.md`, the script-inventory omission, fixed in commit `a0a62a4`. CJ accepts that fix without a further Codex confirm under the sign-off rule. It is NOT the L1 in `AUDIT_20261106_v118.md` (no-job force timeout), which was fixed and confirmed in `AUDIT_20261106_v118_confirm.md`.
- **Step 3a's full suite is dropped for this release,** because the code trees equal the Codex-audited `91ff152318d13a5e5ef7d354b1a915a48289dc4e`. The installer's D4 full suite still runs.

**D90 (CJ, 2026-11-06 20:26 EST):** M1 must not block installs until it is fixed in v1.1.11. CJ moved its target from v1.1.9 to v1.1.11, and v1.1.9 keeps items 5 to 8. D90 is scoped to M1 only. The six tests M1 has hit get a bounded retry: up to 3 attempts, only on M1's own signature, an Edge timeout or scripts the server never answered. A test passes only if one whole attempt passes every assertion. A failure on a page that loaded fails at once. No assertion is removed or loosened. Every retry is logged. **D90 expires when v1.1.11's M1 fix ships: remove the retries then.** See `10_DOCS/DESIGN_v119.md` section 1.1.

**CJ's other decisions, 2026-11-06 20:26 EST, done:** P-09's narrow review, with no drill, is accepted. P-09 section 12 regains its two readings and "It exists only for this install attempt." Reading 3 is accepted: an unconfirmed stop in a tick ends the core's run. Clear and scan is accepted for step 3a. Developer Mode read 0 at 20:31 and 20:47 EST, so CJ's report now holds.

**CJ's decisions, 2026-11-06 20:02 EST, done:** fix L1, docs only. P-08 section 1 points 1 to 3 and 5, its section 12 dates, and the reading that the D8 branch is spent once the attempt is abandoned: accepted. P-09 section 1 accepted, and section 12 is exactly: "P-09 expires at the earliest of: v1.1.8 installed and verified; the v1.1.8 install attempt abandoned by CJ; any pinned file changing; or 91 days after CJ signs. Next review: 60 days after CJ signs." Under the sign-off rule, no further Codex review of P-08 or P-09 is needed. CJ also reported Developer Mode off: see NEEDS FROM CJ, because the PC reads it on.

**Known install risk, recorded in the v1.1.8 runbook:** D4 is one full suite run. D90 makes an M1 stop rarer, not impossible. From reading the code, a D4 stop leaves v1.1.7 running, and the same tag can be applied again with a fresh approval once `releases\.staging-v1.1.8` is removed by hand, which needs CJ's go.

**CJ's ruling on M1, 2026-11-06 16:28 EST:** M1 is REOPENED as a confirmed finding under the standing rule. `test_everything_expanded` failed in two full runs, five browser tests failed in one run, and the diagnostics captured `/shell.js` never reaching the server. It does not block v1.1.8 if the full run is clean; if not, the gate is unmet and CJ decides. It is v1.1.9 item #1, to be investigated from the captured diagnostics together with CJ's observation that the sphere often takes about a minute to load, including whether BelowNormal priority under CJ's normal desktop load contributes (HYPOTHESIS). See `10_DOCS/DESIGN_v119.md` section 1.1. Builder's note on the ruling's premise: no GUI code changed since v1.1.7 (CONFIRMED), but the browser tests' runner did, so the three 180-second hangs are not shown to be pre-existing. This supersedes the 12:56 closure.

**CJ's decisions, 2026-11-06 16:50 EST, done:** the A/B of launch by priority was clean in all 20 runs, 340 Edge launches, so it could not separate them and no harness or rule changed. Run 4's net logs show each hang was one fixture-server request stalling, 65.9 s and 147.5 s, not Edge dying. The empty-DOM hang is not shown to predate v1.1.8: no such hang was found in the retained logs. See `50_HANDOFF/HANDOFF_20261106_v118_gate_ab.md`.

**CJ's STANDING TEST-RUN RULE (2026-11-06):** normal desktop use during test runs is allowed. Do not run another agent session on this repo, another suite or build, or other heavy jobs at the same time. On any failure, re-run that test alone 3 times, then the full suite once. The gate needs one complete clean full-suite run at BelowNormal. The same test failing in two full runs is a finding. **Soft CPU limit:** no stress workloads. **Standing launch form (CJ, 2026-11-06 16:50), from the repo root:** `powershell -NoProfile -ExecutionPolicy Bypass -Command "[System.Diagnostics.Process]::GetCurrentProcess().PriorityClass='BelowNormal'; & '.\30_SCRIPTS\run-test-suite.ps1' <args>; exit (Get-Variable LASTEXITCODE -ValueOnly)"`. CJ's text ended `exit $LASTEXITCODE`, which a PowerShell prompt expands early and so returns 0 on failure; this form has no `$` and returned the right code from cmd, both PowerShells and Git Bash. The old `cmd /c start ... /wait` form is retired: it returned 0 on failed and interrupted runs. Read the log's `EXIT CODE` line as well. Python inherits BelowNormal; Edge sets some of its own processes' priorities.

**CJ's decisions, 2026-11-06, on Codex's v1.1.8 audit:** fix M1, M2, L1, L2 and limit 8. Adopt a separate D8 branch in P-08, written to Codex's section 5 advice: done, draft 2. Draft P-09 for a failed v1.1.8 Apply: done. P-03 stays live (Codex agrees), and signed P-03, P-07 and the v1.1.7 runbook are not modified. **M1 cap, 12:56 EST:** closed as not reproduced and now instrumented, cause UNVERIFIED, across 151 runs. Any recurrence is captured in full.

**Private HTTPS on v1.1.7: CONFIRMED (CJ-reported, not agent-observed), 2026-11-06 07:57 EST.** Tested from the phone, a Samsung Galaxy S25 FE: login works and access is restricted as before.

**Untested after install (2026-11-06):** the engine past its first eight minutes, a restart or reboot on v1.1.7, the next 02:00 backup, and P-03 on a real install (the live part of K11). The settling test for each is in `50_HANDOFF/HANDOFF_20261106_v117_install.md`. HYPOTHESIS, unsettled: a 12-hourly Codex task near 10:16.

**CJ's rulings, 2026-11-06:** `releases\history.json` changing during Apply is an expected effect of the `current` switch, not a stop. The maintenance window is closed, and Codex may be reopened.

**Unverified:** the corrected runbook step 5 block as a whole. It has not been run; only its manifest lines were tested, on the saved manifest.

**Works (CONFIRMED, 2026-11-06):** the v1.1.8 suite at `91ff152` with Developer Mode off, clean, with no retry fired; the same suite without D90 at `a938d64`, with the three file-symlink security tests passing, in one clean run after two that failed on M1, and Codex's clean repeat at `fa5b81b` after one M1 failure; D90's 13 tests with simulated stalls; each fix's before and after tests; the P-08 drill on disposable roots under both module paths, replayed by Codex; the final playbook blocks' decisions under mocks, 25 of 25 in both shells; the tools pin `91ff152` through `-Mode Clone` and `-Mode Check`.

**Untested for v1.1.8:** staged D4, P-08 and its D8 branch on a real install, P-09 on any forced failure, `rollback-jarvis.ps1` with the real library (tested only as a copy beside a stub), the runbook's blocks, `StopUnconfirmed` on a real Job Object, and the retry on a real M1 stall: no retry has fired on a real browser, so only simulated stalls prove it. **Open issue:** M1 is intermittent and its cause is unknown, so it may recur at step 3a or D4. Scripts never reached the server in the recorded failures, `/shell.js` and `/sphere.js` among them. Load and accept stalls did not reproduce that, so "it fails under load" is not assumed.

**CJ's decisions, 2026-11-06:** build v1.1.8 under D66 as fixes, scope items 1, 2, 3, 4 and 9 plus suggestions (a) and (b); items 5 to 8 are v1.1.9; no schema change; Codex audits; draft and drill P-08, draft the runbook, write the v1.1.9 design.

Historical status and dashboard-navigation note recorded 2026-11-06 for the v1.1.8 maintenance window. The current status and next action are at the top of this file; the cited planning set and handoff remain historical evidence.

**CJ's rulings, 2026-11-05 (from the P-03 review):**

| Item | Ruling |
|---|---|
| Roadmap 1-2 | CJ credits the synthetic isolated-copy drill as 1-2's drill evidence. K11's live part stays open. D80(b) still also needs 1-3, 1-4 and CJ's explicit lift, so D66 stands. |
| P-03 data-restored path | P-03 ends paused, with no resume under it. Resume is a separate CJ decision after the restored-state report. |
| P-03 expiry | "P-03 expires at the earliest of: installation of any release subsequent to v1.1.7; after v1.1.7 is installed, v1.1.6 ceasing to be the retained previous release; any pinned file changing; or 2027-02-04." This wording, accepted by CJ on 2026-11-05, replaces the earlier one in P-03 draft 7. |
| P-03 tools | Run from a fresh clone on C:, never relying on `-I -B`. Where a tool cannot leave T:, a preflight stops on any import candidate, and clearing needs CJ's authorization. |
| Precondition 8 | Stays a scope restriction. A paused-code-only branch is future work. |
| Failed Apply | P-07 covers D6, D7 and D8: start the existing task and verify 1-6 rows 1-11, nothing else. |
| T: caches | Clearing is authorized as a runbook step, not a one-off: `__pycache__` under `20_SRC` and `30_SCRIPTS` only, then the scan, right before steps 3a, 6 and 10. Step 3a stays under the same gate. |
| Failed-Apply playbook ID | P-07. Session B keeps its numbering: P-05 is private access and P-06 is revoking grants. CJ first said P-06, then chose P-07 when P-06 proved taken. |
| P-07 expiry | "P-07 expires at the earliest of: v1.1.7 being installed and verified; the v1.1.7 attempt being abandoned; any pinned file changing; or 2027-02-04. It exists only for this install attempt." |
| Uncovered cases | Any case neither playbook covers means stop, take no pre-approved action, and report. |
| D8 trigger | **Not adopted for v1.1.7.** A D8 failure leaving `current` on v1.1.7 or unknown stays uncovered. `10_DOCS/NEXT_CANDIDATE_PLAN_v118.md` item 9 adds the code fix: rollback takes expected tags, with Codex's D8 drill as its acceptance test. |
| Audit N1 to N8 | Fixes as CJ directed, recorded finding by finding in `50_HANDOFF/HANDOFF_20261105_n1-n8_fixes.md`. Next review date 2027-01-04 in both playbooks. |
| **Sign-off rule (standing, playbook and runbook doc reviews)** | When Codex returns READY or READY WITH MINOR FIXES with nothing above LOW, Claude applies the fixes and CJ signs without another Codex round. Anything MEDIUM or higher gets one more targeted confirm. Codex's verdict at `0274f7f` qualifies. |
| P-07 qualified signature row | Accepted as written: no drill covers P-07, and its scope is start-and-verify only. |
| `test_blocks.ps1:175` | Its "draft 6" expectation is accepted as known, and it is expected to fail on any rerun. The hashed harness stays unchanged. |
| N1-N8 builder choices | CJ accepted all five: P-07 starts only from Ready; 10a stops on any scan failure; the 1-6 state read is in 10a; an unreadable schedule file counts as partial; the wider N8 wording is kept. |

**Open items (2026-11-05):** P-03 and P-07 are UNVERIFIED on a real install. Their recovery paths were tested on synthetic data and scratch clones only, and P-07's final block with mocked task commands. A real `-Mode Clone` on C: and a real clearing of T: both ran on 2026-11-05 (CONFIRMED). Untested: steps 10a and 10b on the host. Likely defect for the next candidate: D0 refuses the `C:\Jarvis\source` clone that the installer's preflight accepts (handoff, new finding 5). Assumption: nothing has changed `C:\Jarvis` since the 1-6 read of 2026-11-04. Codex did not review draft 7, under the sign-off rule. `test_blocks.ps1:175` is expected to fail on any rerun.

### v1.1.7 release-gate audit (2026-11-04)

Claude Code (Opus) audited under D35's role swap, as A8 requires. Candidate: `2b4f0a8f582b17761b3a2c3492403c5068c43117`.

| Report | Commit | Verdict |
|---|---|---|
| `60_AUDIT/AUDIT_20261104_claude_v117_release_gate.md` | `5b85817` | READY WITH MINOR FIXES |
| `60_AUDIT/AUDIT_20261104_claude_v117_confirm.md` | `ac2f244` | **READY** |

| Run | Total | Passed | Skipped | Failed |
|---|---|---|---|---|
| Clean copy and staged D4, normal host | 1,448 | 1,430 | 18 | 0 |
| Clean-copy rerun, Developer Mode on temporarily | 1,448 | 1,433 | 15 | 0 |

The three extra passes are the file-symlink security tests. A normal run shows 18 skips. Developer Mode was turned off again and read back as 0. Audit logs are gitignored and stay in `70_LOGS`; their SHA-256 values are in the reports.

**CJ's rulings, 2026-11-04:**

| Finding | Ruling |
|---|---|
| L1, remaining shutdown gaps in `core.py` | Accepted as a known defect for v1.1.7. Fix in the next candidate. |
| L2, concurrent read of `recorded` can raise | Accepted as a known defect for v1.1.7. Fix in the next candidate. |
| L3, release plan predated D68/D69 | Fixed in this docs pass. |
| L4/K3, GUI README wording in `20_SRC` | Held until after v1.1.7. Editing it earlier voids the candidate. |
| F-1, F-2 | Apply only before a cloud lane is enabled, which v1.1.7 does not do. Not a v1.1.7 gate. |

**Remaining pre-install steps, in order:**

| # | Step | Owner |
|---|---|---|
| 1 | 1-6 installed-state read: **done 2026-11-04**, no STOP | CJ authorized; builder ran |
| 2 | **Done.** Targeted confirm READY WITH MINOR FIXES, `60_AUDIT/AUDIT_20261105_n1-n8_confirm.md`. P-03 draft 7 and P-07 draft 3 signed by CJ on 2026-11-05 (1-1). T: caches are cleared by the runbook step. | CJ |
| 3a | **Done 2026-11-05.** Clear, scan and full suite at `562a62c`: 1,448 total, 1,430 passed, 18 skipped, 0 failed. `70_LOGS/v117_pretag_clean.txt`, SHA-256 `a014577612463fd536ff2542550bb521d5eb03fd0bd3ee169081cd5c55cb0826`. All evidence hashes: `50_HANDOFF/HANDOFF_20261105_v117_tag.md`. | CJ authorized; builder ran |
| 3 | **Done 2026-11-05.** Immutable v1.1.7 tag, object `0b8e0c87b78b126aa22713ac90b12ebfeda74199`, naming the confirm audit and `Tests: 1448`, on `562a62c`. `qualify` passed and the remote tag matches. | CJ authorized; builder ran |
| 4 | **Done 2026-11-06.** `qualify --remote-check` exit 0. `70_LOGS/v117_qualify_remote.txt`, SHA-256 `0ffbffc0af719e2464eca94a0ce07d3818af9f36ac58195dd75f086e892d33d3` | CJ authorized; builder ran |
| 5 | **Done 2026-11-06.** Tree `75d73ef6457d48a3b77a4a896b8b84e7e5731246`, manifest `2b519935e6e65e5c14c00438e51b16f3e8b0c5319b5f51588851a07a8421bac9`, 356 files, seven pins match. `70_LOGS/v117_identity.txt`, SHA-256 `0220d77b8d3c835f1f01cd8831fb6fea5d94d9921844f106b6329b7062988214` | CJ authorized; builder ran |
| 6 | **Done 2026-11-06.** Host dry run, exit 0, matches the expected output. `70_LOGS/v117_dry_run.txt` | CJ authorized; builder ran |
| 7 | **Done 2026-11-06.** Target, rollback target and backup verified; recovery key by CJ's report | CJ authorized; builder ran, CJ for the key |
| 8 | **Done 2026-11-06.** Evidence bundle SHA-256 `78cc536af1ba44428c790750301c59a568a8db93d7f148fd985bb819e0b3e203`, 20 items | Builder |
| 10a | **Done 2026-11-06 07:13.** `FINAL CHECK PASSED` | CJ authorized; builder ran |
| 9 | **Done 2026-11-06 07:22 EST.** CJ signed the approval | CJ |
| 10b | **Done 2026-11-06.** Apply ran once: `INSTALLED: YES`, `STARTED: YES`, `HEALTHY: YES`. Log `C:\Jarvis\logs\install_20261106-074218.txt` | CJ |
| 11 | **Done 2026-11-06.** Passed, no STOP. All hashes: `50_HANDOFF/HANDOFF_20261106_v117_install.md` | CJ pre-authorized; builder ran |

Full detail: the governing sequence in `10_DOCS/RELEASE_PLAN_20261102_maintenance.md`, with commands and stop conditions in `10_DOCS/RELEASE_v117_INSTALL_RUNBOOK.md` (signed and run). The next candidate is planned in `10_DOCS/NEXT_CANDIDATE_PLAN_v118.md`, which is not authorized.

### CJ sign-off (2026-11-03)

CJ approved the ratified baseline, Session A, Session B, Session C, addendum 1 and addendum 2, as confirmed by Codex in `60_AUDIT/AUDIT_20261103_final_plan_confirm.md`. The sign-off authorizes **no build, fix or release**, and D66 stays in force.

CJ also ruled on Codex's final minor fix. For RB-16's model-digest case, startup, version and tag checks are permitted before refusal, with zero chat/generate requests. All other refusal cases keep zero spawn and zero requests. This overrides the blanket wording at addendum 2 line 160. The verbatim text is in `INDEX.md`.

### Release, device and host status

| Item | Status | Evidence |
|---|---|---|
| v1.1.6 | Retained as the previous release. It was the installed release until 2026-11-06. | `verify` prints `VERIFIED`, 2026-11-06. **CONFIRMED** on 2026-11-03: GitHub tag `7e551aa` peels to `4e1a2d7`. |
| v1.1.7 | **Installed and verified 2026-11-06.** Candidate `2b4f0a8`, different-model audit **READY**, tagged at `562a62c`. Local AI on with `qwen3:8b`; cloud providers disabled, unchanged by the install. | **CONFIRMED** by step 11 on 2026-11-06: identity, manifest, seven pins, schema 22, DB integrity, health 200, `core_start` `release=v1.1.7`. See `50_HANDOFF/HANDOFF_20261106_v117_install.md`. |
| Rollback target | **v1.1.6**, `previous` and `VERIFIED` on 2026-11-06. Matched backup `jarvis_20261106-072715_pre-v1.1.7.db` with its `.manager.zip`. Playbook P-03; P-07 has expired. | Same handoff. Rollback itself has run on synthetic data only. |
| K6 phone acceptance | **CONFIRMED** by CJ's physical acceptance on 2026-11-03, on a Samsung Galaxy S25 FE: login required, read-only views and Chat worked, local-only controls refused, sign-out cleared the session, and an untrusted device could not connect. | CJ's report. The builder did not observe the test. This closes roadmap item 1-5 only; the other three D80(b) gates are open and D66 stands. |
| Host | Windows 11 Home, build 26300. | **CONFIRMED** by a read-only `Win32_OperatingSystem` query this session. |
| Preview builds | Turned off by CJ. | CJ's report. Session B section 9.1 notes that build 26300 may remain a preview build until the next public release, so isolation evidence stays bound to the exact OS build (K20). |
| Ollama signature | Valid on 2026-11-03 (Ollama Inc., DigiCert). | CJ's report, recorded in addendum 2 line 205 with the issuer and thumbprint. The builder did not repeat this check. |

Defect register changes: K6 closed. K4 (RESUME stale after v1.1.3) addressed by this section. K3, K7, K9 and K21 remain open.

### New decisions D68-D89

**Number check.** All 22 numbers from D68 to D89 are present, with no gaps and no collisions with D1-D67. Sources: D68-D76 ratified baseline section 8; D77-D79 Session B section 7.1; D80-D84 Session B section 9.1; D85-D89 Session C section 2. Session B gives D80 to two rulings; CJ directed on 2026-11-03 that it stays one entry with parts (a) and (b). Session C's labels "D1" to "D5" mean CJ's five decisions of that session, not repository D1-D5, and are written as "Session C decision n" here.

These are CJ decisions of 2026-11-03, signed off as architecture policy. **Recording a decision does not mean it is implemented, and none of them authorizes a build.**

| ID | Decision | Effect on other entries |
|---|---|---|
| D68 | CJ confirms ADR-113/114: each NEW live release, including local/canary, requires full required clean-copy/D4 regression and all protected checks, a different-model independent audit, and immediate CJ approval bound to exact candidate/target/material state. Qualified emergency rollback obeys a separate CJ-approved recovery playbook. | D67's advance local release authorization and test/audit deferral portions superseded; historical defensive controls remain. |
| D69 | Distinguish builder and **different-model** independent auditor: a same-model reviewer is supplemental only, with no permanent time/budget waiver. | Split from D68 for audit trace (A8 Option A). |
| D70 | 24/7 autonomous tasks within CJ-granted scopes. Quiet hours govern notifications by default; per-item schedules still bind. | D57's overnight-pause default superseded for governing future design. |
| D71 | Pin the resident JARVIS core to interim `qwen3:8b`. Only CJ can change the model, after gated evaluation. | D38's model-routing chain and fallback apply to approved specialists/workers, not automatic core substitution. |
| D72 | Independently validated, non-secret, privacy-filtered shared *nonpersonal* knowledge may be auto-promoted within explicit grants. | D53's CJ-reviewed drafts still apply to agent instruction updates and protected personal memory. |
| D73 | No unrestricted AI-written code execution inside the resident engine. A separately owned, OS-isolated execution worker with a controlled verifier may run authorized synthetic fixture code **only after** isolation tests prove blocked network, inherited credentials, path escapes and hard-linked inputs. The first PEE fixture slice proves this before broader access; any promotion requires AITOOLS release gates. Accepted details (Session B section 7.1): fixture runs are authorized by per-Task exact approval, and AppContainer/LPAC is the primary isolation candidate. | D4 narrowed. D87 refines "controlled verifier", and D89 adds the evidence run. |
| D74 | Reaffirm the D66 feature freeze until CJ explicitly lifts it. Read-only planning is permitted; ratification implies no implementation. | D66 stays active. |
| D75 | D49-scoped per-agent grants may read D54-permitted ordinary AITOOLS files through guarded local-first access, with **per-file canonical path logging**. Writes, dispatch, commands and off-machine material require separate explicit scoped authority. | Clarifies D49 and D54. |
| D76 | P3 is expressly **NOT ADOPTED**: no global master-autonomy switch or default-OFF routine-approval gate has been authorized by this architecture ratification. Only D49 per-agent scoped standing grants permit no-prompt routine actions; protected gates remain active. | Clarifies D49. |
| D77 | A Claude call carrying AITOOLS content counts as **off-machine**. The `aitools_content` taint is **local-only** unless that project holds explicit project-scoped off-machine authority. | D8 narrowed: its "LOCAL or CLAUDE" allowance no longer covers AITOOLS-tainted content without project authority. D8's other lane classes are unchanged. |
| D78 | JARVIS-created projects (AC-13) live on **C: under the guarded data root**. Constraint 10 stands: the engine never writes to T:. The existing D54/D55 exact-approval one-file write is the **only** exception. Moving projects to T: would be a separate future decision. | Clarifies AC-13 and ADR-100's "isolated projects". |
| D79 | Priority queuing for the resident brain is **not a cap**, so it does not conflict with D34. | Clarifies D34 and ADR-053. |
| D80 | (a) Fix rule accepted: F-1 to F-4 are fixes under D66. F-6 only after Phase 1 item 1-6 confirms the local model is on. (b) D66 lifts for Phase 2 only after **all four** close: the v1.1.7 decision (1-3), the different-model audit backlog (1-4), K6 phone acceptance (1-5) and the recovery drill (1-2), plus CJ's explicit lift. | (a)'s F-6 gate is replaced by D86's startup checks. Addendum 1 ruling 1 makes F-6 one work package that does not wait for a D66 exception. Neither authorizes a build. |
| D81 | The phone does not count as a trusted interface for high-risk and release approvals. They stay on the local PC (D55). Revisit after 4-B identity. | Keeps the current D55 reading. |
| D82 | Work Mode default when CJ doesn't choose: raw content quarantined and encrypted, then auto-discarded after N = 7 days unless CJ chooses otherwise. | Sets the AC-08 default. |
| D83 | The Work Mode archive is **excluded** from backups by default, especially from the offsite/Drive copy. Opt in per session. | Scopes D30 backups. |
| D84 | **$0 stays the standing policy.** Any paid item needs CJ's explicit approval (ADR-035). | Replaces D25 #4's "$0 until v1". |
| D85 | JARVIS may author changes to its own code **as a proposer only**: in an isolated copy on C: through the PEE, never in the live install. A **protected core** is never JARVIS-editable. Every self-change passes the full ADR-114 gate: a different-model Claude/Codex audit, the full suites and CJ approval of the exact candidate. JARVIS never audits its own work. The output is a patch artifact on C:, constraint 10 holds, and Claude Code imports approved patches. Placement: after the PEE and the sandbox are proven. | D23 superseded in part. See the table below for what survives. |
| D86 | Resident brain default = `qwen3:8b`, replacing `default_config.json:12`. CJ authorizes JARVIS to switch the local lane on and to start, load and warm qwen3:8b at startup, as a **recorded CJ rule**. After load, JARVIS confirms the exact bound digest and one bounded Chat-path reply. On failure, Chat is honestly unavailable with the reason and never falls back. Starting Ollama is a fixed launcher form. | D34 and `local.py:1-4` amended. D21 and D25 #7 amended. D80(a)'s F-6 gate replaced. Compatible with D76. Addenda 1 and 2 set publisher-signature verification with no pinned binary hash. |
| D87 | Completion = black-box acceptance (Session C decision 1). Changed code runs only as a program inside the sandbox. A fixed oracle outside judges its outputs. No test runner imports changed code. Unjudgeable fixtures end `completed_unverified`, and CJ accepts or rejects them. | Refines D73's "controlled verifier" and AC-14. |
| D88 | ADR-064-068 and ADR-075-078 are **explicitly deferred** (named, not designed). Every other ADR/AC gets a WP and acceptance criteria. | The roadmap does not claim to cover the deferred ADRs. |
| D89 | CJ performs **one** admin action during WP3: a single pinned elevated evidence run. That run may only (a) capture packets with pktmon, (b) run a temporary DNS Client name trace, and (c) read the NTFS journal, read-only, C: only. | Operational detail of D73's proof. No standing admin authority, no T: journal read, no DNS configuration change. Text is addendum 1's replacement of the Session C row. |

D90, CJ 2026-11-06, is recorded at the top of this file. It is scoped to M1 and expires when v1.1.11's M1 fix ships.

### Supersession annotations for D1-D67

Original entries stay as history. D1-D49 are recorded in `10_DOCS/OPENJARVIS_PARITY_MAP.md`, whose header makes this file the current list of supersessions, so that file is unchanged. Entries that live in this file also carry an inline note.

| Entry | Status | Points to | What changed, and what survives |
|---|---|---|---|
| D4 | Narrowed | D73, D87 | An isolated worker may run authorized synthetic fixture code once its isolation proof passes. Unrestricted AI-written code execution inside the engine stays barred. |
| D8 | Narrowed | D77 | "LOCAL or CLAUDE" no longer covers AITOOLS-tainted content without project authority. Other lane classes are unchanged. |
| D21 | Amended | D86 | One more fixed launcher form needs no per-action approval. Anything else that starts a program still does. |
| D23 | Superseded in part | D85 | Superseded: "never edits ... its own code", only for authoring a proposed patch in an isolated C: copy. **Survives:** never edits the live install, never edits its own config, and never applies, imports, merges or deploys its own patch. Self-repair stays as D23 and D25 #7 define it. An upgrade is only an ADR-114 deployment of a CJ-approved immutable package. |
| D25 #4 | Replaced | D84 | "$0 until v1" becomes the standing $0 policy. |
| D25 #7 | Amended | D86 | Same change as D21. |
| D30 | Scoped | D83 | The Work Mode archive is out of default backups. |
| D34 | Amended, clarified | D86, D79 | "Only CJ flips it" becomes "CJ, or core acting under D86 at startup", logged as `actor=core, rule=D86`. A CJ-written `resident:autostart=off` wins. Priority queuing is not a cap. |
| D38 | Scoped | D71 | The routing chain and fallback apply to specialists and workers, not the resident brain. |
| D49 | Clarified | D75, D76 | Per-agent scoped standing grants are the sole no-prompt mechanism. |
| D53 | Scoped | D72 | Verified nonpersonal knowledge may auto-promote. CJ-reviewed drafts remain for agent instructions and protected personal memory. |
| D54 | Clarified | D75, D78 | Adds per-file path logging and project-scoped authority (AC-13 cross-reference, A7). The one-file write stays the only T: write exception. |
| D55 | Clarified | D78, D81 | High-risk and release approvals stay on the local PC. |
| D57 | Superseded in part | D70 | The overnight-pause default is superseded for future design. Quiet hours govern notifications. Existing code is unchanged until separately authorized. |
| D66 | **Superseded** | D91 | The feature freeze was lifted by D91 (2026-11-08), which also supersedes D74 and D80(b). D66, D74 and D80 remain historical records. (Corrected 2026-11-13; this row previously still read "Active, reaffirmed".) |
| D61 | Amended | D98 | "No real sign-in/send this build" is lifted for v1.1.20. Exact per-message send approval on the local PC survives unchanged. |
| D91 | Scoped | D96 | Reversible JARVIS/Spam labelling plus archive by a granted spam-filter needs no per-batch preview. Gmail Spam and Trash moves still need the preview. |
| D67 | Superseded in part | D68, D69 | Advance local-install authorization and test/audit deferrals are superseded for future releases. Non-conflicting defensive requirements survive. |

## Private-access security stabilization — 2026-11-01

CJ explicitly authorized scoped source/tests, repository documentation including RESUME, audit, commit and normal push, superseding the usual auditor write limit for this task. Baseline `b867798`, installed version supplied by CJ v1.1.2; no installed application, processes, credentials, actual Tailscale state or private-machine data were inspected or changed. Unrelated Aider artifacts and `da` remain untouched.

Corrected the dormant private listener's remote administrative authority with an explicit allowlist (views, Chat send/cancel, layout/monitor preferences), ambiguous framing/security headers, missing-Origin browser monitor requests and sign-out coupled to disabled setup. Settings snapshots reduce repeated guarded database opens without removing post-body revocation checks. Production INTEGRATION_PREVIEWS=False and deferred routes remain unchanged; no network activation or deployment.

Verdict **NEEDS CORRECTIONS before remote activation**: local clients can forge forwarding headers; even though a separate JARVIS password/session remains required, that does not prove traversal through Serve/tailnet policy. Minimum future protected forwarding boundary and remaining physical-device/HTTPS acceptance are documented in `10_DOCS/PRIVATE_ACCESS_QUALIFICATION.md`. No general remote-control framework was built. Audit/test/performance evidence: `60_AUDIT/AUDIT_20261101_private_access.md`; same-model independent review: `60_AUDIT/AUDIT_20261101_private_access_independent.md`; delivery: `50_HANDOFF/HANDOFF_20261101_private_access.md`.

Next action belongs to the future builder: resolve and qualify the protected proxy boundary under a separate scoped implementation/deployment authorization; keep remote access disabled meanwhile. No CJ setup action is requested by this session.

## Holosphere completeness and System Monitor — 2026-11-01

CJ explicitly authorized builder implementation, focused testing, README/RESUME/GUI documentation and handoff for this task, superseding the usual audit-only write restriction. Starting baseline: v1.1.2 repository `6a3074f`. No packaging, deployment, running-install changes, host telemetry collection, Protocol changes or Project Execution Engine work.

Implemented shared System Monitor from navigation, dashboard and central Jarvis workspace; one bounded demand-sampled provider, one browser controller and persistent preferences in existing engine_state. Default native collection stays disabled with reasons. Dormant Windows counter adapter is tested only with injected fake APIs; no native backend/package was installed. Generic runtime workspaces gain identity/history and fixed services no longer offer AI training. The actual canvas double-click route was exercised for all 28 fixture nodes, including child/shared agents. Complete inventory and limits: `10_DOCS/HOLOSPHERE_SYSTEM_MONITOR.md`. Exact final results and builder handoff: `50_HANDOFF/HANDOFF_20261101_holosphere_system_monitor.md`; verification report: `60_AUDIT/AUDIT_20261101_holosphere_system_monitor.md`. This is builder verification, not independent audit or live-hardware acceptance.

## Audit correction pass — 2026-11-01

CJ explicitly authorized builder source, tests, documentation/RESUME edits, commits and normal push for audit F1–F3; no new installation, tag or deployment. Corrected source `36ede4f` rejects multiply linked Board documents and revalidates opened identity/link count/path/metadata before and after reading. `97d69b7` contains the focused guard/tests; `36ede4f` regenerates seven mandatory service hashes without changing policy. Synthetic README/RESUME probes reproduce acceptance by original `fad4923` and refusal by the correction. Existing Aider artifacts and `da` are preserved; live v1.1.1 remains untouched and does not contain the correction.

Confirmed focused evidence: 173 total, 171 passed, 2 symlink-privilege skips. Separate-agent same-model review: 46 unique tests, 44 passed, 2 privilege skips; scoped READY at `36ede4f`. Different-model/Claude review remains deferred. Final broader regression result is recorded in `60_AUDIT/AUDIT_20261101_v111_corrections.md`; original full-system audit remains historical evidence. F2's accurate release/About summaries remain. F3 remains a disabled-prototype limitation: process completion, validation success and verified task completion must stay distinct in the future Project Execution Engine.

Final full disposable discovery at source `36ede4f`: **1,390 total, 1,372 passed, 18 skipped, zero failures/errors**, exit 0; throwaway runtime cleanup confirmed (`70_LOGS/correction_20261101_full_disposable.txt`). This uses the checkout, not a clean clone. One earlier interrupted checkout run included a read-only host installer dry run (passed, no Apply); the final independently reviewed helper explicitly skips that optional case before setup. All mandatory disposable installer/release/security/database/backup/rollback tests remain included and passed. Scoped correction verdict: READY; current installed v1.1.1 is not declared remediated.

Next recommended milestone: qualify a narrowly scoped v1.1.2 security patch under `10_DOCS/RELEASE_PLAN_20261101_v112_security_patch.md`, then collaborate with Claude on the fixture-only execution-engine contract/isolation/verifier. Current authorization ends at repository correction/testing/documentation/push; deployment requires a separate request. Existing autonomy decisions and historical entries below remain intact.

## Current audit/documentation update — 2026-11-01

CJ explicitly authorized Jarvis-owned documentation corrections for this audit, superseding the auditor's usual RESUME write restriction for this task. Repository HEAD at audit start is `ac82152`; published v1.1.1 peels to `541d746`. Their differences contain installation evidence and documentation, with no production code difference. Existing installation records report v1.1.1 healthy; this audit does not read or change the live installation.

Current capability inventory and proposed first Project Execution Engine slice: `10_DOCS/JARVIS_MASTER_CAPABILITIES_AND_ROADMAP_20261101.md`. Independent evidence/verdict: `60_AUDIT/AUDIT_20261101_v111_full_system.md`. Earlier dated preparation/pending-release statements below remain historical; D67 and the v1.1.1 deployment entry supersede them. Autonomous project execution, project creation, the modular Autonomy Control Center and business/revenue automation remain development direction, not delivered capability. Claude collaboration on architecture precedes implementation; no execution engine code, install or running-instance change is authorized by this audit.

Audit outcome: NEEDS CORRECTIONS for confirmed MEDIUM Board-document hard-link acceptance; no confirmed critical/high defect. Independent disposable regression: 1,376 total, 1,359 passed, 17 skipped, exit 0, cleanup successful. Focused Edge 2/2 and manager release/recovery 10/10 passed. Builder's next correctness task is the document-reader hard-link fix and focused regression, followed by Claude architectural review of the proposed fixture-only execution slice. Live installation remains unchanged and current host state unverified by this audit.

Updated: 2026-10-31 - reduced first manager candidate, D66 feature freeze. Google preserved separately. No release approval claimed.

ABOUT: Jarvis is a supervised manager in development: the sphere and Board share agent instructions, tools, jobs and approvals. Real integrations remain selectively unconfigured; nothing was deployed.

PLAIN SUMMARY: Shared-agent queues/lifecycle, exact local approvals, isolated owned draft dispatch, quiet/mute controls, supervised HTTPS pilot adapters, guided creation, local memory/skill management and safe job checkpoints are implemented and tested with fixtures. Accounts/speech setup and secure remote access remain incomplete.

PROJECT: JARVIS-ENGINE (GitHub Drabsnarg/Jarvis).
STAGE: D66 reduced manager release preparation. Integrations excluded/blocked; backup recovery blocker correction in validation. No deployment/tag or READY claim.
LAST COMPLETED STEP: Google checkpoint6912fdd, audit fix58f0ed0 and independent reportecfbe02 pushed and preserved on preserved/google-connections-20261031. Those connectors are removed from this candidate under CJ's latest direction.
NEXT SINGLE ACTION AND OWNER: Codex resolves release blockers, runs disposable upgrade/backup/rollback and full clean-copy/live validation, obtains independent review/rechecks, prepares concrete release/installer dryrun plan. CJ approves only after that work is reviewable.

DECISIONS (plain):
- This RESUME is the current decision register. CJ’s 2026-10-30 answers (D50–D64 below) supersede conflicting older open choices; older tables and handoffs preserve history.
- D34 and D38: local AI is allowed and comes first; its switch ships off. Private work never goes to free cloud, and a forced brain choice never falls back. **2026-11-03:** D38 scoped by D71; D34 amended by D86 and clarified by D79. See the supersession table at the top of this file.
- D45-D49 (CJ, 2026-10-29): one sphere, six side tabs, agents run by the core, schedules and scoped tool grants. These replace older UI requests for agent runs, schedules and fonts.
- D50 is now explicitly approved by CJ in this conversation: combined thinking/answer budget and manual Answer without thinking. See D51–D64 for the approved manager direction; requested features are not automatically implemented.

NEEDS FROM CJ:
- No blocking CJ decision. Implementation continues; integrations needing credentials remain unconfigured.

## CJ decision update — 2026-10-30 supervised manager

Source: CJ's explicit answers in this conversation, headed “ROLE: BUILDER” and “APPROVED PRODUCT DIRECTION”. This update supersedes conflicting open choices below; the reconciliation tables remain historical evidence. Approval of policy does not establish implementation. Existing D1–D50 identifiers and their history are preserved; new decisions continue at D51.

| ID | Approved policy / requested functionality (CJ, this conversation) | Implementation status at recording |
|---|---|---|
| D50 confirmation | CJ explicitly approves combined thinking/answer budget and manual Answer without thinking; no silent regeneration or assurance that more tokens guarantee quality. | Existing behavior; real-model quality/speed remains unverified. |
| D51 | Sphere is main manager; Board/side tabs share state. Every item exposes meaningful purpose, instructions, permissions, schedule, jobs and lifecycle controls. AI selectors only for AI users. Create agents from sphere and guided Chat with proposal confirmation. | Existing custom-agent console/version editing/Chat creation present; full unified worker controls requested, not yet implemented. |
| D52 | Multi-parent children; parents manage only their own links; prevent cycles/escalation/unbounded creation. Persistent serial child queues; logged provenance/results; parallelism only with isolation and limits. | Requested; existing custom agents have queues, not shared-parent delegation. |
| D53 | Instruction/example/knowledge improvement is not weight training. Version edits; automatic suggestions remain drafts for CJ. Review imported skills before activation; imported code remains inert. Research primary formats/licenses before reuse. | Existing custom-agent versions/knowledge; worker editors and skill creation requested. **2026-11-03:** scoped by D72; see the supersession table at the top of this file. |
| D54 | Ordinary read-only project content across AITOOLS authorized, excluding secrets and outside-root links; no cross-project writing or blanket cloud upload. Digest may read item summaries. Per-project structured Claude/Codex dispatch requires exact-action approval by default; bounded expiring/revocable waiver; owned-process tracking, never process name alone. GPT drafting off pending account/model/cost cap. | Wider read grant and dispatch requested, not enabled by this record. **2026-11-03:** clarified by D75 and D78; see the supersession table at the top of this file. |
| D55 | Granted research/read/draft/delegation permitted; generated commands need approval or bounded grant. Sends/publishing/terms/spend/permanent delete need approval. Exact payload, expiry, replay protection. Phone GUI over Tailscale requires authentication; keep approvals local until secure access verified. | Local approvals exist; remote access/dispatch integrations unconfigured. No live network policy changes authorized. **2026-11-03:** clarified by D78 and D81; see the supersession table at the top of this file. |
| D56 | Delete is recoverable trash; archive inactive/exportable; duplicate config/instructions without secrets or active grants/schedules. Define shared links and running/queued-job effects first. | New lifecycle functionality requested; not implemented at recording. |
| D57 | Keep chat/agent lanes available; global local AI ships off. CJ-confirmed new agents may use AI within approved limits. Default availability 24/7, ordinary quiet hours 23:00–05:30 home timezone; finish safe step then pause, monitoring continues, no overnight wake by default, digest 05:30; per-item critical wake off. 02:00 backup exception, explicit Backup now while paused, Doctor read-only task query approved. | Partly existing; quiet profile/runtime reconciliation requested. **2026-11-03:** overnight-pause default superseded in part by D70; see the supersession table at the top of this file. |
| D58 | Useful plain-English notices with minimal external sensitive detail; aggregate repeats/pending floods rather than discard by old hourly cap. Keep 15-minute dedupe, 15-minute urgent reminders max 8, helper warnings. Mute 1h/until 05:30/manual, ordinary notices by default. Retain retry/deadline/digest/health settings and 30s drive poll unless documented conflict. | Existing notification policy differs; changes requested. |
| D59 | Small real local-only Qwen/Ollama benchmark authorized; Fast/Thorough modes requested. Busy local model waits persistently, recheck 5 min. Actual failures up to 6 separately logged attempts 5 min apart; red/manual Retry. Never repeat uncertain side effects; respect Stop/pause/cancel/shutdown and data/capability boundaries. | Benchmark not run; job-level retry/wait changes requested. Existing per-call policy remains until implemented. |
| D60 | Supervised prospecting: Queens/Brooklyn, editable independent plumbers/HVAC, at most 20/day; at most 3 Claude planning jobs/day only configured/enabled/allowed. Claude access unresolved, no paid calls this build. HTTPS default, HTTP explicit approval, wired/scoped/tested browsing. Evidence-based practical issues, copyright date alone insufficient. Original/licensed unofficial private samples; no autonomous sending/publishing/terms. Worker on/off/edit first. | Production search/render stubs exist; pilot remains unconfigured, no real acquisition authorized here. |
| D61 | Separate outreach/personal inbox agents; exact recipient/subject/body/links/attachments approval for EACH send, no automatic follow-up. App-supported sign-in, multiple accounts and separate permissions, Google first. No real sign-in/send this build. | Requested; account setup pending. |
| D62 | ChatGPT/Claude/Copilot imports only where actual formats understood/fixtures exist; originals unchanged, derived memories CJ-editable; agents cannot rewrite personal imports; imported text is data, never grants. Local-first retrieval, cloud separately controlled. | Limited text imports exist; full adapters/retrieval requested. |
| D63 | Research on demand/local-first/cited, keep reports. Voice push-to-talk/spoken replies/text-only toggle/mic indicator, independent mic/output, wake word off. Research local dependencies/licenses. Hand tracking/Alexa/SMS/calls future backlog. | Research stub/voice deferred; no dependency selected. |
| D64 | Google Drive root “backups”, encrypted archives only, recovery key separate; configuration only, no live backup/upload/restore. Retain AI outcome categories with readable reasons; bundled-font source and shared Board/sphere colors approved. | Existing labels/fonts/colors retained; Drive setup unconfigured. |

Approved resolutions: Sphere 7.1 keep lanes; 7.2 HTTPS; 7.3 useful notices; 7.4 queued delegation requested; 7.5 wider guarded reads; 7.6 quiet boundary above; 7.7 confirmed agent AI grant; 7.8 bundled fonts accepted; UI 9.4 shared colors accepted. D50 now explicitly approved by CJ. S4B operating defaults retained except explicit quiet/digest/notification changes above. Historical “awaiting CJ” rows below no longer request these answers. Implementation gaps are engineering work, not unresolved approval.

## Continuation authorization and investigation — 2026-10-30

CJ explicitly renewed the original builder authorization, authorizes the runner’s checked C: disposable fixtures/clone, and requires continued work after checkpoints while useful work remains. No access/change to deployed C:\Jarvis, paid calls, sends, publishing, network policy, deployment or tags. A fresh different-model reviewer must inspect final code and independently execute tests; builder checks are not independent approval.

Creation investigation: 60 in-process cold-start concurrency rounds produced no refusal; 12 real full-page browser rounds reproduced the original HTTP 409 with chained `DataRootRefused: jarvis.db-shm resolves elsewhere`. This is a connection-opening sidecar race, distinct from the earlier T:-fixture issue. Store opening now retries at most three times for transient WAL/SHM guard failures, rerunning every guard before returning a connection; caller actions are never replayed. Existing redirected-file tests remain. A separate confirmed defect (non-atomic agent activation/version history/log on failure) is corrected with serialized transactions, retained immutable orphan files and fresh retry filenames. GUI edits carry reviewed versions and creation clicks are bounded.

Checked C: service-process tests: **25 tests OK**, `70_LOGS/continuation_c_process_tests.txt`; the previous T:-based failures were fixture location problems. Creation/DB/grants/Chat/browser focused set: **66 tests OK, 1 skipped**, `70_LOGS/continuation_creation_focused.txt`. Full-suite verification follows subsequent implementation.

## Shared-agent and lifecycle checkpoint — current

Owned multi-parent links and bounded AI-draft delegation are persistent, with cycle/ownership/grant checks and serial queue claims. Archive/trash/recover/export/safe duplication are implemented for custom agents, with retained links/data and no grant/schedule activation on duplicate/recover. Migration **14** preserves old task/grant rows; an older engine will refuse this newer disposable/runtime DB rather than silently misread it. No deployed database was opened.

Focused validation: 91 tests OK (one symlink privilege skip), plus 58 management/browser/sphere tests OK. Separate reviewer work remains pending until final code. This checkpoint is not a stopping point: continue approved project dispatch/approval work next.

Current handoff: [manager continuation](50_HANDOFF/HANDOFF_20261030_manager_continuation.md). Historical stage-B limitations below retain their original scope/date and are superseded where this section says implemented.

## Manager implementation verification — stage B historical

- Stage A decision record/capability map: `3196ed8`, pushed. Starting state clean at `0d57a41`, exact AITOOLS label verified; `git pull --ff-only` already up to date. Files, commands and Git network access available.
- Stage B first vertical slice: shared prospecting worker consoles, versioned effective settings, stale-edit refusal and atomic action log/restore, real next-run consumption, custom effective-instruction/knowledge display, and sphere creation with review. Tested implementation: `2c2e842ab1e5baea2106ddaf3c3e94580618be9c` (`2c2e842`), pushed. Clean committed clone `70_LOGS/manager_copy_2c2e842` repeats the same **164 tests OK**, 47.589 s, exit 0 (`70_LOGS/manager_copy_focused164.txt`). This is builder evidence, not READY.
- Working-tree focused execution before that commit: `70_LOGS/manager_b_focused164.txt`, **164 tests OK**, 48.351 s, exit 0, including 17 new tests and two real headless Edge workflows. Pin check and diff whitespace check pass. Earlier 140-test run failed 9 + 1 error in T:-based service subprocess fixtures; expanded initial 164-test run had one fixture-letter failure, corrected without weakening assertions. All failed logs retained.
- Full clean-copy runner refused T:-based TEMP (exit 1); no fresh full/live qualification. C:-based scratch and installed-state snapshot tests are outside this task. One initial browser creation HTTP 409 remains unverified at its original low-level cause; subsequent standalone/three-repeat/final tests pass. See handoff for the exact follow-up probe.
- Authorized local-only benchmark completed: installed qwen3:8b; four synthetic responses. Tool JSON proposal 0.359 s without thinking / 9.500 s with thinking; no tool executed or global AI switch changed. Named presets and persistent waiting/retry are still unfinished.
- No dependencies or schema migration; new worker revisions use namespaced engine_state rows. No deployed installation or live integrations changed.

| Decisions | Implemented and verified in this slice | Still requested / unconfigured |
|---|---|---|
| D51 / D53 | Worker explanations, effective settings and versions; custom next-run instructions/readable notes; reviewed sphere creation | Every-item lifecycle, guided missing-requirement Chat collection, skill creation/draft improvements |
| D52 / D56 | Existing team order state shown truthfully; no general shared delegation claimed | Owned multi-parent links, bounded delegation, provenance, archive/trash/duplicate semantics and isolation |
| D54 / D55 | Existing local HTTP/token boundaries retained | Broader read grants, project dispatch/waivers/owned processes, GPT setup, authenticated phone GUI |
| D57 / D58 / D59 | Local-only benchmark; existing pause and per-call behavior retained | Quiet/digest/notification changes, named modes, persistent busy waits and six-attempt job orchestration |
| D60–D64 | Worker management and private fixture draft verified | Real pilot/browser source/day cap, accounts/Drive, memory adapters/skills/research/voice and later connections |

Builder handoff: [HANDOFF_20261030_manager_stage_b.md](50_HANDOFF/HANDOFF_20261030_manager_stage_b.md). Exact engineering resume point: stage C owned links/delegation/serial queue, with lifecycle effects defined before adding those controls. Do not re-ask CJ's D50–D64 policy choices or treat them as implementation.

## Historical baseline evidence before manager implementation (2026-10-30)

- Starting HEAD after successful `git pull --ff-only`: `9b85adf5a3bb07cac68bad6f788613fb6f1e44d0`, main, clean tree. No later code activity existed at session start.
- A109E tested code: `87600adeac4b2d53975a82591df09ddfb23aadbf`. Builder evidence: [A109 handoff, A109E correction](50_HANDOFF/HANDOFF_20261029_a109.md).
- Independent scoped READY: [A109E audit](60_AUDIT/AUDIT_20261029_a109e.md), committed at `6ce393c`; `9b85adf` corrects its release-qualification header and records CJ's 2026-10-30 one-time same-model review exception, with Claude cross-check deferred. This is the report's recorded authorization, not approval inferred here. A109D's earlier NEEDS CORRECTIONS and A109D-01 are resolved by this sequence. The report does not claim a fresh review of the whole application.
- Saved suites read here: `70_LOGS/a109e_nonlive.txt`: 1216 tests, OK, 17 skipped, exit 0; `70_LOGS/a109e_live.txt`: 1216 tests, OK, 7 skipped, exit 0. Both identify `87600ad`; PowerShell 5.1 and pwsh each passed 60 checks in each run. These are saved executions, not new full-suite runs. Counts 1133/1181/1200/1213 belong to earlier rounds.
- Published `v1.0.6`: local and GitHub tag object `64f6e228c1fb86f4bd9e7d31add4084dcc605c28`, target `9b85adf`, message names A109E audit and `Tests: 1216`. No tag was created or moved here. Tag presence is not a fresh qualification execution or proof of installation.
- Installed release and enabled settings: **UNVERIFIED here**. A109 reports v1.0.5 deployed at its date; old RESUME claims of v1.0.3/v1.0.2 are historical. No current installed-state evidence was obtained; the installed tree was not accessed. A later authorized installed doctor/status result would establish it.
- Current builder record: [documentation handoff](50_HANDOFF/HANDOFF_20261030_docs_reconciliation.md). No deployment, installation, restore, rollback, tray launch, soak or real AI/send calls were performed.

## Historical reconciliation before CJ’s 2026-10-30 answers

The D50–D64 update above is authoritative for CJ’s new answers. This table preserves the earlier reconciliation. NEEDS FROM CJ above is this register's dashboard-facing portion. Tables retain provenance, deferred choices and completed requests; they are not competing immediate action lists. Shipped behavior is not approval. Recommendations are this builder's, not CJ decisions. Where no explicit later CJ answer was found, uncertainty remains. Historical handoffs/audits are unchanged; pre-reconciliation RESUME remains in Git at `9b85adf:RESUME.md`.

Sources: [Sphere](50_HANDOFF/HANDOFF_20261029_sphere.md) section 7; [UI](50_HANDOFF/HANDOFF_20261028_ui.md) section 9; [Fullrun](50_HANDOFF/HANDOFF_20261021_fullrun.md) section 8; [Step 5](50_HANDOFF/HANDOFF_20261021_step5.md) section 7; [S4B](50_HANDOFF/HANDOFF_20261020_s4b.md) section 7. Approved D1-D34 and D37-D49 are recorded in [the parity map](10_DOCS/OPENJARVIS_PARITY_MAP.md); its old implementation snapshots are historical.

| Source / ID | Classification and provenance | Current meaning / remaining choice |
|---|---|---|
| UI 1-2 | Superseded: D48, CJ 2026-10-29 | Core runs agents and schedules; dashboard queues requests. Lane settings are explicitly a builder interpretation, hence Sphere 1 remains open. |
| UI 3 | Superseded: D46, CJ 2026-10-29 | Licensed font vendoring approved; particular upstream source is still Sphere 8. |
| UI 4; Sphere 10 | Still awaiting CJ | Board colours or separate sphere legend; current code shares Board meanings. |
| UI 5; Sphere 10 | Verification/action required, then engineering follow-up | Review deploy/rollback database-holder handling; A108-02 fixed restore, not necessarily both other paths. Settle with code review and disposable multi-holder deploy/rollback tests before proposing changes. No approval inferred. |
| Sphere 1-8 | Still awaiting CJ | Eight choices above. D46/D48/D49 approve general capabilities, not every builder default. |
| Sphere 9 | Deferred maintenance | Engine imports GUI guard for AITOOLS reads. Shared-package extraction is an engineering recommendation; revisit when guard ownership changes, not a new policy decision. |
| A109 checkpoint / Needs CJ | Deferred until outcome labels change | Empty/thinking-only replies use bad_response, cancellation abandoned, with separate reasons. New outcome labels require migration 14. Retaining labels is a builder choice, not located CJ approval. |
| D50, A109C, 2026-10-29 | Recorded decision; CJ approval UNVERIFIED | Shared generation budget and manual no-thinking retry shipped. Source calls it D50 but does not explicitly attribute approval to CJ. Confirm/revise; do not promote to approved. A109D removes invented claims about thinking's share. |
| A109D A109C-03 | Decided as recorded, CJ approved 2026-10-29 | Non-streamed local total deadline explicitly approved in handoff. Streamed and non-streamed calls have 120 s total provider deadlines; adequacy on real models unverified. |
| Fullrun 1; map 6.4; D16 | Superseded: D34 2026-10-21, D38 2026-10-28 | Local permitted; no local cap/cooldown/concurrency limit. Model selected at runtime, old committed-model setup obsolete. D38 records Ollama installed then; current install/model/switch unverified. Speech deferred with voice. |
| Fullrun 1 local pool; A1fix helper pool | Decided D34; separate-process design deferred | Local remains outside D31 pool. Only a future separate AI helper process needs cross-process sharing design. |
| S4BR; Step 5 1 | Decided D31 defaults, CJ 2026-10-21 | Four workers, five-minute stuck WARN, ten-second DNS limit, two-minute digest retry and unqueued heartbeat approved in D31 follow-up. Do not ask again. |
| S4B 2; D36/D40 | Superseded release plans | Version is tag. v1.0.1/v1.0.4 are immutable history, not targets. D36: CJ 2026-10-26, on-track handoff; D40: CJ 2026-10-28. A109 later uses v1.0.6 for code and proposes v1.0.7 -> v1.0.6 for check (g); proposal not newly approved here. |
| S4B 3 | Verification/action; method confirmation unlocated | Shipped core kills its held fixture Job Object; request expiry 120 s, five restarts, sixth kill fails. Literal taskkill alternative was not explicitly chosen. Record method/results in later physical acceptance. |
| S4B 4 | Decided as recorded, 2026-10-20 | Offsite failure = failed with kept-local-copy detail, explicitly attributed to CJ's brief. D30 approves encryption, key custody, 14 copies and optional offsite-off. |
| S4B 5 | Shipped engineering changes | Provider deadline/status summary do not establish new CJ policy. A109D explicitly approves local deadline extension; host behavior still needs verification. |
| S4B 6; map 6.6-6.7 | Still awaiting CJ for unapproved defaults | Shipped: push repeats 15 min, max 8; dedupe 15 min; 10 emails/20 pushes hourly; quiet 22:00-07:00; digest 07:00; mount poll 30 s; restart WARN. Confirm/change. Twilio call escalation is a separate deferred choice. |
| S4B 6 operating choices | Still awaiting CJ where not expressly covered | Confirm/change alert retry 5 min, dispatch batch 10/time budget 60 s, outbound total/socket limits 30/20 s, digest max 4 attempts with 5/10/20 min retry (held/running retry 60 s), health max age 900 s/future tolerance 120 s, backup schedule 02:00, explicit backup-now while paused, doctor's read-only schtasks query. D30 already approves 14 copies/offsite-off; D23 already approves watcher/self-check 300 s and 5 restarts/hour (2026-10-19). |
| D21 formerly open details | Shipped safeguards, not blanket CJ approval | Approval binding/expiry/replay, CJ-only resume/key entry and cap accounting implemented (STEP3/STEP5 designs). Tests/READY do not approve every numeric default. Remote controls deferred below. |
| D35 | Decided CJ 2026-10-26 | Usage-outage role swaps with attribution, recorded in the on-track handoff. Current task also has explicit CJ authorization; builder checks are not independent audits. |
| A109E review exception | Decided as recorded, CJ 2026-10-30 | Scoped same-model review accepted once; Claude cross-check deferred (A109E audit). Does not approve unrelated defaults or these docs. |
| Old A106/A107/A108/UI/Sphere/A109C/D audit dispatches | Completed/superseded | Later audits and fixes culminate in A109E scoped READY. Do not dispatch old ranges or tag with old counts. Each audit retains its scope limits. |

## Deferred choices (no immediate action required)

| Source / ID | Trigger and remaining choice |
|---|---|
| D32 follow-up, CJ 2026-10-21; Step 5 2-9; Fullrun 3 | Before enabling prospecting: renderer, search/page-download grants, areas/categories, data class/AI budgets, AI step, defaults and draft wording. Step 5 item 8 wording is retained although D32 shorthand says 2-7. Sending is not built. |
| Fullrun 2 | Before changing profiles: service autostarts and 24-7 quiet hours. Shipped: registry autostarts for all, home quiet on, 24-7 quiet off, offline-only quiet on and blocks external traffic including watchdog. Explicit approval of defaults not located. |
| Fullrun 4; map 6.11 | Before connectors: Google sign-in, read-only scopes, key senders, refresh-token storage/size validation. Production refuses. ctypes Credential Manager is implemented; OAuth token fit is unverified, not a current library-choice blocker. |
| Fullrun 5; map 6.5 | Before memory import: choose exports; txt/md/jsonl/simple csv supported, not complete ChatGPT/Claude export adapters. Approve AI retrieval wiring/local-first use before connecting it; currently unwired. |
| Fullrun 6; D5 | Before skill import: choose local folder/zip sources. Execution not built, needs its own round. External format compatibility is a verification task. |
| Fullrun 7; D7 | Before optimization: per-node budgets and whether to build an optimizer. Switches off/budgets zero; runner a stub. Editing agent examples is implemented, not weight training. |
| Fullrun 8 | Before research use: budget and whether ideas expire after 7 days. Budget zero/off; outputs are proposals, never actions. |
| Fullrun 9; D26/D39 | When reviewing descriptions: confirm/edit this project's draft. New wording has no explicit approval. Other projects' drafts/approvals are outside this task. |
| Fullrun 10; map 6.16; D11 | Before benchmarks become a release gate: optional evidence versus required gate; whether Claude cap can fund it. Helper code establishes neither approval. |
| Map 6.3/6.10; D8/D10 | Before free cloud/demotion: verify current terms/models/endpoints; choose public classifications, nonzero caps, failure thresholds and recovery. Demotion inactive. Claude cap 20 does not enable it. |
| Map 6.1/6.6/6.15; D13/D33 | When enabling Twilio/voice/remote controls: costs, call escalation interval, audio/devices/speech models, secure inbound path. ntfy ack already exists; remote pause/resume/approvals do not. |
| Map 6.2/6.12 | ntfy and Healthchecks chosen in shipped Step 4/D30 setup. Account/phone delivery and external interval/grace/limits require authorized verification at setup. Design says 5 min plus 10 min grace; not rechecked here. |
| Map 6.13-6.14; D30 | Optional offsite folder waits until enabled; encryption/key custody decided. Optional CNG alternative is engineering work, not a required decision. |
| Map 6.8-6.9/6.17 | Settled: D38 local-first brain order; D34 chain maximum five; D24 replaces JUA phase numbering. Prospecting config retains its older chain order: reconcile in its enablement round, not a claim all lanes were reordered. |
| Map 6.18 | OpenJarvis reference facts remain research tasks; verify primary sources when a feature depends on them. |
| D33 other-project work | AITOOLS-PROTOCOL baseline/templates belong to that project; not performed here. |

## Historical documentation verification and operating limits (before manager implementation)

Shipped capabilities are described in [README](README.md). Shipped does not mean installed, enabled or manually verified. The dashboard shows all 11 current requests; the watcher/digest snapshot intentionally keeps only the first five (200 characters each) plus the total count. Deferred tables are for human review, not automatically imported into the inbox. Documentation validation and read-only service-pin results are recorded in the new handoff.

Later authorized verification is needed for real Ollama thinking/Cancel/deadlines/speed; installed Edge/window/GPU/keyboard/screen-reader behavior; current doctor/status; real delivery/credentials, backup/restore, physical drive checks and upgrade/rollback. [Go-live checklist](10_DOCS/GOLIVE_CHECKLIST.md) records (a)-(c) passed on v1.0.3 and (d)-(g) outstanding at its date; no later saved completion found here. Simulations are not physical acceptance.

Known behavior: post-answer Cancel may leave provider call-log outcome ok while chat/action log records the stop; agent timeout shows all_failed with timeout in the attempt log; local calls have a 120 s total deadline. Same-user hostile DB-sidecar races remain D27's accepted risk. Training is a stub; skills never execute; connectors/prospecting have refusing production stubs. Process liveness does not establish helper progress. Historical limitations stay in dated records; command-line-only agents, missing schedules, per-read-only local deadlines and no installed pwsh are superseded.

No cleanup is requested solely from old stray-file/TEMP/install-folder notes: current state was not established. No outside-project path or other project was changed.

## Continuation checkpoint: approvals, availability and recovery

Implemented and focused-tested after 94f0812: exact-action local approvals/waivers; owned isolated CLI draft dispatcher (real CLI account/configuration off and unverified); configurable home quiet hours and mutes, overnight wake opt-in, 05:30 digest, 02:00 maintenance and explicit paused Backup now exception; conservative persistent five-minute local busy waits and six model-only execution attempts. Migration 15–17 preserves existing rows. No new dependency. 99 focused tests OK (56.939 s), plus 22 real-team/manager tests OK (26.442 s); logs and limits in HANDOFF_20261030_manager_dispatch_availability.md. No independent approval. Next: continue guided Chat creation, ordinary-project guarded reads, prospecting drafts and later configured capabilities; then full final clean-copy/live checks and a different-model reviewer. No stop awaiting Claude.

Stage-E checkpoint after 4e2f3e0: guided Chat creation (AI-off questions, full proposal, atomic confirmation); broader guarded ordinary project reads; configurable off-by-default HTTPS JSON prospect source with robots/scope checks and persistent maximum 20 candidates/day; Queens/Brooklyn plumber/HVAC editable defaults; copyright-alone score zero and original private samples. **135 tests OK in 76.621 s** (70_LOGS/continuation_stage_e_verified.txt). Migration 18 adds append-only candidate reservations. No dependency. Source endpoint/access review and Claude planning remain unconfigured. Builder handoff: HANDOFF_20261030_manager_guided_pilot.md. Continue accounts/memory/skills and remaining dependencies; full final suites and different-model review pending. No deployment.

Memory/skills checkpoint after a10e98c: app-local import with immutable originals/source hashes; strict synthetic-fixture-tested ChatGPT/Claude text JSON subsets (rich/ZIP/Copilot unsupported); CJ-only optimistic derived-memory editing and indexed revisions; original text-only skill creation into quarantine, exact-hash review, no execution. Migration 19; no dependencies. **51 tests OK, 13.823 s** (continuation_exports_verified.txt); earlier broader 69 OK (22.163 s). See HANDOFF_20261030_manager_memory_skills.md. Continue accounts/voice and remaining safe configuration; final full suites/different-model review still required.

## Connections, recovery, research and local voice checkpoint

Current implementation and gaps: [builder handoff](50_HANDOFF/HANDOFF_20261030_manager_connections_recovery_voice.md). Google permission metadata and encrypted-only Drive configuration persist, but secure vault/OAuth exchange and mailbox/calendar/Drive adapters remain unconfigured. Separate outreach/personal-inbox and cited-research templates create reviewed custom agents. No real sends, sign-in or upload. Optional local voice has bounded local adapters/UI, with missing speech packages/models clearly refused; real mic/quality and authenticated Tailscale GUI remain unverified/unfinished. No dependencies added. Schema 20-22 preserves old rows; no deployed DB used.

Safe checkpointed job resumption retains completed tool results across busy/quiet holds; uncertain tools do not replay. Stop/cancel/pause and exact private outbound URL grants are regression-tested. Settings exposes current availability and Fast/Thorough. The historical D51-D64 table records status at decision time; subsequent checkpoint sections record implementation. Separate different-model audit follows code commit; checkpoints do not wait for Claude.

Latest tested implementation checkpoint: **78f5fb54cc613dc77144d19ac81b607acd050b3d**, pushed. Focused regression **229 tests OK,164.128s**, `70_LOGS/continuation_g_verified.txt`. Separate reviewer identified a timing-dependent Windows reset in a large unauthorized-upload test; correction **6a61e24784ab278743fa4821664d65772779e51c** requires exact403 before sending the declared large body and verifies no original rows after each refusal. Authorized full-body upload must still200 and persist identical bytes. Builder7testsOK0.931s; reviewer independently rechecked4APItestsOK1.635s. Production authorization behavior unchanged. Full committed-copy run and independent audit continue; no READY claim.

## 2026-10-31 resumed verification correction

CJ renewed builder authorization after usage interruption. Verified HEAD da3ebec, exact AITOOLS label, clean implementation tree with only prior coordinating-builder RESUME edits and separate reviewer report pending; unrelated Aider artifacts/da preserved. Pull fast-forward-only was already up to date. Prior review committed separately at263b086 without builder edits to its findings.

Full committed-copy run at78f5fb5:1293tests,2failures,17skips,1045.261s; exit1 and checked C: clone cleanup succeeded. Both failures are the watcher import-closure assertion (direct and nested staging run). Root cause: prospecting composition helper in shared services/base.py imported production.py, transitively importing wrapper.py. Corrected architecture: site_finder constructs pilot.Source itself; common base no longer imports AI composition. Isolation test remains and now excludes production/pilot/public_fetch/providers from watcher, and verifies finder has pilot but no wrapper/production.48focusedtestsOK40.605s, including nested stagingcopy; continuation_20261031_import_isolation.txt.

Browser marker investigation: original independent failure and lone passing rerun retained. Harness now creates a phase marker before awaits and captures error/unhandledrejection events; exact creation/review/persistence assertions unchanged, bounded virtual-time30s (was10s) with existing90s wall deadline. Six independent fresh fixtures passed18.331s; continuation_20261031_browser_six_rounds.txt. Larger simultaneous-load and full suites still required; no claim the original timing cause is proven.

Next: built-in worker lifecycle/configuration duplication, followed by guarded project work and remaining adapter/remote stages. Final clean-copy/live suites and fresh different-model review remain required after implementation.

## 2026-10-31 built-in worker lifecycle checkpoint

Implemented fixed prospecting worker archive/recoverable trash/recover-paused, configuration export and independent inactive configuration copies with review-before-apply as a new version. Fixed registry identities/parent links remain; copies are explicitly not runnable service duplicates and confer no grants or active schedules. Queues/history/config remain. Existing safe stop releases interrupted work without counting a failure; lifecycle holds block claims even after ordinary Resume, manager planning/unstick/restart checks respect inactive workers. Recovery sets own pause even if an earlier ordinary Resume was attempted. Manager archive holds descendants without changing sibling/custom links.

No migration/dependency. New tests cover reopen persistence, recovery, retained jobs, safe running stop, stale/non-CJ refusal, logging rollback, copy isolation, exact HTTP guards/export and competing serial claims; real browser archives/recovers fixed worker and verifies paused recovery.68testsOK35.712s, continuation_20261031_worker_lifecycle_final.txt. Earlier40-test selection had2 nonexistent-module loader errors (test_team_work/test_runtime_control); preserved in lifecycle_verified.txt, corrected selection above. Initial new test patched wrong logging attribute, corrected to intercept real callable; original failure retained. Next: guarded project work beyond draft-only, then remaining adapters/remote. Final full suites/review remain outstanding.

## 2026-10-31 bounded project-work checkpoint

Beyond isolated prose drafts: CJ selects one existing ordinary UTF-8 project file (4096-byte limit) and an instruction. Its reviewed content/hash joins exact CLI-dispatch approval. Owned CLI remains isolated/read-only and returns strict JSON replacement data. A separate exact write approval binds project/file/original bytes/hash/replacement/configuration version/expiry. Apply uses exclusive no-reparse Windows file handle, refuses changed/linked/protected files, consumes approval before writing, and retains original bytes in the approval. Uncertain completion is visible and cannot replay. No commands, deletion, creation, renames or automatic writes.

Actual disposable file work, HTTP two-approval flow, original recovery bytes, expiry/replay/pause/config changes, secret/path/hardlink/parser refusal and injected uncertain completion pass.74testsOK29.136s plus90testsOK18.672s with realHTTP/GUI/static/owned-process regressions; logs continuation_20261031_project_work_verified.txt/project_http.txt. No real CLI/account called. Native inventory explicitly documents exclusive file-handle APIs; no dependency/schema added. Initial inventory missing-document failure retained then resolved by documenting the new native site; no gate removed.

Limit: write is through one exclusive held handle, with retained original bytes for manual recovery; an interrupted write can leave partial content and is marked uncertain. No automatic rollback or replay. Real CLI response/account/profile compatibility remains unverified. This is bounded one-file project work, not arbitrary autonomous repository editing. Continue authenticated private GUI and account adapters; final full suites and fresh review pending.

Independent Terra reviewer confirmed project-write pause/config admission race atd606461: pause arriving after initial checks but before file-open completion could still permit a write. Corrected in a separate commit: under one SQLite writer transaction, recheck pause/configuration revision, consume exact approval and record durable applying intent; commit before the single bounded filesystem step. Pause winning admission prevents both consumption and write. Already admitted bounded step may finish. Added pause/config interleaving and intent-record failure rollback tests;77testsOK19.549s, continuation_20261031_write_admission_fix.txt. UI labels an orphaned applying state as applying-or-interrupted requiring file verification; no replay. Independent audit report committed separately91c0061; reviewer recheck follows fix SHA.

## 2026-10-31 authenticated private GUI checkpoint

Implemented optional separate loopback-only private GUI using the same state/routes as local sphere/Board. Disabled by default. Requires configured exact HTTPS .ts.net origin, trusted-proxy HTTPS header and no Funnel; Tailscale identity/membership headers do not authenticate. Passphrase is scrypt-hashed; secure HttpOnly SameSiteStrict host-only cookies expire after1h, revoke on configuration/password/save/disable/restart/logout. Login5/minute and16 active requests bounded. All data/assets require session; writes retain Origin and per-start-token checks, with session recheck after normal body drain. Remote open-terminal/About writes remain local-only. App exposes safe setup fields, no hash/plaintext retrieval, no live proxy/network/certificate changes.

Local fake-HTTPS-proxy tests exercised actual sign-in cookies, protected data/assets, exact action approval/replay, missing/wrong Origin/token, rate limits, expiry/logout/revision/restart/disable and revocation while a request body waits.46testsOK44.749s in continuation_20261031_private_revocation.txt; earlier85OK47.683s and75OK59.553s (one platformskip), private_verified/private_final logs. Initial selection named nonexistent test_dashboard; preserved loader error then used actual test_dashboard_service. No dependency/schema change; pins regenerated.

Live Tailscale HTTPS and physical phone acceptance UNVERIFIED; do not enable remote approvals operationally until separately verified. Optional listener configuration applies on next owned dashboard start; disabling/revocation acts immediately on existing listener. No deployment or live network action performed. Primary sources: https://tailscale.com/docs/features/tailscale-serve and upstream serve.go (Host/HTTPS proxy headers, no code copied). Continue production Google adapter/sign-in plumbing with fakes, then remaining scopes; final full clean-copy/live and fresh reviewer still pending.

Private independent review at9053eab confirmed HIGH large-body revocation bypass and MEDIUM indefinitely held header slots (audit separately committedd169a68). Corrected separately: recheck Host/Origin/session/token after final body read before any mutation; total5s request-line/header and10s body/handler deadlines, accepted-socket shutdown frees bounded slots even with trickled bytes. Actual >64KiB revoked import now403 with no original/derived memory persisted;16 open incomplete peers no longer block a later legitimate login.64testsOK56.573s(oneplatformskip), continuation_20261031_private_security_fix.txt. No network policy/exposure change; native inventory explicitly lists socket shutdown only. Reviewer recheck follows fix SHA. Long private requests exceeding deadline can disconnect while an already-admitted safe step completes; side-effect approvals remain single-consume and must not be replayed automatically.

Read-boundary preparation for final Live: GUI discovery and project guards now explicitly refuse999_PCARCHIVE before inspecting its entry; live snapshot helper follows same archive/link protections and disables Git fsmonitor hooks. No archive contents were read. Live full suite will use -Live together with checked C: -CopyName, so installed-state dryrun tests skip while AITOOLS read-only proof remains enabled; deployed C:\Jarvis untouched. Expected deadline ConnectionError/TimeoutError now ends private request without traceback.92testsOK48.705s(oneplatformskip), continuation_20261031_read_boundaries_verified.txt. Initial new archive fixture called wrong function name; original92-test error retained and corrected1-case test plus full92 rerun passed. Independent private recheck71testsOK recorded/pushed70c03f1; no unresolved confirmed auth defect from that review. LiveTLS/phone stillunverified.

## Full security-checkpoint regression findings corrected

Committed-copy e5ad3c8:1360tests,8failures,17skips,747.508s; exit1, checked C: clone cleanup succeeded (continuation_20261031_security_clean_copy.txt). Seven sphere browser cases exposed a missing parenthesis introduced in project-dispatch.js original-content rendering; corrected and added Node --check for every served JS/ES module plus actual browser review/approve/apply persistence workflow. One engine-isolation failure exposed project_changes importing GUI guard. Moved implementation unchanged into engine/project_guard.py; GUI import is identity-compatible alias. Engine tools import common guard, and the previous isolation exception is removed rather than expanded. Native inventory/pins updated; no dependency/schema.

142testsOK123.575s(oneplatformskip), continuation_20261031_full_findings_verified.txt, including all seven sphere cases, guard/path tests, engine gates, project work and registry. Three extra checksOK4.353s, continuation_20261031_project_ui_verified.txt: actual UI shows original/replacement, records approval, applies exact existing-file change and re-reads persisted bytes; every served JS parses; GUI/engine share same guard object. Original full failures preserved. Provisional Google account code/patch safely parked in70_LOGS/20261031_google_pending while confirmed defects were fixed; no provider/native DPAPI call performed. Resume that implementation after this coherent checkpoint, then remaining approved scope and final full clean-copy/live/review.

## D65 — CJ release-preparation decision, 2026-10-31

Source: CJ's latest instruction in this conversation, “Finish the current Google connections work first. Then pause new feature development and prepare the first manager release.” Approved policy: complete app sign-in/account adapters with separated permissions, secure handling, revocation/failure tests; no real sends/uploads/account actions without applicable approval. After the Google checkpoint, freeze new features, define exact contents/disabled features, fix blockers, verify upgrade/backup/rollback on disposable data, run full clean-copy/live suites, separate-model review/rechecks, release plan and safe installer dryrun. No tags/deployment/live enablement before CJ approves the concrete candidate. This supersedes continuing unrelated new feature stages now; D50-D64 remain product direction/history. Requested functionality is not automatically implemented.

## Google checkpoint and feature freeze — 2026-10-31

Implemented app Desktop-client JSON import into protected app-local blobs, PKCE/native loopback callback with code-query log redaction, exact selected scopes, expiring/replayed/cancelled flow refusal, persistent single-attempt refresh/reconnect behavior, account-generation changes on every sign-in and per-account read/calendar permissions. Manual mail metadata and calendar adapters use bounded fixed-host HTTPS with no redirects, data/response caps and D31 abort/deadline protection. Windows user-bound DPAPI implementation is present; real DPAPI/credentials were NOT exercised. Tests use injected fake protection; FFI buffer/flags/free behavior tested with fake DLLs. Multiple accounts never inherit another's vault reference or permissions.

Gmail workflow: composer shows exact account/from/recipient/subject/body/HTTP(S) links and attachment names/bytes/SHA256/download before approval. Separate explicit execution consumes one exact approval, persists account intent, checks pause/offline/connection generation and serializes sends per account. No follow-ups/retries. Uncertain sends remain visible even after100newer approvals and block new sends until CJ explicitly verifies the provider outcome, waits and confirms prior execution stopped. Native account re-sign-in invalidates old approved sends. Local disconnect immediate; Google revocation attempted only on explicit choice, outcome separate/persistent and unverified on failure. No real Google API call, sign-in, mail send or backup upload occurred.

107testsOK48.860s, continuation_20261031_google_freeze_gate.txt. Includes actual browser account persistence, fake OAuth callback, actual composer/approval/attachment/MIME execution through fake provider, cross-account/permission/refresher races, replay/expiry, pause/offline, stale generation, persistent uncertainties, revocation, shared guards, JS syntax and existing worker UI. Earlier prototype transaction-decorator, overlong vault filename, missing test import/selector/timing, MIME text-vs-bytes assertion and inventory failures retained in Google logs and corrected without widening filename/path guards. Native/consumer inventory explicitly updated; no dependency or schema change beyond existing22. Google source/transports are implemented; real account/OS/provider acceptance remains pending setup.

FEATURE DEVELOPMENT IS NOW FROZEN under D65. Next work only release contents/disabled defaults, blockers, disposable migration/backup/rollback, full clean-copy/live, separate-model review/rechecks, safe installer dryrun and concrete release plan. No CJ input blocks those independent tasks. Google sign-in can remain unconfigured; do not request it until independent release preparation is done. No deployment/tag/live integration enablement authorized.

## D66 — CJ priority change, 2026-10-31

Explicit attribution: CJ's latest message begins “Priority change: stop Google connector development”. Approved policy: preserve Google separately, freeze all new features, use the smallest coherent sphere/agent manager candidate, exclude unfinished integrations, retain necessary shared fixes, complete release checks and separate-model review before concrete approval. No tag/deployment/live account actions authorized. This supersedes D65 Google-first sequencing; original decisions remain history and future direction. **2026-11-03:** D66 stays in force, reaffirmed by D74; D80 sets its fix rule and Phase 2 lift gate. See the supersession table at the top of this file.

Implemented in current candidate work: Google preserved/pushed at ecfbe02 on preserved/google-connections-20261031, connector implementation removed; hard app gates for accounts, private access, voice, pilot and project dispatch. Production dispatcher/private listener disabled regardless stored configuration. Requested release qualification is in progress, not complete. Unconfigured/deferred: all excluded integrations and original vision beyond this candidate. CJ has no setup action until independent preparation is complete.

## Reduced release checkpoint — 2026-10-31

Candidate source7cd47fe (pushed), following narrowed9b5028a and separate restore correctionsb3a585c. Confirmed focused96testsOK26.595s(one privilege skip), reduced21testsOK18.858s, backup/recovery30testsOK42.752s, matched rollback/deploy/installer14testsOK83.842s and canonical-path recheck1OK0.248s. PowerShell5.1/7: restore42checks, deploy40checks and installer96checks each. Logs70_LOGS/continuation_20261031_*. No new dependency or schema in release fixes.

Separate reviewer configuredgpt-6.1-sol confirmed and rechecked future-schema refusal, restored-job replay prevention and legacy missing-file refusal; further HIGH downgradefilecollision led to separate7cd47fe matching DB/file snapshot correction. Its report60_AUDIT/AUDIT_20261031_reduced_manager_candidate.md is independent and owns its current verdict. Recheck of7cd47fe and final included browser/full suites remain pending at this entry. Builder is Codex basedonGPT-6; exactSKU unavailable; configured reviewer identity is not independent runtime attestation.

Predeploy rollback companion is local plaintext like existing predeploy DB copies, never an offsite/Drive artifact. Encrypted nightly archives remain format2. Schema downgrade restores matching file trees and retains newerDB/files; restored work stays paused and pending jobs require fresh review. An interrupted composite restore blocks startup withhome/manager-restore.json rather than guessing. DeployedC:\Jarvis was not accessed.

Full clean-copy9b5028a is running for preserved initial qualification evidence; final fixed source must pass its own clean-copy and safeLive-on-C-clone runs. No livehostinstallerpreflight (forbidden deployedrootread), tag, deployment, realaccount/model/send/upload or network activation. Concrete releaseplan10_DOCS/RELEASE_PLAN_20261031_manager_rc.md remains qualificationpending. Continue release checks only, no new features.

Final source scope57ae37f excludes deferred voice/project-dispatch executable browser assets as well as API activation: no candidate microphone handler or unusable project-task button is served. Browser and HTTP assets share the same production scope; explicit fixture preview remains test-only. Focused gate/syntax2testsOK1.448s.

Old9b5028a full clean-copy completed1373testsOK17skips801.453s, exit0, safeclonecleanup. This predates the subsequent audited fixes and does not qualify finalsource. Separate reviewer independently verified actualunchangedv1.0.6 edits/recreation after matched rollback using both PowerShell versions; all4confirmedfindingsclosed. Its final included Edge/gates/recovery12testsOK6.390s on57ae37f. Final clean-copy and safeLive-on-Cclone runs follow on a frozen committed source. No CJ setup action needed during those checks.

## D66 expedited local-install pause - 2026-10-31

Current exact candidate HEAD: 1f8defc4863797ef28ad60c56d4a2ab97d6fc17c (main, one commit ahead of origin/main). The committed WIP corrects the backup writer/restore-reader limit mismatch and adds a regression test. Focused backup/recovery/registry run on this checkout: 42 tests passed. Separate reviewer independently ran 30 backup/recovery tests, 12 browser/release workflow tests, and PowerShell 5.1/pwsh deploy (40 checks), recovery (26), encrypted restore (42), and installer (96) fixtures; no confirmed critical/high findings. CJ waived the independent review gate for this local install.
The exact-HEAD full clean-copy run was interrupted at CJ request before completion; it is NOT qualification evidence. Partial output is 70_LOGS/continuation_20261031_d66_clean_1f8defc.txt. The runner and its child processes were stopped, and its disposable C: clone was removed with the guarded suite cleanup helper. Existing untracked Aider files and da remain untouched.
Next after restart: rerun the exact-HEAD clean-copy regression suite; then complete the candidate-source installer dry-run/fixture gate and document installation and rollback commands. Do not create a tag, push, or install before CJ separate approval. No full safe-live suite is required under CJ expedited criteria unless new evidence indicates a concrete need. The suspected junction cleanup issue remains unreproduced and is not a confirmed blocker.

## D67 — standing expedited local development release authorization, 2026-10-31

CJ authorizes targeted qualification and routine local packaging/installation of narrowly scoped development releases without repeated approval, when the current request also authorizes deployment. Full regression and independent Claude/Codex cross-audit may be deferred; skipped tests and deferred reviews must be recorded accurately. Security, data integrity, migration, backup, recovery, installer and rollback gates remain mandatory and may not be weakened. Preserve the current qualified release until the new local version is verified; stop for an unresolved critical/high safety blocker or unavailable recovery path. Never claim comprehensive audit until the deferred review is completed. Policy details: `10_DOCS/EXPEDITED_LOCAL_RELEASE_POLICY.md`. **2026-11-03:** superseded in part by D68 and D69 for future releases; see the supersession table at the top of this file.

### Holosphere v1.1.1 work — qualification in progress

The current implementation mounts the existing project Board and Jarvis Chat in double-click workspaces; exposes manager health/controls, global settings, agents, workers/services, approvals, memory, skills and diagnostics; routes custom/child agents to their existing console; and launches validated projects in Windows PowerShell only from a user click. Shared APIs/controllers are reused. Project-private Chat, project-local settings/grants and project dispatch are not available in the D66 baseline and remain explicitly disabled.

Code commit: `3475fd4bf947d347ebb179baa8b28c99e88e4b91`. Focused suite: 147 passed, 1 platform symlink-privilege skip. Release-tool fixtures: 8 passed; PowerShell 5.1 and pwsh checks passed for deploy, recovery, installer and backup. Exact full installer D4 run: 1376 tests passed, 17 skipped, from tag commit `541d746fbad9eda721d25d8564832d980211337e`; installer preflight, backup, deployment and health all passed. Installed `v1.1.1` manifest verifies; DB integrity `ok`, schema 22, pre-upgrade backup and manager snapshot retained. `v1.1.0` remains verified as the previous rollback target. Detailed results/raw logs: `70_LOGS/continuation_20261101_v111_postinstall_verification.md`, `continuation_20261101_v111_staged_full_tests.txt`, and `continuation_20261101_v111_install_log.txt`. Independent Claude/Codex audit remains deferred in `60_AUDIT/AUDIT_20261031_holosphere_v111_qualification.md`; no comprehensive audit claim. Preserve Aider artifacts and untracked `da`.
# v1.1.3 private-access release recovery — 2026-11-01

Installed v1.1.3 (`3bec88a`, immutable tag) after recovering the suite runner's protected-root fixture error. Runner refuses TEMP under `C:\Jarvis`; the clean clone and JARVIS_HOME are both within the verified disposable TEMP base and use the existing guarded cleanup. Final clean clone: 1,426 total, 1,408 passed, 18 skipped, zero failures/errors, exit 0. Staged D4: same count and result; installer repeated D4 successfully. Evidence: `70_LOGS/activation_full_clean_fixed.txt`, `70_LOGS/activation_staged_d4_fixed3.txt`, installer `C:\Jarvis\logs\install_20261101-221157.txt`.

Installed manifest/service pins verified, DB integrity ok/schema 22, D7 matched backup and manager CRC verified, and v1.1.2 remains the verified rollback target. Installer reports HEALTHY; local dashboard endpoints verified. Audit: `60_AUDIT/AUDIT_20261101_activation_release.md`.

Tailscale Serve JARVIS access remains pending. Existing unrelated Serve mappings on 443 (8888) and 8443 (3000) were preserved. JARVIS listener is disabled and no passphrase is configured. **CJ action:** in the local JARVIS dashboard, open **AI & model → Private access**, set a dedicated strong passphrase, enable/save the listener, and report completion. Then verify mapping availability without altering the existing Serve routes; real phone acceptance is still required. Never use Funnel.

The test runner maintenance correction and verified release evidence were committed/pushed separately from immutable v1.1.3; check final handoff for commit IDs and push status. Original failed full-clone and staged runs remain historical evidence.
