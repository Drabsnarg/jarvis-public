# HANDOFF 2026-12-15: v1.1.42 looser rules, whole release (umbrella)

Branch feat/v1142-looser, code audited at ad0c9d68060df588652c6b1840fc13c94565e321, design fixes through 40df1ff88d5ffc1b88712f9d887e7c4649019fbb (base main def2d64dc180099b7fed323c33d1cd636e89a8f3). Install path v1.1.41 -> v1.1.42, schema 52 -> 53 (migration 53: trusted_hold table
with fixed/immutable triggers, chat_message.origin with an unchangeable-after-insert trigger). P-10 is the DATA-RESTORING rollback path again.

## What changed and why
D167 (CJ: looser rules), D169 (plan: every freedom ships OFF behind its own switch), D170 (10-minute phone password window), D172 (Undo never
asks first), D173 (taking power away is free from the phone). Plan: 10_DOCS/ACC_PLAN.md section 8 including the r1-r6 revision blocks and
"Plan audit r7: READY". Parts, each with its own handoff:
- A trusted-list sends, held 2 minutes with Undo: HANDOFF_20261214_v1142_trusted.md
- B trash alone: HANDOFF_20261214_v1142_trash.md
- C no second card in chat: HANDOFF_20261214_v1142_nocard.md
- E/F 10-minute window, phone rules by stored card kind, free Undo, Help page: HANDOFF_20261215_v1142_window_help.md
- design review fixes r1 and r2: HANDOFF_20261215_v1142_design_fixes.md
- builder fixes on the base: plan-audit L-items in migration 53 and freedoms.py; library/local-context PC-only; r7 L4/L5.

## Audits so far
Plan audits 60_AUDIT/AUDIT_20261214_v1142_plan_r1..r7 (r7 READY). Design reviews 60_AUDIT/DESIGN_20261215_v1142_r1, r2 (NOT READY, fixed in
ad0c9d6; r3 pending). Code audit: pending.

## How to test
From inside 40_TESTS with ANTHROPIC_BASE_URL removed: test_v1142_* test_v1141_phone test_private_access test_private_access_browser
test_control_center_browser test_autonomy test_outbound_inventory test_engine_db, then the Full suite on a clean clone (pc-preflight).

## CONFIRMED
Per-part results in each handoff (largest: part A related set 1822 tests OK; design r2 set 1065 tests, 1 failure fixed and rerun OK).

## UNVERIFIED
Real Gmail sends/trash/untrash; a real 390 px phone over Tailscale; light theme; the Full suite on the merged branch (pending).

## Known limits (stated in the plan)
Clock jumps shorten the Undo window; per-run taint (folder text from an earlier run is not outside text); the 10-minute window belongs to the
session cookie.


## Install (2026-12-15)
INSTALLED and ACCEPTED. Apply attempt 1 refused at D4 (launch env, see HANDOFF_20261215_v1142_install_a1_stop.md, D174); attempt 2 DEPLOYED/INSTALLED/STARTED/HEALTHY YES. Step 11 twice clean (70_LOGS/v1142_step11*.txt); live checks 70_LOGS/v1142/live_after.txt and live_state_before/after.txt (before = the pre-install database backup); acceptance 70_LOGS/v1142_acceptance.txt.
