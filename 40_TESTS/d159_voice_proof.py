# Manual real-model proof (run with the voice venv python -I; needs the models; not a unit test). Usage: python -I d159_voice_proof.py 3
import io,sys,time,wave,json,warnings
warnings.simplefilter('ignore')
from pathlib import Path
sys.path[:0]=[str(Path(__file__).resolve().parents[1]/'20_SRC'),str(Path(__file__).resolve().parent)]
import av,numpy as np
from engine_support import temp_home
from jarvis_engine import actionlog,db,voice
M=r'T:\010_AITOOLS\JARVIS-ENGINE\70_LOGS\voice_models'
STT=M+r'\faster-whisper-base.en';TTS=M+r'\piper-en_US-ljspeech-medium\en_US-ljspeech-medium.onnx'
SENT='Please remind me to call the dentist on Tuesday afternoon.'
def to16k(raw):
    with wave.open(io.BytesIO(raw)) as w:rate=w.getframerate();ch=w.getnchannels();pcm=w.readframes(w.getnframes())
    arr=np.frombuffer(pcm,dtype=np.int16).reshape(1,-1)
    fr=av.AudioFrame.from_ndarray(arr,format='s16',layout='mono');fr.sample_rate=rate
    rs=av.AudioResampler(format='s16',layout='mono',rate=16000);out=[]
    for f in [fr,None]:
        for g in (rs.resample(f) if f is not None else rs.resample(None)):out.append(g.to_ndarray().reshape(-1))
    data=np.concatenate(out).astype(np.int16)
    o=io.BytesIO()
    with wave.open(o,'wb') as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000);w.writeframes(data.tobytes())
    return o.getvalue(),rate
from engine_support import forbid_network_and_spawn
def page_path(raw,rate=48000):
    # what voice.js does with a 48 kHz mic: nearest-sample pick of every (rate/16000)th sample, clamp, int16
    with wave.open(io.BytesIO(raw)) as w:r0=w.getframerate();pcm=np.frombuffer(w.readframes(w.getnframes()),dtype='<i2')
    fr=av.AudioFrame.from_ndarray(pcm.reshape(1,-1),format='s16',layout='mono');fr.sample_rate=r0
    rs=av.AudioResampler(format='flt',layout='mono',rate=rate);x=np.concatenate([g.to_ndarray().reshape(-1) for g in list(rs.resample(fr))+list(rs.resample(None))])
    n=int(len(x)*16000/rate);idx=(np.arange(n)*rate//16000);y=np.clip(x[idx],-1,1);i16=np.where(y<0,y*32768,y*32767).astype('<i2')
    o=io.BytesIO()
    with wave.open(o,'wb') as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000);w.writeframes(i16.tobytes())
    return o.getvalue()
with forbid_network_and_spawn(),temp_home() as (base,home,vols):
    store=db.Store(home,base,vols);conn=store.open();log=actionlog.ActionLog(conn,['jarvis'])
    voice.configure(conn,log,dict(voice.DEFAULT,input_enabled=True,spoken_enabled=True,stt_model=STT,tts_model=TTS),'cj_gui')
    for i in range(int(sys.argv[1]) if len(sys.argv)>1 else 2):
        t=time.perf_counter();raw=voice.speak(conn,SENT,clock=lambda:1000);t1=time.perf_counter()-t
        w16,rate=to16k(raw);dur=len(w16)/32000
        t=time.perf_counter();text=voice.transcribe(conn,w16);t2=time.perf_counter()-t
        t=time.perf_counter();text2=voice.transcribe(conn,page_path(raw));t3=time.perf_counter()-t
        print(json.dumps(dict(run=i+1,page48k_whisper_s=round(t3,2),page48k_transcript=text2,piper_s=round(t1,2),piper_rate=rate,wav_bytes=len(raw),audio_s=round(dur,2),whisper_s=round(t2,2),transcript=text)))
    conn.close();voice.unload()
