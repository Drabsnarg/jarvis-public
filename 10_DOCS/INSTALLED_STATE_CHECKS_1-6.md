# Installed-state read, roadmap item 1-6

**RUN ONCE on 2026-11-04 with CJ's authorization. Results: `50_HANDOFF/HANDOFF_20261104_installed_state_1-6.md`. Any further run needs CJ's authorization again.**

Written 2026-11-04 by Claude Code (builder), docs-only. The text below is unchanged from what was authorized, so it still describes the read as a future step.

## Purpose

Read the installed state before the v1.1.7 release decision. It gives the material state for the release checklist, the target facts for `10_DOCS/RECOVERY_PLAYBOOK_P03_ROLLBACK_v116.md`, and the settings Session B section 9 could not read.

## Boundaries

**This read changes nothing.** It does not:

- start, stop or restart anything, including Ollama;
- run installer Apply, change a setting or write inside `C:\Jarvis`;
- read a credential, key, passphrase, cookie or token;
- read agent, account or chat content, or `action_log` beyond the `core_start` detail.

**Two honest limits:**

- The database is opened with `mode=ro`, so no data can change. SQLite may still map the `-shm` file that the running engine already uses.
- `integrity_check` takes a read lock while it runs. It does not block the engine's writes in WAL mode.

Do not use `jarvis doctor` or `status` for this read. They open the DB through the engine's normal store, which is not the same as a read-only connection.

## How to run it, once CJ authorizes

1. Save the script below as `70_LOGS\installed_state_1-6.py`. Use `70_LOGS` because `30_SCRIPTS` must not change while the v1.1.7 candidate is open.
2. Read it through once.
3. From `T:\010_AITOOLS\JARVIS-ENGINE`, run:

```powershell
python -I -B 70_LOGS\installed_state_1-6.py > 70_LOGS\installed_state_1-6.txt 2>&1
```

4. Compare the output with the table below and record the result in a dated `60_AUDIT` or `50_HANDOFF` note.

## Checks and expected results

**PASS or STOP** rows have a known right answer. **RECORD** rows have none; the value itself is the result. A STOP means report to CJ and change nothing.

| # | Check | Key in output | Expected | On anything else |
|---|---|---|---|---|
| 1 | Current release | `current_tag` | `v1.1.6` | STOP |
| 2 | Release identity | `release_json` | tag `v1.1.6`, commit `4e1a2d78e8c6036f81fb8ac24373e1ca76f34cf5`, audited `f7c96bd8a555ead28238f2b2aa0e7fe6aef01325`, tests 1443 | STOP |
| 3 | Installed manifest | `manifest_problems` | empty list | STOP |
| 4 | Manifest hash | `manifest_sha256` | `3dbaff735ab27056523f779504934e849464afa8e6c1f83d23428f3b4f413e0f` | STOP. The expected value was computed from git, so explain the difference before relying on either. |
| 5 | Service pins | `pins` | 7 entries, all true | STOP |
| 6 | Schema version | `schema_version` | 22 | STOP |
| 7 | DB integrity | `integrity_check` | `ok` | STOP |
| 8 | Running version | `latest_core_start` | contains `release=v1.1.6` | STOP |
| 9 | Engine task | `task_status` | `JarvisEngine` present and running | STOP |
| 10 | Local health | `healthz` | 200 | STOP |
| 11 | Restore marker | `restore_marker_present` | false | STOP |
| 12 | Rollback target today | `previous` | `v1.1.5` | RECORD. After v1.1.7 installs it must be `v1.1.6`. |
| 13 | Retained v1.1.5 | `previous_manifest_problems` | empty list | RECORD |
| 14 | Local switch | `local_switch` | Unknown | RECORD. `on`, `off` or absent. Absent means off. |
| 15 | Brain settings | `brain_settings` | Unknown | RECORD |
| 16 | Provider and lane settings | `providers`, `lanes` | Provider `enabled` values equal the shipped config; Claude and free cloud off unless a stored setting says otherwise | RECORD |
| 17 | Installed models | `ollama` | Unknown | RECORD |

### Notes on the RECORD rows

- **Local model.** The shipped config names `llama3.1:8b` (`default_config.json:12`). D71 and D86 name `qwen3:8b`, but that is not built. Either result is a finding to record, not a failure.
- **Model digest.** The repository has no pinned digest for any model, so there is nothing to compare with. This read records the first baseline for `qwen3:8b`, if installed.
- **Ollama not answering.** Record `not answering`. Do not start it.
- **Settings source.** The engine reads the shipped `default_config.json` from the release (`config.py:401-402`, `cli.py:95`), so no separate installed `config.json` is expected, despite the wording in Session B line 453. Stored choices live in `engine_state`.
- **F-1 and F-2.** These apply only before a cloud lane is enabled, and v1.1.7 enables none, so they are not a v1.1.7 gate. Rows 14 to 16 are still reported, because they are part of the release's material state.

