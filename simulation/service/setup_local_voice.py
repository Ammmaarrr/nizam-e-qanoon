"""Download the local voices: Piper's default and Urdu cast (app/voice_cast.py, D-411), and the English cast, Kokoro-82M
as ONNX with its voice table (D-415). Kokoro's files are checked against the SHA-256 they were measured with.

--live also installs the live voice (D-434, app/live_voice.py; about 1.1 GB): Indic-Mio with its codec, and llama.cpp's server to
run it, each checked the same way. The recorded lines need none of this; it speaks the lines nobody could record."""

import argparse
import hashlib
import platform
import subprocess
import tarfile
from pathlib import Path
from urllib.request import urlretrieve

from app.config import Settings


VOICES = {
    "en_US-lessac-medium": "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium",
    "en_US-amy-medium": "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/amy/medium",
    "en_US-ryan-medium": "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/ryan/medium",
    "en_US-l2arctic-medium": "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/l2arctic/medium",
    "ur_PK-fasih-medium": "https://huggingface.co/rhasspy/piper-voices/resolve/main/ur/ur_PK/fasih/medium",
    "ur_PK-aegis_female-medium": "https://huggingface.co/rhasspy/piper-voices/resolve/main/ur/ur_PK/aegis_female/medium",
}


# Kokoro-82M (Apache-2.0): the ONNX export from onnx-community, and kokoro-onnx's voice table (MIT), as benchmarked
KOKORO_FILES = {
    "kokoro-v1.0.onnx": ("https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX/resolve/main/onnx/model.onnx",
                         "8fbea51ea711f2af382e88c833d9e288c6dc82ce5e98421ea61c058ce21a34cb"),
    "voices-v1.0.bin": ("https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/voices-v1.0.bin",
                        "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d"),
}


MIO = "https://huggingface.co/rigstudio/expressive-indian-voices/resolve/f85eeb08bc74a8ea8b3587b2cc5da977fd6d3bb4"
LIVE_FILES = {   # Indic-Mio (Apache-2.0) as GGUF, MioCodec's decoder (MIT) as ONNX, llama.cpp b13736 (MIT) for Linux x64
    "indic-mio-q8_0.gguf": (f"{MIO}/indic-mio-q8_0.gguf", "9c453048c2968cea5f5f94beba124f69b2786e7a761d5b22c81e67037eeef6b8"),
    "mio-decoder.onnx": (f"{MIO}/mio-decoder.onnx", "50e95a29f0c2a5ce2aac87b20947ca98936e344ac9f6bd47a32a3a076379ac9a"),
    "llama.tar.gz": ("https://github.com/ggml-org/llama.cpp/releases/download/b13736/llama-b13736-bin-ubuntu-x64.tar.gz",
                     "d2ba192f478e627850e9dcd3d15dad7bd550089eb83cb740a8ba17541fcb9991"),
}


def fetch(target: Path, url: str, expected: str) -> None:
    if not (target.is_file() and sha256(target) == expected):
        print(f"Downloading {target.name}…")
        urlretrieve(url, target)
        if sha256(target) != expected:
            target.unlink()
            raise RuntimeError(f"{target.name} does not match the file the voices were measured with")
    print(f"Present and checked: {target}")


def install_live_voice(folder: Path) -> None:
    """The model is made smaller on this machine (Q8 to Q4), which speaks a third faster, and the larger file is removed."""
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise RuntimeError("the live voice is packaged for Linux x64 (WSL on Windows); elsewhere build llama.cpp and set NQ_LIVE_VOICE")
    folder.mkdir(parents=True, exist_ok=True)
    small, program = folder / "indic-mio-q4_k_m.gguf", folder / "llama"
    fetch(folder / "mio-decoder.onnx", *LIVE_FILES["mio-decoder.onnx"])
    if not (program / "llama-server").is_file():
        archive = folder / "llama.tar.gz"
        fetch(archive, *LIVE_FILES["llama.tar.gz"])
        with tarfile.open(archive) as packed:
            packed.extractall(folder, filter="data")
        (folder / "llama-b13736").rename(program)
        archive.unlink()
    if not small.is_file():
        large = folder / "indic-mio-q8_0.gguf"
        fetch(large, *LIVE_FILES[large.name])
        making = small.with_suffix(".part")
        subprocess.run([str(program / "llama-quantize"), "--allow-requantize", str(large), str(making), "Q4_K_M"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        making.rename(small)
        large.unlink()
    print(f"Live voice ready in {folder}")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="also install the live voice")
    live = parser.parse_args().live
    destination = Settings().voice_dir
    destination.mkdir(parents=True, exist_ok=True)
    for voice, base in VOICES.items():
        for name in (f"{voice}.onnx", f"{voice}.onnx.json"):
            target = destination / name
            if target.is_file() and target.stat().st_size > 0:
                print(f"Already present: {target}")
                continue
            print(f"Downloading {name}…")
            urlretrieve(f"{base}/{name}", target)
            if not target.is_file() or target.stat().st_size == 0:
                raise RuntimeError(f"Download failed: {target}")
    for name, (url, expected) in KOKORO_FILES.items():
        fetch(destination / name, url, expected)
    if live:
        install_live_voice(destination / "mio")
    print(f"Local voices ready in {destination}")


if __name__ == "__main__":
    main()
