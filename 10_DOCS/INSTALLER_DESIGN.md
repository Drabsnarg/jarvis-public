# Installer and dashboard service design (A107 part B, v1.0.3)

Decision: D37 (CJ, 2026-10-27) in `OPENJARVIS_PARITY_MAP.md`. It replaces D17's "dev-run only" for the dashboard.

## 1. Principles

- **The engine runs on its own.** The dashboard is never required for anything:
  - The self-check, the watchdog heartbeat, alerts, backups and every other helper work the same with the dashboard stopped, failed or never installed.
  - A failed dashboard raises a **WARN**, never a CRITICAL, and it never withholds the heartbeat.
- **Nothing new is privileged.** No admin rights, no service account, no firewall rule, no remote access.
- **The installer reuses, never re-implements:**
  - deploy: `jarvis-deploy-lib.ps1` `Invoke-JarvisDeploy`, unchanged, including its audit gate (`jarvis_release.py qualify`), its D4 release tests, its database backup and its rollback;
  - the task: `jarvis-task-lib.ps1`.
  - `jarvis_release.py` and the gate logic are not changed.

## 2. The dashboard as a supervised service

**Registry entry** `dashboard` (pinned like every service; re-pinned in `registry.json`):

```
module   jarvis_services.dashboard   args --port 8765 --root T:\010_AITOOLS
packages jarvis_engine, jarvis_gui, jarvis_services
parent   jarvis    restart always    max_restarts 5 / 3600 s    autostart true
optional true      fs_write []       data_class sensitive    cap_per_day 0
```

- **New registry key `optional`** (default false). For an optional service, the alert after too many restarts is a WARN, not a CRITICAL. The suggested-fix task is still written.
- **The service** (`20_SRC/jarvis_services/dashboard.py`):
  - It runs the existing `jarvis_gui` server on **127.0.0.1:8765** (the `gui_url` that alert emails already link to), with the same per-start token, Host and Origin checks, CSP and routes.
  - It connects the network view to its own `--home`. It stops when the core closes its stdin, like every service.
- **Health:**
  1. The process is watched like every helper: an exit leads to a restart with backoff and one WARN `service_restarted`. More than 5 exits in an hour marks it failed, with a WARN `max_restarts` and a suggested fix.
  2. On top of that, the service checks itself every 15 s with one loopback request (`GET /healthz` on 127.0.0.1, its own port). Only when that answers 200 does it write `engine_state` `dashboard:beat`.
  3. The core (`jarvis_engine/dashboard.py`, called each tick) ends a dashboard that has run for more than 90 s with no beat for 90 s. The supervisor then restarts it as after a crash, so a hung server gets the same restarts, limit and alerts.
- **Busy port.** Another program on 8765 means the service logs `refuse` / `port_busy` and exits 3. The supervisor restarts it with backoff. After 5 tries in an hour it is failed with a WARN and stays down until CJ resumes it. The engine is unaffected.
- **AITOOLS unplugged.** The service starts and serves. The page says "The AITOOLS drive is not mounted here. Nothing was read." It reads T: only, as before (the containment guard); it never writes there.
- **Deployed layout.** About Confirm/Edit stays refused: `about.writable()` needs the development checkout (`JARVIS-ENGINE` with `.git`). A release folder never qualifies.
- **The terminal button** still opens an empty shell on CJ's click (D17). Known limit: the shell sits in the dashboard's Job Object (kill-on-close, no breakaway, kept for safety), so it **closes when the dashboard is stopped or restarted**.
- **Closing the browser window changes nothing.** The service runs on.
- **Pause:**
  - "Stop/Start dashboard" is the core's existing per-service pause and resume (`pause --service dashboard`). It is durable across restarts.
  - "Pause Jarvis" (the global kill switch) stops every helper, the dashboard included. "Resume Jarvis" brings it back.
  - A resume of the dashboard while all of Jarvis is paused is refused, as for any node.
- **Dev run.** `run-gui-alpha.ps1` still works, on another port, while the deployed service holds 8765.

## 3. Tray icon

- **Script:** `20_SRC/jarvis_tray/jarvis-tray.ps1`, together with `jarvis-tray-lib.ps1`.
- **Why `20_SRC`:**
  - It must start at logon from `C:\Jarvis\current` even when AITOOLS is unplugged, so it ships in the release.
  - The release MANIFEST (`jarvis_release.py verify`) covers only `20_SRC` and `40_TESTS`, so the tray is integrity-checked with the engine.
