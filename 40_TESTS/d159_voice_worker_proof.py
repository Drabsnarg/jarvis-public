# Manual proof (run with the SYSTEM python, no packages): python -I -B d159_voice_worker_proof.py <voice interpreter> [runs]
# The parent first applies launcher.BOOT's own filter (site-packages removed, only approved code importable), then uses voice.py's
# transcribe()/speak() with the real worker in the voice venv. Prints times and the worker's memory.
import audioop,io,json,re,sys,threading,time,wave
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]/'20_SRC';INTERP=sys.argv[1];RUNS=int(sys.argv[2]) if len(sys.argv)>2 else 3
text=(ROOT/'jarvis_engine'/'launcher.py').read_text(encoding='utf-8')
boot=re.search(r'BOOT = r"""(.*?)"""',text,re.S).group(1).split('sys.argv[:] =')[0]
sys.argv=['proof',str(ROOT),'jarvis_engine,jarvis_gui,jarvis_services,psutil','x']
exec(compile(boot,'BOOT','exec'),{'__name__':'boot'})   # the launcher's own path filter and approved-code finder
try:import faster_whisper;print(json.dumps(dict(parent_import_faster_whisper='IMPORTED (unexpected)')));sys.exit(1)
except ImportError as e:print(json.dumps(dict(parent_import_faster_whisper='fails as in the live service',why=str(e))))
import psutil
from jarvis_engine import voice,availability
cfg=dict(voice.DEFAULT,input_enabled=True,spoken_enabled=True,interpreter=INTERP,
         stt_model=str(ROOT.parents[0].parent/'voice_models'/'faster-whisper-base.en'),tts_model=str(ROOT.parents[0].parent/'voice_models'/'piper-en_US-ljspeech-medium'/'en_US-ljspeech-medium.onnx'))
voice.settings=lambda conn:dict(cfg);availability.quiet=lambda conn,now:False
SENT='Please remind me to call the dentist on Tuesday afternoon.'
def tree_rss(pid):
    try:p=psutil.Process(pid);return sum(q.memory_info().rss for q in [p]+p.children(recursive=True))
    except psutil.Error:return 0
def to16(raw):
    with wave.open(io.BytesIO(raw)) as w:rate=w.getframerate();pcm=w.readframes(w.getnframes())
    pcm,_=audioop.ratecv(pcm,2,1,rate,16000,None);o=io.BytesIO()
    with wave.open(o,'wb') as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000);w.writeframes(pcm)
    return o.getvalue()
def timed(fn,*a):
    peak=[0];stop=[False]
    def sample():
        while not stop[0]:
            w=voice._WORKER
            if w is not None:peak[0]=max(peak[0],tree_rss(w.proc.pid))
            time.sleep(0.05)
    th=threading.Thread(target=sample,daemon=True);th.start();t=time.perf_counter();out=fn(*a);dt=time.perf_counter()-t;stop[0]=True;th.join();return out,dt,peak[0]
print(json.dumps(dict(worker_running_before=voice._WORKER is not None)))
for i in range(RUNS):
    raw,ts,rs=timed(voice.speak,None,SENT);text,tt,rt=timed(voice.transcribe,None,to16(raw))
    w=voice._WORKER;pids=[w.proc.pid]+[c.pid for c in psutil.Process(w.proc.pid).children(recursive=True)]
    print(json.dumps(dict(run=i+1,speak_s=round(ts,2),transcribe_s=round(tt,2),peak_rss_mb_after_speak=round(rs/2**20),peak_rss_mb_after_transcribe=round(rt/2**20),
                          transcript=text,exact=text.lower().rstrip('.')==SENT.lower().rstrip('.'),worker_pids=pids)))
w=voice._WORKER;print(json.dumps(dict(cmdline=psutil.Process(w.proc.pid).cmdline(),rss_now_mb=round(tree_rss(w.proc.pid)/2**20))))
proc=w.proc;voice.shutdown();proc.wait(10);print(json.dumps(dict(after_shutdown_worker_alive=proc.poll() is None,voice_worker_ref=voice._WORKER is None)))
