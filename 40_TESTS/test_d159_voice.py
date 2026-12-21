"""D159 voice: separate voice worker (framing, limits, lifecycle, lock-down), settings, plain errors, page logic.
Fakes only: no package, model, mic or speaker is used."""
import base64
import contextlib
import io
import json
import math
import os
import shutil
import struct
import sys
import threading
import types
import unittest
import wave
from pathlib import Path
from unittest import mock
sys.path.insert(0,str(Path(__file__).resolve().parent))
from engine_support import temp_home,forbid_network_and_spawn
from jarvis_engine import actionlog,db,voice,voice_worker


def wav(rate=16000,seconds=1,value=0):
    out=io.BytesIO()
    with wave.open(out,'wb') as f:f.setnchannels(1);f.setsampwidth(2);f.setframerate(rate);f.writeframes(value.to_bytes(2,'little',signed=True)*rate*seconds)
    return out.getvalue()


BARE_PYTHON=str(Path(sys.base_prefix,'python.exe'))  # the base interpreter, never a venv: it has neither voice package unless someone installs them there


class Base(unittest.TestCase):
    def setUp(self):
        voice.shutdown()
        f=temp_home();self.base,self.home,self.vols=f.__enter__();self.addCleanup(f.__exit__,None,None,None)
        self.store=db.Store(self.home,self.base,self.vols);self.conn=self.store.open();self.addCleanup(self.conn.close)
        self.log=actionlog.ActionLog(self.conn,['jarvis'])
        self.folder=Path(self.base,'stt');self.folder.mkdir()
        for name in ('model.bin','config.json','tokenizer.json'):(self.folder/name).write_bytes(b'fixture only')
        self.tts=Path(self.base,'voice.onnx');self.tts.write_bytes(b'fixture only');Path(str(self.tts)+'.json').write_text('{}')
        self.settings=dict(voice.DEFAULT,input_enabled=True,spoken_enabled=True,stt_model=str(self.folder),tts_model=str(self.tts),interpreter=BARE_PYTHON)
        voice.configure(self.conn,self.log,self.settings,'cj_gui');self.addCleanup(voice.shutdown)


# ---------------------------------------------------------------- the worker's own logic (in-process, fake engines)
class FakeSegment:
    def __init__(self,text):self.text=text


class FakeWhisper:
    loads=[];seen=[]
    def __init__(self,path,**kw):FakeWhisper.loads.append((path,kw))
    def transcribe(self,audio,**kw):FakeWhisper.seen.append(audio);return iter([FakeSegment(' Hello'),FakeSegment('there. ')]),None


class FakePiper19:
    loads=[]
    @classmethod
    def load(cls,path,*a,**kw):cls.loads.append(path);return cls()
    def synthesize_wav(self,text,target,**kw):target.setnchannels(1);target.setsampwidth(2);target.setframerate(22050);target.writeframes(b'\1\0'*2205)


class FakePiperOld:
    loads=[]
    @classmethod
    def load(cls,path,*a,**kw):cls.loads.append(path);return cls()
    def synthesize(self,text,target):target.setnchannels(1);target.setsampwidth(2);target.setframerate(22050);target.writeframes(b'\1\0'*2205)


