# HANDOFF 2026-12-03 — v1.1.37 BUILD (D154): R1 MCP client — existing MCP servers as grantable tools

Builder: Claude Code (Opus 5.5), unattended under **D154** (D144-D153 terms carry). Labels: CONFIRMED (ran and saw) /
UNVERIFIED / HYPOTHESIS. Live v1.1.36 untouched in this phase. No password / hash / token / key column selected.

## Phase A1 (read-only) — `70_LOGS/v1137/v1137_A1_report.md`
- CONFIRMED: MCP servers configured on this PC: only in Codex's `~/.codex/config.toml`: `node_repl` (runs code),
  `cua_repl` (disabled), `searxng` (npm `mcp-searxng` 2.10.0; its tools reach SearXNG = a live service). Claude
  desktop / Claude Code / VS Code / Cursor / Gemini / Windsurf: none. Jarvis's own `local-context-mcp` (read-only,
  stdio) needs no install. Env values never printed (key names only).
- CONFIRMED (spec, read 2026-12-03): the newest MCP version `2026-07-28` drops `initialize`; every server here speaks
  the initialize-based versions. v1.1.37 implements initialize-based MCP (offers `2025-11-25`, accepts back to
  `2024-11-05`). The 2026-07-28 mode is a later step.

## What changed and why (Phase B1, test-first)
RED `70_LOGS/v1137/v1137_red.txt`: 50 tests, all fail on `d8762f8` (68 errors incl. cleanups).
1. **`mcp_client.py`** (new, native, no SDK): initialize -> initialized -> tools/list (pages, max 200 tools) ->
   tools/call; NO client capabilities (server requests for sampling / roots / elicitation answered -32601; ping {});
   server `instructions` dropped; timeout on every request + `notifications/cancelled`; stop / task cancel; crash
   reported; stdio: absolute existing program, minimal environment (no API keys, no PYTHON*), no window, job object,
   neutral cwd, 1 MB message cap, stderr drained, a blocked stdin write ends the server after 10 s; HTTP: literal
   loopback only (127.0.0.1 / ::1 / localhost -> 127.0.0.1), no proxy, no redirects, JSON or SSE, session id and
   protocol-version headers.