- **How it runs:**
  - Windows PowerShell 5.1, `-STA`, as CJ (normal user, no admin), started at logon by a Startup-folder shortcut `Jarvis tray.lnk`.
  - One instance only (a named mutex).
- **Menu:**
  - Open dashboard
  - Stop dashboard / Start dashboard: the label follows the dashboard's state; it uses `pause|resume --service dashboard`.
  - Pause Jarvis / Resume Jarvis: the kill switch; a Yes/No confirmation first.
  - Quit tray: closes only the tray.
  - There is **no** "kill engine" item.
- **Colour:**
  - Every 15 s it runs the release's read-only `run_jarvis.py --home C:\Jarvis\home tray-status`, with no window.
  - green: the core is running and its fresh health check passed;
  - amber: health not confirmed, Jarvis paused, or the network stuck;
  - red: the core is not running, or the last check found a problem;
  - grey: the status could not be read.
- **Every CLI call is bounded (A107-C02):**
  - One 30 s deadline covers the child process and both of its output pipes.
  - stdout and stderr are read at the same time, so a full pipe cannot stall the child.
  - The tray waits in steps of at most 50 ms and lets Windows handle its icon and menu between them (`DoEvents`).
  - Past the deadline the child is killed and reaped, and the dot goes grey.
  - One call at a time: a refresh or click that arrives during a call is skipped ("Jarvis is busy; try again in a moment.").
- **Testable:** every action goes through injected script blocks (run CLI, open URL, confirm), so tests drive the menu logic with recorders and never show an icon.

## 4. Shortcut "Jarvis"

- A Start-menu shortcut and a Desktop shortcut named "Jarvis".
- **Target:**
  - `msedge.exe --app=http://127.0.0.1:8765/` (Edge app mode, its own window), when the installer finds Edge.
  - Otherwise an Internet shortcut (`Jarvis.url`) to the same address, which opens the default browser.
- The tray's "Open dashboard" makes the same choice at click time.

## 4b. The `jarvis` command (UI round, 2026-10-28)

- `C:\Jarvis\bin\jarvis.cmd`, two lines: `@echo off`, then `"<python.exe>" -I -B "C:\Jarvis\current\20_SRC\jarvis_engine\run_jarvis.py" --home "C:\Jarvis\home" %*`. It follows `current`, so an upgrade or rollback needs no change to it.
- `C:\Jarvis\bin` is added once to CJ's **user** PATH (HKCU `Environment`, read and written raw so `%VARS%` in it survive; Windows is told with WM_SETTINGCHANGE, so new windows see it). No admin rights, no machine PATH. A109: `jarvis` then works only in a NEW PowerShell window, or Windows Terminal closed completely and opened again (a new tab in a Terminal that was already open keeps the old PATH).
- Install and repair write it when missing; uninstall removes it only if it is the installer's (it runs `run_jarvis.py` with `--home`) and takes only that one entry off the PATH.
- Why: CJ's shortcut `R` collided with PowerShell's built-in alias `R` (Invoke-History).

## 5. Unified installer `30_SCRIPTS/install-jarvis.ps1`

- **Dry run by default:** it prints the full plan and changes nothing (no log file either). `-Apply` performs it.
- **Modes:**
  - `-Tag vX.Y.Z` (install or upgrade)
  - `-Repair`
  - `-Uninstall`

**Preflight** (every mode; each line shows OK, WARN or STOP):
- Windows.
- Windows PowerShell 5.1, and PowerShell 7 (`pwsh`, WARN only if missing).
- Python 3.12 (`python.exe`, next to `pythonw.exe`).
- The repo on the drive labelled exactly AITOOLS.
- The root `C:\Jarvis` passes the release tool's containment guard.
- The tag qualifies (`jarvis_release.py qualify --remote-check`, read-only). Install and upgrade only.

**State detected:**
- the tag `C:\Jarvis\current` points at (`jarvis_release.py current`);
- the JarvisEngine task (present or absent);
- the tray item and the shortcuts.
- A current release with an older tag is an **upgrade** (v1.0.2 → v1.0.3). The same tag means already installed: run `-Repair`. No release means a fresh install.

**Install / upgrade steps** (`-Apply`):
1. Deploy with `Invoke-JarvisDeploy` (stage, D4 tests, promote, stop the task, back up the database, switch, start, wait). A failed start rolls back exactly as deploy does.
2. Fresh install only: register JarvisEngine with `Install-JarvisTask`, then start it and wait for `core_start` from that tag.
3. Create the tray Startup item and the shortcuts.
4. Start the tray now.
5. Wait for health: `tray-status` reports green, and the dashboard is running with a fresh beat, up to `-HealthTimeout` (default 420 s: the first self-check can take up to 5 minutes).

