"""Plain-English layer (D19, D25 #11): turn a collected project into 1-2 sentences a person would say.

Rule 11 (CJ, 2026-10-19): say WHAT HAPPENED and WHAT IT MEANS, for someone walking up; lead with
the outcome; never explain how Jarvis works inside; no jargon. Templates only, no model calls.
Every sentence comes from parsed data; a missing field drops its clause instead of printing "None"
or "not found". A RESUME "PLAIN SUMMARY:" field, written by the agents, is shown first and
verbatim. Raw fields stay in the snapshot for the Details section.
"""
import datetime as dt
import re
import time

from . import about, collect, timeline

# Words that must never appear in generated text (summary, alerts, top bar, timeline, feed).
BANNED_WORDS = ("STATUS.json", "stale", "derived", "staging", "porcelain", "HEAD", "ref", "tracking",
                "verdict", "parse", "unparsed")
# Rule 11's jargon (D25 #11): how the system works inside, never what happened.
RULE11_WORDS = ("commit", "commits", "committed", "blob", "blobs", "parsing", "parsed", "parser", "SHA",
                "schema", "hash", "regex", "JSON", "API", "subprocess", "timestamp")
# A word right after a dot is part of a name ("STATUS.json" is one banned word, not two).
_BANNED_RX = [(w, re.compile(r"(?<![A-Za-z0-9.])" + re.escape(w) + r"(?![A-Za-z0-9])", re.IGNORECASE))
              for w in BANNED_WORDS + RULE11_WORDS]

CARD_CHARS = 110
ABOUT_CARD_CHARS = 120
TURN_LABELS = {"Codex": "Codex's turn", "Claude Code": "Claude Code's turn", "CJ": "Your turn"}
IDLE = "Idle"
UNCLEAR = "Turn unclear"

SHARED_TEXT = "Shared rules and scripts that every project uses. Nothing to do here."
NO_ACTIVITY = "Nothing has been handed off or checked here yet."
MOVE_CODEX = "Your move: ask Codex to check the newest handoff."
MOVE_FIX = "Your move: hand the newest audit to Claude Code."
MOVE_MINOR = "Your move: have Claude Code make the small fixes."
MOVE_DECIDE = "Your move: decide what's next."
_FIX_VERDICTS = ("NEEDS CORRECTIONS", "NOT READY")

# Why the move is what it is (audit M2). Only IDLE_CONFIRMED may say there is nothing to do.
GIVEN, IN_SUMMARY, IDLE_CONFIRMED, UNKNOWN, ERROR = "given", "in_summary", "idle_confirmed", "unknown", "error"
NOTHING_TO_DO = "Nothing for you to do here right now."
CANT_TELL = "Couldn't tell what's next."
_WHOSE = {"CJ": "your", "Codex": "Codex's", "Claude Code": "Claude Code's"}
_RESUME_MOVES = {"CJ": "Your move: do the next step in the project notes.",
                 "Codex": "Your move: open Codex in this project.",
                 "Claude Code": "Your move: open Claude Code in this project."}


def move_view(move, reason, why=""):
    """What the panel's "Your move" section shows: {"show", "kind", "text"}.

    kind: "move" (a move to make), "hidden" (the summary already says it), "idle" (positively
    nothing to do), "unclear" (unknown or error, with the plain reason). Empty move text never
    turns into "nothing to do" by itself.
    """
    if reason == GIVEN and move:
        return {"show": True, "kind": "move", "text": move}
    if reason == IN_SUMMARY:
        return {"show": False, "kind": "hidden", "text": ""}
    if reason == IDLE_CONFIRMED:
        return {"show": True, "kind": "idle", "text": NOTHING_TO_DO}
    return {"show": True, "kind": "unclear", "text": CANT_TELL + (" " + why if why else "")}


def banned_words(text):
    """The banned words found in `text` (whole words, any case)."""
    return [w for w, rx in _BANNED_RX if rx.search(text or "")]


# ---------------------------------------------------------------- words from data