class WorkerLogic(unittest.TestCase):
    def setUp(self):
        voice_worker._ENGINES.clear();FakeWhisper.loads=[];FakeWhisper.seen=[];FakePiper19.loads=[];FakePiperOld.loads=[]
        self.addCleanup(voice_worker._ENGINES.clear)
        import tempfile
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.stt=Path(self.tmp.name,'stt');self.stt.mkdir();(self.stt/'model.bin').write_bytes(b'x')
        self.onnx=Path(self.tmp.name,'v.onnx');self.onnx.write_bytes(b'x');Path(str(self.onnx)+'.json').write_text('{}')

    def ask(self,**h):
        payload=h.pop('payload',b'');return voice_worker.handle(dict(id=7,**h),payload)

    def test_model_loads_once_audio_is_floats_and_changed_file_reloads(self):
        with mock.patch.object(voice_worker,'_whisper_class',lambda:FakeWhisper),mock.patch.object(voice_worker,'_float_audio',lambda raw:('floats',len(raw))):
            for _ in range(2):
                reply,_=self.ask(op='transcribe',model=str(self.stt),payload=wav())
                self.assertEqual((reply['ok'],reply['text'],reply['id']),(True,'Hello there.',7))
            self.assertEqual(len(FakeWhisper.loads),1)
            self.assertEqual(FakeWhisper.seen[0][0],'floats')
            (self.stt/'model.bin').write_bytes(b'xy');self.ask(op='transcribe',model=str(self.stt),payload=wav())
            self.assertEqual(len(FakeWhisper.loads),2)
        kw=FakeWhisper.loads[0][1];self.assertEqual((kw['device'],kw['compute_type'],kw['local_files_only']),('cpu','int8',True))

    def test_piper_19_and_old_api_and_module_preference(self):
        with mock.patch.object(voice_worker,'_piper_class',lambda:FakePiper19):
            for _ in range(2):reply,raw=self.ask(op='speak',model=str(self.onnx),text='Hi.');self.assertTrue(reply['ok'])
            self.assertEqual(len(FakePiper19.loads),1)
            with wave.open(io.BytesIO(raw)) as w:self.assertEqual((w.getframerate(),w.getnframes()),(22050,2205))
        voice_worker._ENGINES.clear()
        with mock.patch.object(voice_worker,'_piper_class',lambda:FakePiperOld):self.assertTrue(self.ask(op='speak',model=str(self.onnx),text='Hi.')[0]['ok'])
        new=types.ModuleType('piper_tts');new.PiperVoice=FakePiper19;old=types.ModuleType('piper');old.PiperVoice=FakePiperOld
        with mock.patch.dict(sys.modules,{'piper_tts':new,'piper':old}):self.assertIs(voice_worker._piper_class(),FakePiper19)
        with mock.patch.dict(sys.modules,{'piper_tts':None,'piper':old}):self.assertIs(voice_worker._piper_class(),FakePiperOld)

    def test_missing_packages_and_bad_input_are_fixed_sentences(self):
        with mock.patch.dict(sys.modules,{'faster_whisper':None}):
            r,_=self.ask(op='transcribe',model=str(self.stt),payload=wav())
        self.assertFalse(r['ok']);self.assertIn('faster-whisper package is not installed',r['error'])
        with mock.patch.dict(sys.modules,{'piper_tts':None,'piper':None}):
            r,_=self.ask(op='speak',model=str(self.onnx),text='Hi.')
        self.assertIn('piper-tts package is not installed',r['error'])
        self.assertIn('not a valid WAV',self.ask(op='transcribe',model=str(self.stt),payload=b'x'*60)[0]['error'])
        self.assertIn('16 kHz',self.ask(op='transcribe',model=str(self.stt),payload=wav(rate=48000))[0]['error'])
        self.assertIn('not accepted',self.ask(op='transcribe',model='rel\\path',payload=wav())[0]['error'])
        self.assertIn('not accepted',self.ask(op='transcribe',model=str(self.stt)+'\\..\\stt',payload=wav())[0]['error'])
        self.assertIn('Unknown',self.ask(op='shell')[0]['error'])
        self.assertIn('Bounded',self.ask(op='speak',model=str(self.onnx),text='')[0]['error'])

    def test_unexpected_failure_leaks_only_the_type_name(self):
        class Boom:
            def __init__(self,*a,**k):raise RuntimeError(r'C:\\secret\\path')
        with mock.patch.object(voice_worker,'_whisper_class',lambda:Boom):
            r,_=self.ask(op='transcribe',model=str(self.stt),payload=wav())
        self.assertEqual(r['error'],'Local speech failed inside the voice worker (RuntimeError).');self.assertNotIn('secret',json.dumps(r))

    def test_frames_roundtrip_and_bounds(self):
        out=io.BytesIO();voice_worker.write_frame(out,{'a':'π'},b'\0\1');out.seek(0)
        self.assertEqual(voice_worker.read_frame(out,10),({'a':'π'},b'\0\1'));self.assertIsNone(voice_worker.read_frame(out,10))
        bad=io.BytesIO(struct.pack('>I',voice_worker.MAX_HEADER+1))
        with self.assertRaises(ValueError):voice_worker.read_frame(bad,10)
        big=io.BytesIO();voice_worker.write_frame(big,{},b'x'*11);big.seek(0)
        with self.assertRaises(ValueError):voice_worker.read_frame(big,10)
        with self.assertRaises(EOFError):voice_worker.read_frame(io.BytesIO(struct.pack('>I',50)+b'{'),10)
        with self.assertRaises(ValueError):voice_worker.read_frame(io.BytesIO(struct.pack('>I',2)+b'[]'+struct.pack('>I',0)),10)

    def test_serve_answers_until_end_of_input_and_stops_on_garbage(self):
        src=io.BytesIO();voice_worker.write_frame(src,dict(id=1,op='status'));voice_worker.write_frame(src,dict(id=2,op='status'));src.seek(0)
        dst=io.BytesIO();self.assertEqual(voice_worker.serve(src,dst,idle_seconds=100),0);dst.seek(0)
        self.assertEqual([voice_worker.read_frame(dst,100)[0]['id'] for _ in range(2)],[1,2])
        self.assertEqual(voice_worker.serve(io.BytesIO(b'\xff\xff\xff\xff'),io.BytesIO(),idle_seconds=100),2)

    def test_real_pcm_conversion_gives_floats_in_range(self):
        try:import numpy
        except ImportError:self.skipTest('numpy not installed here; checked in the voice venv')
        arr=voice_worker._float_audio(wav(value=16384))
        self.assertEqual(arr.dtype.name,'float32');self.assertEqual(len(arr),16000);self.assertAlmostEqual(float(arr[0]),0.5,places=3)


