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

# Keep the original Piper files for the low-latency fallback.
release = (
    "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
)
for name, expected in {
    "kokoro-v1.0.onnx": "7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5",
    "voices-v1.0.bin": "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d",
}.items():
    from hashlib import file_digest

    path = dest / name
    if path.exists():
        with path.open("rb") as saved:
            if file_digest(saved, "sha256").hexdigest() == expected:
                continue
    print("Downloading", name, flush=True)
    tmp = path.with_suffix(path.suffix + ".part")
    digest = sha256()
    with urlopen(release + name, timeout=180) as response, tmp.open("wb") as target:
        while block := response.read(1024 * 1024):
            digest.update(block)
            target.write(block)
    if digest.hexdigest() != expected:
        raise RuntimeError("Kokoro model checksum mismatch")
    tmp.replace(path)

try:
    download_model("base", local_files_only=True)
except OSError:
    download_model("base")
