import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock

from app.core.vector_store import SQLiteVectorStore
from app.core.retrieval import DocumentIndex


class Deterministic:
    def embed_query(self, text):
        return [1, 1 if "new" in text else 0, 1 if "old" in text else 0]

    def embed_documents(self, texts):
        return [self.embed_query(text) for text in texts]


class SQLiteVectorTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "vector.sqlite"
        self.embeddings = Deterministic()
        self.store = SQLiteVectorStore(self.path, self.embeddings, "test")
        self.index = DocumentIndex(self.store, SimpleNamespace(split_text=lambda text: [text]))

    def replace(self, text, name="Guide.pdf", version="first"):
        return self.index.replace([{"source": name, "page_number": 1, "text": text,
                                    "document_id": "doc", "version_id": version}])

    def test_empty_does_not_call_provider(self):
        self.embeddings.embed_query = Mock(side_effect=AssertionError)
        self.assertEqual(self.index.search("question"), [])

    def test_replacement_persistence_and_model_guard(self):
        self.replace("old interval")
        self.replace("other", "Other.pdf")
        self.replace("new interval", version="second")
        self.assertEqual(self.store.count(), 2)
        reopened = SQLiteVectorStore(self.path, Deterministic(), "test")
        first = reopened.similarity_search("new", k=1)[0]
        self.assertEqual(first.page_content, "new interval")
        self.assertEqual(first.metadata["version_id"], "second")
        with self.assertRaises(ValueError):
            SQLiteVectorStore(self.path, Deterministic(), "different-model")

    def test_failure_keeps_original_and_rejects_bad_vectors(self):
        self.replace("old interval")
        for result in ([[1, 2]], [[float("nan"), 1, 1]], [[0, 0, 0]], []):
            self.embeddings.embed_documents = Mock(return_value=result)
            with self.assertRaises(ValueError):
                self.replace("new interval", version="second")
            self.assertEqual(self.index.search("old")[0].page_content, "old interval")
        self.assertEqual(self.store.count(), 1)

    def test_repeat_does_not_call_embedding(self):
        self.replace("old interval")
        self.embeddings.embed_documents = Mock(side_effect=AssertionError)
        self.replace("old interval")
        self.assertEqual(self.store.count(), 1)
