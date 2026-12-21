"""Memory and import staging (D6; D33 part 4; 10_DOCS/FULLRUN_DESIGN.md part 4).

- memory: what Jarvis remembers, each item with its source, data class and times. Searched with
  SQLite FTS5 (memory_fts, made by ensure_index when the build has FTS5) or, without it, the plain
  token index memory_terms (always kept). search() respects the caller's data class (audit O1): a
  public caller never sees a sensitive memory; every result is a lanes.Tagged carrying its class.
- import_file(): LOCAL files only (txt, md, jsonl, simple csv), read and never written, split into
  items, scanned for secrets (secretscan.py) and put in STAGING with a redacted preview.
- decide(): CJ only (cj_cli, cj_gui), logged as an "approval" row (code memory_*): merge (only an
  item with no findings), merge_redacted, merge_as_is (CJ accepts that item's findings), reject. A
  decided staging item is final (DB trigger).
Nothing here sends memory anywhere, and nothing calls a model with it in this round.
"""
import csv
import hashlib
import datetime as dt
import io
import json
import os
import re
import stat

from . import secretscan
from .db import CJ_ACTORS
from .lanes import Tagged

MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_ITEMS = 2000
MAX_TEXT = 20000
KINDS = (".txt", ".md", ".jsonl", ".csv",'.json')
DECISIONS = ("merge", "merge_redacted", "merge_as_is", "reject")
_WORD = re.compile(r"[a-z0-9][a-z0-9'_-]{1,40}")
_LOCAL_PATH = re.compile(r'^[A-Za-z]:\\[^\x00-\x1f<>"|?*]{1,240}$')
_SOURCE = re.compile(r"^[A-Za-z0-9 _.,:()/-]{1,80}$")


