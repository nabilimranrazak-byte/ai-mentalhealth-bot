"""Download the optional English speech models before starting BOBA."""

from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen

from faster_whisper.utils import download_model

dest = Path(__file__).parent / "voice_models"
dest.mkdir(exist_ok=True)
base = "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/amy/medium/"
for ext, expected in {
    "onnx": "cf9ccdec59f05adee47173f6fb4d89e8b0c5f30c178748d2572fe4efd1d2724c",
    "onnx.json": "27490c2197e3e7b566b051fc0b1dae21200e72b44c209731419effdbbe0789e5",
}.items():
    path = dest / ("en_US-amy-medium." + ext)
    if path.exists() and sha256(path.read_bytes()).hexdigest() == expected:
        continue
    print("Downloading", path.name)
    with urlopen(base + path.name, timeout=120) as response:
        content = response.read()
    if sha256(content).hexdigest() != expected:
        raise RuntimeError("Piper model checksum mismatch")
    path.write_bytes(content)

try:
    download_model("base", local_files_only=True)
except OSError:
    download_model("base")