# ---------------------------------------------------------------- the real worker process
FAKE_HEAD=r"""
import sys,struct,json,time,os
i,o=sys.stdin.buffer,sys.stdout.buffer
def rd(n):
    b=b''
    while len(b)<n:
        c=i.read(n-len(b))
        if not c:sys.exit(0)
        b+=c
    return b
def frame():
    h=json.loads(rd(struct.unpack('>I',rd(4))[0]));p=rd(struct.unpack('>I',rd(4))[0]);return h,p
def send(h,p=b''):
    b=json.dumps(h).encode();o.write(struct.pack('>I',len(b))+b+struct.pack('>I',len(p))+p);o.flush()
"""
FAKE_OK=FAKE_HEAD+"""
while True:
    h,p=frame()
    if h['op']=='transcribe':send(dict(id=h['id'],ok=True,text='fake pid %d'%os.getpid()))
    else:send(dict(id=h['id'],ok=True),p or b'W'*60)
"""
FAKE_HANG=FAKE_HEAD+"""
frame();time.sleep(600)
"""
FAKE_CRASH=FAKE_HEAD+"""
frame();sys.exit(3)
"""
FAKE_HUGE=FAKE_HEAD+"""
frame();o.write(struct.pack('>I',4)+b'{}  '+struct.pack('>I',0xFFFFFFF0));o.flush();time.sleep(600)
"""
FAKE_WRONG_ID=FAKE_HEAD+"""
h,p=frame();send(dict(id=h['id']+99,ok=True,text='x'));time.sleep(600)
"""
FAKE_ENV=FAKE_HEAD+"""
h,p=frame();send(dict(id=h['id'],ok=True,text=json.dumps(sorted(os.environ))));time.sleep(1)
"""