def relative_time(epoch, now=None):
    """"about 2 hours ago" style wording, or "" if there is no time."""
    if not epoch:
        return ""
    s = (now if now is not None else time.time()) - epoch
    if s < 90:
        return "just now"
    if s < 3600:
        return "about %d minutes ago" % max(2, round(s / 60))
    if s < 5400:
        return "about an hour ago"
    if s < 86400:
        return "about %d hours ago" % min(23, round(s / 3600))
    if s < 36 * 3600:
        return "about a day ago"
    days = round(s / 86400)
    if days < 14:
        return "%d days ago" % days
    if days < 60:
        return "about %d weeks ago" % round(days / 7)
    if days < 365:
        return "about %d months ago" % round(days / 30)
    return "over a year ago"


_PREFIX = re.compile(r"^(?:HANDOFF|AUDIT)[_-]", re.IGNORECASE)
_DATE = re.compile(r"^\d{8}(?:[-_T]?\d{4,6})?(?:[_-]|$)")
_WORDS = {"gui": "GUI", "reaudit": "re-audit"}


def topic_from_filename(name):
    """HANDOFF_20261018_phase1-write-status.md -> "phase 1 write status". "" if nothing usable."""
    if not name:
        return ""
    base = re.sub(r"\.md$", "", name, flags=re.IGNORECASE)
    base = _DATE.sub("", _PREFIX.sub("", base))
    base = re.sub(r"(?<=[a-z]{2})(?=\d)", " ", base)    # phase1 -> phase 1 (v1 stays v1)
    base = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", base)     # auditC -> audit C
    words = [w for w in re.split(r"[\s_-]+", base) if w]
    topic = " ".join(_WORDS.get(w.lower(), w) for w in words)
    if banned_words(topic):
        return ""  # a file name made of jargon: say "its latest work" instead
    return topic


def _sentence(*parts):
    text = " ".join(p for p in parts if p)
    return text + "." if text and text[-1] not in ".!?" else text


def first_sentence(text):
    m = re.match(r"\s*(.+?[.!?])(?=\s|$)", text or "", re.S)
    return (m.group(1) if m else (text or "")).strip()


def card_text(text, limit=CARD_CHARS):
    s = " ".join(first_sentence(text).split())
    if len(s) <= limit:
        return s
    cut = s[:limit + 1].rsplit(" ", 1)[0].rstrip(",;:.- ")
    return cut + "…"


def _error_reason(err):
    e = (err or "").lower()
    if "not installed" in e or "not on path" in e:
        return "git isn't installed or can't be found"
    if "timed out" in e:
        return "git took too long to answer"
    if "permission" in e or "access is denied" in e:
        return "Windows wouldn't let Jarvis open the folder"
    if "is a link" in e:
        return "the folder is a link, so Jarvis didn't open it"
    if e.startswith("git ") or "git state unavailable" in e:
        return "git couldn't read its history"
    return "something unexpected went wrong (see Details)"


# ---------------------------------------------------------------- summary

def _newer(a, b):
    """True if loop file a is newer than b (or b is missing)."""
    return bool(a) and (not b or a.get("time", 0) > b.get("time", 0))


def generate(p, now=None):
    """(what, move, turn_label, move_reason, why) from parsed data only."""
    what, move, label = _generate(p, now)
    if move:
        return what, move, label, GIVEN, ""
    owner = (p.get("turn") or {}).get("owner") or "unknown"
    if p.get("error"):
        return what, move, label, ERROR, _sentence("Reason: " + _error_reason(p["error"]))
    if owner == "none" or (p.get("kind") == "shared" and not p.get("handoff") and not p.get("audit")):
        return what, move, label, IDLE_CONFIRMED, ""
    if not p.get("handoff") and not p.get("audit"):
        return what, move, label, UNKNOWN, "This project has no handoff or audit yet."
    return what, move, label, UNKNOWN, "The project notes don't say whose turn it is."


