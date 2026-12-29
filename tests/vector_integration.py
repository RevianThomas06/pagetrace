"""Exercise actual persisted SQLite vector store with local deterministic embeddings.

No OpenAI requests are made; this verifies the production vector-store adapter,
replacement behaviour and provenance serialization, not semantic relevance.
"""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.vector_store import SQLiteVectorStore
from app.core.evidence import evidence
from app.core.retrieval import DocumentIndex


class TestEmbeddings:
    def embed_query(self, text):
        lower = text.lower()
        return [1.0, float("interval" in lower), float("30" in lower), float("60" in lower)]

    def embed_documents(self, texts):
        return [self.embed_query(text) for text in texts]


def main():
    with TemporaryDirectory() as tmp:
        store = SQLiteVectorStore(Path(tmp) / "vector.sqlite", TestEmbeddings(), "fixture")
        splitter = SimpleNamespace(split_text=lambda text: [text])
        index = DocumentIndex(store, splitter)
        def page(text, version):
            return [{"source": "Guide.pdf", "page_number": 1, "text": text,
                     "document_id": "fixture-doc", "version_id": version}]
        index.replace(page("Inspection interval: 30 days", "v1"))
        first = evidence(index.search("inspection interval"))
        assert len(first) == 1 and first[0]["version_id"] == "v1"
        index.replace(page("Inspection interval: 60 days", "v2"))
        current = evidence(index.search("inspection interval"))
        assert len(current) == 1 and current[0]["version_id"] == "v2"
        assert current[0]["evidence_id"] != first[0]["evidence_id"]
        reopened = SQLiteVectorStore(Path(tmp) / "vector.sqlite", TestEmbeddings(), "fixture")
        restored = evidence(DocumentIndex(reopened, splitter).search("inspection interval"))
        assert restored == current
        print("PASS: actual SQLite vector persistence, replacement and version-aware retrieval (local embeddings)")


if __name__ == "__main__":
    main()