class Process(Base):
    def fake(self,source):
        path=Path(self.base,'fake_worker.py');path.write_text(source,encoding='utf-8')
        p=mock.patch.object(voice,'WORKER_SCRIPT',path);p.start();self.addCleanup(p.stop)

    def test_nothing_starts_until_first_use_and_off_means_never(self):
        self.fake(FAKE_OK)
        voice.view(self.conn);self.assertIsNone(voice._WORKER)
        voice.configure(self.conn,self.log,dict(self.settings,input_enabled=False,spoken_enabled=False),'cj_gui')
        with self.assertRaises(voice.SpeechUnavailable):voice.transcribe(self.conn,wav())
        with self.assertRaises(voice.SpeechUnavailable):voice.speak(self.conn,'Hi.',clock=lambda:1000)
        self.assertIsNone(voice._WORKER)

    def test_one_worker_serves_calls_then_switch_off_ends_it(self):
        self.fake(FAKE_OK)
        a=voice.transcribe(self.conn,wav());b=voice.transcribe(self.conn,wav());self.assertEqual(a,b)  # same worker pid
        proc=voice._WORKER.proc;self.assertIsNone(proc.poll())
        self.assertGreaterEqual(len(voice.speak(self.conn,'Hi.',clock=lambda:1000)),44)
        voice.configure(self.conn,self.log,dict(self.settings,spoken_enabled=False),'cj_gui')
        self.assertIsNone(voice._WORKER);proc.wait(10);self.assertIsNotNone(proc.poll())

    def test_shutdown_and_interpreter_change_end_the_worker(self):
        self.fake(FAKE_OK);voice.transcribe(self.conn,wav());proc=voice._WORKER.proc
        voice.shutdown();proc.wait(10);self.assertIsNone(voice._WORKER)
        voice.transcribe(self.conn,wav());proc=voice._WORKER.proc
        voice.configure(self.conn,self.log,dict(self.settings,interpreter=''),'cj_gui');proc.wait(10);self.assertIsNone(voice._WORKER)

    def test_hang_times_out_kills_and_next_call_starts_fresh(self):
        self.fake(FAKE_HANG)
        with mock.patch.dict(voice.CALL_TIMEOUT,transcribe=1):
            with self.assertRaises(voice.SpeechUnavailable) as e:voice.transcribe(self.conn,wav())
        self.assertIn('longer than 1 seconds',str(e.exception));self.assertIsNone(voice._WORKER)
        self.assertFalse(voice.LOCK.locked())
        self.fake(FAKE_OK);self.assertIn('fake pid',voice.transcribe(self.conn,wav()))

    def test_crash_oversize_and_wrong_answer_give_plain_messages(self):
        for src,word in ((FAKE_CRASH,'stopped unexpectedly'),(FAKE_HUGE,'stopped unexpectedly'),(FAKE_WRONG_ID,'out of order')):
            with self.subTest(word=word):
                self.fake(src)
                with mock.patch.dict(voice.CALL_TIMEOUT,transcribe=8):
                    with self.assertRaises(voice.SpeechUnavailable) as e:voice.transcribe(self.conn,wav())
                self.assertIn(word,str(e.exception));self.assertIsNone(voice._WORKER)

    def test_worker_gets_a_minimal_environment(self):
        self.fake(FAKE_ENV)
        with mock.patch.dict(os.environ,{'ANTHROPIC_API_KEY':'k','JARVIS_SECRET':'s','PYTHONPATH':'x'}):
            names=json.loads(voice.transcribe(self.conn,wav()))
        self.assertFalse([n for n in names if n.upper() in ('ANTHROPIC_API_KEY','JARVIS_SECRET','PYTHONPATH','APPDATA','USERPROFILE')],names)
        self.assertIn('HF_HUB_OFFLINE',names)

    def test_second_call_while_busy_is_refused_not_queued(self):
        self.fake(FAKE_HANG);out=[]
        def first():
            try:
                with self.store.connect() as c:voice.transcribe(c,wav())
            except voice.SpeechUnavailable as e:out.append(str(e))
        with mock.patch.dict(voice.CALL_TIMEOUT,transcribe=3):
            import threading,time
            t=threading.Thread(target=first);t.start()
            for _ in range(100):
                if voice.LOCK.locked():break
                time.sleep(0.05)
            with self.assertRaises(voice.SpeechUnavailable) as e:voice.transcribe(self.conn,wav())
            self.assertIn('busy',str(e.exception));t.join(15)
        self.assertTrue(out and 'longer than' in out[0])

    def test_switch_off_during_a_call_ends_the_call(self):
        self.fake(FAKE_HANG);out=[]
        def first():
            try:
                with self.store.connect() as c:voice.transcribe(c,wav())
            except voice.SpeechUnavailable as e:out.append(str(e))
        import threading,time
        t=threading.Thread(target=first);t.start()
        for _ in range(100):
            if voice._WORKER is not None and voice.LOCK.locked():break
            time.sleep(0.05)
        time.sleep(0.5);voice.shutdown();t.join(10);self.assertFalse(t.is_alive());self.assertTrue(out)

    def test_real_worker_reports_the_missing_package_in_plain_words(self):
        # BARE_PYTHON has neither package: the real voice_worker.py runs and says so
        with self.assertRaises(voice.SpeechUnavailable) as e:voice.transcribe(self.conn,wav())
        self.assertIn('faster-whisper package is not installed in the voice interpreter',str(e.exception))
        with self.assertRaises(voice.SpeechUnavailable) as e:voice.speak(self.conn,'Hi.',clock=lambda:1000)
        self.assertIn('piper-tts package is not installed',str(e.exception))

    def test_in_process_serve_never_starts_the_exit_timer_and_the_worker_program_ends_when_idle(self):
        import subprocess,time
        before=threading.active_count();voice_worker.serve(io.BytesIO(),io.BytesIO(),idle_seconds=0.2);self.assertEqual(threading.active_count(),before)
        probe=Path(self.base,'idle.py')
        probe.write_text("import importlib.util,sys\nspec=importlib.util.spec_from_file_location('vw',sys.argv[1]);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)\nsys.exit(m.serve(sys.stdin.buffer,sys.stdout.buffer,idle_seconds=1,exit_when_idle=True))\n",encoding='utf-8')
        p=subprocess.Popen([sys.executable,'-I','-B',str(probe),str(voice.WORKER_SCRIPT)],stdin=subprocess.PIPE,stdout=subprocess.PIPE)  # stdin stays open: only idleness can end it
        self.addCleanup(lambda:(p.kill(),p.stdin.close(),p.stdout.close()))
        start=time.time();self.assertEqual(p.wait(30),0);self.assertLess(time.time()-start,20)

    def test_real_worker_refuses_writes_network_and_program_starts(self):
        import subprocess
        probe=Path(self.base,'probe.py');target=Path(self.base,'should_not_exist.txt')
        probe.write_text("""
import importlib.util,sys,socket,subprocess,os
spec=importlib.util.spec_from_file_location('vw',sys.argv[1]);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);m._lock_down()
res=[]
for name,fn in (('write',lambda:open(sys.argv[2],'w')),('append',lambda:open(sys.argv[2],'ab')),('socket',lambda:socket.socket().connect(('127.0.0.1',9))),
                ('spawn',lambda:subprocess.run(['cmd','/c','echo'])),('remove',lambda:os.remove(sys.argv[2])),('read',lambda:open(sys.argv[1],'rb').close()),('ctypes',lambda:__import__('ctypes').windll.kernel32)):  # numpy and onnxruntime need ctypes
    try:fn();res.append(name+':allowed')
    except PermissionError:res.append(name+':refused')
    except Exception as e:res.append(name+':'+type(e).__name__)
print(' '.join(res))
""",encoding='utf-8')
        out=subprocess.run([sys.executable,'-I','-B',str(probe),str(voice.WORKER_SCRIPT),str(target)],capture_output=True,text=True,timeout=60).stdout.split()
        self.assertEqual(out,['write:refused','append:refused','socket:refused','spawn:refused','remove:refused','read:allowed','ctypes:allowed']);self.assertFalse(target.exists())

    def test_worker_module_imports_no_jarvis_module(self):
        import ast
        tree=ast.parse(Path(voice.WORKER_SCRIPT).read_text(encoding='utf-8'))
        names={a.name.split('.')[0] for n in ast.walk(tree) if isinstance(n,ast.Import) for a in n.names}|{(n.module or '').split('.')[0] for n in ast.walk(tree) if isinstance(n,ast.ImportFrom)}
        self.assertFalse({'jarvis_engine','jarvis_gui','jarvis_services','psutil','sqlite3','core','skills'}&names)