def _generate(p, now=None):
    """(what, move, turn_label) from parsed data only."""
    h, a = p.get("handoff"), p.get("audit")
    turn = p.get("turn") or {}
    owner = turn.get("owner") or "unknown"
    label = TURN_LABELS.get(owner, IDLE)
    if p.get("error"):
        return _sentence("Couldn't read this project: " + _error_reason(p["error"])), "", label
    if p.get("kind") == "shared" and not h and not a:
        return SHARED_TEXT, "", IDLE
    ht = topic_from_filename(h and h.get("name"))
    at = topic_from_filename(a and a.get("name"))
    hw = relative_time(h and h.get("time"), now)
    aw = relative_time(a and a.get("time"), now)
    verdict = a.get("verdict") if a else None
    if turn.get("source") == "resume" and owner in _WHOSE:
        last = ""
        if h and _newer(h, a):
            last = _sentence("Claude Code finished", ht or "its latest work", hw) + " "
        elif a and _newer(a, h):
            last = _sentence("Codex checked", at or "the latest work", aw) + " "
        return last + "It's now %s turn." % _WHOSE[owner], _RESUME_MOVES[owner], label
    if turn.get("source") == "tie":
        return ("Two different people are named as next, so it isn't clear whose turn it is.",
                "Your move: read the project notes and the newest handoff and audit, then decide who goes next.",
                UNCLEAR)
    if not h and not a:
        return NO_ACTIVITY, "", IDLE

    if owner == "Codex":
        if h and _newer(h, a):
            return (_sentence("Claude Code finished", ht or "its latest work", hw) +
                    " It's ready for Codex to check.", MOVE_CODEX, label)
        return "It's waiting for Codex to check the latest work.", "Your move: open Codex in this project.", label
    if owner == "Claude Code":
        if a and not _newer(h, a) and verdict in _FIX_VERDICTS:
            return (_sentence("Codex checked", at or "the latest work", aw, "and found problems") +
                    " Claude Code needs to fix them next.", MOVE_FIX, label)
        if a and not _newer(h, a) and verdict == "READY WITH MINOR FIXES":
            lead = " ".join(x for x in ("Codex approved", at or "the latest work", aw) if x)
            return (lead + ", with a few small fixes for Claude Code to make.", MOVE_MINOR, label)
        return "It's waiting for Claude Code to work on this project.", "Your move: open Claude Code in this project.", label
    if owner == "CJ":
        if a and not _newer(h, a) and verdict == "READY":
            return (_sentence("Codex approved", at or "the latest work", aw) +
                    " It's ready for you to decide what comes next.", MOVE_DECIDE, label)
        if a and not _newer(h, a) and verdict == collect.UNPARSED:
            return (_sentence("Codex checked", at or "the latest work", aw) + " The result isn't clear.",
                    "Your move: read the newest audit and decide what's next.", label)
        return "It's waiting on you to decide what's next.", MOVE_DECIDE, label
    if owner == "none":
        return "Nothing is waiting on anyone right now.", "", IDLE
    if h and a and h.get("time") and h.get("time") == a.get("time"):
        return (_sentence("Claude Code finished", ht or "some work", "and Codex checked",
                          at or "some work", "at about the same time", "(" + hw + ")" if hw else "") +
                " It isn't clear who goes next.",
                "Your move: read the newest handoff and audit to see who goes next.", UNCLEAR)
    return "It isn't clear whose turn it is.", "", UNCLEAR


