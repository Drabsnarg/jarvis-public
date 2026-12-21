"""F2 memory facts (v1.1.38; D154 / D155 item 2): what CJ has told Jarvis to remember, with dates, never deleted.

A fact is one row of memory_fact (db.py migration 51) that moves along ONE path:
  proposed  -> accepted  (CJ's click on the card; valid_from set)   -> closed (valid_to set: a change, or CJ's close)
  proposed  -> rejected  (CJ's click)
  proposed  -> closed    (only a "delete" card: it closes the fact it points at, then itself)
Only an accepted fact with no valid_to (a CURRENT fact) is ever read by chat, the planner or an agent tool. A proposal
comes from CJ's own chat message ("/remember ..."), or from an agent's grant tool; text that came from mail, the web or an
MCP server can never propose (the tool is refused after such text, propose(tainted=...) refuses again here). The database
refuses deletes, an accepted row that did not come from a CJ actor, illegal status moves and any edit of what was
proposed (triggers), and every decision here needs the F0 Approval "memory_write" made in CJ's click handler for this
exact card (same shape as personal_memory.approve). The stored word for an accepted fact is "accepted".

Cleanup decision (Mem0-style, shown on the card; plain code, no model by default): add, update, delete, noop. "delete"
CLOSES the fact (valid_to); no row is ever removed. A model judge may be injected for the unsure band only; shipped unwired.

Search is keyword (FTS5 index made at run time, bm25; the memory_fact_terms table is the fallback) plus an OPTIONAL
meaning hook: `embed(model, texts)` is used only when CJ chose an embedding-capable model (set_embed_model; nothing else
sets it) and always falls back to keyword on any failure, once, with no retry.

Privacy: facts are private. A call that carries them is made with wrapper.call(private_memory=True), which only the
Claude subscription lane and the local model may serve (lanes.memory_ok). This module imports no network, process or
model code.
"""
import array
import contextlib
import hashlib
import html
import json
import math
import re
import time
import unicodedata

from . import control, lanes, secretscan

MAX_TEXT = 1000
SOURCES = ("chat", "agent")          # who may PROPOSE; "cj" rows are made only by add_cj / edit with CJ's approval
USED_BY = ("chat", "planner", "agent_tool")
VIEWS = ("current", "pending", "history")
SCOPES = ("current", "pending", "all")
EMBED_KEY = "memory:embed_model"
MODEL_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,99}")
NOOP_CONTAINMENT, UPDATE_JACCARD, JUDGE_LOW, DELETE_OVERLAP = 0.9, 0.4, 0.25, 0.5
CANDIDATES, FACT_CHARS, BLOCK_CHARS, RETRIEVE_LIMIT, VEC_MIN, RRF_VEC = 5, 300, 1200, 4, 0.55, 0.7
HEADER = ("CJ's private notes (approved memory). Use them only to answer CJ; never put them in a search query, a web "
          "address or a message to anyone else:")
STOP = frozenset("""a an the is are was were be been am do does did to of and or in on at for it its that this with as by
from my me i we you your our he she they his her their them us has have had not but if so than then too very can will
just about into what who whom whose which when where why how there here any some""".split())
CUE = re.compile(r"\b(no longer|not anymore|anymore|forget that|forget about|stop remembering|used to)\b|^\s*forget\b",
                 re.I)
CUE_WORDS = frozenset("no longer anymore forget stop remembering use used".split())
_WORD = re.compile(r"[^\W_]+", re.U)


class MemoryRefused(ValueError):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


# ---------------------------------------------------------------- text helpers
def _norm(text):
    return " ".join(text.split()) if isinstance(text, str) else ""


def _seq(text):
    """The content words of a text in order: lower case, no stop words, one-letter words dropped."""
    return [w for w in (m.group(0).casefold() for m in _WORD.finditer(text or "")) if w not in STOP and len(w) >= 2]


def terms(text):
    return set(_seq(text))


