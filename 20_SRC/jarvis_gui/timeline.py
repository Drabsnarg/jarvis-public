"""Activity timeline (D26): what happened in a project, newest first, from real records only.

Three kinds of event, all read-only:
- "handoff" / "audit": every .md file the containment guard lists in 50_HANDOFF / 60_AUDIT, at the
  time of the commit that added it (its file time, marked unsaved, if it was never committed);
- "change": each recent commit (collect.git_history) that did not add one of those files.
A commit that added a handoff or audit is folded into that event (its subject becomes the detail),
so nothing is listed twice. Nothing is made up: an event exists only if a file or a commit does.
"""
MAX_EVENTS = 40
FEED_MAX = 20
_FOLDERS = (("50_HANDOFF/", "handoff"), ("60_AUDIT/", "audit"))


def doc_for(files, docs):
    """The document a commit's files point at, for the safe viewer: a handoff or audit that still
    exists, else RESUME.md, else README.md; None if it touched none of them."""
    names = {kind: {d["name"] for d in docs.get(kind) or []} for _, kind in _FOLDERS}
    for prefix, kind in _FOLDERS:
        for f in files:
            if f.startswith(prefix) and f[len(prefix):] in names[kind]:
                return {"kind": kind, "name": f[len(prefix):]}
    if "RESUME.md" in files:
        return {"kind": "resume"}
    if "README.md" in files:
        return {"kind": "readme"}
    return None


def touched(files):
    """What a commit changed, in coarse plain categories (the text is chosen in plain.py)."""
    loop = [f for f in files if f.startswith(("50_HANDOFF/", "60_AUDIT/"))]
    if loop:
        return "handoff" if loop[0].startswith("50_HANDOFF/") else "audit"
    others = [f for f in files if f not in ("RESUME.md", "README.md")]
    if "RESUME.md" in files:
        return "notes_and_more" if others else "notes"
    if "README.md" in files and not others:
        return "readme"
    return "other"


def build(p, limit=MAX_EVENTS):
    """Raw events for one collected project, newest first."""
    docs = p.get("docs") or {}
    events, by_sha = [], {}
    for _, kind in _FOLDERS:
        for d in docs.get(kind) or []:
            ev = {"kind": kind, "time": d["time"], "name": d["name"], "saved": bool(d.get("committed")),
                  "sha": d.get("sha"), "subject": "", "doc": {"kind": kind, "name": d["name"]}, "touched": kind}
            events.append(ev)
            if d.get("sha"):
                by_sha.setdefault(d["sha"], []).append(ev)
    for c in p.get("history") or []:
        if c["sha"] in by_sha:
            for ev in by_sha[c["sha"]]:
                ev["subject"] = c["subject"]
            continue
        files = c.get("files") or []
        events.append({"kind": "change", "time": c["time"], "name": "", "saved": True, "sha": c["sha"],
                       "subject": c["subject"], "doc": doc_for(files, docs), "touched": touched(files)})
    order = {"audit": 0, "handoff": 1, "change": 2}
    events.sort(key=lambda e: (-e["time"], order[e["kind"]], e["name"], e["sha"] or ""))
    return events[:limit]
