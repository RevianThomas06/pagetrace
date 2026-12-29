"""Persistent, exact cosine retrieval with atomic document replacement.

Only normalized float32 vectors and JSON metadata are stored; no pickle,
external vector service, or executable deserialization is involved.
"""
from contextlib import closing
from dataclasses import dataclass
import heapq
import json
import math
from pathlib import Path
import sqlite3
import struct
from threading import Lock
from typing import Protocol

import numpy as np
from app.core.private_storage import private_database


class Embeddings(Protocol):
    def embed_query(self, text: str): ...
    def embed_documents(self, texts: list[str]): ...


@dataclass(frozen=True)
class Passage:
    page_content: str
    metadata: dict


class SQLiteVectorStore:
    def __init__(self, path, embedding_function: Embeddings, model: str):
        self.path = Path(path)
        private_database(self.path)
        self.embeddings = embedding_function
        self.lock = Lock()
        with closing(self.connection()) as db, db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS passages (
              id TEXT PRIMARY KEY, source TEXT NOT NULL, text TEXT NOT NULL,
              metadata TEXT NOT NULL, vector BLOB NOT NULL
            );
            CREATE INDEX IF NOT EXISTS passages_source ON passages(source);
            """)
            db.execute("INSERT OR IGNORE INTO settings VALUES ('model', ?)", (model,))
            if db.execute("SELECT value FROM settings WHERE key='model'").fetchone()[0] != model:
                raise ValueError("Embedding model changed; rebuild the search index before use.")

    def connection(self):
        return sqlite3.connect(self.path, timeout=15)

    @staticmethod
    def normalized(values):
        vector = tuple(float(x) for x in values)
        if not 1 <= len(vector) <= 4096 or not all(math.isfinite(x) for x in vector):
            raise ValueError("Invalid embedding vector")
        magnitude = math.hypot(*vector)
        if not magnitude or not math.isfinite(magnitude):
            raise ValueError("Invalid embedding magnitude")
        return tuple(x / magnitude for x in vector)

    def replace_document(self, source, chunks):
        """Embed new passages before the transaction; rollback on any failure."""
        with self.lock, closing(self.connection()) as db:
            old = set(row[0] for row in db.execute("SELECT id FROM passages WHERE source=?", (source,)))
            added = [key for key in chunks if key not in old]
            stale = old.difference(chunks)
            rows = []
            dimensions = db.execute("SELECT value FROM settings WHERE key='dimensions'").fetchone()
            dimension = int(dimensions[0]) if dimensions else None
            # Keep upstream batch sizes bounded.
            for offset in range(0, len(added), 64):
                ids = added[offset:offset+64]
                vectors = self.embeddings.embed_documents([chunks[key][0] for key in ids])
                if len(vectors) != len(ids):
                    raise ValueError("Embedding response count did not match the request")
                for key, vector in zip(ids, vectors):
                    normalized = self.normalized(vector)
                    if dimension is None:
                        dimension = len(normalized)
                    if len(normalized) != dimension:
                        raise ValueError("Embedding dimensions changed; rebuild the index")
                    text, metadata = chunks[key]
                    rows.append((key, source, text, json.dumps(metadata, allow_nan=False),
                                 struct.pack(f"<{dimension}f", *normalized)))
            with db:
                db.execute("BEGIN IMMEDIATE")
                if dimension is not None:
                    db.execute("INSERT OR IGNORE INTO settings VALUES ('dimensions', ?)", (str(dimension),))
                    if int(db.execute("SELECT value FROM settings WHERE key='dimensions'").fetchone()[0]) != dimension:
                        raise ValueError("Embedding dimensions changed")
                db.executemany("INSERT INTO passages VALUES (?, ?, ?, ?, ?)", rows)
                db.executemany("DELETE FROM passages WHERE id=? AND source=?", ((key, source) for key in stale))
        return len(chunks)

    def count(self):
        with closing(self.connection()) as db:
            return db.execute("SELECT COUNT(*) FROM passages").fetchone()[0]

    def similarity_search(self, question, k=6):
        if k < 1:
            raise ValueError("k must be positive")
        with closing(self.connection()) as db, db:
            # Hold a consistent read snapshot through ranking and metadata lookup.
            db.execute("BEGIN")
            dimension = db.execute("SELECT value FROM settings WHERE key='dimensions'").fetchone()
            if dimension is None or not db.execute("SELECT 1 FROM passages LIMIT 1").fetchone():
                return []
            size = int(dimension[0])
            query = self.normalized(self.embeddings.embed_query(question))
            if len(query) != size:
                raise ValueError("Query embedding dimensions differ from the index")
            query_array = np.asarray(query, dtype=np.float32)
            cursor = db.execute("SELECT id,vector FROM passages")
            # Bounded vector batches avoid a collection-sized memory allocation.
            def ranked():
                while rows := cursor.fetchmany(128):
                    matrix = np.frombuffer(b"".join(blob for _, blob in rows), dtype="<f4").reshape(len(rows), size)
                    scores = np.einsum("ij,j->i", matrix, query_array)
                    for (key, _), score in zip(rows, scores):
                        yield (-float(score), key)
            keys = [key for _, key in heapq.nsmallest(k, ranked())]
            result = []
            for key in keys:
                text, meta = db.execute("SELECT text, metadata FROM passages WHERE id=?", (key,)).fetchone()
                result.append(Passage(text, json.loads(meta)))
            return result
