"""
Downloads en_US-lessac-medium voice files into data/models/piper/.
Run from project root: python 30_SCRIPTS/download_piper_voice.py
Safe to re-run — skips files that already exist.
"""
import urllib.request
from pathlib import Path

_BASE = (
    "https://huggingface.co/rhasspy/piper-voices/resolve/main"
    "/en/en_US/lessac/medium"
)
_VOICE = "en_US-lessac-medium"
_FILES = [f"{_VOICE}.onnx", f"{_VOICE}.onnx.json"]
_DEST  = Path(__file__).parent.parent / "data" / "models" / "piper"


def _progress(count: int, block: int, total: int) -> None:
    if total > 0:
        pct = min(count * block * 100 / total, 100)
        print(f"\r  {pct:5.1f}%", end="", flush=True)
    if total <= 0 or count * block >= total:
        print()


def main() -> None:
    _DEST.mkdir(parents=True, exist_ok=True)
    for filename in _FILES:
        dest = _DEST / filename
        if dest.exists():
            print(f"Already exists: {dest}")
            continue
        url = f"{_BASE}/{filename}"
        print(f"Downloading {filename} ...")
        urllib.request.urlretrieve(url, dest, reporthook=_progress)
        print(f"  → {dest}")
    print("Done.")


if __name__ == "__main__":
    main()
