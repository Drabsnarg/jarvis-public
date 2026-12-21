"""Bounded local dictation/output with fake speech providers; no microphone/model use."""
import io
import sys
import unittest
import wave
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from engine_support import temp_home,forbid_network_and_spawn
from jarvis_engine import actionlog,db,voice


def wav(rate=16000,channels=1,seconds=1):
    out=io.BytesIO()
    with wave.open(out,'wb') as f:f.setnchannels(channels);f.setsampwidth(2);f.setframerate(rate);f.writeframes(b'\0\0'*rate*channels*seconds)
    return out.getvalue()


class Local(unittest.TestCase):
    def setUp(self):
        f=temp_home();self.base,self.home,self.vols=f.__enter__();self.addCleanup(f.__exit__,None,None,None)
        self.store=db.Store(self.home,self.base,self.vols);self.conn=self.store.open();self.addCleanup(self.conn.close)
        self.log=actionlog.ActionLog(self.conn,['jarvis'])
        self.folder=Path(self.base,'speech-model');self.folder.mkdir()
        for name in ('model.bin','config.json','tokenizer.json'):(self.folder/name).write_bytes(b'fixture only')
        self.tts=Path(self.base,'fixture.onnx');self.tts.write_bytes(b'fixture only');Path(str(self.tts)+'.json').write_text('{}')
        self.assertFalse(voice.DEFAULT['input_enabled']);self.assertFalse(voice.DEFAULT['spoken_enabled'])
        self.settings=dict(voice.DEFAULT,input_enabled=True,stt_model=str(self.folder),tts_model=str(self.tts))
        voice.configure(self.conn,self.log,self.settings,'cj_gui')

    def test_pcm_limits_and_inert_local_provider_and_independent_output(self):
        with forbid_network_and_spawn():
            self.assertEqual(voice.transcribe(self.conn,wav(),provider=lambda model,raw,stopped:'A Tuesday note.'),'A Tuesday note.')
            for raw in (b'not WAV'*20,wav(rate=48000),wav(channels=2),wav(seconds=31)):
                with self.assertRaises(ValueError):voice.transcribe(self.conn,raw,provider=lambda *a:self.fail('invalid input reached provider'))
            with self.assertRaises(ValueError):voice.speak(self.conn,'Reply',provider=lambda *a:wav())
            self.settings.update(input_enabled=False,spoken_enabled=True);voice.configure(self.conn,self.log,self.settings,'cj_gui')
            self.assertEqual(voice.speak(self.conn,'Reply',provider=lambda *a:wav(),clock=lambda:1000),wav())
            with self.assertRaises(ValueError):voice.transcribe(self.conn,wav(),provider=lambda *a:'Should not run')
            with self.assertRaises(ValueError):voice.speak(self.conn,'Reply',provider=lambda *a:self.fail('quiet hours reached provider'),clock=lambda:1793422800)

    def test_stop_during_transcription_is_observed_and_settings_persist(self):
        def provider(model,raw,stopped):
            with self.store.connect() as other:voice.configure(other,actionlog.ActionLog(other,['jarvis']),dict(self.settings,input_enabled=False),'cj_gui')
            self.assertTrue(stopped());return 'Discard'
        with self.assertRaises(ValueError):voice.transcribe(self.conn,wav(),provider=provider)
        with self.store.connect() as conn:self.assertFalse(voice.settings(conn)['input_enabled'])
        with self.assertRaises(ValueError):voice.configure(self.conn,self.log,dict(self.settings,wake_word=True),'cj_gui')
        with self.assertRaises(ValueError):voice.configure(self.conn,self.log,self.settings,'core')
        with self.assertRaises(ValueError):voice.checked_model(r'C:\Jarvis\model.onnx')

    def test_fixture_duration_latency_and_unicode_limit(self):
        with forbid_network_and_spawn():
            for seconds in (5,15,30):
                raw=wav(seconds=seconds)
                start=time.perf_counter()
                result=voice.transcribe(self.conn,raw,provider=lambda model,audio,stopped:'Reviewed π')
                elapsed_ms=round((time.perf_counter()-start)*1000,3)
                self.assertEqual(result,'Reviewed π')
                print('VOICE FIXTURE %ds: %sms (fake provider, no model inference)'%(seconds,elapsed_ms))
            with self.assertRaises(ValueError):
                voice.transcribe(self.conn,wav(),provider=lambda *a:'π'*2001)
