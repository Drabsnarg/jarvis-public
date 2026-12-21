"""Manager files in encrypted backups, and guarded offline restore support.

Only immutable agent content and opaque account blobs are included. Process handles,
temporary work, model caches and credential stores are never copied. Restore is explicit,
with Jarvis stopped; interrupted file swaps block Store.open until recovery is resolved.
"""
import hashlib
import json
import os
import re
import sqlite3
import stat
import uuid
import zipfile
from contextlib import closing
from . import dataroot

ROOTS = ('agents', 'accounts')
MARKER = 'manager-restore.json'
MAX_FILE = 2 * 1024 * 1024
MAX_TOTAL = 512 * 1024 * 1024
MAX_MANIFEST = 2 * 1024 * 1024
MAX_FILES = 10000
NAME = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}')


def tree(folder, base, resolver):
    """Bounded, fully guarded files; reject links instead of traversing them."""
    found = {}
    if not os.path.lexists(folder):return found
    def walk(current, depth=0):
        if depth > 8:raise ValueError('Manager backup nesting exceeds limit')
        dataroot.check(current, base, resolver)
        for name in sorted(os.listdir(current)):
            if not NAME.fullmatch(name):raise ValueError('Manager backup filename refused')
            path = os.path.join(current, name)
            entry = resolver.lstat(path)
            if stat.S_ISDIR(entry.st_mode):
                dataroot.check(path, base, resolver)
                walk(path, depth+1)
            else:
                dataroot.check_entries(current, [name], base, resolver)
                if entry.st_size > MAX_FILE:raise ValueError('Manager backup file exceeds limit')
                found[os.path.relpath(path, folder).replace(os.sep, '/')] = path
                if len(found) > MAX_FILES:raise ValueError('Manager backup file count exceeds limit')
    walk(folder)
    return found


def add_to_zip(z, home, base, resolver):
    files = {}; total = 0
    for root in ROOTS:
        for rel, path in tree(os.path.join(home,root),base,resolver).items():
            pin=dataroot.pin_file(os.path.dirname(path),os.path.basename(path),base,resolver)
            try:
                with open(pin.path,'rb') as src:raw=src.read(MAX_FILE+1)
                pin.verify()
                total+=len(raw)
                if len(raw)>MAX_FILE or total>MAX_TOTAL or len(files)>=MAX_FILES:raise ValueError('Manager backup exceeds limit')
                arc='manager/'+root+'/'+rel
                z.writestr(arc,raw);files[arc]=hashlib.sha256(raw).hexdigest()
            finally:pin.close()
    return files


def unpack(bundle, work, base, resolver):
    """Verify manifest and names before writing. Return format; never extract arbitrary paths."""
    dataroot.check(work,base,resolver)
    with zipfile.ZipFile(bundle) as z:
        entries=z.infolist();names=[e.filename for e in entries]
        if len(entries)>MAX_FILES+4 or len(set(n.lower() for n in names))!=len(names):raise ValueError('Duplicate or excessive backup entries')
        if 'BACKUP.json' not in names or z.getinfo('BACKUP.json').file_size>MAX_MANIFEST:raise ValueError('Missing bounded backup manifest')
        info=json.loads(z.read('BACKUP.json'))
        if info.get('format') not in ('jarvis-backup/1','jarvis-backup/2'):raise ValueError('Unknown backup format')
        hashes=info['files']
        if set(names)!=set(hashes)|{'BACKUP.json'}:raise ValueError('Backup content differs from manifest')
        total=0;validated={}
        for name,digest in hashes.items():
            total+=z.getinfo(name).file_size
            manager=name.startswith('manager/')
            if total>MAX_TOTAL or z.getinfo(name).file_size>(MAX_FILE if manager else MAX_TOTAL):raise ValueError('Backup exceeds limit')
            if manager:
                parts=name.split('/')
                if len(parts)<3 or len(parts)>11 or parts[1] not in ROOTS or any(not NAME.fullmatch(p) or p in ('.','..') for p in parts[2:]):raise ValueError('Unsafe manager backup path')
            elif name not in ('jarvis.db','config/default_config.json','config/registry.json'):raise ValueError('Unexpected backup content')
            raw=z.read(name)
            if hashlib.sha256(raw).hexdigest()!=digest:raise ValueError('Backup content hash mismatch')
            validated[name]=raw
        if 'jarvis.db' not in validated:raise ValueError('Missing database')
        if info['format']=='jarvis-backup/1' and any(k.startswith('manager/') for k in validated):raise ValueError('Legacy backup cannot contain manager state')
        if info['format']=='jarvis-backup/2' and info.get('state_roots')!=list(ROOTS):raise ValueError('Manager root inventory missing')
        for name,raw in validated.items():
            if not (name=='jarvis.db' or name.startswith('manager/')):continue
            current=work
            for part in name.split('/')[:-1]:current=dataroot.ensure_dir(current,part,base,resolver)
            leaf=name.split('/')[-1];dataroot.check_entries(current,[leaf],base,resolver)
            with open(os.path.join(current,leaf),'xb') as out:out.write(raw)
        if info['format']=='jarvis-backup/2':
            parent=dataroot.ensure_dir(work,'manager',base,resolver)
            for root in ROOTS:dataroot.ensure_dir(parent,root,base,resolver)
    return info['format']


