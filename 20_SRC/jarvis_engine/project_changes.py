"""One-file project work: reviewed context, structured result, separate exact write approval.

CLI runs retain draft isolation. Writes require a second approval, unchanged bytes and an
exclusive checked file handle. Original bytes remain in immutable approval payload for recovery.
No command, delete, rename, new file, executable path or model-controlled shell is accepted.
"""
import base64
import ctypes
import hashlib
import json
import os
from . import agents,action_approvals as aa,project_dispatch as pd,secretscan,control
from . import project_guard as guard

LIMIT=4096
KIND='project_file_write'


def sha(raw):return hashlib.sha256(raw).hexdigest()


def read_file(root,pid,relative,label_reader):
    pd.project(root,pid,label_reader)
    if not isinstance(relative,str) or '\\' in relative or relative.startswith('/') or len(relative)>240:raise ValueError('Select one ordinary text file')
    parts=relative.split('/')
    guard.read_content(root,pid,parts,limit=LIMIT)  # extension/credential/root/link boundary
    path=guard.content_path(root,pid,parts)
    with guard._open(path) as f:
        info=os.fstat(f.fileno());actual=guard._handle_path(f)
        if info.st_nlink!=1 or (actual is not None and not guard._same(actual,path)):raise ValueError('File changed')
        raw=f.read(LIMIT+1)
    if len(raw)>LIMIT or b'\0' in raw:raise ValueError('File exceeds bounded text limit')
    text=raw.decode('utf-8-sig')
    if secretscan.find(text):raise ValueError('Protected file content')
    return path,raw,text


@agents.atomic
def propose_work(conn,log,root,pid,relative,instruction,actor,label_reader,clock):
    agents._cj(actor)
    path,raw,text=read_file(root,pid,relative,label_reader)
    instruction=agents._text(instruction,4000,'task',required=True)
    spec=dict(path=relative,before_sha256=sha(raw),before_base64=base64.b64encode(raw).decode())
    prompt=('Propose an edit to exactly this file, as data only. Return ONLY JSON with exactly '
        'path, before_sha256, replacement (the entire replacement UTF-8 text, at most4096bytes). '
        'No commands/deletes/other files. Jarvis will require a separate exact write approval.\n'
        +json.dumps(dict(path=relative,before_sha256=sha(raw),instruction=instruction,current_text=text),ensure_ascii=False))
    payload=pd.payload(conn,root,pid,prompt,label_reader)
    payload['file_work']=spec
    return aa.request(conn,log,'project_dispatch',payload,actor,clock=clock)


def validate_work(root,pid,spec,label_reader):
    if not isinstance(spec,dict) or set(spec)!={'path','before_sha256','before_base64'}:raise ValueError('Invalid file work')
    path,raw,text=read_file(root,pid,spec['path'],label_reader)
    if sha(raw)!=spec['before_sha256'] or base64.b64encode(raw).decode()!=spec['before_base64']:raise ValueError('Project file changed; request new work')
    return path,raw


def parse_result(raw):
    def pairs(items):
        result={}
        for key,value in items:
            if key in result:raise ValueError('Duplicate result field')
            result[key]=value
        return result
    data=json.loads(raw,object_pairs_hook=pairs)
    if not isinstance(data,dict) or set(data)!={'path','before_sha256','replacement'}:raise ValueError('CLI must return the exact edit JSON')
    if not isinstance(data['replacement'],str) or not data['replacement'].strip() or len(data['replacement'].encode())>LIMIT or '\0' in data['replacement'] or secretscan.find(data['replacement']):raise ValueError('Invalid replacement text')
    return data


