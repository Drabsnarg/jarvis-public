# HANDOFF 2026-11-21 — v1.1.24 ACCEPTED (D125); v1.1.25 BUILD DONE (D126): Gmail auth alert, gpt-oss planner adapter, manager keep-alive; Full suite CLEAN (2435 OK); ready for the Codex audit

Builder: Claude Code (Opus 5.5) under **D126** (CJ via chat 2026-11-21 10:09 EST; recorded first, `5497a00`).
Labels: CONFIRMED (run and seen), UNVERIFIED, HYPOTHESIS. No install, no tag. v1.1.24 stays live.

**Audited HEAD for Codex: code candidate `6fb4226`** (the commit the Full suite ran on). Commits after it are
docs/logs only: check with `git diff 6fb4226 HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` (must be empty).
Base: v1.1.24's audited code `de321a7`. `git diff --stat de321a7 6fb4226 -- 20_SRC 30_SCRIPTS 40_TESTS`: 15 files,
+1254/-30.

## Part A — v1.1.24 acceptance (D125) — ACCEPTED

| Check | Result | Evidence (70_LOGS) | Label |
|---|---|---|---|
| Gmail auth, read-only | dashboard Gmail `test` action (GET /profile only): ok, "Gmail connection test passed", 2.8 s; no Gmail change | `v1125_acc_gmail_auth.txt` | CONFIRMED |
| 5 spam sweep (label-only, journal, report from journal) | manual task 91 and **scheduled task 94 (10:30)** `done/ok`: gmail search + classify pass; 0 Gmail operations (nothing flagged), no archive, report "No changes recorded." = journal (empty) | `v1125_acc_manual.txt`, `v1125_acc_sched_1030.txt` | CONFIRMED |
| 6 inbox-watcher | manual task 92 `done/ok`, 2 notices posted (qwen3:14b); **scheduled task 93 (10:30)** `done/ok` | same | CONFIRMED |
| Failed runs 05:30-09:30 today | before the 10:09 reconnect (tasks 81-90), same Gmail error as since 11-18 | `v1125_acc_sched_1.txt` | CONFIRMED |
| ACCEPTED | `jarvis_release.py acceptance --tag v1.1.24` -> `WORKFLOW ACCEPTED v1.1.24` (15:36:24 UTC); schedules unchanged | `v1125_acc_record.txt` | CONFIRMED |
| Step 11 after | 255/255 files, 0 extra/missing/changed, 0 pyc, healthz 200, failed_marks [], doctor "nothing wrong" | `v1125_acc_postaccept_state.txt` | CONFIRMED |

UNVERIFIED: a real spam label + Undo (nothing was flagged). HYPOTHESIS until 2026-11-28: the Google token now survives
past 7 days (OAuth app In production, D126).

## Part B — v1.1.25 build (D126), test-first

Tests: `40_TESTS/test_v1125.py` (33 tests). On a clean clone of `de321a7` with only this file added: 30 fail, 2 pass by
design (the `parse_plan` source-hash guard, which must pass on the old code; the captured-replies test, skipped there
because its fixture is not in that tree), log `70_LOGS/v1125_red_on_de321a7.txt` (that run had 32 tests; the bare-object
test was added red-first later in the session). All 33 pass at `6fb4226`.

### Item 1 — Gmail authorization failure alert
What and why: 46 scheduled runs failed silently for two days (11-18..11-21) while the account showed "connected".
- `gmail_oauth.OAuthAuthFailed(OAuthRefused)`: raised when Google refuses the saved authorization: token endpoint HTTP
  400/401 or an `error` answer, no refresh token saved, or a Gmail API 401. Timeouts, network errors, 403 and 5xx stay
  plain `OAuthRefused` (not an auth alert). Existing callers that catch `OAuthRefused`/`ValueError` behave as before.
  Messages name the fix: "... Reconnect Gmail in Settings." No provider text, token or secret in any message.
- `gmail_oauth.token_fingerprint`: sha256 prefix (16 hex) of the refresh token; the token itself is never stored or shown.
- No hammering: the refused token's fingerprint is kept; `refreshed_token(blocked=...)` fails at once without contacting
  Google while the saved token is the refused one. A reconnect saves a new token, which is tried normally. One refresh
  attempt per call (no retry added).
- New `jarvis_engine/gmail_auth.py`: per-account state in engine_state `gmail_auth:<id>` (state, since, last, failures,
  fp, category; no address). First failure of a streak -> ONE high-priority dashboard notification ("Gmail needs
  reconnecting", names "Reconnect Gmail in Settings") + ONE tray toast (the `mailwatch:toasts` queue inbox-watcher's
  notices use; no Gmail needed). Repeats only count. Next success -> the notice is resolved and one "Gmail works again"
  notice is posted. No email is sent.
