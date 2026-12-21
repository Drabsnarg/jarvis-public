# D93 Daily Operations Brief installed evidence — 2026-11-11

**UNQUALIFIED LOCAL DEVELOPMENT INSTALL — FULL SUITE PENDING**

The installed source candidate is `fe30a54a2d889548516da664d222f6cddcab1e96`, built from
`81f7218302ad7894045700d855046ec743ccb070` (the recovery-audit checkpoint; feature
baseline `410d1ae2a3e1a935cd4209a2d218ba73611918d7`). The candidate was pushed to
`origin/main` and installed from the clean clone in `70_LOGS/d93_clean_candidate`, whose HEAD
matched that SHA. The local identity is v1.1.18, release class D92 Full, with CJ's one-time D93
timing exception in `10_DOCS/D93_SCOPED_FULL_DEFERRAL.md`. Only the complete Full suite's timing
is deferred to 2026-11-12. No qualified tag or production status is claimed.

## Delivered behavior

- Situation combines bounded important-unread and apparent reply-needed Gmail facts with today's
  Calendar, tasks, commitments, waiting items, alerts, health and suggested next actions.
  Source, account, freshness and degraded states are explicit. No body, snippet, recipient,
  credential or token is included in the Gmail brief facts.
- Situation GET remains read-only, including notification and task maintenance. The repeated
  request regression checks SQLite `data_version` and Gmail journal absence.
- Chat `/brief` answers locally and deterministically without hosted or Ollama content transfer;
  palette, Useful Now and dashboard navigation reach the brief. Existing preview and confirmation
  paths remain the only action routes.
- Shared navigation readability, Settings/browser behavior and the project-owned six-frame
  `jarvis.ico` tray image are included. Tray status text and missing-asset fallback remain.
- `_gmail_mutations_enabled` and `_calendar_mutations_enabled` have no enabling assignment in
  installed source. No real Gmail or Calendar content was accessed in installation smoke.

The earlier handoff `50_HANDOFF/HANDOFF_20261111_daily_brief_d93.md` lists the two consulted
official Gmail and Calendar API URLs and the native bounded-read patterns adopted. No OpenClaw,
third-party code or new dependency was installed.

## Focused gate and review

- Combined development gate: 27 modules, 220 tests, all passed at its checkpoint.
- Exact final clean staged install gate: 39 modules, 309 tests, 1 existing platform skip, no
  failures. Output: `C:\Jarvis\scratch\u4-v1.1.18-20261111-210549\focused_tests.txt`.
- Host-only real installer dry-run fixture: 1 test passed from the exact AITOOLS candidate. It
  intentionally skips on a C: staging copy, so it was run separately. Log:
  `70_LOGS/d93_host_real_dryrun_fe30a54.txt`.
- Installed-source smoke using fake data: 6 modules, 23 tests, all passed, covering the Brief,
  Situation browser, palette, providers/Settings, connectors and tray. Log:
  `70_LOGS/d93_installed_smoke.txt`.
- Registry test: 13 passed; runtime core: 3 passed; dashboard service: 19 passed. The registry
  test, runtime core and dashboard modules were also in the 39-module staged gate.
- Installed JavaScript syntax passed for `chat.js`, `palette.js`, `useful-now.js`; installed
  PowerShell parser passed for installer, installer library, deploy library and tray scripts.
- One read-only Luna reviewer found a medium Gmail account-priority issue and a medium test
  assumption that PowerShell 7 was mandatory. Both were fixed and focused-tested. Follow-up
  reviews of the parser and seven updated registry pins found no remaining critical/high issue.

The first v1.1.18 promotion exposed stale committed service-tree pins. Its dashboard was held;
the installer reported unhealthy, and the verified rollback restored v1.1.17/schema 40. The
failed release was archived at `C:\Jarvis\scratch\d93-failed-release-a5c483a`. The project
`repin_services.py --write` changed only seven registry SHA-256 values; its subsequent preview
reported every service pin current. The second installation used the new exact candidate above.

## Install and recovery evidence

- Real installer dry run: passed, plan ID `5eb9071bb99dcec2d26bd0da`, log
  `70_LOGS/d93_installer_dryrun_fe30a54.txt`.
