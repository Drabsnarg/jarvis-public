# v1.1.41 release notes: full control from the phone

Audited code: `a1b790a7` (feat/v1141-phone), audit `60_AUDIT/AUDIT_20261214_v1141_r1.md` (READY). Full suite on a clean clone:
`70_LOGS/v1141_full.txt`. Decisions: RESUME D166 (approved part), D168 (builder calls).

## What is new
- From the phone (private access): every dashboard action works. Turning an area off, Stop, chat send/cancel, alert acknowledge and
  display preferences need nothing more. Anything else (turning an area on, Start again, card confirms, approvals, mail rules,
  agents, ...) asks for the Jarvis password again on that one action; three wrong passwords end that phone session.
- Stays at the PC: phone sign-in settings, provider keys and set-up, backups, open terminal, account connections, MCP servers,
  voice set-up, file inbox folders, and Gmail account actions.
- Phone sessions last 12 hours (was 1); "Sign out everywhere" on the phone banner. Every phone action is in the history as the phone.
- No schema change (52). Installing changes nothing until CJ turns phone access on (it stays off on this PC).

## What a rollback would lose
Phone actions beyond turning off and Stop, and the longer sessions. Nothing stored changes.

## Live checks (step 14, read-only; nothing is changed on CJ's install)
1. `GET /api/autonomy`: `connected: true`, six areas as before the install.
2. `/private-session.js` is not served without a phone session; `GET /api/private-access` shows `enabled` as before the install (off).
3. CJ's switches unchanged from before the install: mail-rule switch, morning brief, auto-send, pause state.
4. `/healthz` 200; nothing sent (send journal and outbound counts unchanged).
