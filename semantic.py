"""Run the real quantized MiniLM sentence transformer locally on the CPU."""
from functools import lru_cache
import hashlib
from pathlib import Path
import numpy as np

MODEL_ID = "sentence-transformers/all-MiniLM-L6-v2"
REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
MODEL_DIR = Path(__file__).resolve().parent / "model"
WEIGHTS = "model_quint8_avx2.onnx"
MODEL_SHA = "b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21"
TOKENIZER_SHA = "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037"


class ModelUnavailable(RuntimeError):
    pass


def checksum(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


@lru_cache(maxsize=1)
def load_model():
    try:
        import onnxruntime as ort
        from tokenizers import Tokenizer

        weights, vocab = MODEL_DIR / WEIGHTS, MODEL_DIR / "tokenizer.json"
        if checksum(weights) != MODEL_SHA or checksum(vocab) != TOKENIZER_SHA:
            raise ValueError("Unexpected model checksum")
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        session = ort.InferenceSession(str(weights), sess_options=options, providers=["CPUExecutionProvider"])
        tokenizer = Tokenizer.from_file(str(vocab))
        tokenizer.enable_truncation(max_length=256)
        tokenizer.enable_padding(length=256, pad_id=0, pad_token="[PAD]")
        return tokenizer, session
    except Exception as exc:
        raise ModelUnavailable("Local SBERT is unavailable. Run scripts/restore_model.py and manage.py model-check.") from exc


def embedding(text):
    tokenizer, session = load_model()
    first = tokenizer.encode(text)
    chunks = [first, *first.overflowing]
    totals, count = None, 0
    names = {item.name for item in session.get_inputs()}
    for offset in range(0, len(chunks), 4):
        batch = chunks[offset:offset + 4]
        mask = np.asarray([c.attention_mask for c in batch], dtype=np.int64)
        inputs = {
            "input_ids": np.asarray([c.ids for c in batch], dtype=np.int64),
            "attention_mask": mask,
            "token_type_ids": np.asarray([c.type_ids for c in batch], dtype=np.int64),
        }
        encoded = session.run(None, {k:v for k,v in inputs.items() if k in names})[0]
        pooled = (encoded * mask[:, :, None]).sum(axis=(0, 1))
        totals = pooled if totals is None else totals + pooled
        count += int(mask.sum())
    mean = totals / max(count, 1)
    return mean / max(np.linalg.norm(mean), 1e-12)


@lru_cache(maxsize=32)
def job_embedding(evidence):
    return embedding(evidence)


def semantic_similarity(role, resume):
    return float(np.clip(np.dot(job_embedding(role), embedding(resume)), 0, 1))
