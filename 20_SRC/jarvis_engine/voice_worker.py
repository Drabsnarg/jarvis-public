"""Local speech worker (D159). Run by voice.py as:  <voice interpreter> -I -B voice_worker.py

It talks over stdin/stdout only (frames below), loads the two local models it is told to, and answers one
request at a time. It never opens a port, never downloads, never writes a file and never starts a program:
an audit hook refuses sockets, process starts, deletes/renames and any file opened for writing. That hook is
defence in depth against a mistake, NOT a security boundary against code that sets out to evade it (native
libraries are not audited). It imports no Jarvis data module (only the standard library, then
faster_whisper / piper_tts / numpy inside the chosen interpreter). It exits on end of input or after
IDLE_SECONDS without a request.

Frame (both directions): 4-byte big-endian header length, UTF-8 JSON header (object), 4-byte big-endian payload
length, payload bytes (a 16 kHz mono 16-bit WAV in, a WAV out, or empty).
Requests: {"id","op":"status"} | {"id","op":"transcribe","model":<folder>} + WAV | {"id","op":"speak","model":<onnx>,"text"}
Replies:  {"id","ok":true,...} (+ WAV) | {"id","ok":false,"error":<fixed plain sentence>}
"""
import importlib.util
import io
import json
import os
import struct
import sys
import threading
import time
import wave

MAX_HEADER = 64 * 1024
MAX_IN = 1000000            # a 30 s 16 kHz mono recording is 960044 bytes
MAX_OUT = 8 * 1024 * 1024   # one spoken reply
MAX_TEXT = 2000
IDLE_SECONDS = 300
_ENGINES = {}               # 'stt' / 'tts' -> (key, engine): a model loads once per worker, not on every call


class WorkerError(Exception):
    """Carries a fixed plain sentence for the reply (never a traceback or a file path)."""


# ---------------------------------------------------------------- framing (shared with voice.py)
def _read_exact(stream, n):
    parts, got = [], 0
    while got < n:
        chunk = stream.read(n - got)
        if not chunk:
            if got == 0:
                return None
            raise EOFError("short read")
        parts.append(chunk)
        got += len(chunk)
    return b"".join(parts)


def read_frame(stream, max_payload):
    """(header dict, payload bytes), or None at a clean end of input. ValueError when a size or shape is out of bounds."""
    raw = _read_exact(stream, 4)
    if raw is None:
        return None
    (size,) = struct.unpack(">I", raw)
    if size > MAX_HEADER:
        raise ValueError("header too large")
    body = _read_exact(stream, size) if size else b""
    raw = _read_exact(stream, 4)
    if body is None or raw is None:
        raise EOFError("truncated frame")
    (psize,) = struct.unpack(">I", raw)
    if psize > max_payload:
        raise ValueError("payload too large")
    payload = (_read_exact(stream, psize) if psize else b"")
    if payload is None:
        raise EOFError("truncated frame")
    header = json.loads(body.decode("utf-8"))
    if not isinstance(header, dict):
        raise ValueError("header is not an object")
    return header, payload


