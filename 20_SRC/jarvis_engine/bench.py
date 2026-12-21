"""Lane benchmarks (D11; D33 part 3; 10_DOCS/FULLRUN_DESIGN.md part 3).

A benchmark is a small fixed set of prompts for one lane with plain checks on each reply
(contains, not_contains, max_chars, min_chars; case-insensitive). run() sends each prompt through
the one wrapper (wrapper.call), so the lane's data class, the caps, the pause and the $0 policy all
apply, and every attempt is in the call log. A lane that is off, or whose chain has no provider
switched on, is SKIPPED before anything is called ("provider disabled"; a chain whose only enabled
choices are local says "local disabled" when those are off). No AI judges another AI.
"""
import datetime as dt
import json
import os
import re

from . import dataroot

MAX_BENCH_BYTES = 256 * 1024
_ID = re.compile(r"^[a-z0-9_-]{1,40}$")
_CHECKS = {"contains", "not_contains", "max_chars", "min_chars"}


class BenchError(ValueError):
    pass


def load(path):
    """A validated benchmark set from a JSON file. Raises BenchError."""
    try:
        with open(path, "rb") as f:
            raw = f.read(MAX_BENCH_BYTES + 1)
        doc = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        raise BenchError("the benchmark file is unreadable")
    if len(raw) > MAX_BENCH_BYTES or not isinstance(doc, dict) or set(doc) - {"lane", "purpose", "cases", "note"}:
        raise BenchError("the benchmark file has the wrong shape")
    cases = doc.get("cases")
    if not (isinstance(doc.get("lane"), str) and isinstance(doc.get("purpose"), str) and isinstance(cases, list)
            and 1 <= len(cases) <= 50):
        raise BenchError("a benchmark needs a lane, a purpose and 1-50 cases")
    for c in cases:
        exp = c.get("expect") if isinstance(c, dict) else None
        if not (isinstance(c.get("id"), str) and _ID.match(c["id"]) and isinstance(c.get("prompt"), str) and c["prompt"]
                and isinstance(exp, dict) and set(exp) <= _CHECKS):
            raise BenchError("a case needs an id, a prompt and known checks")
        for k in ("contains", "not_contains"):
            if not (isinstance(exp.get(k, []), list) and all(isinstance(x, str) for x in exp.get(k, []))):
                raise BenchError("%s must be a list of words" % k)
        for k in ("max_chars", "min_chars"):
            if k in exp and not (isinstance(exp[k], int) and not isinstance(exp[k], bool) and exp[k] >= 0):
                raise BenchError("%s must be a whole number" % k)
    return doc


def check(text, expect):
    """[failed check labels] for one reply (empty = passed)."""
    low = (text or "").lower()
    out = ["contains:" + w for w in expect.get("contains", []) if w.lower() not in low]
    out += ["not_contains:" + w for w in expect.get("not_contains", []) if w.lower() in low]
    if "max_chars" in expect and len(text or "") > expect["max_chars"]:
        out.append("max_chars")
    if "min_chars" in expect and len(text or "") < expect["min_chars"]:
        out.append("min_chars")
    return out


def skip_reason(cfg, lane, local_on=False):
    """None if the lane can be run now; else the plain reason it is skipped (nothing is called).
    A local provider counts as on only while CJ's local switch is on (D34)."""
    ln = cfg.lanes.get(lane)
    if ln is None:
        return "unknown lane"
    if not ln.enabled:
        return "provider disabled"
    # v1.1.23 (D121): a subscription CLI lane never serves the bench (it states no clean origin, so the lane refuses)
    usable = [p for p in ln.chain if cfg.providers[p].enabled and cfg.providers[p].kind not in ("claude", "codex")]
    if any(cfg.providers[p].kind != "local" or local_on for p in usable):
        return None
    if usable:  # only local entries are enabled, and the local switch is off
        return "local disabled"
    return "provider disabled"


def run(doc, engine, now=None, local_on=False):
    """Run one set through the wrapper. Returns the result (labels and numbers; no reply text)."""
    from . import wrapper
    cfg = engine.cfg
    lane = doc["lane"]
    started = (now or dt.datetime.now(dt.timezone.utc)).isoformat(timespec="seconds")
    reason = skip_reason(cfg, lane, local_on)
    if reason is None and doc["purpose"] not in cfg.purposes:
        reason = "purpose not configured"
    if reason:
        return {"lane": lane, "when": started, "skipped": reason, "passed": 0, "total": len(doc["cases"]), "cases": []}
    cases = []
    for c in doc["cases"]:
        res = wrapper.call(lane, c["prompt"], agent=cfg.root_agent, purpose=doc["purpose"], engine=engine)
        failed = check(res.text, c["expect"]) if res.ok else ["no_answer:" + res.reason]
        cases.append({"id": c["id"], "passed": not failed, "failed": failed, "provider": res.provider,
                      "attempts": res.attempts})
    return {"lane": lane, "when": started, "skipped": None, "passed": sum(1 for c in cases if c["passed"]),
            "total": len(cases), "cases": cases}


def save(result, home, allowed_base=dataroot.ALLOWED_BASE, resolver=None):
    """Write the result to <data root>\\bench\\<lane>.json through the data-root guard. Returns the path."""
    if not _ID.match(result["lane"]):
        raise BenchError("bad lane name")
    folder = dataroot.ensure_dir(home, "bench", allowed_base, resolver)
    name = result["lane"] + ".json"
    dataroot.check_entries(folder, [name], allowed_base, resolver)
    path = os.path.join(folder, name)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=1, sort_keys=True)
    return path


def summary(result):
    """One plain sentence."""
    if result.get("skipped"):
        return "Benchmark for the %s lane: skipped: %s (nothing was called)." % (result["lane"], result["skipped"])
    return "Benchmark for the %s lane: %d of %d passed." % (result["lane"], result["passed"], result["total"])
