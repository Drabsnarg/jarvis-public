"""Explicit, preview-first organization for a configured local inbox."""
import datetime as dt
import hashlib
import json
import os
import secrets
import stat
import time
import uuid

MAX_FILES, MAX_FILE = 300, 100 * 1024 * 1024
_PRIVATE = (".env", "credential", "secret", "token", "password", "private", ".pem", ".key", ".pfx")


def _safe(path, existing=True):
    from .local_context_mcp import _safe_root
    return _safe_root(path, existing)


def _file(path):
    parent=_safe(os.path.dirname(os.path.abspath(path)),True)
    safe=os.path.join(parent,os.path.basename(path));info=os.lstat(safe)
    if not stat.S_ISREG(info.st_mode) or getattr(info,"st_file_attributes",0)&0x400 or info.st_size>MAX_FILE:
        raise ValueError("Only regular files up to 100 MB can be previewed.")
    if os.path.islink(safe) or os.path.normcase(os.path.realpath(safe))!=os.path.normcase(safe):raise ValueError("Reparse-point files are not allowed.")
    with open(safe,"rb") as f: digest=hashlib.sha256(f.read(MAX_FILE+1)).hexdigest()
    return safe,info,digest


def roots(conn):
    return [dict(id=r[0],path=r[1],label=r[2],created_at=r[3]) for r in conn.execute("SELECT id,path,label,created_at FROM file_inbox_root ORDER BY label")]


