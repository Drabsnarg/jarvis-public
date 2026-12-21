"""Roadmap 1-6: read-only installed-state report, clone-safe. Run only with CJ's authorization.

Same checks as the script printed in 10_DOCS/INSTALLED_STATE_CHECKS_1-6.md. Only REPO differs: it comes
from this file's own location, so a fresh tools clone uses its own release tool and never imports from
the T: checkout (P-03 section 2).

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
REPO = Path(__file__).resolve().parents[1]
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
