TOOL: Claude Code (desktop app, Code tab), folder T:\010_AITOOLS\JARVIS-ENGINE
MODEL: Opus 5.5
EFFORT: high

BEFORE PASTING: pick ONE line under "INSTALLS" below and delete the other.

You are the BUILDER for JARVIS-ENGINE. Read CLAUDE.md, then RESUME.md rows D155, D156, D157 and D158, then
50_HANDOFF/HANDOFF_20261208_v1138_stop_audit.md and 50_HANDOFF/HANDOFF_20261207_d155_run.md. Labels: CONFIRMED /
UNVERIFIED / HYPOTHESIS. Never estimate time. Use sub-agents where work is independent.

## Approval (CJ, 2026-12-08, recorded as D157 + D158)
One long unattended build through the "Recommended build order" of the master list (Claude Doc
https://claude.ai/artifact/RySgxFS9PbHBjdZwWYP7Us). Each item is its own release under D155's terms: build test-first,
re-pin, ONE Full suite on a clean clone, fresh Codex audit (max 2 fix rounds), install (backup-now + AUTO test-restore,
STEP10, ONE -Apply with healthz every 30 s during D4, step 11), read-only live proof, ACCEPTED before the next. Any STOP
ends the run. CJ's D158 message is the go-ahead to install v1.1.38 if audit r4 is READY (D157 had held that back).
Favour live-proven function over polish. Steal ideas: prefer existing open-source patterns and MCP servers (Claude Duet,
Cursor, Grok-style assistants) over building from scratch. No paid API dependency, ever.
Record each release's scope as a new D-row (D159 onward) before building it.

## INSTALLS (CJ picks one)
- INSTALLS: YES. CJ lifts D155's "no software installed" line for FREE, OPEN-SOURCE software only, from the official
  source (MCP servers, Python speech packages such as faster-whisper / Piper, an Ollama embedding model such as
  nomic-embed-text). Each install is listed in the handoff with its source, version and how to remove it. Nothing paid,
  no API keys, no installs outside what an item needs. Record this in D158 (replace its "Builder reading (asked of CJ,
  not yet answered)" sentence).
- INSTALLS: NO. D155's install line stands. An item that needs an install stops at a CJ CHECK (one line: what, from
  where, why) and the run moves to the next item that needs none.

## Exact state you pick up (CONFIRMED by the previous builder, 2026-12-08)
- Live: C:\Jarvis = v1.1.37 ACCEPTED, healthz 200. No v1.1.38 tag. main pushed through 2f362a6 (check `git log`).
- v1.1.38 fix round 3 (D157) is committed: d820e72 (agent_tools._memory_url: fetch_public_url and every web_fetch hop
  call memory_facts.leaks() when memory_facts.marked(ctx), refusal "memory_in_url", fails closed; memory_facts._current_rows
  has no row limit, used by retrieve_for_prompt and cleanup_decision), re-pin e5a8027. Tests 40_TESTS/test_v1138_r3fix.py:
  RED 7 failures before the fix, GREEN 9 OK after (70_LOGS/v1138/v1138_r3fix_red.txt, _green.txt). Focused 26 modules
  Ran 697 OK (70_LOGS/v1138/v1138_r3fix_focused.txt).
- A Full suite on a clean clone of e5a8027 was started at about 14:30 EST:
  `70_LOGS\v1138_full_clean.ps1 -Commit e5a8027 -Log v1138_full_clean_r4.txt -Csv v1138_suite_cpu_r4.csv -SummaryName v1138_suite_cpu_summary_r4.txt`.
  FIRST check 70_LOGS/v1138_full_clean_r4.txt. If no python process is still running from a 70_LOGS\jx-v1138-full-*
  clone and the log ends with `EXIT CODE: 0`, use it (record Ran / OK / skipped / healthz missed / SHA-256 from
  v1138_full_clean_r4.launcher.txt). If it is still running, wait for it. If it failed or is incomplete, investigate
  (a flaky crash may be the Dec 8 XMP 3600 RAM change: rerun once, say so, never edit a test to pass) and run again
  with -Log v1138_full_clean_r4b.txt -Csv v1138_suite_cpu_r4b.csv -SummaryName v1138_suite_cpu_summary_r4b.txt.