def add_root(conn,path):
    safe=_safe(path,True)
    from .local_context_mcp import load_settings
    allowed={_safe(p,True) for p in load_settings(conn)["allowed_folders"]}
    if safe not in allowed: raise ValueError("Configure this folder in Local Context before enabling File Inbox.")
    ident=uuid.uuid4().hex
    conn.execute("INSERT INTO file_inbox_root(id,path,label,created_at) VALUES(?,?,?,?)",(ident,safe,os.path.basename(safe.rstrip(os.sep)) or "Inbox",dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")))
    return ident


def exclude(conn,root_id,relative,kind):
    root=conn.execute("SELECT path FROM file_inbox_root WHERE id=?",(root_id,)).fetchone()
    if not root or kind not in ("file","folder") or not isinstance(relative,str) or not relative or os.path.isabs(relative): raise ValueError("File exclusion is invalid.")
    rel=os.path.normpath(relative)
    if rel==os.pardir or rel.startswith(os.pardir+os.sep): raise ValueError("File exclusion must remain under the configured root.")
    conn.execute("INSERT INTO file_inbox_exclusion(root_id,path,kind) VALUES(?,?,?) ON CONFLICT(root_id,path) DO UPDATE SET kind=excluded.kind",(root_id,rel,kind))


def scan(conn,root_id):
    from . import automations
    row=conn.execute("SELECT path FROM file_inbox_root WHERE id=?",(root_id,)).fetchone()
    if not row: raise ValueError("Configured inbox was removed.")
    root=_safe(row[0],True);ex=list(conn.execute("SELECT path,kind FROM file_inbox_exclusion WHERE root_id=?",(root_id,)))
    found=[];stack=[(root,0)];seen=0;hashes={};hash_bytes=0;started=time.monotonic()
    while stack and seen<MAX_FILES:
        folder,depth=stack.pop()
        try: entries=list(os.scandir(folder))
        except OSError: continue
        for ent in entries:
            seen+=1
            if seen>MAX_FILES or time.monotonic()-started>3: break
            if any(x in ent.name.lower() for x in _PRIVATE): continue
            try:
                st=ent.stat(follow_symlinks=False);p=os.path.abspath(ent.path);rel=os.path.relpath(p,root)
                if ent.is_symlink() or getattr(st,"st_file_attributes",0)&0x400:continue
                if any(rel==x or (kind=="folder" and rel.startswith(x+os.sep)) for x,kind in ex):continue
                if stat.S_ISDIR(st.st_mode) and depth<2:stack.append((p,depth+1));continue
                if not stat.S_ISREG(st.st_mode) or st.st_size>MAX_FILE:continue
                digest=None
                if st.st_size<=16*1024*1024 and hash_bytes+st.st_size<=64*1024*1024 and time.monotonic()-started<3:
                    try: _,_,digest=_file(p);hash_bytes+=st.st_size
                    except (OSError,ValueError):pass
                item={"relative":rel.replace(os.sep,"/"),"name":ent.name,"size_bytes":st.st_size,"modified_at":dt.datetime.fromtimestamp(st.st_mtime).astimezone().isoformat(timespec="seconds"),"sha256":digest,"duplicate":False,"possible_duplicate":False,"suggested_category":_category(ent.name)}
                if digest:
                    if digest in hashes:item["duplicate"]=True;hashes[digest]["duplicate"]=True
                    else:hashes[digest]=item
                found.append(item)
            except OSError:continue
    found.sort(key=lambda x:x["modified_at"],reverse=True)
    for item in found:
        if item.get("sha256"):
            automations.suggest(conn,"new_inbox_file",root_id+":"+item["sha256"],"A file in the configured inbox can be reviewed for organization.")
    return {"state":"bounded" if stack or seen>=MAX_FILES or time.monotonic()-started>=3 else "current","files":found[:MAX_FILES],"scanned_entries":min(seen,MAX_FILES)}


def _category(name):
    ext=os.path.splitext(name)[1].lower()
    return {".pdf":"Documents",".docx":"Documents",".txt":"Documents",".md":"Documents",".jpg":"Images",".jpeg":"Images",".png":"Images",".gif":"Images",".zip":"Archives",".7z":"Archives"}.get(ext,"Review")


def _destination(root,relative,allow_missing=True):
    if not isinstance(relative,str) or not relative or len(relative)>512 or os.path.isabs(relative) or "\0" in relative:raise ValueError("Destination must be a relative path under the configured inbox.")
    rel=os.path.normpath(relative)
    if rel in (os.curdir,os.pardir) or rel.startswith(os.pardir+os.sep):raise ValueError("Destination escapes the configured inbox.")
    full=os.path.abspath(os.path.join(root,rel))
    if os.path.commonpath((root,full))!=root:raise ValueError("Destination escapes the configured inbox.")
    parent=os.path.dirname(full);_safe(parent,not allow_missing)
    return full


def preview(conn,root_id,source,destination,operation="move",now=None):
    rootrow=conn.execute("SELECT path FROM file_inbox_root WHERE id=?",(root_id,)).fetchone()
    if not rootrow:raise ValueError("Configured inbox was removed.")
    root=_safe(rootrow[0],True)
    if operation not in ("move","rename"):raise ValueError("Only move and rename previews are supported.")
    src=_destination(root,source,False)
    if os.path.commonpath((root,src))!=root:raise ValueError("Source escapes the configured root.")
    src,info,digest=_file(src);dst=_destination(root,destination,True)
    if src==dst or os.path.lexists(dst):raise ValueError("Destination already exists or is unchanged.")
    payload={"root_id":root_id,"operation":operation,"source":src,"destination":dst,"sha256":digest,"size_bytes":info.st_size}
    raw=json.dumps(payload,sort_keys=True,separators=(",",":"));sig=hashlib.sha256(raw.encode()).hexdigest();ident=secrets.token_hex(16)
    created=time.time() if now is None else now
    conn.execute("INSERT INTO file_inbox_preview(id,digest,payload,expires_at) VALUES(?,?,?,?)",(ident,sig,raw,created+600))
    return {"id":ident,"digest":sig,"operation":operation,"source":source.replace(os.sep,"/"),"destination":destination.replace(os.sep,"/"),"size_bytes":info.st_size,"expires_at":created+600,"confirm_required":True}


def confirm(conn,preview_id,digest,now=None):
    row=conn.execute("SELECT digest,payload,expires_at FROM file_inbox_preview WHERE id=?",(preview_id,)).fetchone()
    created=time.time() if now is None else now
    if not row or row[0]!=digest or created>=row[2]:raise ValueError("File preview expired or changed; create a fresh preview.")
    p=json.loads(row[1]);rootrow=conn.execute("SELECT path FROM file_inbox_root WHERE id=?",(p["root_id"],)).fetchone()
    if not rootrow:raise ValueError("Configured inbox was removed.")
    root=_safe(rootrow[0],True);src=_destination(root,os.path.relpath(p["source"],root),False);dst=_destination(root,os.path.relpath(p["destination"],root),True)
    if os.path.lexists(dst):raise ValueError("Destination now exists; no file was changed.")
    _,_,actual=_file(src)
    if actual!=p["sha256"]:raise ValueError("Source changed since preview; no file was changed.")
    operation_id=secrets.token_hex(16);stamp=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    conn.execute("INSERT INTO file_inbox_operation(id,digest,source,destination,sha256,state,created_at) VALUES(?,?,?,?,?,'in_flight',?)",(operation_id,digest,src,dst,p["sha256"],stamp))
    conn.commit()  # Persist recoverable intent before crossing into the filesystem.
    try:
        os.makedirs(os.path.dirname(dst),exist_ok=True)
        _safe(os.path.dirname(dst),True)
        os.rename(src,dst)
    except Exception:
        conn.execute("UPDATE file_inbox_operation SET state='failed' WHERE id=?",(operation_id,));conn.commit();raise
    conn.execute("UPDATE file_inbox_operation SET state='applied' WHERE id=?",(operation_id,));conn.execute("DELETE FROM file_inbox_preview WHERE id=?",(preview_id,))
    conn.commit()
    return {"operation_id":operation_id,"state":"applied","source":os.path.basename(src),"destination":os.path.relpath(dst,root).replace(os.sep,"/")}


def history(conn):
    return [dict(id=r[0],source=r[1],destination=r[2],state=r[3],created_at=r[4]) for r in conn.execute("SELECT id,source,destination,state,created_at FROM file_inbox_operation ORDER BY created_at DESC LIMIT 30")]


def undo(conn,operation_id):
    row=conn.execute("SELECT source,destination,sha256,state FROM file_inbox_operation WHERE id=?",(operation_id,)).fetchone()
    if not row or row[3]!="applied":raise ValueError("Only a completed File Inbox move can be undone.")
    src,dst,digest,_=row;_,_,actual=_file(dst)
    if actual!=digest or os.path.exists(src):raise ValueError("Undo refused because the destination changed or the original path is occupied.")
    _safe(os.path.dirname(src),True);os.rename(dst,src)
    conn.execute("UPDATE file_inbox_operation SET state='undone',undone_at=? WHERE id=?",(dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),operation_id))
    return {"state":"undone","restored":os.path.basename(src)}
