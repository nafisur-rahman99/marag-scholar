"""Hybrid retriever: dense (MiniLM sentence embeddings, cosine) + sparse (BM25),
fused with min-max normalised scores. The same retriever is shared by the
single-agent baseline and the multi-agent system so the comparison is fair."""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

import numpy as np
from rank_bm25 import BM25Okapi

from .config import CFG

_TOKEN = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


@lru_cache(maxsize=1)
def _encoder():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(CFG["retrieval"]["embed_model"])


def embed(texts: list[str]) -> np.ndarray:
    return _encoder().encode(texts, batch_size=64, normalize_embeddings=True, show_progress_bar=False)


def load_chunks() -> list[dict]:
    with open(CFG["paths"]["chunks"], encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def build_index():
    chunks = load_chunks()
    vecs = embed([f"{c['title']}. {c['text']}" for c in chunks])
    np.savez_compressed(CFG["paths"]["index"], vecs=vecs.astype(np.float32))
    print(f"Indexed {len(chunks)} chunks, dim={vecs.shape[1]} -> {CFG['paths']['index']}")


def _minmax(x: np.ndarray) -> np.ndarray:
    lo, hi = float(x.min()), float(x.max())
    return np.zeros_like(x) if hi - lo < 1e-9 else (x - lo) / (hi - lo)


class HybridRetriever:
    def __init__(self):
        self.chunks = load_chunks()
        if not Path(CFG["paths"]["index"]).exists():
            build_index()
        self.vecs = np.load(CFG["paths"]["index"])["vecs"]
        self.bm25 = BM25Okapi([tokenize(c["title"] + " " + c["text"]) for c in self.chunks])
        self.alpha = CFG["retrieval"]["hybrid_alpha"]
        embed(["warm-up"])          # load the encoder now so it is not counted in query latency

    def search(self, query: str, k: int | None = None) -> list[dict]:
        k = k or CFG["retrieval"]["top_k"]
        dense = self.vecs @ embed([query])[0]
        sparse = np.asarray(self.bm25.get_scores(tokenize(query)))
        fused = self.alpha * _minmax(dense) + (1 - self.alpha) * _minmax(sparse)
        top = np.argsort(-fused)[:k]
        return [dict(self.chunks[i], score=round(float(fused[i]), 4)) for i in top]


if __name__ == "__main__":
    build_index()
