from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import sqlite3
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.api.documents import document_router
from app.core.document_registry import DocumentRegistry


class DocumentsAPITests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.registry = DocumentRegistry(self.root / "registry.sqlite")
        self.registry.initialize()
        self.pipeline = object()
        self.index_ok = True

        async def index_pdf(path, pipeline, provenance):
            self.last_provenance = provenance
            return self.index_ok

        app = FastAPI()
        app.include_router(document_router(
            self.registry, lambda: self.pipeline, self.root / "pdfs", index_pdf
        ))
        self.client = TestClient(app)

    def upload(self, content=b"%PDF-sample"):
        return self.client.post("/upload-pdf/", files={"file": ("Guide.pdf", content, "application/pdf")})

    def test_upload_list_and_history(self):
        a = self.upload()
        self.assertEqual(a.status_code, 200)
        b = self.upload(b"%PDF-other")
        self.assertEqual(b.json()["revision"], 2)
        docs = self.client.get("/documents/").json()["documents"]
        self.assertEqual(docs[0]["version_count"], 2)
        self.assertEqual(docs[0]["index_status"], "indexed")
        versions = self.client.get(f"/documents/{docs[0]['id']}/versions/").json()["versions"]
        self.assertEqual(len(versions), 2)
        self.assertTrue(versions[0]["is_current"])

    def test_failed_index_keeps_last_revision(self):
        first = self.upload().json()
        self.index_ok = False
        self.assertEqual(self.upload(b"%PDF-fail").status_code, 422)
        doc = self.client.get("/documents/").json()["documents"][0]
        self.assertEqual(doc["current_version_id"], first["version_id"])
        self.assertEqual(doc["index_status"], "failed")

    def test_validation_and_missing_document(self):
        self.assertEqual(self.upload(b"not a pdf").status_code, 400)
        self.assertEqual(self.client.get("/documents/").json()["documents"], [])
        self.assertEqual(self.client.get("/documents/missing/versions/").status_code, 404)

    def test_unavailable_pipeline(self):
        self.pipeline = None
        self.assertEqual(self.upload().status_code, 503)
        self.assertEqual(self.client.get("/documents/").status_code, 200)

    def test_catalogue_failure_after_index_preserves_original_and_pending_attempt(self):
        with patch.object(self.registry, "complete", side_effect=sqlite3.OperationalError("disk")):
            failed = self.upload()
        self.assertEqual(failed.status_code, 503)
        self.assertEqual(len(list((self.root / "pdfs").glob("*/*.pdf"))), 1)
        docs = self.client.get("/documents/").json()["documents"]
        self.assertEqual(docs[0]["index_status"], "indexing")
        self.assertIsNone(docs[0]["current_version_id"])
        self.assertEqual(self.upload().status_code, 200)
        self.assertEqual(self.client.get("/documents/").json()["documents"][0]["index_status"], "indexed")
