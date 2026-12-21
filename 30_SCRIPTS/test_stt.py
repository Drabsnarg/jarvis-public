"""
Standalone STT test — records from mic, prints faster-whisper transcription.
Run from project root: python 30_SCRIPTS/test_stt.py
Press Enter to start each recording. Ctrl-C to quit.
Stops on ~1.5 s of silence or 15 s max.

Tuning knobs if needed:
  SILENCE_RMS  — raise if it stops too early; lower if it never stops
  SILENCE_SECS — how long silence must hold before stopping
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

import numpy as np
import sounddevice as sd
from faster_whisper import WhisperModel

SAMPLE_RATE   = 16_000   # Hz — Whisper's native rate; avoids resampling
CHUNK_FRAMES  = 512      # ~32 ms per chunk at 16 kHz
SILENCE_RMS   = 0.015    # RMS below this counts as silence
SILENCE_SECS  = 1.5      # seconds of silence to trigger stop
MAX_SECS      = 15.0     # hard cap
MIN_SECS      = 0.5      # don't check silence during first 0.5 s (handles mic spin-up)
WHISPER_MODEL = "base"


def record() -> np.ndarray:
    silence_needed = int(SILENCE_SECS * SAMPLE_RATE / CHUNK_FRAMES)
    max_chunks     = int(MAX_SECS    * SAMPLE_RATE / CHUNK_FRAMES)
    min_chunks     = int(MIN_SECS    * SAMPLE_RATE / CHUNK_FRAMES)

    chunks: list[np.ndarray] = []
    silent_count = 0

    with sd.InputStream(samplerate=SAMPLE_RATE, channels=1,
                        dtype="float32", blocksize=CHUNK_FRAMES) as stream:
        for i in range(max_chunks):
            chunk, _ = stream.read(CHUNK_FRAMES)
            chunks.append(chunk.copy())
            if i >= min_chunks:
                rms = float(np.sqrt(np.mean(chunk ** 2)))
                silent_count = silent_count + 1 if rms < SILENCE_RMS else 0
                if silent_count >= silence_needed:
                    break

    return np.concatenate(chunks).flatten()


def main() -> None:
    print(f"Loading Whisper '{WHISPER_MODEL}' — first run downloads ~145 MB to ~/.cache/huggingface/ ...")
    model = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8")
    print("Model ready.\n")

    while True:
        input("Press Enter then speak:")
        print("Listening...")
        audio = record()
        print("Transcribing...")
        segments, _ = model.transcribe(audio, language="en")
        text = " ".join(s.text.strip() for s in segments).strip()
        print(f"Heard: {text or '(nothing detected)'}\n")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nDone.")