class Settings(Base):
    def test_interpreter_is_cj_only_validated_and_off_by_default(self):
        self.assertEqual(voice.DEFAULT['interpreter'],'')
        with self.assertRaises(ValueError):voice.configure(self.conn,self.log,self.settings,'core')
        with self.assertRaises(ValueError):voice.configure(self.conn,self.log,dict(self.settings,interpreter='python.exe'),'cj_gui')
        with self.assertRaises(ValueError):voice.configure(self.conn,self.log,dict(self.settings,interpreter=5),'cj_gui')
        bad=dict(self.settings);bad.pop('interpreter')
        with self.assertRaises(ValueError):voice.configure(self.conn,self.log,bad,'cj_gui')
        voice.configure(self.conn,self.log,dict(self.settings,interpreter=''),'cj_gui')

    def test_checked_interpreter_refusals(self):
        for path in (r'C:\Jarvis\py\python.exe',r'C:\jarvis\python.exe','relative\\python.exe',self.base+r'\..\python.exe'):
            with self.subTest(path=path),self.assertRaises(ValueError):voice.checked_interpreter(path)
        with self.assertRaises(voice.SpeechUnavailable):voice.checked_interpreter('')
        with self.assertRaises(voice.SpeechUnavailable):voice.checked_interpreter(str(Path(self.base,'missing','python.exe')))
        txt=Path(self.base,'notexe.txt');txt.write_text('x')
        with self.assertRaises(ValueError):voice.checked_interpreter(str(txt))
        self.assertEqual(voice.checked_interpreter(sys.executable),str(Path(sys.executable)))

    def test_junction_in_the_interpreter_path_is_refused(self):
        import subprocess
        real=Path(self.base,'realpy');real.mkdir();shutil.copy(sys.executable,real/'python.exe')
        link=Path(self.base,'linkpy')
        r=subprocess.run(['cmd','/c','mklink','/J',str(link),str(real)],capture_output=True)
        if r.returncode:self.skipTest('cannot make a junction here')
        self.addCleanup(lambda:os.rmdir(link))
        with self.assertRaises(ValueError):voice.checked_interpreter(str(link/'python.exe'))

    def test_view_names_exactly_which_piece_is_missing(self):
        v=voice.view(self.conn)
        self.assertFalse(v['stt_package']);self.assertFalse(v['stt_ready'])
        self.assertTrue(any('faster-whisper package was not found' in x for x in v['stt_missing']),v['stt_missing'])
        self.assertTrue(any('piper-tts package was not found' in x for x in v['tts_missing']),v['tts_missing'])
        voice.configure(self.conn,self.log,dict(self.settings,interpreter=''),'cj_gui')
        v=voice.view(self.conn);self.assertTrue(any('No voice interpreter is set' in x for x in v['stt_missing']))
        # a venv-shaped fixture with both packages and both models present is ready
        scripts=Path(self.base,'venv','Scripts');scripts.mkdir(parents=True);shutil.copy(sys.executable,scripts/'python.exe')
        site=Path(self.base,'venv','Lib','site-packages');(site/'faster_whisper').mkdir(parents=True);(site/'piper_tts').mkdir()
        voice.configure(self.conn,self.log,dict(self.settings,interpreter=str(scripts/'python.exe')),'cj_gui')
        v=voice.view(self.conn);self.assertEqual((v['stt_ready'],v['tts_ready'],v['stt_missing'],v['tts_missing']),(True,True,[],[]))
        (self.folder/'model.bin').unlink();Path(str(self.tts)+'.json').unlink()
        v=voice.view(self.conn)
        self.assertTrue(any('model.bin' in x for x in v['stt_missing']));self.assertTrue(any('.json' in x or 'not found' in x for x in v['tts_missing']))
        self.assertFalse(v['worker_running'])

    def test_remote_private_access_has_no_voice_route(self):
        from jarvis_gui import private_access
        from jarvis_gui import phone_policy as pp,server  # v1.1.41: voice settings name PC paths, so PC only
        self.assertIn('/api/voice',pp.PC_ONLY_ROUTES)
        self.assertEqual(pp.classify('/api/voice',{'action':'save'},server.POST_ROUTES),pp.PC_ONLY)

    def test_old_saved_settings_without_interpreter_still_load_and_stay_off(self):
        from jarvis_engine import availability
        availability._put(self.conn,'voice:settings',json.dumps(dict(input_enabled=False,spoken_enabled=False,wake_word=False,stt_model='',tts_model='')))
        s=voice.settings(self.conn);self.assertEqual((s['interpreter'],s['input_enabled'],s['spoken_enabled']),('',False,False))

    def test_off_is_plain_and_quiet_hours_plain(self):
        voice.configure(self.conn,self.log,dict(self.settings,input_enabled=False),'cj_gui')
        with self.assertRaises(voice.SpeechUnavailable) as e:voice.transcribe(self.conn,wav())
        self.assertIn('off',str(e.exception))

    def test_missing_model_files_are_plain(self):
        voice.configure(self.conn,self.log,dict(self.settings,stt_model=str(Path(self.base,'nope')),tts_model=str(Path(self.base,'nope.onnx'))),'cj_gui')
        with self.assertRaises(voice.SpeechUnavailable) as e:voice.transcribe(self.conn,wav())
        self.assertIn('not found',str(e.exception))
        with self.assertRaises(voice.SpeechUnavailable) as e:voice.speak(self.conn,'Hi.',clock=lambda:1000)
        self.assertIn('not found',str(e.exception))
        voice.configure(self.conn,self.log,self.settings,'cj_gui');(self.folder/'model.bin').unlink()
        with self.assertRaises(voice.SpeechUnavailable) as e:voice.transcribe(self.conn,wav())
        self.assertIn('model.bin',str(e.exception))

    def test_no_interpreter_is_a_plain_message_on_use(self):
        voice.configure(self.conn,self.log,dict(self.settings,interpreter=''),'cj_gui')
        with self.assertRaises(voice.SpeechUnavailable) as e:voice.transcribe(self.conn,wav())
        self.assertIn('No voice interpreter',str(e.exception))


