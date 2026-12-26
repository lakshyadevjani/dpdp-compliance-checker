"""Pinned MiniLM sentence-transformer inference using CPU-only ONNX Runtime."""
import hashlib
import os
from pathlib import Path
import urllib.request

import numpy as np

REPOSITORY = "sentence-transformers/all-MiniLM-L6-v2"
REVISION = "321b1453a093b6ed637ddb765600dbdd288610c8"
MODEL_PATH = "onnx/model_quint8_avx2.onnx"
MODEL_SHA256 = "b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21"
TOKENIZER_PATH = "tokenizer.json"
MAX_TOKENS = 256
BATCH_SIZE = 8


def get_model_dir():
    return Path(os.getenv("DPDP_MODEL_DIR", str(Path.home() / ".cache" / "dpdp" / REVISION)))


def download_assets(directory=None):
    """Explicit build/setup step; inference itself makes no network requests."""
    directory = Path(directory or get_model_dir())
    directory.mkdir(parents=True, exist_ok=True)
    for source, name, expected in [
        (MODEL_PATH, "model.onnx", MODEL_SHA256),
        (TOKENIZER_PATH, "tokenizer.json", None),
    ]:
        target = directory / name
        if target.is_file() and (not expected or hashlib.sha256(target.read_bytes()).hexdigest() == expected):
            continue
        tmp = directory / (name + ".part")
        try:
            url = f"https://huggingface.co/{REPOSITORY}/resolve/{REVISION}/{source}"
            with urllib.request.urlopen(url, timeout=60) as remote, tmp.open("wb") as output:
                total = 0
                while chunk := remote.read(128 * 1024):
                    total += len(chunk)
                    if total > 100 * 1024 * 1024:
                        raise ValueError("Unexpected model asset size.")
                    output.write(chunk)
            if expected and hashlib.sha256(tmp.read_bytes()).hexdigest() != expected:
                raise ValueError("Model asset checksum mismatch.")
            tmp.replace(target)
        finally:
            tmp.unlink(missing_ok=True)
    return directory


class MiniLM:
    def __init__(self, directory=None):
        import onnxruntime as ort
        from tokenizers import Tokenizer
        directory = Path(directory or get_model_dir())
        model = directory / "model.onnx"
        if not model.is_file() or not (directory / "tokenizer.json").is_file():
            raise RuntimeError("Model assets not installed; run python -m services.semantic_model.")
        if hashlib.sha256(model.read_bytes()).hexdigest() != MODEL_SHA256:
            raise RuntimeError("Model integrity verification failed.")
        self.tokenizer = Tokenizer.from_file(str(directory / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=MAX_TOKENS)
        self.tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")
        config = ort.SessionOptions()
        config.intra_op_num_threads = 1
        config.inter_op_num_threads = 1
        config.enable_cpu_mem_arena = False
        config.enable_mem_pattern = False
        self.session = ort.InferenceSession(str(model), sess_options=config, providers=["CPUExecutionProvider"])
        self.names = {item.name for item in self.session.get_inputs()}
        self.output = "last_hidden_state"

    def encode(self, texts):
        vectors = []
        for offset in range(0, len(texts), BATCH_SIZE):
            batch = self.tokenizer.encode_batch(texts[offset:offset+BATCH_SIZE])
            inputs = {
                "input_ids": np.array([item.ids for item in batch], dtype=np.int64),
                "attention_mask": np.array([item.attention_mask for item in batch], dtype=np.int64),
                "token_type_ids": np.array([item.type_ids for item in batch], dtype=np.int64),
            }
            hidden = self.session.run([self.output], {k:v for k,v in inputs.items() if k in self.names})[0]
            mask = inputs["attention_mask"][...,None]
            pooled = (hidden * mask).sum(axis=1) / np.maximum(mask.sum(axis=1), 1)
            vectors.append((pooled / np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-12)).astype(np.float32))
        return np.concatenate(vectors, axis=0)


if __name__ == "__main__":
    download_assets()
    print("Pinned MiniLM assets ready.")
