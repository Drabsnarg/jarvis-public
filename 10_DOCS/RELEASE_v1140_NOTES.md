# v1.1.40 release notes: Autonomy Control Center, part 1

Audited code: `30c9ec23` (feat/acc), audits `60_AUDIT/AUDIT_20261211_v1140_r1.md` to `r6.md`. Full suite on a clean clone:
`70_LOGS/v1140_full_4.txt`. Decision: RESUME D166 (approved part only).

## What is new
- Settings > Control Center: six areas (Mail, Sending, Web research, Agents, AI, MCP tools), each
  On or Off. Off refuses Jarvis's own actions in that area at the central permission check, child and delegated agent runs included.
  CJ's own clicks, card confirms, chat and typed requests are never stopped by an area. The AI area stops agents' AI use and
  the Claude/Codex lanes for agents, watchlists and page reads only.
- Stop everything / Start again (pause and resume of all services), and a history of area changes (PC or phone).
- From the phone (private access, still off on this PC): areas can only be turned off, and only "stop everything" is allowed.
- No schema change (52). Installing changes nothing: every area starts On (today's behaviour).

## What a rollback would lose
The Control Center page and any area CJ turned off since the install. v1.1.39 ignores the stored setting.

## Live checks (step 14, read-only; no area is changed on CJ's install)
1. `GET /api/autonomy`: `connected: true`, six areas, all `on`, empty history.
2. Dashboard Settings shows the Control Center fold; `/control-center.js` is 200.
3. CJ's switches unchanged from before the install: mail-rule switch off, morning brief and auto-send as before, pause state running.
4. `/healthz` 200; nothing sent (send journal and outbound counts unchanged).