## Read-only script

```python
"""Roadmap 1-6: read-only installed-state report. Run only with CJ's authorization.

Starts, stops and writes nothing under C:\\Jarvis. Prints labels and settings only; reads no
credentials and no agent, account or chat content.
"""
import hashlib
import importlib.util
import json
import sqlite3
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(r"C:\Jarvis")
REPO = Path(r"T:\010_AITOOLS\JARVIS-ENGINE")
CODE = ROOT / "current" / "20_SRC"
sys.path.insert(0, str(CODE))
from jarvis_engine import core, registry  # noqa: E402

spec = importlib.util.spec_from_file_location("audit_release", REPO / "30_SCRIPTS" / "jarvis_release.py")
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)
out = {}


def get(url):
    try:
        with urllib.request.urlopen(url, timeout=5) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as ex:
        return ex.code, b""
    except OSError:
        return None, b""


# Release identity, manifest and pins
out["current_tag"] = release.current_tag(str(ROOT))
facts = json.loads((ROOT / "current" / "RELEASE.json").read_text(encoding="utf-8"))
out["release_json"] = {k: facts.get(k) for k in ("tag", "commit", "audited", "tests")}
out["manifest_problems"] = release.verify(str(ROOT / "current"))
out["manifest_sha256"] = hashlib.sha256((ROOT / "current" / "MANIFEST.json").read_bytes()).hexdigest()
reg = registry.load(str(CODE / "jarvis_engine" / "registry.json"), code_root=str(CODE),
                    job_functions=tuple(core.JOB_FUNCTIONS))
out["pins"] = {e.name: bool(registry.program_ok(reg, e)) for e in reg.services()}

# Database, read-only
uri = (ROOT / "home" / "data" / "jarvis.db").as_uri() + "?mode=ro"
conn = sqlite3.connect(uri, uri=True)
try:
    out["integrity_check"] = conn.execute("PRAGMA integrity_check").fetchone()[0]
    out["schema_version"] = conn.execute("SELECT MAX(version) FROM schema_version").fetchone()[0]
    row = conn.execute("SELECT ts, detail FROM action_log WHERE kind = 'core_start' "
                       "ORDER BY id DESC LIMIT 1").fetchone()
    out["latest_core_start"] = list(row) if row else None
    row = conn.execute("SELECT value FROM engine_state WHERE key = 'local:switch'").fetchone()
    out["local_switch"] = row[0] if row else None
    rows = conn.execute("SELECT key, value FROM engine_state WHERE key LIKE 'brain:mode%' OR key IN "
                        "('brain:local_model', 'brain:routine_model', 'brain:claude_cap', 'brain:keep_alive') "
                        "ORDER BY key").fetchall()
    out["brain_settings"] = dict(rows)
finally:
    conn.close()

# Running state
out["restore_marker_present"] = (ROOT / "home" / "manager-restore.json").exists()
task = subprocess.run(["schtasks", "/Query", "/TN", "JarvisEngine", "/FO", "LIST"], capture_output=True, text=True)
out["task_status"] = [ln.strip() for ln in task.stdout.splitlines() if ln.startswith(("TaskName", "Status"))]
out["healthz"] = get("http://127.0.0.1:8765/healthz")[0]

# Rollback target
try:
    out["previous"] = release.previous(str(ROOT))
    out["previous_manifest_problems"] = release.verify(str(ROOT / "releases" / out["previous"]))
except release.Refused as ex:
    out["previous"] = "REFUSED: %s" % ex

# Settings shipped with the installed release; notes are left out
config = json.loads((CODE / "jarvis_engine" / "default_config.json").read_text(encoding="utf-8-sig"))
out["providers"] = {k: {f: v.get(f) for f in ("kind", "model", "enabled", "cap_per_day")}
                    for k, v in config.get("providers", {}).items()}
out["lanes"] = {k: {f: v.get(f) for f in ("data_class", "chain", "enabled", "cap_per_day")}
                for k, v in config.get("lanes", {}).items()}

# Ollama: loopback, read-only list. It is never started from here.
status, body = get("http://127.0.0.1:11434/api/tags")
if status == 200:
    out["ollama"] = [{"name": m.get("name"), "digest": m.get("digest")} for m in json.loads(body).get("models", [])]
else:
    out["ollama"] = "not answering (status %s)" % status

print(json.dumps(out, indent=1, sort_keys=True))
```

## What this read does not settle

- Whether a backup can actually be restored, and whether the recovery key is available. Those belong to step 7 of the governing release sequence in `10_DOCS/RELEASE_PLAN_20261102_maintenance.md`.
- The installer's own preflight, which is the host dry run in step 6.
- Private access and Serve state. They are outside CJ's list for this read, and v1.1.7 does not change them.
