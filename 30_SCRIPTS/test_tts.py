"""
Standalone TTS test — speaks a string aloud via Piper.
Run from project root:
    python 30_SCRIPTS/test_tts.py
    python 30_SCRIPTS/test_tts.py "Hello, this is a custom message."
Requires: python 30_SCRIPTS/download_piper_voice.py run first.
"""
import io
import sys
import wave
from pathlib import Path

import numpy as np
import sounddevice as sd
from piper.voice import PiperVoice

_VOICE_PATH   = Path(__file__).parent.parent / "data" / "models" / "piper" / "en_US-lessac-medium.onnx"
_DEFAULT_TEXT = "Jarvis online. Voice output is working correctly."


def speak(text: str, voice: PiperVoice) -> None:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        voice.synthesize(text, wf)
    buf.seek(0)
    with wave.open(buf, "rb") as wf:
        rate   = wf.getframerate()
        frames = wf.readframes(wf.getnframes())
    audio = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
    sd.play(audio, samplerate=rate)
    sd.wait()


def main() -> None:
    text = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else _DEFAULT_TEXT

    if not _VOICE_PATH.exists():
        print(f"Voice model not found at {_VOICE_PATH}")
        print("Run first: python 30_SCRIPTS/download_piper_voice.py")
        sys.exit(1)

    print("Loading voice model...")
    voice = PiperVoice.load(str(_VOICE_PATH))
    print(f"Speaking: {text!r}")
    speak(text, voice)
    print("Done.")


if __name__ == "__main__":
    main()
