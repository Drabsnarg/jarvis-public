# Builder: full-regression architecture and UI fixes

CONFIRMED full e5ad3c8 clean copy:1360tests,8failures,17skips,747.508s, exit1; safe cleanup completed. Seven browser failures were project-dispatch.js syntax (missing closing parenthesis), not unrelated Edge diagnostics. Corrected renderer and added syntax gate for all served JS. Actual UI replacement workflow now confirms original/replacement, approval and persisted write, and reloads the dialog after creating its approval.

CONFIRMED engine isolation failure: project_changes imported GUI guard. Shared implementation moved intact to engine/project_guard.py; GUI compatibility import resolves to same module object so existing monkeypatch/open-handle behavior is preserved. Agent tools and project writes use engine guard; removed old engine->GUI exception. Native inventory and service pins updated, no weaker assertions/dependency/schema.

Evidence:142testsOK123.575s(oneplatformskip), full_findings_verified;3testsOK4.353s, project_ui_verified. Includes all seven sphere page cases, engine/path/gate/registry checks plus real UI approval/write persistence. Original failures retained. No real providers, deployment, C:\Jarvis, other-project writes or credential/certificate stores used.

Continue Google adapter code preserved under70_LOGS/20261031_google_pending (four modules plus tracked.patch/inventory_notes). Apply only those builder changes, then test actual adapters with fake protection/HTTP before registering production. Final clean-copy/live and independent review remain required; no READY/full-completion claim.
