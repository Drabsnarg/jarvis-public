# Manual check (voice venv python -I): Piper speech -> 48 kHz -> voice.js's own converter (old file vs current) under Node -> faster-whisper.
# Usage: python -I d159_voice_decimation_check.py <old voice.js> <runs>   Same audio goes through both converters (paired).
import io,json,os,re,subprocess,sys,tempfile,time,wave,warnings
warnings.simplefilter('ignore')
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/'20_SRC')]
import av,numpy as np
from jarvis_engine import voice_worker as vw
M=Path(__file__).resolve().parents[2]/'voice_models'
STT=str(M/'faster-whisper-base.en');TTS=str(M/'piper-en_US-ljspeech-medium'/'en_US-ljspeech-medium.onnx')
SENTENCES=['Please remind me to call the dentist on Tuesday afternoon.','She sells sea shells by the sea shore, then Thursday at six.','Send the invoice to the office before the second of December.']
norm=lambda t:re.sub(r'[^a-z0-9 ]','',t.lower()).split()
def to48(raw):
    with wave.open(io.BytesIO(raw)) as w:r0=w.getframerate();pcm=np.frombuffer(w.readframes(w.getnframes()),dtype='<i2')
    fr=av.AudioFrame.from_ndarray(pcm.reshape(1,-1),format='s16',layout='mono');fr.sample_rate=r0
    rs=av.AudioResampler(format='flt',layout='mono',rate=48000)
    return np.concatenate([g.to_ndarray().reshape(-1) for g in list(rs.resample(fr))+list(rs.resample(None))]).astype('<f4')
def page(js,x48,tmp):
    src=tmp/'in.f32';dst=tmp/'out.wav';src.write_bytes(x48.tobytes())
    subprocess.run(['node',str(HERE/'d159_voice_js_harness.js'),'convert'],check=True,capture_output=True,env=dict(os.environ,VOICE_JS=str(js),RATE='48000',INFILE=str(src),OUTFILE=str(dst)))
    return dst.read_bytes()
def words(raw):
    r,_=vw.handle(dict(id=1,op='transcribe',model=STT),raw);return norm(r['text'])
def main():
    old,runs=Path(sys.argv[1]),int(sys.argv[2]);new=HERE.parent/'20_SRC'/'jarvis_gui'/'static'/'voice.js';ok={'old':0,'new':0};t0=time.time()
    with tempfile.TemporaryDirectory() as d:
        tmp=Path(d)
        for i in range(runs):
            ref=SENTENCES[i%len(SENTENCES)];r,raw=vw.handle(dict(id=1,op='speak',model=TTS,text=ref),b'');x=to48(raw)
            row={'run':i+1,'ref':ref}
            for name,js in (('old',old),('new',new)):
                got=words(page(js,x,tmp));good=got==norm(ref);ok[name]+=good;row[name]=' '.join(got) if not good else 'exact'
            print(json.dumps(row))
    print(json.dumps(dict(runs=runs,old_exact=ok['old'],new_exact=ok['new'],seconds=round(time.time()-t0,1))))
main()
