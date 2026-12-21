# Protected safety files

A commit that changes one of these must name the decision that allows it (`D100` or later, with a row in `RESUME.md`) in
its commit message. The check is `80_GUARDRAILS/protected_check.py`, run by the git hook `80_GUARDRAILS/githooks/commit-msg`.

It is a seat belt for mistakes, not a lock: anyone who types a decision number gets through, and `--no-verify` skips it.
Sub-agents: do not edit these files unless your task names the file and the decision.

The check reads the lines below that start with `- ` and a pattern in backticks. It uses the list as it was BEFORE the
commit, so a commit cannot take a file off the list and change it in one go.

## Who may do what
- `20_SRC/jarvis_engine/permissions.py`
- `20_SRC/jarvis_engine/grants.py`
- `20_SRC/jarvis_engine/approvals.py`
- `20_SRC/jarvis_engine/action_approvals.py`
- `20_SRC/jarvis_engine/approval_queue.py`
- `20_SRC/jarvis_engine/pause.py`
- `20_SRC/jarvis_engine/control.py`
- `20_SRC/jarvis_gui/guard.py`
- `20_SRC/jarvis_gui/private_access.py`

## Which programs may start
(`registry.json`: a commit that changes only its `sha256` pins is a routine re-pin and passes.)
- `20_SRC/jarvis_engine/registry.json`
- `20_SRC/jarvis_engine/registry.py`
- `20_SRC/jarvis_engine/launcher.py`
- `20_SRC/jarvis_engine/project_guard.py`
- `20_SRC/jarvis_engine/dataroot.py`
- `20_SRC/jarvis_engine/mcp_registry.py`

## What may leave the PC
- `20_SRC/jarvis_engine/outbound.py`
- `20_SRC/jarvis_engine/public_fetch.py`
- `20_SRC/jarvis_engine/query_privacy.py`
- `20_SRC/jarvis_engine/secretscan.py`
- `20_SRC/jarvis_engine/keystore.py`
- `10_DOCS/OUTBOUND_INVENTORY.md`
- `40_TESTS/test_outbound_inventory.py`

## Sending mail
- `20_SRC/jarvis_engine/self_send.py`
- `20_SRC/jarvis_engine/send_cards.py`

## Release gates and recovery
- `30_SCRIPTS/jarvis_release.py`
- `30_SCRIPTS/jarvis-*-lib.ps1`
- `30_SCRIPTS/install-jarvis.ps1`
- `30_SCRIPTS/deploy-jarvis.ps1`
- `30_SCRIPTS/rollback-jarvis.ps1`
- `30_SCRIPTS/restore-jarvis.ps1`
- `30_SCRIPTS/manager-recovery.py`
- `30_SCRIPTS/release-class-policy.json`

## These guardrails
- `10_DOCS/PROTECTED_FILES.md`
- `80_GUARDRAILS/*`
