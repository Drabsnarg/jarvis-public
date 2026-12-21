"""Small, explicit, read-only local text library built on Local Context permissions."""
import datetime as dt
import hashlib
import os
import stat
import uuid

FORMATS = {".txt", ".md", ".markdown", ".csv", ".json", ".log"}
MAX_FILES, MAX_FILE, MAX_TOTAL = 300, 512 * 1024, 20 * 1024 * 1024
_PRIVATE = __import__("re").compile(r"(?i)(secret|credential|password|token|oauth|private|\.env|authorized[_-]?keys?|id[_-]?rsa|\.pem|\.key|\.pfx)")
_SECRET_VALUE = __import__("re").compile(r"(?i)(api[_-]?key|client[_-]?secret|token|password|credential|secret)\s*[:=]\s*[^\s,;]+")
_EMAIL = __import__("re").compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", __import__("re").I)


def _path(path):
    from .local_context_mcp import _safe_root
    return _safe_root(path, True)


def roots(conn):
    return [dict(id=r[0],path=r[1],label=r[2],state=r[3],updated_at=r[4],files=conn.execute("SELECT count(*) FROM knowledge_document WHERE root_id=?",(r[0],)).fetchone()[0],
                  size_bytes=conn.execute("SELECT coalesce(sum(size_bytes),0) FROM knowledge_document WHERE root_id=?",(r[0],)).fetchone()[0])
            for r in conn.execute("SELECT id,path,label,state,updated_at FROM knowledge_library_root ORDER BY label")]


def add_root(conn, path):
    safe = _path(path)
    from .local_context_mcp import load_settings
    allowed = {_path(x) for x in load_settings(conn)["allowed_folders"]}
    if safe not in allowed: raise ValueError("Add this folder to Local Context's allowed folders first.")
    ident=uuid.uuid4().hex; label=os.path.basename(safe.rstrip(os.sep)) or "Approved folder"
    conn.execute("INSERT INTO knowledge_library_root(id,path,label,state,updated_at) VALUES(?,?,?,'not_indexed',?)",
                 (ident,safe,label,dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")))
    return ident


def exclude(conn, path, kind):
    if kind not in ("file","folder"): raise ValueError("Exclusion must be a file or folder.")
    candidate=os.path.abspath(path)
    roots_list=[r[0] for r in conn.execute("SELECT path FROM knowledge_library_root")]
    if not any(os.path.commonpath((candidate,r))==r for r in roots_list): raise ValueError("Exclusion must remain inside a library folder.")
    conn.execute("INSERT INTO knowledge_library_exclusion(path,kind,created_at) VALUES(?,?,?) ON CONFLICT(path) DO UPDATE SET kind=excluded.kind,created_at=excluded.created_at",
                 (candidate,kind,dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")))


def rebuild(conn, root_id):
    root=conn.execute("SELECT path FROM knowledge_library_root WHERE id=?",(root_id,)).fetchone()
    if not root: raise ValueError("Library folder was removed.")
    root=_path(root[0]); exclusions=list(conn.execute("SELECT path,kind FROM knowledge_library_exclusion"))
    count=total=errors=0; now=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    conn.execute("DELETE FROM knowledge_document WHERE root_id=?",(root_id,))
    stack=[root]
    while stack and count<MAX_FILES and total<MAX_TOTAL:
        folder=stack.pop()
        try: entries=list(os.scandir(folder))
        except OSError: errors+=1; continue
        for entry in entries:
            if count>=MAX_FILES or total>=MAX_TOTAL: break
            try:
                info=entry.stat(follow_symlinks=False); p=os.path.abspath(entry.path)
                if entry.is_symlink() or getattr(info,"st_file_attributes",0)&0x400: continue
                if any((kind=="folder" and os.path.commonpath((p,x))==x) or (kind=="file" and p==x) for x,kind in exclusions): continue
                if stat.S_ISDIR(info.st_mode):
                    if os.path.commonpath((p,root))==root: stack.append(p)
                    continue
                if not stat.S_ISREG(info.st_mode) or os.path.splitext(entry.name)[1].lower() not in FORMATS or info.st_size>MAX_FILE: continue
                if _PRIVATE.search(entry.name): continue
                if os.path.commonpath((p,root))!=root: continue
                with open(p,"rb") as f: raw=f.read(MAX_FILE+1)
                text=raw.decode("utf-8")
                if len(raw)>MAX_FILE: continue
                text=text.replace("\x00","")
                text=_SECRET_VALUE.sub(r"\1=[redacted]",text)
                text=_EMAIL.sub("[redacted email]",text)
                rel=os.path.relpath(p,root).replace(os.sep,"/")
                conn.execute("INSERT INTO knowledge_document(path,root_id,relative_path,name,size_bytes,modified_ns,sha256,content,indexed_at) VALUES(?,?,?,?,?,?,?,?,?)",
                    (p,root_id,rel,entry.name,len(raw),info.st_mtime_ns,hashlib.sha256(raw).hexdigest(),text,now))
                count+=1;total+=len(raw)
            except (OSError,UnicodeError,ValueError): errors+=1
    state="error" if errors and not count else "partial" if errors or stack else "current"
    conn.execute("UPDATE knowledge_library_root SET state=?,updated_at=? WHERE id=?",(state,now,root_id))
    return {"state":state,"files":count,"size_bytes":total,"errors":errors,"updated_at":now}


def ask(conn, question, limit=5):
    if not isinstance(question,str) or not question.strip() or len(question)>300: raise ValueError("Ask a question of up to 300 characters.")
    terms=[x.lower() for x in question.split() if len(x)>2][:12]
    if not terms: return {"state":"empty","answer":"Add more detail to the question.","citations":[]}
    hits=[]
    for p,name,rel,content in conn.execute("SELECT path,name,relative_path,content FROM knowledge_document LIMIT 300"):
        for number,line in enumerate(content.splitlines(),1):
            low=line.lower(); score=sum(low.count(t) for t in terms)
            if score: hits.append((score,name,rel,number,line[:500],p))
    hits.sort(key=lambda x:x[0],reverse=True)
    citations=[{"file":h[1],"path":h[2],"line":h[3],"excerpt":h[4],"original":h[5]} for h in hits[:max(1,min(int(limit),10))]]
    return {"state":"current" if citations else "empty","answer":("Matching source excerpts (no generated facts): " + " ".join(x["excerpt"] for x in citations)) if citations else "No matching source lines were found.","citations":citations}


def remove(conn, root_id):
    conn.execute("DELETE FROM knowledge_library_root WHERE id=?",(root_id,))