def plain_alert(alert, p):
    """One collected alert -> {level, text, fix} in plain words."""
    kind, lvl = alert.get("kind"), alert["level"]
    if kind == "error":
        return {"level": lvl, "text": _sentence("Couldn't read this project: " + _error_reason(p.get("error"))),
                "fix": "Check that the folder and its git folder can be opened, then press Refresh."}
    if kind == "audit_problems":
        a, h = p.get("audit") or {}, p.get("handoff")
        topic = topic_from_filename(alert.get("audit_name") or a.get("name"))
        text = _sentence("Codex's last check" + (" (" + topic + ")" if topic else ""), "found problems that still need fixing")
        if _newer(h, a):
            return {"level": lvl, "text": text + " Claude Code has sent newer work since then, which may fix them.",
                    "fix": "Have Codex check the newest handoff."}
        return {"level": lvl, "text": text, "fix": "Give Claude Code the newest audit; then have Codex check again."}
    if kind == "dirty":
        n = alert.get("count") or 0
        if n == 1:
            return {"level": lvl, "text": "1 changed file isn't saved in git yet.",
                    "fix": "Save it in git, or throw it away if it isn't wanted."}
        return {"level": lvl, "text": "%d changed files aren't saved in git yet." % n,
                "fix": "Save them in git, or throw them away if they aren't wanted."}
    if kind == "unpushed":
        n = alert.get("count") or 0
        where = "GitHub" if p.get("github_remote") else "the online copy"
        text = ("1 saved change isn't backed up to %s yet." % where if n == 1
                else "%d saved changes aren't backed up to %s yet." % (n, where))
        return {"level": lvl, "text": text, "fix": "Run end-session or git push in this project."}
    if kind == "doc_refused":
        return {"level": lvl,
                "text": "Jarvis skipped part of this project's notes: a file or folder is a link, or too big to read.",
                "fix": "Make RESUME.md, 50_HANDOFF and 60_AUDIT real files and folders, not links (Details lists which)."}
    if kind == "no_remote":
        return {"level": lvl, "text": "This project has no GitHub backup.", "fix": "Add a GitHub remote and push."}
    if kind == "notes_old":
        return {"level": lvl, "text": "The project notes haven't been updated in %d days." % alert.get("days", 0),
                "fix": "Update RESUME.md at the end of the next session here."}
    return {"level": lvl, "text": "Something needs a look here (see Details).", "fix": "Open Details for the full message."}


def _resume_summary(p):
    v = ((p.get("resume") or {}).get("plain_summary") or "").strip()
    return "" if v in ("", collect.NOT_FOUND, collect.EMPTY) else v


def describe(p, now=None):
    what, move, label, reason, why = generate(p, now)
    out = {"source": "generated", "what": what, "move": move, "turn_label": label,
           "move_reason": reason, "move_why": why,
           "generated_what": what, "generated_move": move,
           "handoff_topic": topic_from_filename((p.get("handoff") or {}).get("name")),
           "audit_topic": topic_from_filename((p.get("audit") or {}).get("name")),
           "alerts": [plain_alert(x, p) for x in p.get("alerts") or []]}
    verbatim = _resume_summary(p)
    if verbatim:
        out["source"] = "resume"
        out["what"] = verbatim
        if "your move" in verbatim.lower():
            out["move"] = ""  # the agents' own text already says it; keep exactly one
            out["move_reason"], out["move_why"] = IN_SUMMARY, ""
    out["move_view"] = move_view(out["move"], out["move_reason"], out["move_why"])
    out["card"] = card_text(out["what"])
    out["about"] = about_view(p.get("about"))
    out["dropdowns"] = dropdowns(p)
    needs = out["dropdowns"]["needs"]
    out["needs_badge"] = needs_badge(needs["total"]) if needs else ""
    out["stage"] = stage(p)
    out["needs_count"] = needs["total"] if needs else 0
    out["chips"] = chips(out["turn_label"], out["needs_count"])
    out["last_activity"] = last_activity(p)
    out["search_text"] = " ".join([p.get("id") or "", out["about"]["text"] if not out["about"]["empty"] else ""]).casefold()
    out["timeline"] = timeline_view(timeline.build(p), p, now)
    out["docs"] = docs_view(p)
    return out


# ---------------------------------------------------------------- D26 stage bar, filter chips, sort keys

