# Handoff: v1.1.40 Autonomy Control Center, part 1 (turn-down only)

Branch `feat/acc`, from main `1451e92`. Decision: RESUME row D166 (approved part: build the Control Center with full phone
control; the looser-rules part is a PROPOSAL and is NOT built). Plan: `10_DOCS/ACC_PLAN.md`.

## What changed and why
- `20_SRC/jarvis_engine/autonomy.py` (new): eight areas (mail, sending, research, agents, ai, calendar, memory, tools),
  each `on` / `off`, in ONE engine_state key `autonomy:areas`. Missing or damaged = all on (today's behaviour). Every
  `permissions.PATH_ACTIONS` path/action maps to an area except `gui` and `chat_confirm` (CJ's own routes and confirms).
- `permissions.check()`: after an allowed decision, `autonomy.refuses()` may turn it into a refusal
  (`autonomy_off:<area>`, or `autonomy_unreadable` when the key cannot be read). CJ actors (`cj_cli`, `cj_gui`) are never
  refused by an area. An area can only take away; it never allows anything `_decide` refused.
- Phone identity: `server.Handler.ACTOR = "cj_gui"`, `private_access.PrivateHandler.ACTOR = "cj_phone"`. Only the new
  `/api/autonomy` route uses it so far. `autonomy.set_level` refuses `on` from `cj_phone`.
- `private_access.REMOTE_POSTS` adds `/api/autonomy` and `/api/runtime/pause` (Stop from the phone). Resume stays local.
- `/api/autonomy` (GET view, POST `{"area","level"}`), `runtime.autonomy()`, `GUI_ROUTES` / `POST_ROUTES` entry.
- Page: Settings > Control Center (`static/control-center.js`, `index.html` fold): areas table, Stop everything,
  Start again, "always asks" list, change history (PC / phone).
- `registry.json` re-pinned (`30_SCRIPTS/repin_services.py --write`).

## Files touched
20_SRC/jarvis_engine/{autonomy.py,permissions.py,registry.json}, 20_SRC/jarvis_gui/{server.py,private_access.py,runtime.py},
20_SRC/jarvis_gui/static/{control-center.js,index.html}, 40_TESTS/{test_autonomy.py,test_control_center_browser.py,test_gui_v02.py},
10_DOCS/{ACC_PLAN.md,ACC_POLICY.md}, RESUME.md (D166), 80_GUARDRAILS/{claude_guard.py,README.md}, 40_TESTS/test_guardrails.py.

## How to test
`python -B -m unittest test_autonomy test_control_center_browser test_v1120_s3 test_private_access test_gui_v02` in 40_TESTS.
Full: `80_GUARDRAILS\pc-preflight.ps1 -Run 30_SCRIPTS\run-test-suite.ps1 -Log 70_LOGS\v1140\<name>.txt`.

## CONFIRMED
- 12 area tests, the browser test (Mail turned off: stored, shown, logged), and 124 permission / private-access tests pass.
- Full run 1 (`70_LOGS/v1140/v1140_full_suite_1.txt`, HEAD b8312ae): 3478 tests, 23 failures + 5 subtests. All explained:
  27 were stale service pins (fixed by the re-pin, acc05da); 1 (`test_brain...test_claudes_runtime_cap`) fails only because
  this builder session's environment has `ANTHROPIC_BASE_URL`, which `claude_cli.BLOCKED_ENV` refuses; it passes with the
  variable removed. The 9 affected modules (113 tests) pass after the re-pin.

## UNVERIFIED / known limits
- Pause from the phone: the route is allowed, but `runtime.pause` logs actor `cj_gui` (it does not take the handler's actor yet).
- `chat_tool` defaults to the mail area; Gmail chat reads count as "mail".
- Backups, digest, heartbeat and alert dispatch are outside the areas on purpose (they only tell CJ).
- `ai` covers only the subscription lanes; free cloud and local AI are not affected by it.
- Not live-tested on CJ's install; phone not tested live (private access is off on CJ's PC).

## Round 1 fixes (`60_AUDIT/AUDIT_20261211_v1140_r1.md`), commit 70e5224
- HIGH 1 fixed: Stop everything / Start again send `target: "all"`; the browser test now presses Stop and checks the 200.
- MEDIUM 1 fixed: agent tools map by what they do (`tool:gmail` = mail; `tool:web_fetch`, `tool:fetch_public_url`, `web_search`
  = research; `tool:mcp` = tools; `tool:use_ai` = ai). The Memory area is removed (every memory write is CJ-approved).
- MEDIUM 2 fixed: a refusal because an area is off writes no action-log row, so a due agent no longer writes one per tick.
- MEDIUM 3 fixed: `chat_tool` is exempt (tools chat uses to answer CJ's own message); the page says what Off stops. The web
  card CJ clicks goes through `chat_confirm`, already exempt.
- LOW 1 fixed: from the phone, pause accepts only `all` (403 otherwise). LOW 3 fixed: non-string area/level = 400.
- LOW 2 kept, documented: a damaged value reads as all on (today's behaviour); the next change rewrites it whole.
- LOW 4 kept, documented: a phone Stop is logged by the existing pause path as the PC; refusals are not in the history;
  `set_level` has no transaction (only CJ writes it, one click at a time).
- LOW 5/6: a test for each fix; role swap recorded in RESUME D166 (builder's call under D160); full file list:
  `git diff --stat 1451e92..HEAD`. Targeted: 160 tests pass (`70_LOGS/v1140/fix_r1_targeted.txt`, one stale assertion then fixed).

## Round 2 fixes (`60_AUDIT/AUDIT_20261211_v1140_r2.md`)
- MEDIUM 1 fixed: in `grants.use`, a child or delegated run's tool is also checked against that tool's own area
  (`autonomy.refuses(conn, "agent_tool", "tool:<name>", actor)`), after the `subagent/child_tool` check. Test
  `test_autonomy.ChildRun` covers child and delegated runs for gmail, web_fetch and fetch_public_url.
- LOW 1 fixed: the AI area's text now says it also stops agents' AI use, local included; chat is not affected.
- LOW 2 fixed: `autonomy_unreadable` refusals also write no per-check row; ACC_PLAN's history promise corrected.
- LOW 3, LOW 4: as round 1 (documented); a request through the phone handler is still tested only by the existing
  private-access tests plus `Phone` unit tests.
- Targeted: test_autonomy 15 OK; test_v1136_autosend, test_v1137_mcp, test_v1138_memory, test_v1139_r8fix, test_v1120_s3: 272 OK.

## Round 5 (fresh auditor, `60_AUDIT/AUDIT_20261211_v1140_r5.md`, NOT READY) fixes
- MEDIUM 1 fixed: `model_lane` is no longer an area path (the lane check knows no origin). `subscription_lanes.admit_detail` applies
  the AI area itself, only to unattended origins (`query_privacy.UNATTENDED`: agent, watchlist, pilot). CJ's typed text and chat are
  untouched. Test `test_autonomy.Lanes` compares chat / typed results with AI on and off.
- LOW 1 fixed: the Calendar area is removed (every calendar change is CJ's confirmed card, so it never refused anything); `calendar` is exempt.
- LOW 2 fixed: the Sending text no longer mentions drafts.
- LOW 3 (queued agent tasks still run with Agents off; the areas also stop tasks CJ starts and Research Desk runs), LOW 4-7: kept, documented.
- Six areas now: Mail, Sending, Web research, Agents, AI, MCP tools.
- Targeted: test_autonomy 17 OK; every module that uses the lane check (10 modules, 213 tests) OK after the re-pin (`70_LOGS/v1140/fix_r5_targeted.txt` is before the re-pin).
