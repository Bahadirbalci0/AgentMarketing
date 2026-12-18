"""Embeddings computed on this machine, free and offline after first use.

The agent's memory ranks memories by similarity, which needs an embedding
model. Claude has no embedding endpoint, and requiring an OpenAI or AWS
account only for this made setup harder than it needs to be. This uses a
small multilingual model (about 220 MB, downloaded once, supports Turkish
and English) through fastembed, which runs on ONNX without PyTorch.
"""

from __future__ import annotations

import asyncio
import os
import threading

MODEL_NAME = os.environ.get(
    "AGENTMARKETING_EMBEDDING_MODEL",
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
)

_model = None
_lock = threading.Lock()


def _get_model():
    global _model
    with _lock:
        if _model is None:
            from fastembed import TextEmbedding

            _model = TextEmbedding(model_name=MODEL_NAME)
        return _model


def embed_sync(texts: list[str]) -> list[list[float]]:
    model = _get_model()
    vectors = []
    for v in model.embed(texts):
        norm = float((v**2).sum()) ** 0.5 or 1.0
        vectors.append((v / norm).tolist())  # unit length, so dot = cosine
    return vectors


async def embed(texts: list[str]) -> list[list[float]]:
    return await asyncio.to_thread(embed_sync, texts)
