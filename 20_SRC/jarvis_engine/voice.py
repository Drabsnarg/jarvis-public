"""Local-only, bounded push-to-talk adapters. Optional packages/models are never downloaded.

Input and spoken output settings are independent. Wake word is unimplemented and remains off.
Tests inject providers; no real speech model or microphone is used during the build.
"""
import io
import json
import os
import stat
import threading
import time
import wave
from pathlib import Path
from . import availability,secretscan,voice_worker

DEFAULT=dict(input_enabled=False,spoken_enabled=False,wake_word=False,stt_model='',tts_model='',interpreter='')
LOCK=threading.Lock()

WORKER_SCRIPT=Path(__file__).with_name('voice_worker.py')
CALL_TIMEOUT=dict(transcribe=90,speak=60)  # seconds, the whole call including a cold model load; then the worker is ended
_WORKER=None                               # the one running voice_worker process (or None); started lazily, never at import
_WLOCK=threading.Lock()                    # guards _WORKER only; LOCK (below) is the one-call-at-a-time gate
_NEXT_ID=[0]


class SpeechUnavailable(ValueError):
    """A plain, user-readable reason local speech cannot run (package or model missing, off, busy)."""


def _worker_env():
    # Only what Windows needs to start an interpreter; no key, token, PYTHON* or Jarvis variable. Offline flags for the libraries.
    keep={k:v for k,v in os.environ.items() if k.upper() in ('SYSTEMROOT','WINDIR','TEMP','TMP','NUMBER_OF_PROCESSORS')}
    root=keep.get('SystemRoot') or keep.get('SYSTEMROOT') or r'C:\Windows'
    keep['PATH']=root+r'\System32;'+root
    keep.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',PYTHONDONTWRITEBYTECODE='1')
    return keep