class RuntimeHooks(Base):
    def fake_view(self):
        conn=self.conn
        class Fake:
            connected=True
            tree=types.SimpleNamespace(nodes=lambda:['jarvis'])
            def _store(self):return types.SimpleNamespace(connect=lambda:contextlib.nullcontext(conn))
        return Fake()

    def test_runtime_shows_plain_message_and_hides_other_errors(self):
        from jarvis_gui import runtime
        b64=base64.b64encode(wav()).decode()
        with self.assertRaises(runtime.RuntimeRefused) as e:runtime.RuntimeView.voice(self.fake_view(),{'action':'transcribe','base64':b64})
        self.assertEqual(e.exception.code,409);self.assertIn('faster-whisper package is not installed',e.exception.message)
        with self.assertRaises(runtime.RuntimeRefused) as e:runtime.RuntimeView.voice(self.fake_view(),{'action':'transcribe','base64':'!!'})
        self.assertIn('off, busy or unconfigured',e.exception.message)

    def test_paused_engine_stops_the_worker_and_refuses(self):
        from jarvis_gui import runtime
        with mock.patch.object(voice,'shutdown') as sd,mock.patch('jarvis_engine.control.engine_state',return_value='paused'):
            with self.assertRaises(runtime.RuntimeRefused) as e:runtime.RuntimeView.voice(self.fake_view(),{'action':'speak','text':'Hi.'})
        sd.assert_called();self.assertIn('paused',e.exception.message)

    def test_closing_the_page_server_ends_the_worker(self):
        from jarvis_gui import runtime
        with mock.patch.object(voice,'shutdown') as sd:
            try:runtime.RuntimeView.close(types.SimpleNamespace(_gmail_scan_lock=threading.Lock(),_gmail_scan_jobs={}))
            except Exception:pass
        sd.assert_called_once()