@agents.atomic
def propose_write(conn,log,root,job_id,actor,label_reader,clock):
    agents._cj(actor)
    row=conn.execute('SELECT payload,state,result FROM project_dispatch_job WHERE id=?',(job_id,)).fetchone()
    if not row or row[1]!='done':raise ValueError('Select a completed file-work job')
    original=json.loads(row[0]);spec=original.get('file_work')
    if pd.config(conn,original['project_id'])['version']!=original['config_version']:raise ValueError('Project settings changed')
    path,raw=validate_work(root,original['project_id'],spec,label_reader)
    data=parse_result(row[2])
    if data['path']!=spec['path'] or data['before_sha256']!=spec['before_sha256']:raise ValueError('Result targets another file or version')
    if data['replacement'].encode()==raw:raise ValueError('No changes proposed')
    request=dict(project_id=original['project_id'],project=original['project'],job_id=job_id,
        config_version=original['config_version'],path=data['path'],before_sha256=sha(raw),before_base64=base64.b64encode(raw).decode(),
        replacement=data['replacement'],after_sha256=sha(data['replacement'].encode()),
        limits='Replace only this existing text file. Keep original bytes for manual recovery. No other file, command, deletion, publication or spending.')
    return aa.request(conn,log,KIND,request,actor,clock=clock)


def exclusive(path):
    if os.name!='nt':return open(path,'r+b')
    import msvcrt
    from ctypes import wintypes
    create=ctypes.WinDLL('kernel32',use_last_error=True).CreateFileW
    create.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,wintypes.LPVOID,wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE]
    create.restype=wintypes.HANDLE
    handle=create(str(path),0xC0000000,0,None,3,0x00200000,None)
    if handle==ctypes.c_void_p(-1).value:raise OSError(ctypes.get_last_error(),'Exclusive project file unavailable')
    try:fd=msvcrt.open_osfhandle(handle,os.O_RDWR|os.O_BINARY)
    except BaseException:
        close=ctypes.WinDLL('kernel32').CloseHandle;close.argtypes=[wintypes.HANDLE];close(handle);raise
    return os.fdopen(fd,'r+b')


def apply(conn,log,root,ident,digest,actor,label_reader,clock):
    agents._cj(actor)
    row=aa.get(conn,ident)
    if row['kind']!=KIND:raise ValueError('Not a file write approval')
    request=row['payload']['request'];pid=request['project_id']
    if control.engine_state(conn)!='running':raise agents.AgentRefused('paused')
    if pd.config(conn,pid)['version']!=request['config_version']:raise ValueError('Project settings changed')
    path,raw=validate_work(root,pid,{k:request[k] for k in ('path','before_sha256','before_base64')},label_reader)
    if str(pd.project(root,pid,label_reader))!=request['project']:raise ValueError('Project location changed')
    after=request['replacement'].encode('utf-8')
    if sha(after)!=request['after_sha256'] or len(after)>LIMIT:raise ValueError('Replacement changed')
    # The handle permits no other reader/writer/rename on Windows; never reopen by path to write.
    with exclusive(path) as f:
        info=os.fstat(f.fileno());actual=guard._handle_path(f)
        if info.st_nlink!=1 or (actual is not None and not guard._same(actual,path)):raise ValueError('Opened file changed')
        if f.read(LIMIT+1)!=raw:raise ValueError('File changed while opening')
        guard.content_path(root,pid,request['path'].split('/'))
        @agents.atomic
        def admit(conn):
            # Pause/config writers use the same SQLite writer lock. A pause that won
            # admission prevents the write; after commit this one bounded safe step may finish.
            if control.engine_state(conn)!='running':raise agents.AgentRefused('paused')
            if pd.config(conn,pid)['version']!=request['config_version']:raise ValueError('Project settings changed')
            approved=aa.consume(conn,log,ident,digest,KIND,clock=clock)
            if approved!=request:raise ValueError('Write action changed')
            pd._put(conn,'project_write:'+ident,dict(state='applying',original_in_approval=ident))
        admit(conn)  # consumed + durable intent commit together BEFORE uncertain outside write
        try:
            f.seek(0)
            if f.write(after)!=len(after):raise OSError('Short project write')
            f.truncate();f.flush();os.fsync(f.fileno())
            pd._put(conn,'project_write:'+ident,dict(state='done',after_sha256=sha(after),original_in_approval=ident))
        except BaseException:
            pd._put(conn,'project_write:'+ident,dict(state='uncertain',original_in_approval=ident))
            raise
    log.write('run','jarvis',actor,code='project_file_written',detail=ident)
    return dict(state='done',path=request['path'],original_in_approval=ident)