- Apply: `INSTALLED: YES`, `STARTED: YES`, `HEALTHY: YES`; log
  `70_LOGS/d93_installer_apply_fe30a54.txt` and
  `C:\Jarvis\logs\install_20261111-211058.txt`. Exit code **4** records pending workflow
  acceptance, not a health or focused-test failure.
- `C:\Jarvis\releases\v1.1.18\RELEASE.json` records candidate SHA, D92 Full, D93 authorization,
  `qualified: false`, `PENDING_2026-11-12_D93`, and the exact unqualified label. Package
  manifest verification returned `VERIFIED`; current release is v1.1.18 and previous is v1.1.17.
- Live database `C:\Jarvis\home\data\jarvis.db`: schema **41**, `PRAGMA integrity_check=ok`.
  Migration from a copy of installed schema 40 to candidate schema 41 passed before install.
- Installer preinstall backup: `C:\Jarvis\backups\jarvis_20261111-210549_pre-v1.1.18.db`,
  8,740,864 bytes, schema 40, integrity `ok`. Manager snapshot:
  `C:\Jarvis\backups\jarvis_20261111-210549_pre-v1.1.18.db.manager.zip`, 1,389,900 bytes;
  `manager-recovery.py unpack` returned `UNPACKED ok 40` in
  `C:\Jarvis\scratch\d93-manager-verify-final`. The earlier manual verified backup and manager
  snapshot at `jarvis_20261111-200943_pre-v1.1.18.db*` are also retained.
- Immediate rollback target: v1.1.17, commit
  `c6114b71269486f60ae93b4e93be423f7dbda8b3`. Exact rollback command:

  ```powershell
  powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\rollback-jarvis.ps1 -ExpectedCurrent v1.1.18 -ExpectedTarget v1.1.17
  ```

- Dashboard `http://127.0.0.1:8765/` and `/useful-now.js` returned HTTP 200. Tray-status was
  green with dashboard running; `jarvis doctor` reported `Result: nothing wrong`. Tray process
  started from current release, and the packaged 13,799-byte `jarvis.ico` has 16, 24, 32, 48,
  64 and 256 pixel frames. Before/after navigation screenshots are
  `70_LOGS/d93_nav_before.png` and `70_LOGS/d93_nav_after.png`.

## Deferred qualification and acceptance

Run the uninterrupted Full suite on the morning of 2026-11-12 against the exact installed source:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File C:\Jarvis\releases\v1.1.18\30_SCRIPTS\run-test-suite.ps1 -Log 70_LOGS\d93_full_v118_20261112.txt -CopyName d93-v118-full
```

Preserve its complete log and exit status. Any source-code change creates a new candidate. Real
Google consent and real-account acceptance remain pending; they were not exercised tonight.
If Full fails or a critical/high defect, integrity problem, credential exposure, broken recovery
path or unhealthy installation appears, follow the verified rollback path above.

**One next CJ action:** on 2026-11-12 run the exact Full-suite command above and send back its
complete log and exit status.

## Exact candidate changes

Relative to audit commit `81f7218`, the installed candidate changed:

`10_DOCS/D93_SCOPED_FULL_DEFERRAL.md`;
`20_SRC/jarvis_engine/{chat.py,command_palette.py,daily_brief.py,gmail_workflows.py,notifications.py,personal_tasks.py,registry.json}`;
`20_SRC/jarvis_gui/{runtime.py,server.py}`;
`20_SRC/jarvis_gui/static/{app.css,chat.js,palette.js,shell.css,theme.css,useful-now.js}`;
`20_SRC/jarvis_tray/jarvis-tray.ps1`;
`30_SCRIPTS/{install-jarvis.ps1,jarvis-deploy-lib.ps1,jarvis-install-lib.ps1,jarvis_release.py}`;
`40_TESTS/{test_calendar_connector.py,test_chat_gmail.py,test_expedited_local_install.py,test_gmail_production.py,test_gmail_triage.py,test_install_scripts.ps1,test_notifications.py,test_palette_browser.py,test_providers_gui.py,test_situation_browser.py,test_tray_scripts.ps1,test_unittest_summary_ps.py,test_useful_now.py}`;
`50_HANDOFF/HANDOFF_20261111_daily_brief_d93.md`; and `RESUME.md`.