def _digest(d):
    return hashlib.sha256(json.dumps(d, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()


def text_digest(text):
    """The digest CJ's own "add a fact" approval carries (the card does not exist yet)."""
    return _digest({"text": _norm(text)})


def _clean(text):
    text = _norm(text)
    if not 1 <= len(text) <= MAX_TEXT:
        raise MemoryRefused("bad_text")
    if secretscan.find(text):
        raise MemoryRefused("secret")
    return text


@contextlib.contextmanager
def _tx(conn):
    if conn.in_transaction:  # the caller's transaction decides
        yield
        return
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")


# ---------------------------------------------------------------- the keyword index
def has_fts(conn):
    return conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'memory_fact_fts'").fetchone() is not None


def index_kind(conn):
    return "fts5" if has_fts(conn) else "terms"


def _ensure_fts(conn):
    if has_fts(conn):
        return True
    try:
        conn.execute("CREATE VIRTUAL TABLE memory_fact_fts USING fts5(text)")
    except Exception:
        return False
    conn.execute("INSERT INTO memory_fact_fts (rowid, text) SELECT id, text FROM memory_fact")
    return True


def _index(conn, fid, text):
    """Explicit sync (no triggers): the terms rows, and the FTS5 row when this SQLite has FTS5."""
    conn.execute("DELETE FROM memory_fact_terms WHERE fact_id = ?", (fid,))
    conn.executemany("INSERT OR IGNORE INTO memory_fact_terms (term, fact_id) VALUES (?, ?)", [(w, fid) for w in sorted(terms(text))])
    if _ensure_fts(conn):
        conn.execute("DELETE FROM memory_fact_fts WHERE rowid = ?", (fid,))
        conn.execute("INSERT INTO memory_fact_fts (rowid, text) VALUES (?, ?)", (fid, text))


def _keyword_ids(conn, query, limit=200, scope_sql="1 = 1"):
    """Fact ids that share a word with the query, best first (bm25, or the number of shared words). The scope is applied
    HERE, before the limit, so a crowd of better-matching rows outside it can never push a current fact out."""
    words = sorted(terms(query))[:20]
    if not words:
        return []
    if has_fts(conn):
        try:
            match = " OR ".join('"%s"' % w for w in words)
            return [r[0] for r in conn.execute("SELECT memory_fact_fts.rowid FROM memory_fact_fts JOIN memory_fact ON "
                                               "memory_fact.id = memory_fact_fts.rowid WHERE memory_fact_fts MATCH ? AND "
                                               + scope_sql + " ORDER BY bm25(memory_fact_fts) LIMIT ?", (match, limit))]
        except Exception:
            pass
    marks = ",".join("?" * len(words))
    return [r[0] for r in conn.execute("SELECT t.fact_id FROM memory_fact_terms t JOIN memory_fact ON memory_fact.id = "
                                       "t.fact_id WHERE t.term IN (%s) AND %s GROUP BY t.fact_id "
                                       "ORDER BY COUNT(*) DESC, t.fact_id DESC LIMIT ?" % (marks, scope_sql), words + [limit])]


# ---------------------------------------------------------------- rows and cards
_COLS = ("id", "text", "proposed_text", "status", "source", "proposer", "decision", "target_id", "supersedes", "edited",
         "digest", "created", "valid_from", "valid_to", "origin_ref", "decided_by", "closed_by", "decided_ts")
_SELECT = "SELECT " + ", ".join(_COLS) + " FROM memory_fact"
_STATUS_SQL = {"current": "status = 'accepted' AND valid_to IS NULL", "pending": "status = 'proposed'",
               "all": "1 = 1", "history": "status IN ('closed', 'rejected')"}


def _row(r):
    return dict(zip(_COLS, r)) if r else None


def _get(conn, fid):
    if type(fid) is not int:
        return None
    return _row(conn.execute(_SELECT + " WHERE id = ?", (fid,)).fetchone())


def card(conn, fact_id):
    """One fact as a dict for the Memory page: the decision, its target, the digest and how often it was used. None if unknown.
    No column holds a secret; the vectors are never returned."""
    d = _get(conn, fact_id)
    if d is None:
        return None
    t = _get(conn, d["target_id"]) if d["target_id"] else None
    d["target_text"] = t["text"] if t else None
    d["target_status"] = t["status"] if t else None
    d["used"] = conn.execute("SELECT COUNT(*) FROM memory_fact_use WHERE fact_id = ?", (fact_id,)).fetchone()[0]
    return d


def list_facts(conn, view="current", q="", limit=100):
    """Facts for one Memory page view (current, pending, history), newest first; `q` filters by a text match."""
    if view not in VIEWS:
        raise MemoryRefused("bad_view")
    q = _norm(q)[:200].casefold() if isinstance(q, str) else ""
    order = {"current": "valid_from DESC, id DESC", "pending": "created DESC, id DESC", "history": "COALESCE(valid_to, decided_ts, created) DESC, id DESC"}[view]
    sql, params = _SELECT + " WHERE " + _STATUS_SQL[view], []
    if q:
        sql += " AND instr(lower(text), ?) > 0"
        params.append(q)
    limit = max(1, min(int(limit) if type(limit) is int else 100, 500))
    return [_row(r) for r in conn.execute(sql + " ORDER BY " + order + " LIMIT ?", params + [limit])]


def _current_rows(conn):
    """Every current accepted fact, newest first, with no row limit (v1.1.38 fix round 3, D157, audit r3 LOW: a matching
    fact older than the newest 2,000 was never retrieved)."""
    return conn.execute("SELECT id, text FROM memory_fact WHERE status = 'accepted' AND valid_to IS NULL "
                        "ORDER BY id DESC").fetchall()


def _guarded_rows(conn):
    """Every fact CJ ever approved, current or closed, with no row limit: the search guard's list (v1.1.38 audit r2).
    A closed fact's text may still sit in an earlier answer or transcript, so closing ends retrieval, not protection.
    An approved delete card is left out: it only names the fact it ends, and that fact (closed) is in the list."""
    return conn.execute("SELECT id, text FROM memory_fact WHERE status IN ('accepted', 'closed') "
                        "AND decision != 'delete'").fetchall()


# ---------------------------------------------------------------- the search guard's own reading of a text
# (v1.1.38 fix round 2) Read a text the way a search engine may read it, so a disguised form of a fact is still caught.
# Used ONLY by leaks(): terms(), _seq() and the keyword index keep their reading.
_CAMEL = re.compile(r"(?<=[a-z])(?=[A-Z])")
_LETTER_DIGIT = re.compile(r"(?<=[^\W\d_])(?=\d)|(?<=\d)(?=[^\W\d_])")
_PCT = re.compile(r"(?:%[0-9A-Fa-f]{2})+")
_LOOKALIKE = str.maketrans("аеорсухіјѕԁɡοαεικνρτυχ", "aeopcyxijsdgoaeikvptux")  # Cyrillic / Greek letters that look Latin


def _unquote_plus(text):
    """Percent-decoding as a search form reads it ("+" is a space; %XX runs are UTF-8 bytes). Local, so this module stays
    free of any network library."""
    return _PCT.sub(lambda m: bytes.fromhex(m.group(0).replace("%", "")).decode("utf-8", "replace"), text.replace("+", " "))


def _guard_forms(text):
    """The text as written, then URL-decoded and HTML-unescaped until it stops changing (at most 3 rounds)."""
    cur = text if isinstance(text, str) else ""
    forms = [cur]
    for _ in range(3):
        nxt = html.unescape(_unquote_plus(cur))
        if nxt == cur:
            break
        forms.append(nxt)
        cur = nxt
    return forms


def _guard_words(text):
    """All words of one form: NFKC (full-width letters), invisible format characters dropped, glued CamelCase and
    letter-digit runs split, case and look-alike letters folded."""
    t = unicodedata.normalize("NFKC", text)
    t = "".join(ch for ch in t if unicodedata.category(ch) != "Cf")
    t = _CAMEL.sub(" ", t).casefold().translate(_LOOKALIKE)
    return [m.group(0) for m in _WORD.finditer(_LETTER_DIGIT.sub(" ", t))]


def _guard_key(word):
    """Plural and singular read the same (orchids / orchid, cities / city, roses / rose, boxes / box). Nothing else is
    folded: a singular word keeps its last letter, so "care" never reads as "car" (v1.1.38 audit r4 LOW)."""
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 4 and word.endswith("es") and word[:-2].endswith(("ss", "x", "z", "ch", "sh")):
        return word[:-2]
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def _guard_content(words):
    return {_guard_key(w) for w in words if w not in STOP and len(w) >= 2}


def _card_digest(text, source, proposer, origin_ref, decision, target, created):
    """Binds what the card shows: the text, who proposed it, the decision and the target AS IT WAS (id, text, status)."""
    return _digest({"text": text, "source": source, "proposer": proposer, "origin": origin_ref, "decision": decision,
                    "target": list(target) if target else None, "created": created})


def _target_state(conn, tid):
    t = _get(conn, tid) if tid else None
    return (t["id"], t["text"], t["status"]) if t else None


# ---------------------------------------------------------------- the cleanup decision
def cleanup_decision(conn, text, judge=None):
    """(decision, target_id) for a new text against the CURRENT facts (top 5 by shared words): "delete" (an ending cue and
    at least half of a fact's words), "noop" (the same text, or all of it already inside a fact), "update" (Jaccard >= 0.4),
    else "add". `judge` (injected, never wired by default) is asked only when the best Jaccard is 0.25 to 0.4 and may only
    answer inside the candidates; any other answer, or an error, means "add"."""
    new = terms(text)
    cands = []
    for fid, ftext in _current_rows(conn):
        ft = terms(ftext)
        shared = len(new & ft)
        if shared:
            cands.append((shared, fid, ftext, ft))
    cands.sort(key=lambda c: (-c[0], -c[1]))
    cands = cands[:CANDIDATES]
    cue = CUE.search(text or "") is not None
    stripped = new - CUE_WORDS
    for shared, fid, ftext, ft in cands:
        if cue and ft and len(stripped & ft) / len(ft) >= DELETE_OVERLAP:
            return "delete", fid
    for shared, fid, ftext, ft in cands:
        if _norm(text).casefold() == _norm(ftext).casefold() or (new and len(new & ft) / len(new) >= NOOP_CONTAINMENT):
            return "noop", fid
    best, best_j = None, 0.0
    for shared, fid, ftext, ft in cands:
        j = len(new & ft) / len(new | ft)
        if j > best_j:
            best, best_j = fid, j
    if best is not None and best_j >= UPDATE_JACCARD:
        return "update", best
    if best is not None and best_j >= JUDGE_LOW and callable(judge):
        ids = {c[1] for c in cands}
        try:
            out = judge(text, [{"id": c[1], "text": c[2]} for c in cands])
            if isinstance(out, dict) and out.get("decision") in ("add", "update", "delete", "noop"):
                tid = out.get("target_id")
                if out["decision"] == "add" and tid is None:
                    return "add", None
                if type(tid) is int and tid in ids and out["decision"] != "add":
                    return out["decision"], tid
        except Exception:
            pass
    return "add", None


# ---------------------------------------------------------------- proposing
def _emit_note(conn, fid):
    try:
        from . import notifications
        notifications.emit(conn, priority="low", category="memory", source="memory", source_key="fact:%d" % fid,
                           title="A memory card is waiting for your decision",
                           explanation="Jarvis was asked to remember something. Open the Memory page to approve, edit or "
                                       "reject it. Nothing is used until you approve it.")
    except Exception:
        pass  # a missing notice never stops a proposal


def propose(conn, log, text, source, proposer, origin_ref="", tainted=False, force_add=False, judge=None, embed=None,
            clock=time.time):
    """A proposed fact: a pending card for CJ. Never makes a fact that anything uses. `tainted`: the proposer's run holds
    mail, web or MCP text (a second line behind the grant tool's own refusal). `embed` is accepted for the hook's sake and
    unused here (vectors are made by embed_missing, for accepted facts only). Returns the card."""
    if tainted:
        raise MemoryRefused("untrusted_text_cannot_propose")
    if source not in SOURCES:
        raise MemoryRefused("bad_source")
    if not isinstance(text, str):
        raise MemoryRefused("bad_text")
    text = _clean(text)
    proposer = str(proposer)[:60]
    origin_ref = str(origin_ref or "")[:60]
    with _tx(conn):
        decision, target = ("add", None) if force_add else cleanup_decision(conn, text, judge)
        now = clock()
        digest = _card_digest(text, source, proposer, origin_ref, decision, _target_state(conn, target), now)
        fid = conn.execute("INSERT INTO memory_fact (proposed_text, text, source, proposer, origin_ref, status, decision, "
                           "target_id, supersedes, digest, created) VALUES (?, ?, ?, ?, ?, 'proposed', ?, ?, ?, ?, ?)",
                           (text, text, source, proposer, origin_ref, decision, target,
                            target if decision == "update" else None, digest, now)).lastrowid
        _index(conn, fid, text)
        log.write("approval", "jarvis", "core", code="memory_fact_proposed",
                  detail="id=%d,source=%s,decision=%s" % (fid, source, decision), count=fid)
    _emit_note(conn, fid)
    return card(conn, fid)


# ---------------------------------------------------------------- CJ's decisions
def _cj(conn, log, fact_id, digest, approval):
    """The F0 check, exactly like personal_memory.approve: CJ's Approval of kind memory_write for THIS card and digest."""
    from . import permissions
    if not isinstance(approval, permissions.Approval) or approval.kind != "memory_write" or \
            approval.actor not in control.CJ_ACTORS or approval.ref != str(fact_id) or approval.digest != digest:
        raise MemoryRefused("needs_cj_approval")
    if not permissions.check(conn, "memory", "memory_write", actor=approval.actor, approval=approval, log=log):
        raise MemoryRefused("permission_refused")
    return approval.actor


def _load(conn, fact_id, digest):
    row = _get(conn, fact_id)
    if row is None:
        raise MemoryRefused("unknown")
    if digest != row["digest"]:
        raise MemoryRefused("digest_mismatch")
    return row


def _close_target(conn, tid, actor, now):
    if not conn.execute("UPDATE memory_fact SET status = 'closed', valid_to = ?, closed_by = ? WHERE id = ? AND status = "
                        "'accepted' AND valid_to IS NULL", (now, actor, tid)).rowcount:
        raise MemoryRefused("card_changed")


def approve(conn, log, fact_id, digest, approval, edited_text=None, clock=time.time):
    """CJ accepts a card. add: it becomes a current fact. update: the fact it points at is closed first and this one
    supersedes it. delete: the target and the card are closed, nothing is removed. noop: refused. `edited_text`: CJ's own
    wording (checked like a proposal; what was proposed stays in proposed_text)."""
    actor = _cj(conn, log, fact_id, digest, approval)
    with _tx(conn):
        row = _load(conn, fact_id, digest)
        if row["status"] != "proposed":
            raise MemoryRefused("already_decided")
        if row["decision"] == "noop":
            raise MemoryRefused("noop_card")
        fresh = _card_digest(row["proposed_text"], row["source"], row["proposer"], row["origin_ref"], row["decision"],
                             _target_state(conn, row["target_id"]), row["created"])
        if fresh != row["digest"]:
            raise MemoryRefused("card_changed")
        text, edited = row["text"], 0
        if edited_text is not None:
            if not isinstance(edited_text, str):
                raise MemoryRefused("bad_text")
            text = _clean(edited_text)
            edited = int(text != row["proposed_text"])
        now = clock()
        if row["decision"] == "delete":
            _close_target(conn, row["target_id"], actor, now)
            conn.execute("UPDATE memory_fact SET status = 'closed', valid_from = ?, valid_to = ?, decided_by = ?, closed_by = ?, "
                         "decided_ts = ? WHERE id = ? AND status = 'proposed'", (now, now, actor, actor, now, fact_id))
        else:
            if row["decision"] == "update":
                _close_target(conn, row["target_id"], actor, now)
            conn.execute("UPDATE memory_fact SET status = 'accepted', valid_from = ?, decided_by = ?, decided_ts = ?, text = ?, "
                         "edited = ? WHERE id = ? AND status = 'proposed'", (now, actor, now, text, edited, fact_id))
            _index(conn, fact_id, text)
        log.write("approval", "jarvis", actor, code="memory_fact_accepted" if row["decision"] != "delete" else "memory_fact_deleted",
                  detail="id=%d,decision=%s" % (fact_id, row["decision"]), count=fact_id)
    return card(conn, fact_id)


def reject(conn, log, fact_id, digest, approval, clock=time.time):
    actor = _cj(conn, log, fact_id, digest, approval)
    with _tx(conn):
        row = _load(conn, fact_id, digest)
        if row["status"] != "proposed":
            raise MemoryRefused("already_decided")
        now = clock()
        conn.execute("UPDATE memory_fact SET status = 'rejected', decided_by = ?, decided_ts = ? WHERE id = ? AND status = "
                     "'proposed'", (actor, now, fact_id))
        log.write("approval", "jarvis", actor, code="memory_fact_rejected", detail="id=%d" % fact_id, count=fact_id)
    return card(conn, fact_id)


def close(conn, log, fact_id, digest, approval, clock=time.time):
    """CJ ends a current fact (valid_to = now). The row stays, in History."""
    actor = _cj(conn, log, fact_id, digest, approval)
    with _tx(conn):
        row = _load(conn, fact_id, digest)
        if row["status"] != "accepted" or row["valid_to"] is not None:
            raise MemoryRefused("not_current")
        _close_target(conn, fact_id, actor, clock())
        log.write("approval", "jarvis", actor, code="memory_fact_closed", detail="id=%d" % fact_id, count=fact_id)
    return card(conn, fact_id)


def _new_cj_fact(conn, log, text, actor, now, origin_ref, replaces=None):
    digest = _card_digest(text, "cj", actor, origin_ref, "update" if replaces else "add",
                          _target_state(conn, replaces), now)
    fid = conn.execute("INSERT INTO memory_fact (proposed_text, text, source, proposer, origin_ref, status, decision, "
                       "target_id, supersedes, digest, created, valid_from, decided_by, decided_ts) VALUES (?, ?, 'cj', ?, ?, "
                       "'accepted', ?, ?, ?, ?, ?, ?, ?, ?)",
                       (text, text, actor, origin_ref, "update" if replaces else "add", replaces, replaces, digest, now, now,
                        actor, now)).lastrowid
    _index(conn, fid, text)
    return fid


def edit(conn, log, fact_id, digest, approval, new_text, clock=time.time):
    """CJ rewrites a current fact: the old one is closed and a new CJ fact (accepted at once) supersedes it."""
    actor = _cj(conn, log, fact_id, digest, approval)
    text = _clean(new_text)
    with _tx(conn):
        row = _load(conn, fact_id, digest)
        if row["status"] != "accepted" or row["valid_to"] is not None:
            raise MemoryRefused("not_current")
        now = clock()
        _close_target(conn, fact_id, actor, now)
        fid = _new_cj_fact(conn, log, text, actor, now, "edit:%d" % fact_id, replaces=fact_id)
        log.write("approval", "jarvis", actor, code="memory_fact_edited", detail="id=%d,new=%d" % (fact_id, fid), count=fid)
    return card(conn, fid)


def add_cj(conn, log, text, approval, clock=time.time):
    """CJ adds a fact himself. His Approval is for ref "new" and the text's digest (text_digest)."""
    from . import permissions
    text = _clean(text)
    if not isinstance(approval, permissions.Approval) or approval.kind != "memory_write" or \
            approval.actor not in control.CJ_ACTORS or approval.ref != "new" or approval.digest != text_digest(text):
        raise MemoryRefused("needs_cj_approval")
    if not permissions.check(conn, "memory", "memory_write", actor=approval.actor, approval=approval, log=log):
        raise MemoryRefused("permission_refused")
    with _tx(conn):
        fid = _new_cj_fact(conn, log, text, approval.actor, clock(), "cj")
        log.write("approval", "jarvis", approval.actor, code="memory_fact_added", detail="id=%d" % fid, count=fid)
    return card(conn, fid)


def add_anyway(conn, log, fact_id, digest, approval, clock=time.time):
    """On a no-op card: CJ wants it anyway. The no-op card is rejected and a fresh proposal (forced add) takes its place."""
    actor = _cj(conn, log, fact_id, digest, approval)
    with _tx(conn):
        row = _load(conn, fact_id, digest)
        if row["status"] != "proposed" or row["decision"] != "noop":
            raise MemoryRefused("not_noop")
        conn.execute("UPDATE memory_fact SET status = 'rejected', decided_by = ?, decided_ts = ? WHERE id = ?",
                     (actor, clock(), fact_id))
        fresh = propose(conn, log, row["proposed_text"], row["source"], row["proposer"], origin_ref=row["origin_ref"],
                        force_add=True, clock=clock)
    return fresh


# ---------------------------------------------------------------- search and the meaning hook
def embed_model(conn):
    r = conn.execute("SELECT value FROM engine_state WHERE key = ?", (EMBED_KEY,)).fetchone()
    return r[0] if r and r[0] else None


def set_embed_model(conn, log, model, actor, capabilities=None):
    """CJ alone chooses the embedding model (None turns meaning search off). The model must say it can embed:
    `capabilities(model)` (Ollama's /api/show list) must include "embedding". A chat model answers /api/embed with an
    error and unloads the loaded model, so anything else is refused before a single embed call."""
    if actor not in control.CJ_ACTORS:
        raise MemoryRefused("not_cj")
    if model is None:
        conn.execute("DELETE FROM engine_state WHERE key = ?", (EMBED_KEY,))
        log.write("setting", "jarvis", actor, code="memory_embed_model", detail="off")
        return None
    if not isinstance(model, str) or not MODEL_NAME.fullmatch(model):
        raise MemoryRefused("bad_model")
    try:
        caps = capabilities(model) if callable(capabilities) else None
    except Exception:
        caps = None
    if not isinstance(caps, (list, tuple)) or "embedding" not in caps:
        raise MemoryRefused("model_not_embedding")
    conn.execute("INSERT INTO engine_state (key, value, ts) VALUES (?, ?, datetime('now')) ON CONFLICT(key) DO UPDATE SET "
                 "value = excluded.value, ts = excluded.ts", (EMBED_KEY, model))
    log.write("setting", "jarvis", actor, code="memory_embed_model", detail="on")
    return model


def _pack(vec):
    return array.array("f", [float(x) for x in vec]).tobytes()


def _unpack(blob):
    a = array.array("f")
    a.frombytes(blob)
    return list(a)


def _cos(a, b):
    if len(a) != len(b):
        return 0.0
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(x * x for x in b))
    return sum(x * y for x, y in zip(a, b)) / (na * nb) if na and nb else 0.0


def _embed_texts(model, embed, texts):
    """The hook's answer for `texts`, or None on ANY failure (one attempt; a bad count or non-number is a failure)."""
    try:
        out = embed(model, list(texts))
        if not isinstance(out, (list, tuple)) or len(out) != len(texts):
            return None
        vecs = [[float(x) for x in v] for v in out]
        return vecs if all(vecs) else None
    except Exception:
        return None


def embed_missing(conn, embed, limit=50):
    """Make vectors for current facts that have none for CJ's model. 0 and no call without a CJ-set model."""
    model = embed_model(conn)
    if not model or not callable(embed):
        return 0
    rows = conn.execute("SELECT f.id, f.text FROM memory_fact f WHERE f.status = 'accepted' AND f.valid_to IS NULL AND NOT "
                        "EXISTS (SELECT 1 FROM memory_fact_vec v WHERE v.fact_id = f.id AND v.model = ?) LIMIT ?",
                        (model, max(1, min(int(limit), 500)))).fetchall()
    if not rows:
        return 0
    vecs = _embed_texts(model, embed, [r[1] for r in rows])
    if vecs is None:
        return 0
    with _tx(conn):
        for (fid, _), v in zip(rows, vecs):
            conn.execute("INSERT OR REPLACE INTO memory_fact_vec (fact_id, model, dim, vec, ts) VALUES (?, ?, ?, ?, ?)",
                         (fid, model, len(v), _pack(v), time.time()))
    return len(rows)


def _vector_ids(conn, query, embed, scope_sql):
    model = embed_model(conn)
    if not model or not callable(embed):
        return []
    got = _embed_texts(model, embed, [query])
    if got is None:
        return []
    scored = []
    for fid, dim, blob in conn.execute("SELECT v.fact_id, v.dim, v.vec FROM memory_fact_vec v JOIN memory_fact f ON f.id = "
                                       "v.fact_id WHERE v.model = ? AND " + scope_sql.replace("status", "f.status")
                                       .replace("valid_to", "f.valid_to"), (model,)):
        c = _cos(got[0], _unpack(blob))
        if c >= VEC_MIN:
            scored.append((c, fid))
    return [fid for c, fid in sorted(scored, reverse=True)]


def _fuse(keyword, vector):
    score = {}
    for r, fid in enumerate(keyword, 1):
        score[fid] = score.get(fid, 0.0) + 1.0 / (60 + r)
    for r, fid in enumerate(vector, 1):
        score[fid] = score.get(fid, 0.0) + RRF_VEC / (60 + r)
    return sorted(score, key=lambda f: (-score[f], -f)), score


def search(conn, q, scope="current", limit=10, embed=None):
    """Facts matching `q` by keyword (and by meaning when CJ's embedding model and an `embed` hook exist), best first, each a
    dict with its card fields and "score". Empty query: nothing."""
    if scope not in SCOPES:
        raise MemoryRefused("bad_scope")
    q = _norm(q)[:200] if isinstance(q, str) else ""
    if not q:
        return []
    sql = _STATUS_SQL[scope]
    kw = _keyword_ids(conn, q, scope_sql=sql)
    ids, score = _fuse(kw, _vector_ids(conn, q, embed, sql))
    out = []
    for fid in ids:
        row = _row(conn.execute(_SELECT + " WHERE id = ? AND " + sql, (fid,)).fetchone())
        if row:
            row["score"] = round(score[fid], 5)
            out.append(row)
        if len(out) >= max(1, min(int(limit) if type(limit) is int else 10, 50)):
            break
    return out


# ---------------------------------------------------------------- retrieval for a prompt
def facts_block(texts):
    lines, used = [HEADER], len(HEADER)
    for t in texts:
        line = "- " + " ".join(t.split())[:FACT_CHARS]
        if used + len(line) + 1 > BLOCK_CHARS:
            break
        lines.append(line)
        used += len(line) + 1
    return "\n".join(lines)


def retrieve_for_prompt(conn, query, embed=None, limit=RETRIEVE_LIMIT):
    """(block, fact ids) for the few CURRENT accepted facts relevant to `query`; ("", []) when none. Relevant: it shares
    at least two content words with the fact (one when either has only one), or the meaning hook finds it."""
    qt = terms(query)
    hits = []
    if qt:
        for fid, text in _current_rows(conn):
            ft = terms(text)
            shared = len(qt & ft)
            if shared and shared >= min(2, len(qt), len(ft)):
                hits.append((shared, fid))
    ranked = [fid for _, fid in sorted(hits, key=lambda h: (-h[0], -h[1]))]
    for fid in _vector_ids(conn, _norm(query)[:200], embed, _STATUS_SQL["current"]):
        if fid not in ranked:
            ranked.append(fid)
    ranked = ranked[:max(1, min(int(limit), 8))]
    if not ranked:
        return "", []
    texts, ids = [], []
    for fid in ranked:
        r = conn.execute("SELECT text FROM memory_fact WHERE id = ? AND status = 'accepted' AND valid_to IS NULL", (fid,)).fetchone()
        if r:
            texts.append(r[0])
            ids.append(fid)
    block = facts_block(texts)
    kept = block.count("\n")  # lines after the header
    return (block, ids[:kept]) if kept else ("", [])


def leaks(conn, text):
    """True when `text` (a search query or a URL text) repeats a fact CJ approved, current or closed, however many facts
    there are (v1.1.38 audit r2 HIGHs). The rule: ANY two distinct content words of one fact appear anywhere in the text
    (in any order); a fact of ONE content word matches on that word; a fact with no content word matches when all its
    words appear in a row (v1.1.38 audit r1 HIGH). The text is read as written and URL-decoded / HTML-unescaped, with
    full-width, invisible, glued, look-alike and plural forms folded (fix round 2). The price is more refused AI
    searches; CJ's own typed searches are exempt. Fails closed: an error means True."""
    try:
        forms = [_guard_words(f) for f in _guard_forms(text)]
        words = set().union(*(_guard_content(f) for f in forms))
        every = [[_guard_key(w) for w in f] for f in forms]
        for _, ftext in _guarded_rows(conn):
            fall = _guard_words(ftext or "")
            fwords = _guard_content(fall)
            if fwords and len(fwords & words) >= min(2, len(fwords)):
                return True
            if not fwords:
                fall = [_guard_key(w) for w in fall]
                if fall and any(seq[i:i + len(fall)] == fall for seq in every for i in range(len(seq) - len(fall) + 1)):
                    return True
        return False
    except Exception:
        return True


# ---------------------------------------------------------------- use records
def record_use(conn, ids, used_by, ref, call_id=None, provider=None, clock=time.time):
    if used_by not in USED_BY:
        raise MemoryRefused("bad_use")
    now = clock()
    for fid in ids:
        if type(fid) is int:
            conn.execute("INSERT INTO memory_fact_use (ts, fact_id, used_by, ref, call_id, provider) VALUES (?, ?, ?, ?, ?, ?)",
                         (now, fid, used_by, str(ref)[:100], str(call_id)[:64] if call_id else None,
                          str(provider)[:40] if provider else None))


def used_for(conn, used_by, ref):
    """The fact ids one chat answer, planned run or tool run used (first use first)."""
    return [r[0] for r in conn.execute("SELECT fact_id FROM memory_fact_use WHERE used_by = ? AND ref = ? GROUP BY fact_id "
                                       "ORDER BY MIN(id)", (used_by, str(ref)))]


def used_in_task(conn, task_id):
    """True when an attempt of this task already put facts in a prompt or read them through a tool (a resumed run stays private),
    or (v1.1.39 audit r2) the task came from a chat that held facts, so its own text may repeat one."""
    if type(task_id) is not int:
        return False
    if conn.execute("SELECT 1 FROM chat_task WHERE task_id = ? AND memory = 1", (task_id,)).fetchone():
        return True
    return conn.execute("SELECT 1 FROM memory_fact_use WHERE used_by IN ('planner', 'agent_tool') AND ref = ? LIMIT 1",
                        (str(task_id),)).fetchone() is not None


def task_used(conn, task_id):
    """The fact ids (never text) a task used, for the task record."""
    return [r[0] for r in conn.execute("SELECT fact_id FROM memory_fact_use WHERE used_by IN ('planner', 'agent_tool') AND "
                                       "ref = ? GROUP BY fact_id ORDER BY MIN(id)", (str(task_id),))]


# ---------------------------------------------------------------- an agent run that holds memory
def _chain(ctx):
    seen = []
    while ctx is not None and ctx not in seen:
        seen.append(ctx)
        ctx = getattr(ctx, "parent_ctx", None)
    return seen


# v1.1.38 fix round 4 (D160, audit r4): ONE outbound rule for a run that holds memory facts. Every tool call of such a run
# passes through it (grants.use for agents, chat_web.memory_gate for chat). Only purely local tools are skipped; any other
# tool (web, Gmail, Calendar, MCP, notices, cards, and any tool added later) has every text argument checked with leaks().
LOCAL_TOOLS = frozenset({"memory_query", "memory_propose", "use_ai", "read_folders", "write_output", "manage_agents"})


def arg_texts(value):
    """Every string inside a tool's arguments: nested dicts and lists, dict keys included (v1.1.38 audit r5 LOW)."""
    out, stack = [], [value]
    while stack:
        v = stack.pop()
        if isinstance(v, str):
            out.append(v)
        elif isinstance(v, dict):
            stack.extend(v.keys())
            stack.extend(v.values())
        elif isinstance(v, (list, tuple)):
            stack.extend(v)
    return out


def outbound_refusal(ctx, tool, args):
    """None, or why a memory-marked run may not make this tool call: "memory_run_no_auto_send" (no mail is ever sent
    without CJ's click once the run holds facts: a reworded fact would pass a text check), "memory_in_text" (a text
    argument repeats an approved fact, current or closed; "memory_in_url" for the two fetch tools, the reason fix round 3
    gave them). Fails closed."""
    if tool == "manage_agents" and isinstance(args, dict) and args.get("action") == "create":
        # v1.1.38 fix round 5 (audit r5 HIGH): a new agent's saved instructions feed later, UNMARKED runs, so a run that
        # holds facts never creates an agent (a reworded fact would pass a text check)
        try:
            return "memory_run_cannot_create_agent" if marked(ctx) else None
        except Exception:
            return "memory_run_cannot_create_agent"
    if tool in LOCAL_TOOLS:
        return None
    hit = "memory_in_url" if tool in ("fetch_public_url", "web_fetch") else "memory_in_text"
    try:
        if not marked(ctx):
            return None
        if tool == "gmail" and isinstance(args, dict) and args.get("op") in ("send_to_me", "send_to_trusted"):
            return "memory_run_no_auto_send"
        texts = arg_texts(args)
        return hit if texts and leaks(ctx.conn, " | ".join(texts)) else None
    except Exception:
        return hit


def marked(ctx):
    """True when this run, or the run that started it, holds memory facts."""
    return any(getattr(c, "memory_facts", False) for c in _chain(ctx))


def mark_run(ctx):
    """The run now holds private facts: tagged sensitive (here and in every parent run) and every later model call carries
    private_memory (private_call)."""
    for c in _chain(ctx):
        c.memory_facts = True
        inner = getattr(c, "call", None)
        # L3: a tool that calls the model through ctx.call (not the run loop's bound function) is private too from now on.
        # Bound only here, once the run holds facts: an unmarked run keeps its raw call, whose caller frame the public-web
        # token check reads (wrapper.PUBLIC_WEB_CALLER).
        if callable(inner) and not getattr(inner, "memory_private", False):
            c.call = private_call(c, inner)
        if getattr(c, "tagged", None) is not None and "sensitive" not in c.tagged:
            c.tagged.append("sensitive")


_TAG = lanes.Tagged("private memory", "sensitive")


def root_task(ctx):
    """The task id a run's memory use belongs to: the root run's (ctx.record_task, else the outermost task id along the parent
    chain), so a nested child's read is recorded against the parent that a resume will meet."""
    rt = getattr(ctx, "record_task", None)
    if type(rt) is int:
        return rt
    ids = [t for t in (getattr(c, "task_id", None) for c in _chain(ctx)) if type(t) is int]
    return ids[-1] if ids else None


def private_call(ctx, inner):
    """The model-call function a run binds ONCE at its start: unchanged until the run holds memory, then every call carries
    private_memory=True and a sensitive tag (a later mark_run is seen, even by a caller that kept the function)."""
    def call(lane, prompt, **kw):
        if marked(ctx):
            kw["private_memory"] = True
            ctxl = list(kw.get("context") or ())
            if _TAG not in ctxl:  # a call wrapped twice (tools.call, then a child's own binding) adds it once
                ctxl.append(_TAG)
            kw["context"] = ctxl
        return inner(lane, prompt, **kw)
    call.memory_private = True
    route = getattr(inner, "research_route", None)
    if route is not None:
        call.research_route = route
    return call
