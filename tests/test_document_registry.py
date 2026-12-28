from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from app.core.document_registry import DocumentRegistry


class RegistryTests(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.registry = DocumentRegistry(self.root / "catalogue.sqlite")
        self.registry.initialize()

    def ingest(self, content, name="Guide.pdf", success=True):
        p = self.root / name
        p.write_bytes(content)
        attempt = self.registry.begin(p)
        if success:
            return self.registry.complete(attempt)
        self.registry.fail(attempt)

    def test_restart_and_revision_history(self):
        first = self.ingest(b"first")
        second = self.ingest(b"second")
        registry = DocumentRegistry(self.registry.path)
        registry.initialize()
        doc = registry.list_documents()[0]
        self.assertEqual(doc["id"], first["document_id"])
        self.assertEqual(doc["current_version_id"], second["version_id"])
        self.assertEqual(doc["version_count"], 2)
        history = registry.list_versions(doc["id"])["versions"]
        self.assertEqual([v["revision"] for v in history], [2, 1])
        self.assertEqual([v["is_current"] for v in history], [True, False])

    def test_same_content_and_reactivation(self):
        a = self.ingest(b"one")
        self.ingest(b"two")
        again = self.ingest(b"one")
        self.assertTrue(again["reused_revision"])
        self.assertEqual(a["version_id"], again["version_id"])
        self.assertEqual(self.registry.list_documents()[0]["version_count"], 2)
        self.assertEqual(self.registry.list_documents()[0]["revision"], 1)

    def test_failed_attempt_does_not_replace_current(self):
        first = self.ingest(b"one")
        self.ingest(b"bad", success=False)
        doc = self.registry.list_documents()[0]
        self.assertEqual(doc["current_version_id"], first["version_id"])
        self.assertEqual(doc["index_status"], "failed")
        self.assertEqual(doc["version_count"], 1)

    def test_pending_attempt_survives_restart(self):
        p = self.root / "Pending.pdf"
        p.write_bytes(b"data")
        self.registry.begin(p)
        doc = DocumentRegistry(self.registry.path).list_documents()[0]
        self.assertEqual(doc["index_status"], "indexing")
        self.assertIsNone(doc["current_version_id"])

    def test_same_bytes_different_names(self):
        a = self.ingest(b"same", "A.pdf")
        b = self.ingest(b"same", "B.pdf")
        self.assertNotEqual(a["document_id"], b["document_id"])
        self.assertEqual(len(self.registry.list_documents()), 2)

    def test_missing_and_no_filesystem_paths_in_response(self):
        self.assertIsNone(self.registry.list_versions("not-found"))
        doc = self.ingest(b"hi")
        self.assertNotIn("stored_path", self.registry.list_documents()[0])
        self.assertNotIn("stored_path", self.registry.list_versions(doc["document_id"])["versions"][0])

    def test_invalid_transition(self):
        p = self.root / "Guide.pdf"
        p.write_bytes(b"x")
        attempt = self.registry.begin(p)
        self.registry.complete(attempt)
        with self.assertRaises(ValueError):
            self.registry.complete(attempt)

    def test_newer_schema_rejected(self):
        with self.registry.connection() as db:
            db.execute("PRAGMA user_version = 99")
        with self.assertRaises(RuntimeError):
            self.registry.initialize()
