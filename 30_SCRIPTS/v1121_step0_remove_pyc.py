"""v1.1.21 step 0 (CJ pre-authorized 2026-11-17): remove EXACTLY the 20 .pyc files the builder's planner capture
wrote into C:\\Jarvis\\current\\20_SRC\\jarvis_engine\\__pycache__ at 05:36-05:37 EST. Nothing else.
Each file must be: in the expected list, a regular file (no reparse point), not in MANIFEST.json, and
dated 2026-11-17 05:36-05:37 local. Any mismatch -> stop before deleting anything. Run with python -B -I."""
import datetime as dt
import json
import os
import sys

ROOT = r"C:\Jarvis\current"
PC = os.path.join(ROOT, "20_SRC", "jarvis_engine", "__pycache__")
NAMES = ["__init__", "agents", "availability", "config", "control", "dataroot", "db", "grants", "home_time",
         "job_checkpoint", "lanes", "mail_watch", "notifications", "ollama", "openai_compat", "outbound", "pause",
         "planner", "secretscan", "task_record"]
EXPECTED = sorted(n + ".cpython-312.pyc" for n in NAMES)

manifest = json.load(open(os.path.join(ROOT, "MANIFEST.json"), encoding="utf-8"))["files"]
present = sorted(os.listdir(PC))
print("present:", len(present), "expected:", len(EXPECTED))
if present != EXPECTED:
    sys.exit("STOP: the folder does not hold exactly the expected 20 files: %s" % sorted(set(present) ^ set(EXPECTED)))
st_dir = os.stat(PC, follow_symlinks=False)
if st_dir.st_file_attributes & 0x400:
    sys.exit("STOP: __pycache__ is a reparse point")
lo, hi = dt.datetime(2026, 11, 17, 5, 36), dt.datetime(2026, 11, 17, 5, 38)
for f in EXPECTED:
    p = os.path.join(PC, f)
    st = os.stat(p, follow_symlinks=False)
    rel = "20_SRC/jarvis_engine/__pycache__/" + f
    when = dt.datetime.fromtimestamp(st.st_mtime)
    if st.st_file_attributes & 0x400 or not os.path.isfile(p) or rel in manifest or not lo <= when < hi:
        sys.exit("STOP: %s failed a check (reparse/regular/manifest/time %s)" % (f, when))
print("all 20 checks passed (regular file, no reparse point, not in MANIFEST, mtime 05:36-05:37)")
for f in EXPECTED:
    os.remove(os.path.join(PC, f))
    print("removed", f)
print("left:", os.listdir(PC), "(the now-empty __pycache__ folder is left in place; it is not pinned)")
