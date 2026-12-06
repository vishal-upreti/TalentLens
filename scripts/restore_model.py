"""Fetch only the two pinned model assets. No resume data is sent."""
from pathlib import Path
from tempfile import NamedTemporaryFile
import os
import sys
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from semantic import MODEL_ID, REVISION, MODEL_DIR, WEIGHTS, MODEL_SHA, TOKENIZER_SHA, checksum


def restore():
    MODEL_DIR.mkdir(exist_ok=True)
    for upstream, name, digest in [("onnx/" + WEIGHTS, WEIGHTS, MODEL_SHA), ("tokenizer.json", "tokenizer.json", TOKENIZER_SHA)]:
        target = MODEL_DIR / name
        if target.exists() and checksum(target) == digest:
            print(name, "verified")
            continue
        with NamedTemporaryFile(dir=MODEL_DIR, suffix=".part", delete=False) as handle:
            temp = Path(handle.name)
        try:
            url = f"https://huggingface.co/{MODEL_ID}/resolve/{REVISION}/{upstream}"
            print("Downloading", name, flush=True)
            with urllib.request.urlopen(url, timeout=90) as src, temp.open("wb") as out:
                while block := src.read(65536):
                    out.write(block)
            if checksum(temp) != digest:
                raise ValueError("Download checksum mismatch: " + name)
            os.replace(temp, target)
        finally:
            temp.unlink(missing_ok=True)


if __name__ == "__main__":
    restore()
