# Local Context

Local Context is a read-only, local MCP server and dashboard source. Database migration 24 stores one validated settings record in `local_context_settings`; a new installation has no allowed folders. The MCP launcher is exposed by `/api/local-context` as a stdio command that runs the installed, isolated JARVIS engine. The process exits when its stdio input closes.

The settings screen can enable individual sources and explicitly allow up to ten existing local folders. Drive roots, UNC/network drives, symbolic links and junctions are refused. Recent-file collection reads directory metadata only (never file contents), scans at most 1,000 entries per root and two directory levels, uses a two-second scan budget and returns at most 20 entries. Sensitive-looking names are omitted; output strings redact credentials and email addresses and the complete MCP response is capped at 8 KiB. Results include a source, timestamp and explicit current, empty, degraded, denied, unavailable or disabled state.

Local Context can report JARVIS health, project watcher summaries, personal tasks, connector status, storage warnings, review queue items and recent failures. Its task proposal tool only returns a draft; it does not create or execute a task. The MCP has no file mutation, upload, shell or execution tool. Configure roots only when the operator has selected them in Settings. Useful Now consumes enabled local-file and storage summaries without showing file contents or connector labels.

Focused tests: `test_local_context_mcp`, `test_local_context_production`, and `test_useful_now` cover the bounded read-only source, folder boundary, authenticated settings route, launcher EOF lifecycle, disabled source, and dashboard integration.