class MemoryRefused(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def terms(text):
    return sorted(set(_WORD.findall((text or "").lower())))


# ---------------------------------------------------------------- the index
def has_fts(conn):
    return conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'memory_fts'").fetchone() is not None


def ensure_index(conn):
    """Create the FTS5 index if this SQLite has FTS5 (and fill it). Returns "fts5" or "terms"."""
    if has_fts(conn):
        return "fts5"
    try:
        conn.execute("CREATE VIRTUAL TABLE memory_fts USING fts5(title, text, content='memory', content_rowid='id')")
    except Exception:
        return "terms"
    conn.execute("INSERT INTO memory_fts (memory_fts) VALUES ('rebuild')")
    return "fts5"


def _index(conn, mid, title, text):
    conn.execute("DELETE FROM memory_terms WHERE memory_id = ?", (mid,))
    conn.executemany("INSERT OR IGNORE INTO memory_terms (term, memory_id) VALUES (?, ?)",
                     [(w, mid) for w in terms(title + " " + text)])
    if has_fts(conn):
        conn.execute("INSERT INTO memory_fts (rowid, title, text) VALUES (?, ?, ?)", (mid, title, text))


def add(conn, source, data_class, text, title="", staging_id=None):
    """One memory (used by decide; CJ's merge is the only way in from an import)."""
    if data_class not in ("public", "sensitive"):
        raise MemoryRefused("bad_class")
    ensure_index(conn)
    now = _now()
    cur = conn.execute("INSERT INTO memory (ts, updated_ts, source, data_class, title, text, staging_id) "
                       "VALUES (?, ?, ?, ?, ?, ?, ?)", (now, now, source, data_class, title, text, staging_id))
    _index(conn, cur.lastrowid, title, text)
    return cur.lastrowid


def search(conn, query, caller_class, k=5, backend=None):
    """The top-k memories the caller may see, as Tagged(text, class) with id, title and source.
    caller_class "public" sees only public memories (O1); anything else sees all."""
    words = terms(query)
    if not words:
        return []
    k = max(1, min(int(k), 50))
    allowed = ("public",) if caller_class == "public" else ("public", "sensitive")
    marks = ",".join("?" * len(allowed))
    backend = backend or ensure_index(conn)
    if backend == "fts5":
        match = " OR ".join('"%s"' % w.replace('"', "") for w in words)
        rows = conn.execute("SELECT m.id, m.title, m.text, m.data_class, m.source FROM memory_fts f JOIN memory m "
                            "ON m.id = f.rowid WHERE memory_fts MATCH ? AND m.data_class IN (%s) "
                            "ORDER BY bm25(memory_fts), m.id LIMIT ?" % marks, [match] + list(allowed) + [k]).fetchall()
    else:
        wm = ",".join("?" * len(words))
        rows = conn.execute("SELECT m.id, m.title, m.text, m.data_class, m.source FROM memory m JOIN "
                            "(SELECT memory_id, COUNT(*) AS hits FROM memory_terms WHERE term IN (%s) GROUP BY memory_id) h "
                            "ON h.memory_id = m.id WHERE m.data_class IN (%s) ORDER BY h.hits DESC, m.id LIMIT ?"
                            % (wm, marks), list(words) + list(allowed) + [k]).fetchall()
    return [{"id": r[0], "title": r[1], "source": r[4], "data_class": r[3], "item": Tagged(r[2], r[3])} for r in rows]


# ---------------------------------------------------------------- import (local files only)
def check_source(path):
    """The checked local file to read, or MemoryRefused. No URL, no UNC path, no link."""
    if not isinstance(path, str) or not _LOCAL_PATH.match(path) or ".." in re.split(r"[\\/]+", path):
        raise MemoryRefused("not_a_local_path")
    ext = os.path.splitext(path)[1].lower()
    if ext not in KINDS:
        raise MemoryRefused("unsupported_type")
    cur = path[:3]
    for part in [p for p in re.split(r"[\\/]+", path[3:]) if p]:
        cur = os.path.join(cur, part)
        try:
            st = os.lstat(cur)
        except OSError:
            raise MemoryRefused("missing")
        if stat.S_ISLNK(st.st_mode) or getattr(st, "st_file_attributes", 0) & 0x400:
            raise MemoryRefused("link")
    if not stat.S_ISREG(st.st_mode):
        raise MemoryRefused("not_a_file")
    if st.st_size > MAX_FILE_BYTES:
        raise MemoryRefused("too_big")
    return path


def parse(name, raw):
    """[(title, text)] from the file's bytes, by type."""
    text = raw.decode("utf-8-sig", errors="replace")
    ext = os.path.splitext(name)[1].lower()
    items = []
    if ext=='.json':
        from . import conversation_exports
        try:return conversation_exports.parse(raw)
        except (ValueError,UnicodeError,AttributeError,TypeError):raise MemoryRefused('unsupported_export_subset')
    if ext in (".txt", ".md"):
        title = ""
        for block in re.split(r"\n\s*\n", text.replace("\r\n", "\n")):
            block = block.strip()
            if not block:
                continue
            if ext == ".md" and block.startswith("#"):
                head, _, rest = block.partition("\n")
                title = head.lstrip("#").strip()[:200]
                block = rest.strip()
                if not block:
                    continue
            items.append((title, block))
    elif ext == ".jsonl":
        for line in text.splitlines():
            if not line.strip():
                continue
            try:
                d = json.loads(line)
            except ValueError:
                raise MemoryRefused("bad_jsonl")
            if not isinstance(d, dict) or not isinstance(d.get("text"), str):
                raise MemoryRefused("bad_jsonl")
            items.append((str(d.get("title") or "")[:200], d["text"]))
    else:
        reader = csv.DictReader(io.StringIO(text))
        if not reader.fieldnames or "text" not in reader.fieldnames:
            raise MemoryRefused("csv_needs_text_column")
        for row in reader:
            if row.get("text"):
                items.append(((row.get("title") or "")[:200], row["text"]))
    items = [(t, x.strip()[:MAX_TEXT]) for t, x in items if x.strip()]
    if len(items) > MAX_ITEMS:
        raise MemoryRefused("too_many_items")
    return items


def import_file(conn, log, path, source=None, data_class="sensitive", actor="cj_cli"):
    """Stage every item of one local file. Returns (staged count, flagged count). Nothing is merged."""
    if actor not in CJ_ACTORS:
        raise MemoryRefused("not_cj")
    if data_class not in ("public", "sensitive"):
        raise MemoryRefused("bad_class")
    path = check_source(path)
    source = source or os.path.basename(path)
    if not _SOURCE.match(source):
        raise MemoryRefused("bad_source_label")
    with open(path, "rb") as f:
        raw = f.read(MAX_FILE_BYTES + 1)
    if len(raw) > MAX_FILE_BYTES:
        raise MemoryRefused("too_big")
    return stage_bytes(conn,log,os.path.basename(path),raw,source,data_class,actor)


def stage_bytes(conn,log,name,raw,source,data_class,actor):
    if actor not in CJ_ACTORS:raise MemoryRefused('not_cj')
    if data_class not in ('public','sensitive'):raise MemoryRefused('bad_class')
    if not isinstance(name,str) or os.path.basename(name)!=name or os.path.splitext(name)[1].lower() not in KINDS:raise MemoryRefused('unsupported_type')
    if not isinstance(source,str) or not _SOURCE.fullmatch(source):raise MemoryRefused('bad_source_label')
    if not isinstance(raw,bytes) or len(raw)>MAX_FILE_BYTES:raise MemoryRefused('too_big')
    items = parse(name, raw)
    now, flagged = _now(), 0
    conn.execute("BEGIN IMMEDIATE")
    try:
        import_id=conn.execute('INSERT INTO memory_original(ts,source,sha256,content) VALUES (?,?,?,?)',
            (now,source,hashlib.sha256(raw).hexdigest(),raw)).lastrowid
        for title, text in items:
            found = secretscan.find(title + "\n" + text)
            t_found, x_found = secretscan.find(title), secretscan.find(text)
            flagged += bool(found)
            conn.execute("INSERT INTO memory_staging (ts, source, data_class, title, text, findings, preview,import_id) "
                         "VALUES (?, ?, ?, ?, ?, ?, ?,?)",
                         (now, source, data_class, secretscan.redact(title, t_found) if t_found else title, text,
                          json.dumps(secretscan.kinds(x_found + t_found)), secretscan.redact(text, x_found)[:2000],import_id))
        log.write("approval", "jarvis", actor, code="memory_staged", detail="items=%d,flagged=%d" % (len(items), flagged),
                  count=len(items))
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    return len(items), flagged


def edit(conn,log,mid,title,text,expected,actor):
    """CJ edits only derived memory; originals and staging text remain unchanged."""
    if actor not in CJ_ACTORS:raise MemoryRefused('not_cj')
    if type(mid)is not int or not isinstance(title,str) or len(title)>200 or not isinstance(text,str) or not 1<=len(text)<=MAX_TEXT or secretscan.find(title+'\n'+text):raise MemoryRefused('bad_edit')
    conn.execute('BEGIN IMMEDIATE')
    try:
        old=conn.execute('SELECT title,text FROM memory WHERE id=?',(mid,)).fetchone()
        if not old or hashlib.sha256(json.dumps(list(old),ensure_ascii=False).encode()).hexdigest()!=expected:raise MemoryRefused('stale_edit')
        conn.execute('INSERT INTO memory_revision(memory_id,ts,actor,title,text) VALUES (?,?,?,?,?)',(mid,_now(),actor,*old))
        if has_fts(conn):conn.execute("INSERT INTO memory_fts(memory_fts,rowid,title,text) VALUES ('delete',?,?,?)",(mid,*old))
        conn.execute('UPDATE memory SET title=?,text=?,updated_ts=? WHERE id=?',(title,text,_now(),mid))
        _index(conn,mid,title,text)
        log.write('approval','jarvis',actor,code='memory_edited',count=mid)
        conn.execute('COMMIT')
    except BaseException:
        conn.execute('ROLLBACK');raise


# ---------------------------------------------------------------- CJ's decision
STAGING_KEYS = ("id", "ts", "source", "data_class", "title", "findings", "preview", "state", "decided_by",
                "decided_ts", "decision",'import_id')


def staging(conn, states=("staged",), limit=200):
    marks = ",".join("?" * len(states))
    out = []
    for r in conn.execute("SELECT %s FROM memory_staging WHERE state IN (%s) ORDER BY id LIMIT ?"
                          % (", ".join(STAGING_KEYS), marks), list(states) + [max(1, min(int(limit), 1000))]):
        d = dict(zip(STAGING_KEYS, r))
        d["findings"] = json.loads(d["findings"])
        out.append(d)  # the raw text is never returned here: the preview is redacted
    return out


def decide(conn, log, item_id, decision, actor):
    """CJ's merge or reject of one staging item. Returns the new state; MemoryRefused otherwise."""
    if actor not in CJ_ACTORS:
        raise MemoryRefused("not_cj")
    if decision not in DECISIONS:
        raise MemoryRefused("bad_decision")
    conn.execute("BEGIN IMMEDIATE")
    try:
        r = conn.execute("SELECT id, source, data_class, title, text, findings, state FROM memory_staging WHERE id = ?",
                         (item_id,)).fetchone()
        err = None
        if r is None:
            err = "not_found"
        elif r[6] != "staged":
            err = "already_decided"
        elif decision == "merge" and json.loads(r[5]):
            err = "flagged_needs_choice"  # CJ must choose merge_redacted or merge_as_is for a flagged item
        if err:
            log.write("approval", "jarvis", actor, code="memory_refused_" + err, detail="item=%s" % item_id)
            conn.execute("COMMIT")
            raise MemoryRefused(err)
        state = "rejected" if decision == "reject" else "merged"
        now = _now()
        conn.execute("UPDATE memory_staging SET state = ?, decided_by = ?, decided_ts = ?, decision = ? WHERE id = ?",
                     (state, actor, now, decision, item_id))
        mid = None
        if state == "merged":
            text = secretscan.redact(r[4]) if decision == "merge_redacted" else r[4]
            title = secretscan.redact(r[3]) if decision == "merge_redacted" else r[3]
            mid = add(conn, r[1], r[2], text, title, staging_id=r[0])
        log.write("approval", "jarvis", actor, code="memory_" + decision, detail="item=%d" % item_id, count=mid)
        conn.execute("COMMIT")
        return state
    except MemoryRefused:
        raise
    except BaseException:
        conn.execute("ROLLBACK")
        raise


def counts(conn):
    s = dict(conn.execute("SELECT state, COUNT(*) FROM memory_staging GROUP BY state").fetchall())
    return {"memories": conn.execute("SELECT COUNT(*) FROM memory").fetchone()[0], "staged": s.get("staged", 0),
            "merged": s.get("merged", 0), "rejected": s.get("rejected", 0)}