class PageLogic(unittest.TestCase):
    """voice.js driven by a fake DOM under Node (no browser, no microphone)."""
    def run_mode(self,mode,env=None):
        import json,shutil,subprocess
        node=shutil.which('node')
        if not node:self.skipTest('node not installed')
        out=subprocess.run([node,str(Path(__file__).resolve().parent/'d159_voice_js_harness.js'),mode],capture_output=True,text=True,encoding='utf-8',timeout=60,env=dict(os.environ,**(env or {})))
        self.assertEqual(out.returncode,0,out.stderr);return json.loads(out.stdout.strip().splitlines()[-1])

    def test_hold_and_release_posts_one_wav_and_fills_chat_box_without_sending(self):
        r=self.run_mode('normal')
        self.assertEqual((r['posts'],r['action'],r['riff'],r['chatBox']),(1,'transcribe','RIFF','hello world'))
        self.assertFalse(r['sentAnywhere']);self.assertEqual(r['tracksStopped'],1);self.assertIn('Review the text',r['statusAfter'])

    def test_thirty_second_limit_stops_and_transcribes_once(self):
        r=self.run_mode('timeout');self.assertEqual((r['postsAt29999'],r['postsAt30001'],r['tracksStopped']),(0,1,1))

    def test_mic_denied_records_and_posts_nothing(self):
        r=self.run_mode('denied');self.assertEqual((r['posts'],r['tracksStopped']),(0,0));self.assertIn('permission was denied',r['statusAfter'])

    def test_release_before_permission_answer_releases_the_stream_and_says_so(self):
        r=self.run_mode('slow');self.assertEqual((r['posts'],r['tracksStopped']),(0,1));self.assertIn('nothing was recorded',r['statusAfter'])

    def test_losing_focus_cancels_without_transcribing(self):
        r=self.run_mode('blur');self.assertEqual((r['posts'],r['postsAfterRelease'],r['tracksStopped']),(0,0,1))

    def test_second_press_while_held_does_not_open_a_second_stream(self):
        self.assertEqual(self.run_mode('twice')['streams'],1)

    def converted(self,hz,rate,seconds=1.0):
        import array,math,tempfile
        n=int(rate*seconds);samples=array.array('f',(0.5*math.sin(2*math.pi*hz*i/rate) for i in range(n)))
        with tempfile.TemporaryDirectory() as d:
            src=Path(d,'in.f32');dst=Path(d,'out.wav');src.write_bytes(samples.tobytes())
            r=self.run_mode('convert',dict(RATE=str(rate),INFILE=str(src),OUTFILE=str(dst)));self.assertTrue(r['wrote'])
            with wave.open(str(dst)) as w:
                self.assertEqual((w.getframerate(),w.getnchannels(),w.getsampwidth()),(16000,1,2))
                pcm=array.array('h');pcm.frombytes(w.readframes(w.getnframes()))
        mid=pcm[len(pcm)//4:3*len(pcm)//4]  # skip the edges
        return len(pcm),math.sqrt(sum(x*x for x in mid)/len(mid))/32768.0

    def test_resampling_keeps_speech_band_and_removes_sound_above_nyquist(self):
        want=0.5/math.sqrt(2)
        for rate in (48000,44100):
            n,rms=self.converted(1000,rate);self.assertAlmostEqual(rms,want,delta=0.02,msg=rate);self.assertAlmostEqual(n,16000,delta=400)  # whole 4096-sample chunks
            n,rms=self.converted(4000,rate);self.assertAlmostEqual(rms,want,delta=0.03,msg=rate)
            _,rms=self.converted(10000,rate);self.assertLess(rms,0.01,rate)  # a naive pick folds this to 6 kHz at full strength
            _,rms=self.converted(12500,rate);self.assertLess(rms,0.01,rate)

    def test_status_names_the_missing_piece_and_hold_stays_disabled(self):
        r=self.run_mode('notready')
        self.assertTrue(r['holdDisabled']);self.assertIn('faster-whisper package was not found in that interpreter',r['status']);self.assertIn('Missing',r['status'])

    def test_settings_form_sends_the_interpreter_field(self):
        text=(Path(__file__).resolve().parents[1]/'20_SRC'/'jarvis_gui'/'static'/'voice.js').read_text(encoding='utf-8')
        self.assertIn("'interpreter']",text);self.assertIn("interpreter:interp.value.trim()",text);self.assertIn('runs as you',text)

    def test_server_reason_is_shown_and_chat_box_untouched(self):
        r=self.run_mode('refused');self.assertEqual(r['chatBox'],'');self.assertIn('faster-whisper package is not installed',r['statusAfter'])


if __name__=='__main__':unittest.main()
