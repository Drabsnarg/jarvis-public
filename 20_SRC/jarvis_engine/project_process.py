"""Structured PowerShell/native CLI bridge and in-memory owned process handles.

This adapter is never probed against real accounts during the build. Native .exe paths only;
no batch shim, shell command, PATH program lookup, model-text arguments or PID adoption.
"""
import json
import hashlib
import os
import subprocess
import threading

from . import dataroot, jobobject, launcher, project_dispatch, secretscan

BRIDGE=os.path.join(os.path.dirname(__file__),'project_dispatch_bridge.ps1')


def arguments(payload):
    if payload['engine']=='claude':
        return ['--print','--tools','','--disallowedTools','mcp__*','--strict-mcp-config',
                '--mcp-config','{"mcpServers":{}}','--setting-sources','','--settings','{"disableAllHooks":true}',
                '--permission-mode','dontAsk','--max-turns','1','--no-session-persistence']
    return ['--permission-profile',payload['permissions_profile'],'--disable','shell_tool','--disable','shell_snapshot',
            '--disable','multi_agent','--disable','plugins','--config','mcp_servers={}','--config','hooks={}',
            '--config','project_doc_max_bytes=0',
            'exec','--sandbox','read-only','--ephemeral','--cd',payload['project'],'-']


class OwnedProcess:
    def __init__(self,proc,job):
        self.proc,self.job=proc,job
        self.pid=proc.pid
        self.output=bytearray()
        self.reader=threading.Thread(target=self._read,daemon=True)
        self.reader.start()

    def _read(self):
        try:
            while True:
                chunk=self.proc.stdout.read(4096)
                if not chunk:break
                room=256*1024-len(self.output)
                if room>0:self.output.extend(chunk[:room])
        except (OSError,ValueError):pass

    def poll(self):return self.proc.poll()

    def stop(self):
        if self.job is not None:self.job.terminate()

    def result(self):
        if self.proc.poll() is not None:self.reader.join(timeout=1)
        return secretscan.redact(bytes(self.output).decode('utf-8','replace'))

    def close(self):
        if self.job is not None:
            self.job.close();self.job=None
        try:self.proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.proc.kill();self.proc.wait(timeout=3)  # held child handle only
        self.reader.join(timeout=1)
        self.proc.stdout.close()


def spawn_owned(argv,cwd,popen=subprocess.Popen):
    job=jobobject.JobObject()
    proc=None
    try:
        proc=popen(argv,cwd=cwd,env=launcher.child_env(),stdin=subprocess.DEVNULL,
                   stdout=subprocess.PIPE,stderr=subprocess.STDOUT,shell=False,
                   creationflags=launcher.CREATE_NO_WINDOW|launcher.CREATE_SUSPENDED,close_fds=True)
        job.assign(proc.pid)
        jobobject.resume_process(proc.pid)
        return OwnedProcess(proc,job)
    except BaseException:
        job.close()
        if proc is not None:
            proc.kill();proc.wait(timeout=3)
        raise


def launch(home,allowed_base,resolver,payload,ident):
    if project_dispatch.program_hash(payload['executable'])!=payload['executable_sha256']:
        raise ValueError('Executable changed')
    with open(BRIDGE,'rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=payload['bridge_sha256']:raise ValueError('Bridge changed')
    folder=dataroot.ensure_dir(home,'dispatch',allowed_base,resolver)
    folder=dataroot.ensure_dir(folder,ident,allowed_base,resolver)
    name=ident+'.json'
    dataroot.check_entries(folder,[name],allowed_base,resolver)
    path=os.path.join(folder,name)
    request=dict(executable=payload['executable'],arguments=subprocess.list2cmdline(arguments(dict(payload,project=folder))),
                 project=folder,prompt=payload['prompt'],max_seconds=payload['max_seconds'])
    with open(path,'x',encoding='utf-8') as f:json.dump(request,f,ensure_ascii=False)
    return spawn_owned([launcher.powershell_exe(),'-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass',
                        '-File',BRIDGE,'-RequestPath',path],folder)