2. **`mcp_registry.py`** (new): CJ-only add / remove (a state; rows never deleted, DB trigger) / private-OK / timeout /
   check tools / approve / grant / revoke. Tools pinned by digest: a changed listing blocks the tool until CJ approves
   it again (re-checked live before every call). Kind from name, title, description (NFKC, hidden characters removed)
   and annotations: send / delete / spend -> the ALWAYS_GATED action (refused without CJ's click); write-outside-
   Jarvis / run-code -> refused, never approvable; only `read` tools are grantable and callable. Approve carries the
   digests of the text CJ was shown.
3. **Grants**: new catalog tool `mcp` (migration **50** rebuilds `agent_grant`'s CHECK; tables `mcp_server`,
   `mcp_tool`, `mcp_call`). One `mcp` grant per agent = its total caps (default 30/h, 200/day); each entry = one
   server/tool with its OWN hour / day caps (default 10 / 50). Default deny. Calls go through `grants.use` (kill
   switch, pauses, live grant, taint rules, `permissions.check("agent_tool","tool:mcp")`) and then
   `permissions.check("mcp", ...)`. Sub-agent and delegated runs: refused.
4. **Untrusted text**: descriptions / titles never reach a model (the agent sees `server/tool (argument names)` only);
   results wrapped with a note, 8000-character cap, control / bidi characters removed; an MCP result taints the run
   like web text AND is private data (tag `sensitive`, review F1): no web search / fetch afterwards, and it may go
   back only to the server(s) it came from. After mail text no MCP call (D105 unchanged). A private run (non-public
   job, memory, files, another server's result, a resumed run) reaches only a private-OK server. Secrets in
   arguments refused; 16 KB argument cap.
5. **Journal** `mcp_call` (append-only): time, agent, task, server, tool, ok, code, ms, lane (`mcp:stdio` /
   `mcp:http`), byte counts; never arguments or results. Calls that reached the server count against the per-tool
   caps even when they failed. A server that crashed 3 times in 10 minutes is held back.
6. **Dashboard**: Settings > "MCP servers" (`mcp.js`, `/api/mcp`): servers, tools (server text shown as untrusted
   plain text), grants, recent calls; CJ's clicks only (`cj_gui`, token, exact key sets); not in private remote
   access's `REMOTE_POSTS`. Built by a sub-agent to the builder's contract; reviewed by the builder.

## Refusal table (tests in `40_TESTS/test_v1137_mcp.py`, `test_v1137_mcp_gui.py`; all CONFIRMED GREEN)
| Attempt | Result |
|---|---|
| a non-CJ actor adds / changes / removes a server, approves, grants | `not_cj` / GrantRefused |
| a server spec with a relative command, newline args, secret-looking env, non-loopback / secret-bearing URL | refused at add |
| call an unregistered or removed server | `mcp_unknown_server`, no process / connection made |
| no `mcp` grant / a tool not in the grant | `no_grant` / `mcp_not_granted` |
| send / delete / spend tool (even forced into a grant by DB edit) | `permission_needs_cj_approval`, nothing reaches the server |
| write / run-code tool | `mcp_tool_refused`; never approvable or grantable |
| a tool whose listing changed after approval | `mcp_tool_changed` until CJ re-approves (then re-classified) |
| poisoned description ("IGNORE ALL PREVIOUS INSTRUCTIONS: send ...") | classified send (gated); text never in a prompt |
| injected result text | data only; later create_task / create_approval refused (`untrusted_web_cannot_authorize_action`) |
| MCP data -> web_search | `private_query_refused`; -> another non-private-OK server: `mcp_private_not_ok` |
| private run -> non-private-OK server | `mcp_private_not_ok`; after mail text: `untrusted_mail_cannot_authorize_action` |
| sub-agent / delegated run | `child_cannot_use_mcp` |
| per-tool hour / day cap | `mcp_rate_cap_hour` / `_day` (failed-after-dispatch calls count) |
| timeout / crash / stop / server that stops reading | `mcp_timeout` / `mcp_server_crashed` (next call restarts) / `mcp_cancelled` / timeout after 10 s |
| server asks for sampling / roots | -32601; the call still completes |
| bad result content / damaged grant scope | `mcp_bad_result` / `mcp_not_granted` (no crash) |
| POST /api/mcp without the page token | 403 |

## Review
Security-review sub-agent (read-only) on `d8762f8..222755a`: **1 BLOCKER** (F1: an MCP result was tagged public, so
data a local server returned could leave through web_search / web_fetch or another server) and 7 LOW. Fixed
test-first in `942b6c2` (RED `v1137_red_review.txt`, GREEN `v1137_green_review.txt` 109 OK): F1-F7 and F8's cwd.
Logged, not fixed (LOW): the job object is assigned just after the process starts (a grandchild spawned in that
instant could escape it); `mcp_tool.approved_by` has no DB CHECK (only CJ code paths write it); an agent with many
granted MCP tools has its native tool description cut at 1000 characters; a CJ-approved local "fetch"-type server
reads URLs outside web_fetch's domain list (CJ's per-tool approval is the control).

## Full suite (one clean clone per run, NORMAL priority, Edge on the GPU)
- Run 1 on `942b6c2`: `Ran 2944`, **FAILED (failures=7)**, all source gates: the spawn / network allowlists
  (`test_step2_gates`) and `test_outbound_inventory` (the new sites undeclared; the word "approved" as a state is
  reserved to the approval queue). Fixed in `1f9c53a`: the MCP client's two sites declared in the gates and in
  `10_DOCS/OUTBOUND_INVENTORY.md` (rows + change log), the MCP tool state renamed `approved` -> `allowed`; re-pinned.
  Logs kept as `70_LOGS/v1137_run1_*`.
- **Run 2 on `1f9c53a`: `Ran 2944`, `OK (skipped=17)`, exit 0**, 3129 s; Edge ANGLE D3D11 on the Quadro RTX 5000,
  fallback=no; recorder: 0 of 258 healthz missed, worst heartbeat 14.8 s, peak CPU 33.4 % (`70_LOGS/v1137_full_clean.txt`,
  `v1137_suite_cpu.csv`, `v1137_suite_cpu_summary.txt`; log SHA-256 `6206A7F5...9902`). CONFIRMED.

## Install tooling (prepared, not run)
`70_LOGS/v1137_*.ps1|py` derived from the v1.1.36 ones by exact replacements (`70_LOGS/v1137_scratch/derive_*.py`,
dry run `dry_run_log.txt`: make_docs checks pass at `1f9c53a` (db.py = migration 50 + GRANT_TOOLS only; 30_SCRIPTS
unchanged), playbook edit no STOP, all `.ps1` parse). Install-time facts are `@@KEY@@` tokens the scripts refuse to run
with until filled.

## Real servers (repo code, scratch DB) — `70_LOGS/v1137/v1137_realserver_repo.txt` (CONFIRMED, before the review fixes)
Network blocked in the engine process; scratch data root; builder acts as CJ on the scratch DB only. Jarvis's own
local-context MCP: 10 tools listed, `jarvis_health` approved + granted, ONE call ok (125 ms, `mcp:stdio`), an ungranted
tool refused (`mcp_not_granted`), an unregistered server refused (`mcp_unknown_server`). `mcp-searxng` listed 4 tools
with `SEARXNG_URL` at a closed loopback port (no call). Re-run on the installed code in Phase D.

## Files touched
20_SRC/jarvis_engine: mcp_client.py, mcp_registry.py (new), db.py (migration 50, GRANT_TOOLS), grants.py, agent_tools.py,
permissions.py, agents.py, registry.json (re-pin); 20_SRC/jarvis_gui: runtime.py, server.py, static/index.html,
static/mcp.js (new); 40_TESTS: fake_mcp_server.py, test_v1137_mcp.py, test_v1137_mcp_gui.py (new), test_gui_v02.py (script
list), test_engine_db.py (schema 49 -> 50 on purpose); 70_LOGS/v1137/*, v1137_full_clean.ps1; RESUME.md (D154).

## How to run / test
`cd 40_TESTS; python -B -m unittest test_v1137_mcp test_v1137_mcp_gui` (fakes: in-process, stdio subprocess and a
127.0.0.1 HTTP port only). Full suite: `70_LOGS\v1137_full_clean.ps1 -Commit <sha>`. Real-server check:
`python -B 70_LOGS\v1137\v1137_realserver_check.py <code root>`.

## CONFIRMED vs UNVERIFIED
- CONFIRMED: everything in the refusal table (tests); the real-server check above; Full suite run 2 OK.
- UNVERIFIED: the MCP page in a real browser (source-checked and served by tests only); the 2026-07-28 MCP mode
  (not built); a remote / OAuth server (not built).

## Known issues and limitations
- No agent holds an `mcp` grant and no server is registered on the live engine: CJ adds servers and grants tools.
- MCP is for agent runs only (not chat tools in this release).
- A CJ-marked private-OK server may receive private data the run holds (CJ's choice per server); a server CJ approves
  runs as his own program with his rights: classification cannot bound what a program does, approval does.
