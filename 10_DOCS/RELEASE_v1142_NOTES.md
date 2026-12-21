# v1.1.42 release notes: looser rules

Audited code: `2993415` (feat/v1142-looser). Plan audit `60_AUDIT/AUDIT_20261214_v1142_plan_r7.md` (READY), code audits
`60_AUDIT/AUDIT_20261215_v1142_r1.md`, `_r2.md`, `_r3.md` (READY; r3 names 2993415), design reviews `60_AUDIT/DESIGN_20261215_v1142_r1..r3.md`
(all findings fixed). Full suite on a clean clone: `70_LOGS/v1142_full.txt` (3778 tests, OK, skipped 19). Decisions: RESUME D167, D169 to D173.

## What is new (every new freedom is OFF until CJ turns it on)
- **Email people on a trusted list** (switch "Email people on my list", list of at most 25 plain addresses, set at the PC). An agent's
  email to one listed address is held for 2 minutes with Undo, then sent. Turning any area, freedom, agent, tool or switch off, Stop
  or the kill switch refuses every held email in the same step. Never from mail, web, folder or memory text.
- **Move mail to Gmail Trash alone** (switch "Clean up mail on its own"): with Undo for 2 minutes; Gmail keeps Trash 30 days. Never
  deletes forever.
- **No second card for agents and mail rules CJ types in chat at the PC** (switch "Skip the extra card for my own chat"), with Undo.
  Phone-typed chat still shows the card.
- **Phone:** the Jarvis password, once given, lasts 10 minutes for actions on items already shown (D170). Taking power away needs no
  password (D173). One-row phone bar with a Phone menu. Undo never asks first (D172).
- **Help page** and one consistent set of buttons and words across the dashboard.
- **Schema 52 -> 53** (migration 53: `trusted_hold`, `chat_message.origin`).

## What a rollback would lose
A rollback restores the pre-install database (schema 53 -> 52): everything Jarvis wrote after the install, the three freedoms, the
trusted list and the held-email record (P-10 exports `trusted_hold` first). Emails already sent stay sent; mail in Gmail Trash stays
for Gmail's 30 days. Jarvis comes back paused.

## Live checks (step 14, read-only; nothing is changed on CJ's install)
1. `GET /api/autonomy`: `connected: true`, six areas as before the install.
2. `GET /api/freedoms` (or the Control Center card): all three freedoms off, trusted list empty.
3. `trusted_hold` exists and is empty; schema `ok 53`.
4. `/help.js` is served at the PC (Settings > Help); `GET /api/private-access` shows `enabled` as before the install (off).
5. CJ's switches unchanged from before the install: mail-rule switch, morning brief, auto-send, pause state.
6. `/healthz` 200; nothing sent (send journal and outbound counts unchanged).
