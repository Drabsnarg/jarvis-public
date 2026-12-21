# BACKLOG - JARVIS-ENGINE

Ideas CJ wants kept, not scheduled. Each needs its own plan (and audit lane) before any code. Newest first.

| Added | Item | Target | Notes |
|---|---|---|---|
| 2026-12-14 (CJ, project chat: "Add it but I like the idea") | **Code mode.** For a multi-step job the model writes one small script that runs in a sandbox and calls Jarvis's tools and MCP servers itself, instead of one model call per step. Saves tokens and time on bulk work. | 2.0.0 era | Read-only bulk jobs first (inbox scans, research sweeps). Anything gated (send, delete, spend, grants) stays one step at a time through the existing checks; the sandbox gets no network, keys or file writes of its own. Ties in with the Project Execution Engine's throwaway copies (ACC_PLAN "Later"). |
| 2026-12-14 (audit v1.1.41 r1 LOWs) | Phone follow-ups: make /api/library and /api/local-context PC-only (they take PC folder paths); chat slash commands like /morning on from the phone without the password; step-up and sign-in share one rate budget; the pause-any-target and monitor-notifications free cases. | with v1.1.42 | 60_AUDIT/AUDIT_20261214_v1141_r1.md L1-L8. None blocks. |

## v1.1.42 audit LOWs (non-blocking; code audits r1 and r2, both READY)
- r1 L2: `folders_read` is in-memory only (grants.py, agent_tools.py); persist it as a task_record taint marker so a resumed run remembers folder text.
- r1 L3: a hold inside a caller's transaction emits its notice and push before the outer commit (trusted_send.py); emit only when not nested.
- r1 L4: the release-time taint re-check reads only mail/web/public markers, not folder or memory taint (both refused at hold time).
- r1 L5: test_private_access_browser's narrow check should assert the expected width per run.
- r1 L6: chat undo trusts `no_card.made` from the stored draft (only confirm_cardless writes it; Undo only takes away). Note only.
- r2 L-r2-a: the free phone revoke shape should require `tool` to be a string in grants.CATALOG; grants.revoke should refuse anything else.
- r2 L-r2-b: mail-rules OFF from the phone may also save a higher `per_run`; allow it free only if per_run <= the stored value.
- r2 L-r2-c: the phone bar's `say()` overwrites `status.title`, so the minutes tooltip is blank; join armed text, minutes and note.
- r2: Help could name "removing a trusted address" among free actions and say MCP Revoke stays at the PC.
- v1.1.42 install a1: test_brain.Routing.test_claudes_runtime_cap (and other Claude-lane tests) read the ambient environment; clear claude_cli.BLOCKED_ENV names in the test so a builder shell holding ANTHROPIC_BASE_URL cannot fail the D4 gate (HANDOFF_20261215_v1142_install_a1_stop.md).
