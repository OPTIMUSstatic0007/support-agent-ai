"""Hybrid search over one pack: by meaning (Chroma) and by exact words (SQLite FTS5)."""

import re
import sqlite3
import threading
from dataclasses import dataclass
from pathlib import Path

import chromadb
from chromadb.config import Settings as ChromaSettings

from app.llm.base import LLM
from app.packs import Document, Pack
from app.rag.chunk import Chunk, split_document

RRF_K = 60
CANDIDATES = 12
STOPWORDS = set(
    "a an and are at be can do does for from how i in is it me my of on or the to we what when where which with you your "
    "hai hain ka ke ki kya ko mein me se aur kitna kitne".split()
)
_clients: dict[str, "chromadb.ClientAPI"] = {}
_clients_lock = threading.Lock()


def _client(path: Path):
    key = str(path.resolve())
    with _clients_lock:
        if key not in _clients:
            path.mkdir(parents=True, exist_ok=True)
            _clients[key] = chromadb.PersistentClient(path=key, settings=ChromaSettings(anonymized_telemetry=False))
        return _clients[key]


@dataclass(frozen=True)
class Hit:
    chunk: Chunk
    score: float
    similarity: float


class PackIndex:
    def __init__(self, pack: Pack, llm: LLM, data_dir: Path):
        self.pack = pack
        self.llm = llm
        self.chunks: dict[str, Chunk] = {}
        self._lock = threading.Lock()
        model = re.sub(r"[^a-zA-Z0-9]+", "-", llm.embed_name).strip("-")
        self._collection = _client(data_dir / "index").get_or_create_collection(
            f"{pack.id}--{model}", metadata={"hnsw:space": "cosine"}, embedding_function=None
        )
        self._words = sqlite3.connect(":memory:", check_same_thread=False)
        self._words.execute("CREATE VIRTUAL TABLE words USING fts5(id UNINDEXED, body)")

    def build(self, extra: list[Document] = ()) -> int:
        """Bring the index in line with the documents. Returns how many chunks had to be embedded."""
        chunks = {c.id: c for doc in [*self.pack.documents, *extra] for c in split_document(doc)}
        with self._lock:
            stored = set(self._collection.get(include=[])["ids"])
            new = [c for c in chunks.values() if c.id not in stored]
            for start in range(0, len(new), 32):
                batch = new[start : start + 32]
                self._collection.add(
                    ids=[c.id for c in batch], embeddings=self.llm.embed([c.indexed_text for c in batch])
                )
            gone = list(stored - set(chunks))
            if gone:
                self._collection.delete(ids=gone)
            self._words.execute("DELETE FROM words")
            self._words.executemany("INSERT INTO words VALUES (?, ?)", [(c.id, c.indexed_text) for c in chunks.values()])
            self.chunks = chunks
        return len(new)

    def search(self, query: str, k: int = 8) -> list[Hit]:
        words = [w for w in re.findall(r"\w+", query.lower()) if w not in STOPWORDS]
        if not self.chunks or not re.search(r"\w", query):
            return []
        vector = self.llm.embed([query])[0]
        with self._lock:
            found = self._collection.query(
                query_embeddings=[vector], n_results=min(CANDIDATES, len(self.chunks)), include=["distances"]
            )
            by_words = []
            if words:
                match = " OR ".join(f'"{w}"' for w in words)
                by_words = [
                    row[0]
                    for row in self._words.execute(
                        "SELECT id FROM words WHERE words MATCH ? ORDER BY rank LIMIT ?", (match, CANDIDATES)
                    )
                ]
        similarity = {i: 1 - d for i, d in zip(found["ids"][0], found["distances"][0])}
        scores: dict[str, float] = {}
        for ranking in (list(similarity), by_words):
            for rank, chunk_id in enumerate(ranking):
                scores[chunk_id] = scores.get(chunk_id, 0) + 1 / (RRF_K + rank + 1)
        best = sorted(scores, key=scores.get, reverse=True)[:k]
        return [Hit(self.chunks[i], scores[i], similarity.get(i, 0.0)) for i in best if i in self.chunks]