STAGES = ("Plan", "Build", "Audit", "Fix", "Ready")
STAGE_UNKNOWN = "Stage unknown"
# The RESUME "STAGE:" value's FIRST word only; anything else is not guessed at.
_STAGE_WORDS = (
    (re.compile(r"^\W*(plan|planning|planned|design|designing)\b", re.IGNORECASE), 0),
    (re.compile(r"^\W*(build|building|built|implement|implementing|implementation)\b", re.IGNORECASE), 1),
    (re.compile(r"^\W*(audit|auditing|review|reviewing|re-audit)\b", re.IGNORECASE), 2),
    (re.compile(r"^\W*(fix|fixing|corrections)\b", re.IGNORECASE), 3),
    (re.compile(r"^\W*(ready|done|shipped|released|complete|completed)\b", re.IGNORECASE), 4),
)
STAGE_WHY = {
    "handoff": "Claude Code handed off work that Codex hasn't checked yet.",
    "fix": "Codex's newest check asked for fixes.",
    "ready": "Codex's newest check approved the work.",
    "notes": "From the stage written in the project notes.",
    "unknown": "There isn't enough to go on to tell the stage.",
}


def stage(p):
    """Where the project is on Plan -> Build -> Audit -> Fix -> Ready, from real data only (D26).

    1. The newest handoff is newer than the newest audit: Audit (waiting to be checked).
    2. The newest audit is newer: asked for fixes -> Fix; approved -> Ready.
    3. Otherwise the first word of RESUME's "STAGE:" (plan, build, audit, fix, ready and their forms).
    4. Otherwise unknown, shown greyed out. Never guessed.
    """
    def out(i, why):
        return {"index": i, "label": STAGES[i] if i is not None else STAGE_UNKNOWN, "known": i is not None,
                "why": STAGE_WHY[why], "steps": list(STAGES)}
    if p.get("error"):
        return out(None, "unknown")
    h, a = p.get("handoff"), p.get("audit")
    if h and _newer(h, a):
        return out(2, "handoff")
    if a and _newer(a, h):
        v = a.get("verdict")
        if v in _FIX_VERDICTS or v == "READY WITH MINOR FIXES":
            return out(3, "fix")
        if v == "READY":
            return out(4, "ready")
    st = ((p.get("resume") or {}).get("stage") or "").strip()
    if st and st not in (collect.NOT_FOUND, collect.EMPTY):
        for rx, i in _STAGE_WORDS:
            if rx.match(st):
                return out(i, "notes")
    return out(None, "unknown")


CHIPS = (("needs_me", "Needs me"), ("codex", "Codex's turn"), ("claude", "Claude Code's turn"),
         ("idle", "Idle"), ("unclear", "Turn unclear"))
_CHIP_BY_LABEL = {"Codex's turn": "codex", "Claude Code's turn": "claude", IDLE: "idle", UNCLEAR: "unclear",
                  "Your turn": "needs_me"}


def chips(turn_label, needs_count):
    """Filter chips a project matches. "Needs me" = it's your turn, or it lists something for you."""
    out = []
    if needs_count or turn_label == "Your turn":
        out.append("needs_me")
    c = _CHIP_BY_LABEL.get(turn_label)
    if c and c not in out:
        out.append(c)
    return out


def last_activity(p):
    """Newest real time seen for the project (latest change, handoff or audit), or None."""
    times = [c.get("time") for c in (p.get("commits") or [])[:1]]
    times += [(p.get(k) or {}).get("time") for k in ("handoff", "audit")]
    times = [t for t in times if isinstance(t, (int, float)) and t > 0]
    return max(times) if times else None


# ---------------------------------------------------------------- D26 activity timeline and documents

_AUDIT_RESULT = {"READY": " and approved it", "READY WITH MINOR FIXES": " and approved it with small fixes",
                 "NEEDS CORRECTIONS": " and asked for fixes", "NOT READY": " and found it not ready"}
_CHANGE_TEXT = {"notes": "Updated the project notes", "notes_and_more": "Saved work and updated the project notes",
                "readme": "Updated the README", "other": "Saved work"}