def inspect_bundle(bundle,database_path):
    """Verify a decrypted archive's bounded manifest, member hashes and SQLite integrity.

    `database_path` must be a caller-created exclusive temporary path in its guarded work folder.
    """
    with zipfile.ZipFile(bundle) as z:
        entries=z.infolist();names=[e.filename for e in entries]
        if len(entries)>MAX_FILES+4 or len(set(n.lower() for n in names))!=len(names):raise ValueError('Duplicate or excessive backup entries')
        if 'BACKUP.json' not in names or z.getinfo('BACKUP.json').file_size>MAX_MANIFEST:raise ValueError('Missing bounded backup manifest')
        total=sum(e.file_size for e in entries if e.filename!='BACKUP.json')
        if total>MAX_TOTAL:raise ValueError('Backup exceeds limit')
        info=json.loads(z.read('BACKUP.json'))
        if info.get('format') not in ('jarvis-backup/1','jarvis-backup/2'):raise ValueError('Unknown backup format')
        hashes=info.get('files')
        if not isinstance(hashes,dict) or set(names)!=set(hashes)|{'BACKUP.json'}:raise ValueError('Backup content differs from manifest')
        files={}
        for name,digest in hashes.items():
            manager=name.startswith('manager/')
            if manager:
                parts=name.split('/')
                if len(parts)<3 or len(parts)>11 or parts[1] not in ROOTS or any(not NAME.fullmatch(p) or p in ('.','..') for p in parts[2:]):raise ValueError('Unsafe manager backup path')
            elif name not in ('jarvis.db','config/default_config.json','config/registry.json'):raise ValueError('Unexpected backup content')
            raw=z.read(name)
            if hashlib.sha256(raw).hexdigest()!=digest:raise ValueError('Backup content hash mismatch')
            if name in ('jarvis.db','config/default_config.json','config/registry.json'):files[name]=raw
        if 'jarvis.db' not in files:raise ValueError('Missing database')
        if info['format']=='jarvis-backup/1' and any(k.startswith('manager/') for k in hashes):raise ValueError('Legacy backup cannot contain manager state')
        if info['format']=='jarvis-backup/2' and info.get('state_roots')!=list(ROOTS):raise ValueError('Manager root inventory missing')
    with open(database_path,'xb') as out:out.write(files['jarvis.db'])
    with closing(sqlite3.connect(database_path)) as conn:
        if conn.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('Backup database damaged')
        row=conn.execute('SELECT MAX(version) FROM schema_version').fetchone();schema=row[0] if row else None
        if type(schema) is not int:raise ValueError('Backup schema missing')
    return {'created':info.get('created'),'schema':schema,'release':info.get('release',''),
            'contents':['database','configuration','manager state'] if any(k.startswith('manager/') for k in hashes) else ['database','configuration'],
            'size_bytes':total,'state':'verified'}


