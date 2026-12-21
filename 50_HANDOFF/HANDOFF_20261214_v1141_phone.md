# Handoff 2026-12-14: v1.1.41 phone full control with a password step-up (D166, D168)

Branch feat/v1141-phone, code commit a1b790a70659932bd7b06a32c018e3509bc6c42b on main bb3633a (+ plan eeb4d95, D167 wording fe77674).

## What changed and why
CJ approved full control from the phone with the password asked again for more freedom (D166). Design and builder calls: 10_DOCS/ACC_PLAN.md section 7, RESUME D168.
- New 20_SRC/jarvis_gui/phone_policy.py: every server.POST_ROUTES entry is FREE (only takes away or is display), STEP_UP (acts or gives more), or PC_ONLY, worked out from the parsed body. /api/gmail allows only four actions from the phone. Unknown route or non-object body = refused.
- private_access.py: PrivateHandler refuses PC-only, unknown and release-deferred routes and bodies over 64 KiB before reading; _admit_body (called by server.do_POST after the final read and the Host/Origin/session/token recheck, before any runtime call) pops step_up_password, classifies, checks the password against the current revision (Sessions.step_up shares the 5-a-minute login limit; 3 wrong end the session), sets stepped_up, writes a cj_phone action-log row phone_action (route, action, step_up yes/no; never the body) and fails closed if the row cannot be written. Sessions 12 h (cookie the same). /logout-all ends every phone session. The page script shows a password dialog on step_up_required and retries once; the password is not stored.
- server.py: Handler._admit_body (PC: unchanged body), stepped_up reset per POST, autonomy gets verified=stepped_up, phone resume needs stepped_up.
- autonomy.set_level(verified=False): cj_phone may set ON only with verified True; verified means nothing for any other actor. cj_phone stays outside control.CJ_ACTORS.
- UI wording (settings.js, voice.js, control-center.js comment, private_access.view status). registry.json re-pinned.

## Tests
New 40_TESTS/test_v1141_phone.py (17). Rewritten: REMOTE_POSTS assertions in test_autonomy, test_d159_rule_job, test_d159_voice, test_v1138_memory_gui now assert the class; test_private_access route loop and chat cases; 12-hour expiry in test_private_access, _read_budget, _browser; the Edge browser test now proves Cancel keeps a raise refused and the password lets it through once.
CONFIRMED: from 40_TESTS, ANTHROPIC_BASE_URL unset: python -m unittest test_v1141_phone test_private_access test_autonomy test_d159_rule_job test_d159_voice test_v1138_memory_gui test_v1137_mcp_gui test_private_activation test_private_access_burst test_private_access_read_budget test_private_access_browser -> Ran 178, OK (skipped=1).
UNVERIFIED: Full suite (next); live phone over Tailscale (needs CJ, after install).

## Known limits
- Engine actions other than autonomy still run as cj_gui inside the runtime; the phone is told apart by the cj_phone History rows written at the gateway.
- Chat send stays free from the phone; for v1.1.42 a chat typed from the phone without step-up must still get the card when the second card is dropped.

## Install (2026-12-14)
INSTALLED and ACCEPTED: tag v1.1.41 at d2d74d3, Apply attempt 1 healthy, step 11 twice clean, live checks unchanged (70_LOGS/v1141_live_*.txt). P-10 for v1.1.41 corrected: a 52 -> 52 rollback leaves the database unchanged (the v1.1.40 copy wrongly said it restores).