def event_text(ev, p):
    """One timeline event in plain words. Only the newest audit's result is known, so only it says one."""
    kind = ev["kind"]
    unsaved = "" if ev.get("saved", True) else " (not saved in git yet)"
    if kind == "handoff":
        return "Claude Code handed off " + (topic_from_filename(ev["name"]) or "new work") + unsaved
    if kind == "audit":
        newest = p.get("audit") or {}
        result = _AUDIT_RESULT.get(newest.get("verdict"), "") if newest.get("name") == ev["name"] else ""
        return "Codex checked " + (topic_from_filename(ev["name"]) or "the work") + result + unsaved
    t = ev.get("touched")
    if t in ("handoff", "audit"):
        topic = topic_from_filename((ev.get("doc") or {}).get("name"))
        what = "the handoff" if t == "handoff" else "the audit"
        return "Updated " + what + (" on " + topic if topic else "")
    return _CHANGE_TEXT.get(t, "Saved work")


def _local(epoch):
    return dt.datetime.fromtimestamp(epoch).strftime("%Y-%m-%d %H:%M") if epoch else ""


def timeline_view(events, p, now=None):
    """Events as the project page shows them: plain text, when, the original note as detail, and
    the document (if any) that the safe viewer can open. Newest first."""
    out = []
    for ev in events:
        out.append({"kind": ev["kind"], "time": ev["time"], "when": relative_time(ev["time"], now),
                    "date": _local(ev["time"]), "text": event_text(ev, p), "detail": ev.get("subject") or "",
                    "doc": ev.get("doc"), "saved": ev.get("saved", True)})
    return out


def docs_view(p):
    """Every handoff and audit the guard allows, newest first, each with a plain topic."""
    d = p.get("docs") or {}
    newest = {k: (p.get(k) or {}).get("name") for k in ("handoff", "audit")}
    return {k: [{"name": x["name"], "topic": topic_from_filename(x["name"]), "date": _local(x["time"]),
                 "saved": x["committed"], "newest": x["name"] == newest[k]} for x in d.get(k) or []]
            for k in ("handoff", "audit")}


def about_view(a):
    """What the card and the project page show about a project (D26): full text, a shortened
    card line, and whether it is an unconfirmed draft."""
    a = a or {"text": about.NO_ABOUT, "source": about.SOURCE_NONE, "draft": False, "origin": ""}
    text = a.get("text") or about.NO_ABOUT
    s = " ".join(text.split())
    card = s if len(s) <= ABOUT_CARD_CHARS else s[:ABOUT_CARD_CHARS + 1].rsplit(" ", 1)[0].rstrip(",;:.- ") + "…"
    return {"text": text, "card": card, "draft": bool(a.get("draft")), "source": a.get("source") or about.SOURCE_NONE,
            "origin": a.get("origin") or "", "empty": a.get("source") == about.SOURCE_NONE}


# ---------------------------------------------------------------- D20 dropdowns and inbox

INBOX_TITLE = "Needs you"
INBOX_EMPTY = "Nothing needs you right now."
INBOX_MAX = 100
HANDOFF_NOTE = "These come from the newest handoff only."

# Document viewer provenance (audit S1): the viewer shows the file as it is on disk now, while
# whose turn it is comes from the saved (committed) version.
COPY_NOTES = {
    "differs": "This file has edits that aren't saved in git yet. Whose turn it is still follows the last saved version.",
    "uncommitted": "This file isn't saved in git yet.",
}


def copy_note(state):
    return COPY_NOTES.get(state, "")


def needs_badge(n):
    return "" if not n else ("1 needs you" if n == 1 else "%d need you" % n)


def more_text(n):
    return "+%d more" % n if n else ""


def _dropdown(lst):
    """A parsed list -> what the panel shows, or None (no section) when there are no items."""
    if not lst or not lst.get("items"):
        return None
    out = {"items": list(lst["items"]), "total": lst["total"], "more_text": more_text(lst["more"]),
           "source": lst["source"], "doc": lst["doc"], "note": ""}
    if lst["doc"] == "handoff":
        out["note"] = HANDOFF_NOTE
    return out


def dropdowns(p):
    f = p.get("fields") or {}
    return {"decisions": _dropdown(f.get("decisions")), "needs": _dropdown(f.get("needs"))}


def _could_not_read(n):
    return ("1 project couldn't be read, so its items may be missing." if n == 1 else
            "%d projects couldn't be read, so their items may be missing." % n)


