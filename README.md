# Jarvis

[![tests](https://github.com/Drabsnarg/jarvis-public/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/Drabsnarg/jarvis-public/actions/workflows/tests.yml)

Jarvis is a self-hosted personal AI assistant for Windows, built in the open by
CJ Dreher ([Drabsnarg](https://drabsnarg.com)). It runs on your own PC as a set of
supervised local services with a web dashboard, and it is built so you can see and
control everything it does.

- **Rule-based routing.** Every model call goes through one wrapper. Before
  anything leaves the machine it checks the content's data class (public,
  sensitive or private research), the provider chain set for that role, the pause
  switch, usage caps and a $0 spend policy.
- **More than one brain.** Claude runs through the `claude -p` command line on a
  Claude subscription with every tool switched off. Local models run through
  Ollama, and you can add other providers yourself. API keys live in Windows
  Credential Manager, never in files.
- **Approvals before actions.** Sending mail, moving it and similar actions wait
  for your approval in the local dashboard unless you turn on a specific freedom.
- **A trail you can read.** What Jarvis did goes to an append-only action log in
  SQLite, separate from the log of model calls.
- **Optional pieces.** Gmail and Google Calendar connectors, mail rules and a
  morning summary, a phone view over Tailscale, and opt-in push-to-talk voice.

Jarvis is a personal project with one user so far. It targets Windows 11 and is
not packaged for general installation yet.

## How it is built

Development follows a two-agent workflow. Claude Code is the builder: it writes
code and tests and leaves a handoff in `50_HANDOFF`. Codex is the auditor: it
reviews from those files and writes findings to `60_AUDIT`. Releases go out only
after the audit is clear and the full test suite passes. `CLAUDE.md` and
`AGENTS.md` hold the rules each agent follows, and `RESUME.md` is the running
decision register.

## Status

The latest installed release is **v1.1.42** (2026-12-15). See
[RESUME.md](RESUME.md) for the current state and next step, and
[10_DOCS/RELEASES.md](10_DOCS/RELEASES.md) for release history and evidence.

The rest of this file is the developer overview.

## Capabilities and boundaries

| State | What exists |
|---|---|
| Implemented in the manager release | Holosphere and double-click workspaces; project Board/document views; Chat; agent and fixed-worker consoles; local approvals, settings and health; versioned instructions; bounded serial AI-draft delegation; recoverable lifecycle controls; memory staging/retrieval and quarantined text skills |
| Operational infrastructure | Registered/pinned supervised services; durable schedules, pause/resume and safe job checkpoints; notification/quiet-hour controls; guarded SQLite; encrypted backups and matched DB/file recovery |
| Private access | Separate loopback backend behind Tailscale Serve HTTPS, independent passphrase/session and restricted remote writes; release evidence records it enabled on the host |
| Available but configuration-dependent | AI providers/local Ollama, credential-backed notifications and offsite backup destinations; shipped defaults do not prove current account/model/channel setup |
| Setup or acceptance required | Gmail and Calendar show Setup Required; Calendar and Drive report `consent_required`. Local Context and File Inbox have no configured roots. Automation recipes are present and disabled by default. Opt-in push-to-talk and a one-frame camera UI are implemented; voice and camera hardware acceptance is pending. |
| Future or prototype only | General autonomous project execution, parallel/general tool delegation, project-private Chat/settings, business/revenue automation, unattended webcam capture, Alexa/SMS/calls and weight training |

Remote authority permits authenticated views, Chat send/cancel, sphere layout and
monitor preferences. Approvals, agent/task confirmation, grants, settings,
credentials, shell launch and other administration require the local GUI. AI
traffic still follows existing data-class, grant, provider and spending policy;
Chat availability does not imply a configured model or authorize free-cloud use
of private data. Instruction editing is text versioning, not model training.

Qualification verified the current local connector/setup states only. It did not
perform Gmail mutations, access Calendar or Drive, or use microphone/camera
hardware. See the linked audit for exact states and evidence.

## Architecture and repository

The core owns the supervisor, scheduler and bounded workers. Registered service
programs run through the fixed launcher; the dashboard owns local HTTP and its
optional private listener. Both GUI listeners share `RuntimeView` and the guarded
SQLite store. The watcher and Board read AITOOLS projects without writing them.
Model/provider transports are wired at the production composition point, with
calls off the core tick. The [engineering guide](10_DOCS/ENGINEERING_GUIDE.md) maps
these relationships to code and explains configuration and operational limits.

| Location | Purpose |
|---|---|
| `README.md` | Current entry point and navigation |
| [RESUME.md](RESUME.md) | Decision register, development state and next actions; dated older entries may be superseded |
| [10_DOCS](10_DOCS/ENGINEERING_GUIDE.md#documentation-map) | Architecture, operations, security, designs and release reference |
| `20_SRC/jarvis_engine`, `jarvis_services`, `jarvis_gui`, `jarvis_tray` | Runtime, supervised services, web GUI and Windows tray |
| `20_SRC/core`, `20_SRC/skills`, `20_SRC/main.py` | Retained legacy prototype; not the deployed manager entry point |
| [30_SCRIPTS](30_SCRIPTS/README.md) | Supported development, qualification, credential and install/recovery tools |
| `40_TESTS` | Python/browser/PowerShell regressions and isolated fixtures |
| `50_HANDOFF`, `60_AUDIT`, `70_LOGS` | Dated builder handoffs, audit evidence and supporting test/diagnostic output |

## Develop and test

Use **Windows 11, Python 3.12, Git and Windows PowerShell 5.1**. PowerShell 7
is also exercised by applicable script tests; Edge is needed for browser checks.
The manager uses the standard library and vendored browser assets. Root
`requirements.txt` belongs to the legacy audio/tracker prototype; do not install
it as the manager's dependency set. The optional dev-venv helper has its own
pinned requirements. Ollama/Claude and external accounts are optional and must
remain unconfigured unless separately authorized.

From this repository, a disconnected development GUI can be started on a spare
port, without opening a browser:

```powershell
# Use a fresh shell with JARVIS_HOME unset; never connect a dev server to production data.
powershell -NoProfile -ExecutionPolicy Bypass -File .\30_SCRIPTS\run-gui-alpha.ps1 -Port 8875 -NoBrowser
```

Open `http://127.0.0.1:8875/`; stop with Ctrl+C. This view does not start the core.
The core intentionally refuses to run from a development checkout; there is no
general `pip install`/build-server step. Existing release tools package Git tags
and verify manifests and service hashes.

```powershell
# Focus a directly affected module; select modules from the active release-class policy.
python -B -m unittest discover -s 40_TESTS -p test_<component>.py -v
# Full gate: committed HEAD in a guarded disposable C: clone, with synthetic runtime data.
powershell -NoProfile -ExecutionPolicy Bypass -File .\30_SCRIPTS\run-test-suite.ps1 -Log 70_LOGS\full_<commit>.txt -CopyName full-<commit>
```

The full runner requires an ordinary C: TEMP outside the installation and authority
to use disposable C: fixtures. It refuses other fixture locations; never weaken
the guard to run on T:. Do not run unrestricted checkout discovery casually: one
test intentionally inspects the real host installer in dry-run mode. See the
[testing and release workflow](10_DOCS/ENGINEERING_GUIDE.md#testing-and-release-workflow).

## Access, credentials and operations

The normal installed GUI is `http://127.0.0.1:8765/`. The private backend is
`127.0.0.1:8766`; authorized remote devices use the exact HTTPS origin above,
including **9443**. Neither backend is a LAN listener. JARVIS configures no
Tailscale mapping, ACL, firewall or certificate itself. Never target administrative
port 8765 with Serve and never use Funnel. Preserve unrelated 443/8443 mappings.

Provider/alert/backup secrets use Windows Credential Manager through supported
tools. The private passphrase is stored as a salted scrypt verifier; sessions are
volatile, expiring and revocable. No live secret belongs in Git, `.env`, logs or
examples. The retained `.env.example` is a legacy artifact, not manager setup.
See [configuration and security](10_DOCS/ENGINEERING_GUIDE.md#configuration-and-security).

Release class sets the qualification breadth; Full requires complete-suite and
applicable independent review. Installer preflight, matched backup, health and
rollback checks remain mandatory for every installation. Existing tags are
immutable. See the dated current release evidence and [risk-based expedited
policy](10_DOCS/EXPEDITED_LOCAL_RELEASE_POLICY.md) before release operations;
historical runbooks do not describe the current host.

For installation, backup, recovery, rollback and common failures, start with
[operations and diagnostics](10_DOCS/ENGINEERING_GUIDE.md#operations-and-diagnostics).
For history, use [releases](10_DOCS/RELEASES.md), the
[private-access contract](10_DOCS/PRIVATE_ACCESS_QUALIFICATION.md),
[Holosphere/Monitor reference](10_DOCS/HOLOSPHERE_SYSTEM_MONITOR.md) and
[v1.1.17 qualification audit](60_AUDIT/AUDIT_20261110_bcd_expedited_qualification.md).

## Contributing

Issues and pull requests are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) first.

## License

Jarvis is released under the [MIT License](LICENSE).

It includes third-party code under its own licenses:

| Component | License | Where |
|---|---|---|
| psutil 7.2.2 | BSD 3-Clause | `20_SRC/psutil`, license in `20_SRC/psutil-7.2.2.dist-info/LICENSE` |
| three.js | MIT | `20_SRC/jarvis_gui/static/vendor`, license in `three.LICENSE.txt` |
| Inter, Manrope, IBM Plex Mono, Big Shoulders Display and Big Shoulders Stencil Display fonts | SIL Open Font License 1.1 | `20_SRC/jarvis_gui/static/fonts`, one `*-OFL.txt` per font |