def safe_database(path, manager_home=None, base=None, resolver=None):
    """Restore cannot replay old approvals, resurrect a process or automatically resume work."""
    with closing(sqlite3.connect(path)) as conn, conn:
        if conn.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('Backup database damaged')
        tables={r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if 'schema_version' not in tables:raise ValueError('Backup schema missing')
        from . import db
        version=conn.execute('SELECT MAX(version) FROM schema_version').fetchone()[0]
        if not isinstance(version,int) or not 1<=version<=db.SCHEMA_VERSION:raise ValueError('Backup schema is unsupported')
        if 'engine_state' in tables:
            refs=conn.execute("SELECT key FROM engine_state WHERE key LIKE 'agent_active:%'").fetchall()
            if refs and manager_home is None:raise ValueError('Database-only backup omits referenced manager files')
            if refs:
                from . import agents
                ah=agents.Home(manager_home,base,resolver)
                for key, in refs:
                    spec=agents.get(conn,ah,key[len(agents.ACTIVE):])
                    for name in spec['knowledge']:ah.read(ah.folder(spec['name'],'knowledge'),name,agents.LIMITS['knowledge_bytes'])
            conn.execute("INSERT OR REPLACE INTO engine_state(key,value,ts) VALUES ('pause','paused',datetime('now'))")
            conn.execute("DELETE FROM engine_state WHERE key LIKE 'project_waiver:%'")
            row=conn.execute("SELECT value FROM engine_state WHERE key='private_access:settings'").fetchone()
            if row:
                settings=json.loads(row[0]);settings['enabled']=False;settings['revision']+=1
                conn.execute("UPDATE engine_state SET value=? WHERE key='private_access:settings'",(json.dumps(settings),))
        if 'managed_approval' in tables:conn.execute("UPDATE managed_approval SET state='expired' WHERE state IN ('pending','approved')")
        if 'agent_task' in tables:conn.execute("UPDATE agent_task SET state='cancelled',why='Restored backup; previous completion is unknown. Create a newly reviewed task.',finished_ts=datetime('now') WHERE state IN ('queued','running')")
        if 'team_work' in tables:conn.execute("UPDATE team_work SET state='failed',result='Restored backup; previous completion is unknown. Create a newly reviewed order.',finished_ts=datetime('now') WHERE state IN ('queued','claimed')")
        if 'project_dispatch_job' in tables:conn.execute("UPDATE project_dispatch_job SET state='unknown',pid=NULL,owner=NULL,result='Restored backup; previous execution cannot be established' WHERE state IN ('queued','launching','running')")
        if 'connected_account' in tables:conn.execute("UPDATE connected_account SET status='reconnect_required',token_ref=NULL,revision=revision+1")
        if 'google_connection' in tables:conn.execute("UPDATE google_connection SET used=1,verifier=''")
        # v1.1.42 (D169, plan audit r1 M4): a restored database never replays a trusted-list send: a held email is refused,
        # one caught mid-send is uncertain (never retried), and every final row's body is blanked
        if 'trusted_hold' in tables:
            conn.execute("UPDATE trusted_hold SET state='refused',why='restored_backup',state_ts=datetime('now') WHERE state='held'")
            conn.execute("UPDATE trusted_hold SET state='uncertain',why='restored_backup',state_ts=datetime('now') WHERE state='sending'")
            conn.execute("UPDATE trusted_hold SET body='' WHERE body<>'' AND state IN ('undone','sent','uncertain','refused')")
        # ...and every freedom switch is OFF again (the trusted list is kept); CJ turns them back on himself
        if 'engine_state' in tables:
            from . import freedoms
            row=conn.execute("SELECT value FROM engine_state WHERE key=?",(freedoms.KEY,)).fetchone()
            if row:
                try:
                    stored=json.loads(row[0])
                    trusted=stored.get('trusted') if isinstance(stored,dict) and isinstance(stored.get('trusted'),list) else []
                except (TypeError,ValueError):
                    trusted=[]
                conn.execute("UPDATE engine_state SET value=? WHERE key=?",(json.dumps({'switches':{s:False for s in freedoms.SWITCHES},'trusted':trusted},sort_keys=True),freedoms.KEY))


def restore_files(home, work, base, resolver, restore_database):
    """Swap checked trees, then call transactional DB restore; roll trees back on failure.

    Old trees are retained next to the restore marker for recovery. A process crash leaves
    the marker in place and the engine refuses to start instead of using a mixed snapshot.
    The caller must stop engine AND helpers before this operation.
    """
    dataroot.check(home,base,resolver);dataroot.check(work,base,resolver)
    marker=os.path.join(home,MARKER)
    dataroot.check_entries(home,[MARKER],base,resolver)
    if os.path.lexists(marker):raise ValueError('An interrupted manager restore needs recovery')
    staged=os.path.join(work,'manager')
    if not os.path.isdir(staged):
        if any(os.path.lexists(os.path.join(home,r)) for r in ROOTS):raise ValueError('Legacy database-only backup cannot replace manager content')
        return restore_database()
    for root in ROOTS:
        tree(os.path.join(home,root),base,resolver);tree(os.path.join(staged,root),base,resolver)
    keep=dataroot.ensure_dir(home,'restore-kept-'+uuid.uuid4().hex[:16],base,resolver)
    with open(marker,'x',encoding='utf-8') as out:
        json.dump({'work':work,'kept':keep,'roots':list(ROOTS)},out);out.flush();os.fsync(out.fileno())
    moved=[];installed=[]
    database_started=False
    try:
        for root in ROOTS:
            target=os.path.join(home,root);old=os.path.join(keep,root)
            if os.path.lexists(target):
                dataroot.check(target,base,resolver);os.rename(target,old);moved.append((old,target))
            source=os.path.join(staged,root);dataroot.check(source,base,resolver)
            os.rename(source,target);installed.append((target,source))
        database_started=True
        result=restore_database()
    except BaseException:
        # No deletes: retain every tree and reverse successful moves. If a reverse fails,
        # leave the marker so startup refuses and the retained paths remain explicit.
        for target,source in reversed(installed):os.rename(target,source)
        for old,target in reversed(moved):os.rename(old,target)
        if not database_started:
            dataroot.check_entries(home,[MARKER],base,resolver);os.remove(marker)
        raise
    dataroot.check_entries(home,[MARKER],base,resolver);os.remove(marker)
    return result