def inbox(snap):
    """Every needs item across projects, grouped by project. Capped at INBOX_MAX items."""
    out = {"title": INBOX_TITLE, "groups": [], "total": 0, "shown": 0, "more_text": "",
           "unreadable": 0, "empty_text": "", "note": ""}
    if not (snap.get("label") or {}).get("ok", False) or snap.get("error"):
        out["note"] = "Jarvis couldn't read the projects, so it can't list what needs you."
        return out
    left, unlisted = INBOX_MAX, 0
    for p in snap.get("projects") or []:
        if p.get("error") or not p.get("fields_ok", False):
            out["unreadable"] += 1
        d = _dropdown((p.get("fields") or {}).get("needs"))
        if not d:
            continue
        out["total"] += d["total"]
        take = d["items"][:left]
        left -= len(take)
        if not take:
            unlisted += d["total"]  # this project's items are past the inbox cap
            continue
        out["shown"] += len(take)
        out["groups"].append({"project": p["id"], "source": d["source"], "doc": d["doc"], "note": d["note"],
                              "items": take, "more_text": more_text(d["total"] - len(take))})
    out["more_text"] = more_text(unlisted)
    if out["unreadable"]:
        out["note"] = _could_not_read(out["unreadable"])
    elif not out["total"]:
        out["empty_text"] = INBOX_EMPTY
    return out


# ---------------------------------------------------------------- snapshot level

def _count(n, one, many):
    return "%d %s" % (n, one if n == 1 else many)


def top_bar(snap):
    if not (snap.get("label") or {}).get("ok", False):
        return "Wrong drive · nothing was read"
    if snap.get("error"):
        return "Couldn't list the projects"
    counts = {"red": 0, "amber": 0, "green": 0}
    for p in snap.get("projects") or []:
        counts[p.get("color", "green")] = counts.get(p.get("color", "green"), 0) + 1
    if not counts["red"] and not counts["amber"]:
        n = counts["green"]
        return "No projects found" if not n else ("1 project, all good" if n == 1 else "All %d projects look good" % n)
    parts = []
    if counts["red"]:
        parts.append(_count(counts["red"], "needs fixing", "need fixing"))
    if counts["amber"]:
        parts.append(_count(counts["amber"], "needs a look", "need a look"))
    if counts["green"]:
        parts.append("%d all good" % counts["green"])
    return " · ".join(parts)


def banner(snap):
    label = snap.get("label") or {}
    if not label.get("ok", False):
        if label.get("label") is None:  # D37: no drive there at all (AITOOLS unplugged)
            return "The AITOOLS drive is not mounted here (nothing at %s). Nothing was read." % label.get("drive", "T:")
        return "Drive %s isn't the AITOOLS drive. Nothing was read." % label.get("drive", "T:")
    if snap.get("error"):
        return "Couldn't list the projects in %s." % snap.get("root")
    return ""


FEED_TITLE = "Recent activity"
FEED_EMPTY = "No activity recorded yet."


def feed(snap, limit=timeline.FEED_MAX):
    """The newest events across every project (D26), each tagged with its project. Built only from
    the projects' own timelines, so it holds nothing they don't."""
    items = []
    for p in snap.get("projects") or []:
        for ev in (p.get("plain") or {}).get("timeline") or []:
            items.append(dict(ev, project=p["id"]))
    items.sort(key=lambda e: (-e["time"], e["project"].lower()))
    items = items[:limit]
    return {"title": FEED_TITLE, "items": items, "empty_text": "" if items else FEED_EMPTY}


def annotate(snap, now=None):
    """Add p["plain"] to every project and snap["plain"] = {top, banner, inbox, feed}. Returns snap."""
    now = now if now is not None else snap.get("generated_epoch") or time.time()
    for p in snap.get("projects") or []:
        p["plain"] = describe(p, now)
    snap["plain"] = {"top": top_bar(snap), "banner": banner(snap), "inbox": inbox(snap), "feed": feed(snap)}
    return snap