- Wiring: `GmailRestTransport.auth_watch` (observer; an observer fault never changes the Gmail outcome), attached in
  `GmailAccess.service` (agents, chat, brief, both branches) and `GmailConnector.triage` (dashboard actions).
  `GmailAccess` reports `auth_failed` (with the fix) while the refused token is still saved, so agent runs stop at once
  with that reason instead of calling Google.
- Status: `jarvis doctor` shows `[PROBLEM] Gmail authorization failed since ... Reconnect Gmail in Settings.` /
  `[ok] Gmail authorization works (confirmed ...)` / `[info] ... no Gmail call recorded yet`. `/api/gmail` rows carry
  `auth` and `status: "expired"` while failed (the card's existing "Reconnect your account" label).
- Kept for an old pinned call-site inventory (`test_v1120_s1_fix2`): the request body stays in `_request_locked`; the
  observer wrapper is `_request_observed`.

### Item 2 — gpt-oss planner adapter
- `task_record.plan_from_tool_calls(calls)`: native tool calls -> the PLAN line TEXT (one step per call, check tool_ok,
  or a `PLAN` call holding `steps`; `functions.` prefix dropped; malformed -> no plan). `parse_plan` is **unchanged**
  (source sha256 pinned in the test, `4fdc0588a3be1853`, = `de321a7`): grants, tool allowlist, step limits, refusals,
  fixed-Gmail-workflow refusal all apply to the converted text. Nothing runs from the calls themselves.
- `AttemptRequest.native_plan` (default False) -> `wrapper.call(native_plan=)` -> local attempts only; the planner's
  planning call is the only caller that sets it (`planner.run`, once). `OllamaProvider.attempt`: with native_plan and no
  tools offered, a reply holding `tool_calls` and no PLAN line is converted; a bare `{"steps"...}` object (gpt-oss's own
  form, captured) gets the PLAN word. Every other caller (chat etc.): unchanged (`empty_reply` as before).
- Captured replies: `30_SCRIPTS/v1125_planner_bench.py --mode capture` (live planning prompts via `planner.planning_system`,
  live DB mode=ro, fixed public task texts, addresses scrubbed) -> `70_LOGS/v1125_gptoss_capture.json`; fixture
  `40_TESTS/v1125_gptoss_replies.json` (10 rows with expected outcome: 7 valid, 1 invented tool refused, 1 truncated
  refused, 1 reasoning-only -> provider error).

**Bench** (`--mode bench`, production adapter `OllamaProvider.attempt` + `parse_plan`, 10 standard planner prompts each,
one attempt, Quadro RTX 5000, NUM_PARALLEL 1; `70_LOGS/v1125_planner_bench.json/.txt`):

| Model | ctx | First-try valid plans | tok/s (median) | VRAM (Ollama size_vram) | nvidia-smi used max | % GPU | Failures |
|---|---|---|---|---|---|---|---|
| gpt-oss:20b | 32768 | **6/10** (research 5/5, inbox 1/3, spam 0/1, send-card 0/1) | 68.9 | 12.77 GB | 14341 MiB | 100 | reasoning used the 1024-token budget (empty_thinking); 2x Ollama HTTP 500 "error parsing tool call" (gpt-oss wrote a malformed tool call; Ollama refuses it before Jarvis gets a reply); 1 plan named `tool.gmail` (refused: not a granted tool) |
| qwen3:14b (live default) | 24576 | **10/10** | 31.7 | 13.03 GB | 13799 MiB | 100 | — |
| qwen3:8b | 32768 | **9/10** | 53.8 | 9.99 GB | 10905 MiB | 100 | spam-filter planned a label step -> `fixed_gmail_workflow` (by design; spam-filter runs the fixed sweep, not a plan) |

Before the adapter, gpt-oss on the same prompts (captured run, raw replies through today's `parse_plan`): 1/10 (only the
send-card PLAN line). The default model is NOT changed (CJ switches in the model manager). Reading (not a decision):
gpt-oss:20b is fastest but plans validly 6/10 on the first try; qwen3:14b stays the most reliable planner.

### Item 3 — model manager keep-alive (LOW from the v1.1.24 fix plan)
`local_models._keep_alive(conn)`: Test and switch loads send the brain keep-alive setting (`host` default -> none sent,
so Ollama's OLLAMA_KEEP_ALIVE 24h applies; CJ's 30m/4h/always respected; `off` -> 5m for that load so the GPU fit can
still be read). Live Ollama check with the repo's `LocalApi.generate` as the fixed Test sends it: qwen3:14b expiry
**24.00 h** after the load (`70_LOGS/v1125_item3_live_keepalive.txt`). CONFIRMED. `recheck_fit` keeps its short 5m
probe loads (unchanged; out of scope).

## Files touched
20_SRC: `jarvis_engine/{gmail_auth.py (new), gmail_oauth.py, gmail_workflows.py, cli.py, local_models.py, ollama.py,
openai_compat.py, planner.py, task_record.py, wrapper.py, registry.json (8 sha256 re-pins)}`, `jarvis_gui/runtime.py`.
30_SCRIPTS: `v1125_planner_bench.py` (new; evidence tool). 40_TESTS: `test_v1125.py`, `v1125_gptoss_replies.json` (new).
Docs/logs: RESUME.md (D126 + entry), 10_DOCS/RELEASES.md, this handoff, 70_LOGS `v1125_*`.

## How to run and test
- `cd 40_TESTS; python -B -m unittest test_v1125` (33 OK).
- Full suite: `powershell -NoProfile -File 70_LOGS\v1125_full_clean.ps1 -Commit 6fb4226` (clean clone, Normal priority,
  recorder beside it).
- Bench: `python -B -I 30_SCRIPTS\v1125_planner_bench.py --mode bench --src <clone>\20_SRC --models gpt-oss:20b,qwen3:14b,qwen3:8b --out <json>`
  (loads models on the live Ollama; unload afterwards).

## Full suite (once)
| | v1.1.25 build (this run, `6fb4226`, 10:45-11:07 EST) | v1.1.24 build (`adc54f9`) | v1.1.24 D4 |
|---|---|---|---|
| Result | **Ran 2435, OK (skipped=17), EXIT CODE 0**, 1328 s | 2401 OK (17), 1323 s | 2402 OK (18) |
| Edge runs | 40: 36 Quadro RTX 5000 (ANGLE D3D11), 4 the fake program; 0 renderer fallback | 36 Quadro, 0 fallback | — |
| Recorder samples | 120 (10 s) | 124 | 121 |
| Missed healthz | **0 / 120** | 0 | 0 |
| Heartbeat max | **15.8 s** | 15.8 s | 15.8 s |
| Peak CPU | **48.6 %** at 10:46:47 (MsMpEng 8.4 %, suite python 5.0 %) | 50.9 % | 54.1 % |
| Culprits (top-5 appearances) | python 181, LightingService 119, System 111, MsMpEng (Defender) 93, pythonw 90 | similar | similar |
| GPU | util max 3 %, VRAM max 14041 / 15360 MiB (qwen3:14b loaded + Edge) | max 43 %, 6.5 GB | — |

Logs: `70_LOGS/v1125_full_clean.txt` (SHA-256 `7CECFD0C...4DA8`), `v1125_suite_cpu.csv` (`207B8988...1B331`),
`v1125_suite_cpu_summary.txt`, `v1125_full_clean_console.txt`; runner `70_LOGS/v1125_full_clean.ps1` (copy of v1.1.24's,
names only). Clone kept: `70_LOGS/jx-v1125-full-47719703`. CONFIRMED.
Live install after the suite (standing rule): doctor "nothing wrong", healthz 200, failed_marks [], tree 255/255, 0 pyc
(`70_LOGS/v1125_postsuite_state.txt`). CONFIRMED.

## CONFIRMED vs UNVERIFIED
CONFIRMED: everything marked so above. UNVERIFIED: item 1 against a real Google refusal (unit-tested with fake HTTP
400/401 and a real `GmailRestTransport`; the live token works now, so no live failure exists to observe); the dashboard
card text and the tray toast in a browser/tray (code path tested, not seen on screen); item 2 inside a live agent run on
gpt-oss (bench used the production adapter + parse_plan, not a whole planned run); any v1.1.25 behaviour on the
installed engine (not installed).

## Known issues and limitations
- gpt-oss:20b reasons even with `think: false`; at the agents' max_tokens 1024 its reasoning can use the whole budget
  (2 of 10 captured, 1 of 10 in the bench). Not changed (agent caps are CJ's).
- Ollama itself returns HTTP 500 "error parsing tool call" for some gpt-oss replies; Jarvis never receives that reply.
- A 401 from the Gmail API (not the refresh) carries no fingerprint, so it alerts but does not block the next call.
- Calendar shares `refreshed_token`; its refresh refusals now raise `OAuthAuthFailed` (a subclass; Calendar's handling
  unchanged) but Calendar has no alert of its own (out of scope).
- Open from before: v1.1.23 audit LOW 1, renderer fallback on a no-GPU machine, screenshot helpers SwiftShader, WATCH
  LIST; `C:\Jarvis\releases\.staging-v1.1.23` and the u4 scratch folder left for CJ, untouched.
