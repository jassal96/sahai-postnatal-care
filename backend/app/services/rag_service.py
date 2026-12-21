"""Local TF-IDF retrieval over WHO postnatal guideline chunks."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.config import get_settings


class RagIndex:
    def __init__(self, path: Path):
        self.path = path
        self.chunks: list[dict] = []
        self.vectorizer: TfidfVectorizer | None = None
        self.matrix = None
        self.load()

    def load(self) -> None:
        if not self.path.exists():
            self.chunks = []
            return
        self.chunks = json.loads(self.path.read_text(encoding="utf-8"))
        texts = [f"{c.get('section','')} {c.get('text','')}" for c in self.chunks]
        self.vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
        self.matrix = self.vectorizer.fit_transform(texts)

    @property
    def ready(self) -> bool:
        return bool(self.chunks) and self.matrix is not None

    def retrieve(self, query: str, k: int = 4) -> list[dict]:
        if not self.ready or not query.strip():
            return self.chunks[:k]
        q = self.vectorizer.transform([query])
        scores = cosine_similarity(q, self.matrix)[0]
        idx = np.argsort(scores)[::-1][:k]
        out = []
        for i in idx:
            if scores[i] <= 0:
                continue
            c = dict(self.chunks[i])
            c["score"] = float(scores[i])
            out.append(c)
        if not out:
            return self.chunks[:k]
        return out


_index: RagIndex | None = None


def get_rag() -> RagIndex:
    global _index
    if _index is None or not _index.ready:
        _index = RagIndex(get_settings().resolved_who_chunks)
    return _index
