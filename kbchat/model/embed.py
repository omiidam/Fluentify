"""Encoders - the only "vector model" in the system, and it generates nothing.

`sentence-transformers` (all-MiniLM-L6-v2, bge-small-en) is the production
choice named in the brief: it is an encoder, not an LLM, and it would be
swapped in by `load_encoder("minilm")`. It is deliberately *optional* here:
this project ships stdlib-only and offline into an APK, and a 90 MB model
download is not something a knowledge-base chatbot should require to boot.

`HashingEncoder` is the default. It is the classic signed feature-hashing
trick over word terms and character 4-grams, L2-normalised, so cosine
similarity behaves the way it does over a real embedding space (typos and
inflections land close) while staying deterministic: the hash is blake2b, not
Python's salted `hash()`, so a vectors table built once is valid forever.
"""

import hashlib
import math

from ..text import char_ngrams, terms

DIM = 512
UNIGRAM_WEIGHT = 1.0
NGRAM_WEIGHT = 0.35


def _bucket(feature: str, dim: int) -> tuple[int, float]:
    digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
    value = int.from_bytes(digest, "big")
    return value % dim, 1.0 if (value >> 63) & 1 else -1.0


class HashingEncoder:
    """Deterministic, dependency-free, CPU-only document/query encoder."""

    name = "hashing-v1"

    def __init__(self, dim: int = DIM):
        self.dim = dim

    def embed(self, text: str) -> dict[int, float]:
        vec: dict[int, float] = {}
        for term in terms(text):
            for feature, weight in [(f"w:{term}", UNIGRAM_WEIGHT)] + [
                    (f"c:{term}:{gram}", NGRAM_WEIGHT)
                    for gram in char_ngrams(term)]:
                idx, sign = _bucket(feature, self.dim)
                vec[idx] = vec.get(idx, 0.0) + sign * weight
        norm = math.sqrt(sum(v * v for v in vec.values()))
        if not norm:
            return {}
        return {int(k): round(v / norm, 6) for k, v in vec.items() if abs(v / norm) > 1e-4}

    @staticmethod
    def cosine(a: dict, b: dict) -> float:
        """Cosine of two sparse vectors; 0.0 when either is empty."""
        if not a or not b:
            return 0.0
        if len(a) > len(b):
            a, b = b, a
        dot = sum(weight * b.get(idx, 0.0) for idx, weight in a.items())
        return max(0.0, min(1.0, dot))


class SentenceTransformerEncoder:
    """Adapter for the brief's production encoder (optional, not installed here).

    Kept as a real class rather than a comment so the swap is one argument:
    the rest of the pipeline only ever calls `.embed()` and `.cosine()`, and
    the vectors table stores whatever dimension the encoder produces.
    """

    name = "minilm"

    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        from sentence_transformers import SentenceTransformer  # noqa: PLC0415
        self.model = SentenceTransformer(model_name)
        self.dim = int(self.model.get_sentence_embedding_dimension())

    def embed(self, text: str) -> dict[int, float]:
        vector = self.model.encode([text], normalize_embeddings=True)[0]
        return {i: round(float(v), 6) for i, v in enumerate(vector)
                if abs(float(v)) > 1e-4}

    @staticmethod
    def cosine(a: dict, b: dict) -> float:
        return HashingEncoder.cosine(a, b)


ENCODERS = {"hashing": HashingEncoder, "minilm": SentenceTransformerEncoder}


def load_encoder(name: str = "hashing"):
    if name not in ENCODERS:
        raise ValueError(f"unknown encoder {name!r}; choose from {sorted(ENCODERS)}")
    return ENCODERS[name]()