class _Client:
    """One voice_worker child: its own Job Object (ends with this process or on kill), stdin/stdout frames only, bounded reads."""
    def __init__(self,interp):
        import queue,subprocess,tempfile
        self.q=queue.Queue();self.dead=False
        flags=getattr(subprocess,'CREATE_NO_WINDOW',0)|getattr(subprocess,'CREATE_NEW_PROCESS_GROUP',0)
        try:
            self.proc=subprocess.Popen([interp,'-I','-B',str(WORKER_SCRIPT)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                                       cwd=tempfile.gettempdir(),env=_worker_env(),creationflags=flags,close_fds=True,shell=False)
        except OSError:raise SpeechUnavailable('The voice interpreter could not be started. Check the interpreter path in Settings > Local voice.')
        self.job=None
        try:
            from . import jobobject
            self.job=jobobject.JobObject();self.job.assign(self.proc.pid)
        except Exception:self.job=None  # kill() still ends the direct child
        threading.Thread(target=self._read,daemon=True).start()

    def _read(self):
        try:
            while True:
                frame=voice_worker.read_frame(self.proc.stdout,voice_worker.MAX_OUT)
                if frame is None:break
                self.q.put(frame)
        except (OSError,ValueError,EOFError,UnicodeDecodeError):pass
        self.dead=True;self.q.put(None)

    def alive(self):return not self.dead and self.proc.poll() is None

    def kill(self):
        self.dead=True
        if self.job is not None:
            try:self.job.terminate();self.job.close()
            except Exception:pass
            self.job=None
        try:
            if self.proc.poll() is None:self.proc.kill()
        except OSError:pass
        for f in (self.proc.stdin,self.proc.stdout):
            try:f.close()
            except (OSError,ValueError):pass

    def call(self,header,payload,timeout):
        import queue
        _NEXT_ID[0]+=1;header=dict(header,id=_NEXT_ID[0]);failed=[]
        def write():
            try:voice_worker.write_frame(self.proc.stdin,header,payload)
            except (OSError,ValueError):failed.append(True)
        t=threading.Thread(target=write,daemon=True);t.start();end=time.monotonic()+timeout
        t.join(timeout)
        if t.is_alive():
            self.kill();raise SpeechUnavailable('The voice worker stopped reading and was ended. Try again.')
        if failed:
            self.kill();raise SpeechUnavailable('The voice worker stopped unexpectedly. The next try starts it fresh.')
        try:frame=self.q.get(timeout=max(0.1,end-time.monotonic()))
        except queue.Empty:
            self.kill();raise SpeechUnavailable('The voice worker took longer than %d seconds and was ended. Try again.'%timeout)
        if frame is None:
            self.kill();raise SpeechUnavailable('The voice worker stopped unexpectedly, or was switched off. The next try starts it fresh.')
        reply,raw=frame
        if reply.get('id')!=header['id']:
            self.kill();raise SpeechUnavailable('The voice worker answered out of order and was ended. Try again.')
        return reply,raw


def shutdown():
    """End the voice worker now (switch-off, pause, GUI shutdown). Safe from any thread, safe when none runs."""
    global _WORKER
    with _WLOCK:
        w,_WORKER=_WORKER,None
    if w is not None:w.kill()


unload=shutdown


def _call(interp,header,payload):
    """Start the worker if needed (one at a time, caller holds LOCK) and make one bounded call."""
    global _WORKER
    with _WLOCK:
        w=_WORKER
        if w is not None and (not w.alive() or w.interp!=interp):
            _WORKER=None;w.kill();w=None
        if w is None:
            w=_WORKER=_Client(interp);w.interp=interp
    try:reply,raw=w.call(header,payload,CALL_TIMEOUT[header['op']])
    except SpeechUnavailable:
        with _WLOCK:
            if _WORKER is w:_WORKER=None
        w.kill();raise
    if not reply.get('ok'):raise SpeechUnavailable(str(reply.get('error') or 'Local speech failed.')[:300])
    return reply,raw


def checked_interpreter(path):
    """CJ's voice interpreter: an existing absolute .exe, no links/reparse points on the way, not inside C:\\Jarvis."""
    if not isinstance(path,str) or not path:raise SpeechUnavailable('No voice interpreter is set in Settings > Local voice.')
    p=Path(path)
    if not p.is_absolute() or '..' in p.parts or p.suffix.casefold()!='.exe':raise ValueError('Voice interpreter must be an absolute path to a python.exe')
    _walk(p,'Voice interpreter')
    if not p.is_file():raise SpeechUnavailable('Voice interpreter not found: %s'%p.name)
    return str(p)


def _probe(interp):
    """(stt package folder present, tts package folder present) in that interpreter's site-packages; reads folder names only."""
    base=Path(interp).parent
    for lib in (base.parent/'Lib'/'site-packages',base/'Lib'/'site-packages'):
        if lib.is_dir():
            return (lib/'faster_whisper').is_dir(),((lib/'piper_tts').is_dir() or (lib/'piper').is_dir())
    return False,False


def settings(conn):
    raw=availability._get(conn,'voice:settings')
    return dict(DEFAULT,**json.loads(raw)) if raw else dict(DEFAULT)


def _piece(label,fn):
    try:fn();return ''
    except (ValueError,OSError) as ex:return label+': '+str(ex)


def view(conn):
    s=settings(conn);interp_ok,stt_pkg,tts_pkg='',False,False
    interp_problem=_piece('Voice interpreter',lambda:checked_interpreter(s['interpreter']))
    if not interp_problem:stt_pkg,tts_pkg=_probe(s['interpreter'])
    stt_missing=[x for x in (interp_problem,'' if interp_problem or stt_pkg else 'The faster-whisper package was not found in that interpreter',
                 _piece('Speech model',lambda:checked_model(s['stt_model'],folder=True)) if s['stt_model'] else 'No speech-to-text model folder is set') if x]
    tts_missing=[x for x in (interp_problem,'' if interp_problem or tts_pkg else 'The piper-tts package was not found in that interpreter',
                 _piece('Piper model',lambda:(checked_model(s['tts_model']),checked_model(s['tts_model']+'.json'))) if s['tts_model'] else 'No Piper model file is set') if x]
    return dict(s,stt_package=stt_pkg,tts_package=tts_pkg,stt_ready=not stt_missing,tts_ready=not tts_missing,stt_missing=stt_missing,tts_missing=tts_missing,
                worker_running=_WORKER is not None and _WORKER.alive(),
                note='Push-to-talk only. Speech runs in a separate worker program, started only while voice is on, using the interpreter, packages and models you set here; nothing is downloaded and no cloud speech is used. Wake word is unavailable and off.')


@availability.atomic
def configure(conn,log,values,actor):
    availability._cj(actor)
    if not isinstance(values,dict) or set(values)!=set(DEFAULT) or any(type(values[k])is not bool for k in ('input_enabled','spoken_enabled','wake_word')) or values['wake_word']:raise ValueError('Push-to-talk settings required; wake word remains off')
    for key in ('stt_model','tts_model','interpreter'):
        path=values[key]
        if not isinstance(path,str) or len(path)>400 or (path and not Path(path).is_absolute()):raise ValueError('Choose an existing local path')
        if path and any(x.casefold() in ('999_pcarchive',) for x in Path(path).parts):raise ValueError('Protected model location')
    settings_before=settings(conn)
    availability._put(conn,'voice:settings',json.dumps(values));log.write('setting','jarvis',actor,code='voice_settings',detail='local_only')
    old=settings_before
    if not (values['input_enabled'] and values['spoken_enabled']) or values['interpreter']!=old['interpreter']:shutdown()  # switching either off, or another interpreter, ends the worker


def _walk(p,label):
    if str(p).casefold().startswith('c:\\jarvis\\') or str(p).casefold()=='c:\\jarvis':raise ValueError('%s inside C:\\Jarvis refused'%label)
    if p.drive.startswith('\\\\'):raise ValueError('%s on a network share refused'%label)  # local disk only (v1.1.39 audit r4)
    current=Path(p.anchor)
    for part in p.parts[1:]:
        current=current/part
        if part.casefold() in ('999_pcarchive','credentials','certificates','secrets','crypto','protect','vault'):raise ValueError('Protected location')
        try:info=os.lstat(current)
        except OSError:raise SpeechUnavailable('%s not found: %s. Check the path in Settings > Local voice.'%(label,p.name))
        if stat.S_ISLNK(info.st_mode) or getattr(info,'st_file_attributes',0)&0x400:raise ValueError('Linked %s refused'%label.lower())


def checked_model(path,folder=False):
    p=Path(path)
    if not path or not p.is_absolute() or '..' in p.parts or str(p).casefold().startswith('c:\\jarvis\\') or str(p).casefold()=='c:\\jarvis':raise ValueError('Local speech model unconfigured')
    _walk(p,'Speech model')
    if folder:
        if not p.is_dir():raise SpeechUnavailable('Speech model folder required (not found or not a folder): %s'%p.name)
        # faster-whisper expects this local model; no model identifier/download fallback.
        for name in ('model.bin','config.json','tokenizer.json'):
            if not (p/name).exists():raise SpeechUnavailable('Speech model file %s not found in %s.'%(name,p.name))
            checked_model(str(p/name))
        stack=[p];count=0
        while stack:
            for item in os.scandir(stack.pop()):
                entry=Path(item.path);count+=1
                if count>100 or len(entry.relative_to(p).parts)>4:raise ValueError('Speech model tree exceeds bounds')
                info=os.lstat(entry)  # Windows DirEntry's cached stat may omit the hardlink count
                if stat.S_ISLNK(info.st_mode) or getattr(info,'st_file_attributes',0)&0x400 or (stat.S_ISREG(info.st_mode) and info.st_nlink!=1):raise ValueError('Linked model content refused')
                if stat.S_ISDIR(info.st_mode):stack.append(entry)
    elif not p.is_file():raise SpeechUnavailable('Speech model not found: %s. Check the path in Settings > Local voice.'%p.name)
    elif p.stat().st_nlink!=1:raise ValueError('Plain speech model file required')
    return str(p)


def check_wav(raw):
    if not isinstance(raw,bytes) or not 44<=len(raw)<=1000000:raise ValueError('Bounded PCM WAV required')
    try:f=wave.open(io.BytesIO(raw),'rb')
    except (wave.Error,EOFError):raise ValueError('Invalid PCM WAV')
    with f:
        if f.getnchannels()!=1 or f.getsampwidth()!=2 or f.getframerate()!=16000 or f.getcomptype()!='NONE' or not 1<=f.getnframes()<=480000:raise ValueError('16 kHz mono PCM, maximum thirty seconds')
        frames=f.readframes(f.getnframes())
        if len(frames)!=f.getnframes()*2:raise ValueError('Truncated recording')


def transcribe(conn,raw,provider=None):
    s=settings(conn)
    if not s['input_enabled'] or not s['stt_model']:raise SpeechUnavailable('Local microphone transcription is off or has no model folder set in Settings > Local voice.')
    check_wav(raw)
    model=checked_model(s['stt_model'],folder=True)
    if not LOCK.acquire(blocking=False):raise SpeechUnavailable('Local speech is busy with another request; try again in a moment.')
    try:
        if provider is None:
            def provider(path,audio,stopped):
                reply,_=_call(checked_interpreter(s['interpreter']),dict(op='transcribe',model=path),audio)
                return reply.get('text','')
        text=provider(model,raw,lambda:not settings(conn)['input_enabled'])
        if not settings(conn)['input_enabled']:raise ValueError('Microphone input was switched off')
        if not isinstance(text,str) or len(text)>2000:raise ValueError('Transcription exceeded the chat limit')
        return secretscan.redact(text).strip()
    finally:LOCK.release()


def speak(conn,text,provider=None,clock=time.time):
    s=settings(conn)
    if not s['spoken_enabled'] or not s['tts_model']:raise SpeechUnavailable('Local spoken output is off or has no Piper model set in Settings > Local voice.')
    if availability.quiet(conn,clock()):raise SpeechUnavailable('Spoken replies wait during home quiet hours')
    if not isinstance(text,str) or not 1<=len(text)<=2000:raise ValueError('Bounded reply text required')
    model=checked_model(s['tts_model']);checked_model(model+'.json')
    if not LOCK.acquire(blocking=False):raise SpeechUnavailable('Local speech is busy with another request; try again in a moment.')
    try:
        if provider is None:
            def provider(path,words):
                return _call(checked_interpreter(s['interpreter']),dict(op='speak',model=path,text=words),b'')[1]
        raw=provider(model,text)
        if not settings(conn)['spoken_enabled']:raise ValueError('Spoken output was switched off')
        if not isinstance(raw,bytes) or not 44<=len(raw)<=8*1024*1024:raise ValueError('Invalid local speech reply')
        return raw
    finally:LOCK.release()