def write_frame(stream, header, payload=b""):
    body = json.dumps(header, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    stream.write(struct.pack(">I", len(body)) + body + struct.pack(">I", len(payload)) + payload)
    stream.flush()


# ---------------------------------------------------------------- engines
def _whisper_class():
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        raise WorkerError("The faster-whisper package is not installed in the voice interpreter, so local dictation cannot run.")
    return WhisperModel


def _piper_class():
    for name in ("piper_tts", "piper"):  # piper-tts 1.9 renamed the module; the old name is a deprecated shim
        try:
            return __import__(name, fromlist=["PiperVoice"]).PiperVoice
        except (ImportError, AttributeError):
            continue
    raise WorkerError("The piper-tts package is not installed in the voice interpreter, so local spoken replies cannot run.")


def _float_audio(raw):
    # The recording is checked as 16 kHz mono 16-bit PCM first; faster-whisper takes floats, so no container decoder (av) is used.
    import numpy
    with wave.open(io.BytesIO(raw), "rb") as f:
        pcm = f.readframes(f.getnframes())
    return numpy.frombuffer(pcm, dtype="<i2").astype("float32") / 32768.0


def _engine(kind, path, loader, marker):
    info = os.stat(marker)
    key = (path, info.st_size, info.st_mtime_ns)  # a replaced model file reloads; an unchanged one is reused
    held = _ENGINES.get(kind)
    if held and held[0] == key:
        return held[1]
    _ENGINES.pop(kind, None)
    engine = loader(path)
    _ENGINES[kind] = (key, engine)
    return engine


def _plain_path(path):
    if not isinstance(path, str) or not path or len(path) > 400 or not os.path.isabs(path) or ".." in path.replace("/", "\\").split("\\"):
        raise WorkerError("The speech model path was not accepted.")
    return path


def check_wav(raw):
    try:
        f = wave.open(io.BytesIO(raw), "rb")
    except (wave.Error, EOFError):
        raise WorkerError("The recording is not a valid WAV.")
    with f:
        if f.getnchannels() != 1 or f.getsampwidth() != 2 or f.getframerate() != 16000 or f.getcomptype() != "NONE" \
                or not 1 <= f.getnframes() <= 480000:
            raise WorkerError("The recording must be 16 kHz mono 16-bit, at most thirty seconds.")


def op_status(header, payload):
    has = lambda name: importlib.util.find_spec(name) is not None
    return {"ok": True, "stt": has("faster_whisper"), "tts": has("piper_tts") or has("piper"), "numpy": has("numpy")}, b""


def op_transcribe(header, payload):
    path = _plain_path(header.get("model"))
    check_wav(payload)
    if not os.path.isfile(os.path.join(path, "model.bin")):
        raise WorkerError("The speech model folder has no model.bin.")
    whisper = _whisper_class()
    engine = _engine("stt", path, lambda where: whisper(where, device="cpu", compute_type="int8", local_files_only=True),
                     os.path.join(path, "model.bin"))
    segments, _ = engine.transcribe(_float_audio(payload), beam_size=1, vad_filter=False)
    text = " ".join(s.text for s in segments).strip()
    return {"ok": True, "text": text}, b""


def op_speak(header, payload):
    path = _plain_path(header.get("model"))
    text = header.get("text")
    if not isinstance(text, str) or not 1 <= len(text) <= MAX_TEXT:
        raise WorkerError("Bounded reply text required.")
    if not os.path.isfile(path) or not os.path.isfile(path + ".json"):
        raise WorkerError("The Piper model file or its .json is missing.")
    piper = _piper_class()
    voice = _engine("tts", path, piper.load, path)
    out = io.BytesIO()
    with wave.open(out, "wb") as target:
        if hasattr(voice, "synthesize_wav"):
            voice.synthesize_wav(text, target)
        else:
            voice.synthesize(text, target)
    raw = out.getvalue()
    if not 44 <= len(raw) <= MAX_OUT:
        raise WorkerError("The spoken reply was empty or too long.")
    return {"ok": True}, raw


OPS = {"status": op_status, "transcribe": op_transcribe, "speak": op_speak}


def handle(header, payload):
    """One request -> (reply header, reply payload). Never raises: failures become a fixed sentence."""
    rid = header.get("id")
    try:
        op = OPS.get(header.get("op"))
        if op is None:
            raise WorkerError("Unknown request.")
        reply, raw = op(header, payload)
    except WorkerError as ex:
        reply, raw = {"ok": False, "error": str(ex)}, b""
    except MemoryError:
        reply, raw = {"ok": False, "error": "The voice worker ran out of memory."}, b""
    except Exception as ex:  # type name only: no path, text or traceback leaves the worker
        reply, raw = {"ok": False, "error": "Local speech failed inside the voice worker (%s)." % type(ex).__name__}, b""
    reply["id"] = rid
    return reply, raw


def serve(src, dst, idle_seconds=IDLE_SECONDS, exit_when_idle=False):
    """Answer calls until end of input. Returns 0. With exit_when_idle (the worker program only) the process ends after idle_seconds without a call."""
    state = {"last": time.monotonic(), "busy": False}

    def watch():
        while True:
            time.sleep(min(5.0, max(0.05, idle_seconds / 4)))
            if not state["busy"] and time.monotonic() - state["last"] > idle_seconds:
                os._exit(0)
    if exit_when_idle:
        threading.Thread(target=watch, daemon=True).start()
    while True:
        try:
            frame = read_frame(src, MAX_IN)
        except (ValueError, EOFError, UnicodeDecodeError):
            return 2
        if frame is None:
            return 0
        state["busy"] = True
        try:
            reply, raw = handle(*frame)
            write_frame(dst, reply, raw)
        except OSError:
            return 0
        finally:
            state["busy"] = False
            state["last"] = time.monotonic()


def _lock_down():
    """Refuse network, program starts, deletes/renames and any file opened for writing from here on."""
    blocked = ("socket.", "subprocess.", "os.system", "os.exec", "os.spawn", "os.posix_spawn", "os.remove", "os.rename",
               "os.rmdir", "os.mkdir", "os.truncate", "shutil.", "webbrowser.", "urllib.")
    writing = set("wax+")

    def hook(event, args):
        if event.startswith(blocked) or event == "os.startfile":
            raise PermissionError("voice worker: %s refused" % event.split("/")[0])
        if event == "open" and len(args) >= 2:
            mode, flags = args[1], args[2] if len(args) > 2 else None
            if isinstance(mode, str) and writing & set(mode):
                raise PermissionError("voice worker: file writes refused")
            if mode is None and isinstance(flags, int) and flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC):
                raise PermissionError("voice worker: file writes refused")
    sys.addaudithook(hook)


def main():
    out = sys.stdout.buffer
    sys.stdout = sys.stderr  # a library that prints can never corrupt the frames
    _lock_down()
    return serve(sys.stdin.buffer, out, exit_when_idle=True)


if __name__ == "__main__":
    sys.exit(main())