**Report:** `INSTALLED`, `STARTED` and `HEALTHY`, each YES/NO with the reason. A HEALTHY NO does not undo the install: the doctor says why. From v1.1.8 it exits 3, so a caller cannot read it as success. Exit codes: 0 done and healthy, 1 refused or failed, 2 stopped by a check, 3 installed but not healthy.

**Repair:** without redeploying, it re-creates whatever is missing (task, tray item, shortcuts), starts what is not running, and checks health.

**Uninstall:**
- It stops and removes the JarvisEngine task, removes the tray Startup item and both shortcuts, and stops the tray.
- It **never** deletes `C:\Jarvis` (data, releases, logs), `C:\JarvisBackup` or any Credential Manager entry, and it says exactly what it left.

**Log:** `C:\Jarvis\logs\install_<yyyyMMdd-HHmmss>.txt` (made through the guarded mkdir), only with `-Apply`.

**Upgrade safety:**
- The database and the release history are kept. Deploy backs up the database first (D7). Old releases are never removed.
- **Migration 12** (A107-02b) rebuilds one table. If the upgrade must roll back to v1.0.2, the existing R3 path restores the pre-deploy database backup, because v1.0.2 refuses a newer database.

**Testability:** every effect (deploy, register, unregister, shortcut, startup item, tray start or stop, health wait) is an injected script block. Tests run apply, repair and uninstall on throwaway `jx-*` roots with recorders, in both shells.

## 6. What is NOT built

- No remote access: the dashboard listens on 127.0.0.1 only, and nothing is reachable from the phone or the network.
- No auto-update: CJ runs the installer for each release after Codex says READY.
- No admin anything: no elevation, no Windows service, no machine-wide install, no firewall change, no certificate-store change.
- No new launcher: the tray only calls Jarvis's own CLI and opens the browser; the dashboard's one terminal button is unchanged (D17, D21).

## 7. The downloadable bootstrap (D43, UI round)

- **One file to download:** `30_SCRIPTS/Install-Jarvis.cmd`. It is a short cmd header plus an exact
  copy of `30_SCRIPTS/bootstrap-jarvis.ps1` after a marker line (`build_install_cmd.py` writes it;
  `test_bootstrap.py` checks the copy). The header writes the PowerShell part to one new file in
  `%TEMP%`, runs it with Windows PowerShell (all arguments passed on), deletes it and returns its
  exit code. No compiled code and no build tools; the two pieces could later be wrapped as an .exe.
- **Flow:** shows what it found and the plan; `-WhatIf` stops there (no question, no change).
  Otherwise it asks about PowerShell 7 and Ollama one at a time (only when missing), then
  "Proceed? [y/N]". Then: winget installs of what is missing (`--scope user`), a PATH refresh, the
  clone of `https://github.com/Drabsnarg/Jarvis.git` into `C:\Jarvis\source` (or a fetch of that
  clone), a check that its origin is exactly that repo, the newest tag the clone's
  `jarvis_release.py qualify --remote-check` accepts (or `-Tag`, which must qualify), a detached
  checkout of that tag, and the TAG's own `install-jarvis.ps1 -Tag <tag> -Apply`, which qualifies
  again and deploys with the release's own tests. `-Mode Repair` / `-Mode Uninstall` run the clone's
  installer with `-Repair` / `-Uninstall`.
- **Secrets:** none. A private repo's sign-in is Git Credential Manager's own window; the script
  never asks for, stores, or passes a password or token, and uses only the plain https address.
- **The installer's drive check** (D43): the repo may be on the AITOOLS drive, or be exactly
  `<Root>\source`, a plain folder (no link), whose origin is Drabsnarg/Jarvis on GitHub
  (`Test-JarvisVerifiedClone`). The release is still built from the qualified tag, never the
  working tree, and the engine still only reads T:.
- **Never deleted:** `C:\Jarvis` (data, releases, logs, the clone), `C:\JarvisBackup`, saved secrets.
- **UNVERIFIED until a real fresh PC:** winget's per-user installs (Git and PowerShell 7 may need a
  machine-wide install and an admin prompt); the GCM sign-in window for a private repo; the deploy's
  D4 tests on a PC without the AITOOLS drive (some tests expect it).