- NOT done yet: the "Fix round 3" section in 50_HANDOFF/HANDOFF_20261207_d155_run.md (the audit prompt points to it),
  and the Codex audit r4. A prompt template is ready: 70_LOGS/v1138/v1138c_codex_prompt_r4.md (fill @HEAD@ with the full
  SHA of the commit that carries the handoff section, @SHORT@ with its 7-char form; save as _r4_filled.md).
- Outbound-channel inventory for the handoff (builder's reading, for Codex to judge): agent web_search -> research_desk
  guard (leaks, origin agent) and refused anyway in a sensitive run; agent fetch_public_url / web_fetch (all hops) -> now
  guarded; cited research parent and child fetch through agent_tools web_fetch -> guarded (a marked run now checks
  search-result URLs too: fail-closed, more refusals); chat web_search / web_fetch -> guarded since round 2 (redirect hops
  are chosen by the remote site after a checked first address, so not a new leak channel; not changed); chat /fetch is
  CJ-typed (exempt); pilot / watchlist search through research_desk.search_url origin pilot (guarded), pilot page fetches
  are CJ-configured URLs; MCP from a private run only to private-OK servers (mcp_registry._private_run); notices / own-
  address email carry no memory text (UNVERIFIED by a test: add one if cheap).
- Untracked leftovers in the repo (.aider*, `da`, two November handoffs, a modified 70_LOGS/v1120_s3_perf.txt) are OLD
  and not yours: never add them; stage by explicit path only. 70_LOGS/v1138 is gitignored: `git add -f <file>`.

## Order
1. v1.1.38: handoff section -> commit -> push -> fresh Codex audit r4 (`codex exec --sandbox workspace-write`, model and
   effort as in the r3 run log 70_LOGS/v1138/v1138c_codex_audit_run_r3.txt; Codex commits ONLY its audit file in a clone
   under 70_LOGS; check parent = audited HEAD, one file, blob matches, then fast-forward unchanged and push). READY ->
   install as v1.1.37's (tooling 70_LOGS/v1138_*.ps1 / .py, dry-run only so far: re-run v1138_memory_check.py on the final
   code, run v1138_live_reads.py), D2 live proof (D154), ACCEPTED. NOT READY -> D157 allows no further round: STOP and
   report with options.
2. D155 item 3: lanes / busy overflow (design 70_LOGS/d155/v1139_design.md).
3. D155 item 4: mail path (rescue pass, plain-English rules, unsubscribe card, cold-email blocker).
4. D155 item 5: auto-send step 2 (allowlist ships empty, undo hold, cancel). Hard-line release, alone.
5. D155 item 7 + 8(b): 3D Drabsnarg core node + agent icon library and picker; instrument the heartbeat stall.
6. D155 item 9: two-lane release design + release-tool diff on a branch, Codex-reviewed, NOT merged.
7. D156 B1-B8 (delegate-and-report loop) as recorded.
8. Then, each needing its own D-row: offsite encrypted backup to Google Drive (D64; CJ signs in: one action), meaning
   search for memory (needs the embedding model), voice (push-to-talk end to end, then wake word, then voice approvals),
   phone (Tailscale private access is a CJ action; then phone push for important mail), Autonomy Control Center,
   Project Execution Engine fixture slice, prospecting out of disabled mode with per-send approval, self-hosted watchdog
   / published installer / drabsnarg.com embed, Work Mode.

## Hard lines (D155, unchanged except INSTALLS above)
READY audit before install; no send without CJ's click except D153's own-address path (and the step-2 allowlist once
ACCEPTED); no permanent delete (move to _to_delete); $0 spend; no ANTHROPIC_API_KEY; no --force; never move or delete a
tag; no history rewrite; no secrets printed (never select password / hash / token / key columns); no git stash / reset;
no Codex CLI with the sandbox off; never edit or bypass release gates or the installer; never edit a 60_AUDIT file;
never change CJ-only settings or grants; never ClawHub or OpenClaw (D120). `-B` on every Python run against C:\Jarvis;
tests at NORMAL priority; scratch in the repo scratch folder; never write outside the project folder.

## Reporting
ntfy after each phase and at any stop (70_LOGS/tools/ntfy.ps1). Handoff per release in 50_HANDOFF, RESUME updated,
commit and push after each step. When CJ must act, give exactly ONE action (where, expected result, what to send back).
A usage limit -> stop at a clean point, write the resume point and the next prompt.
