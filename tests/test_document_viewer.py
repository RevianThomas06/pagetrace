from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase

import fitz
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.documents import document_router
from app.core.document_registry import DocumentRegistry
from app.core.evidence import evidence
from app.core.retrieval import DocumentIndex
from app.models.chat import ChatResponse
from test_retrieval import MemoryStore


def pdf(text):
    with fitz.open() as doc:
        doc.new_page().insert_text((50, 50), text)
        doc.new_page()
        doc.new_page().insert_text((50, 50), "Third page")
        return doc.tobytes()


class Pipeline:
    def __init__(self):
        self.store = MemoryStore()
        self.index = DocumentIndex(self.store, SimpleNamespace(split_text=lambda text: [text]))

    async def add_documents(self, pages):
        self.index.replace(pages)


class ViewerTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.registry = DocumentRegistry(self.root / "registry.sqlite")
        self.registry.initialize()
        self.pipeline = Pipeline()
        app = FastAPI()
        app.include_router(document_router(self.registry, lambda: self.pipeline, self.root / "pdfs"))
        self.client = TestClient(app)
        self.first_bytes = pdf("Original interval: 30 days")
        self.new_bytes = pdf("Revised interval: 60 days")
        self.first = self.upload(self.first_bytes)

    def upload(self, data, name="Guide.pdf"):
        r = self.client.post("/upload-pdf/", files={"file": (name, data, "application/pdf")})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    @staticmethod
    def route(revision):
        return f"/documents/{revision['document_id']}/versions/{revision['version_id']}/"

    def test_exact_revision_metadata_and_binary_original(self):
        second = self.upload(self.new_bytes)
        for revision, data, number in ((self.first, self.first_bytes, 1), (second, self.new_bytes, 2)):
            root = self.route(revision)
            meta = self.client.get(root).json()
            self.assertEqual(meta["revision"], number)
            self.assertEqual(meta["page_count"], 3)
            self.assertNotIn("stored_path", meta)
            original = self.client.get(root + "file/")
            self.assertEqual(original.content, data)
            self.assertIn("attachment", original.headers["content-disposition"])

    def test_png_pages_include_blank_and_original_page_number(self):
        root = self.route(self.first)
        for page in (1, 2, 3):
            result = self.client.get(root + f"pages/{page}/")
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.headers["content-type"], "image/png")
            self.assertTrue(result.content.startswith(b"\x89PNG"))
            self.assertEqual(result.headers["cache-control"], "no-store")
        for page in (0, 4, -1):
            self.assertEqual(self.client.get(root + f"pages/{page}/").status_code, 404)

    def test_accessible_text_is_revision_specific(self):
        second = self.upload(self.new_bytes)
        for revision, expected in ((self.first, "30 days"), (second, "60 days")):
            route = self.route(revision)
            self.assertIn(expected, self.client.get(route + "pages/1/text/").json()["text"])
            self.assertEqual(self.client.get(route + "pages/2/text/").json()["text"], "")
            self.assertEqual(self.client.get(route + "pages/4/text/").status_code, 404)

    def test_version_aware_evidence_includes_exact_id_and_survives_replacement(self):
        before = evidence(self.pipeline.index.search("interval"))
        self.assertEqual(before[0]["version_id"], self.first["version_id"])
        self.assertEqual(before[0]["document_id"], self.first["document_id"])
        self.assertEqual([source["page_number"] for source in before], [1, 3])
        second = self.upload(self.new_bytes)
        after = evidence(self.pipeline.index.search("interval"))
        self.assertTrue(all(s["version_id"] == second["version_id"] for s in after))
        self.assertNotEqual(before[1]["evidence_id"], after[1]["evidence_id"])
        # Pydantic serialization must retain metadata sent to the client.
        serialized = ChatResponse(response="Answer [1]", sources=before).model_dump()
        self.assertEqual(serialized["sources"][0]["version_id"], self.first["version_id"])
        self.assertEqual(self.client.get(self.route(self.first) + "file/").content, self.first_bytes)

    def test_reactivation_reuses_registered_version_and_passage_ids(self):
        initial_ids = [s["evidence_id"] for s in evidence(self.pipeline.index.search("x"))]
        self.upload(self.new_bytes)
        again = self.upload(self.first_bytes)
        self.assertEqual(again["version_id"], self.first["version_id"])
        self.assertEqual([s["evidence_id"] for s in evidence(self.pipeline.index.search("x"))], initial_ids)

    def test_reject_mismatched_document(self):
        other = self.upload(self.new_bytes, "Other.pdf")
        wrong = {**self.first, "document_id": other["document_id"]}
        self.assertEqual(self.client.get(self.route(wrong)).status_code, 404)

    def test_tampered_and_missing_original_are_not_substituted(self):
        record = self.registry.get_version(self.first["document_id"], self.first["version_id"])
        path = Path(record["stored_path"])
        path.write_bytes(self.new_bytes)
        self.assertEqual(self.client.get(self.route(self.first)).status_code, 409)
        path.unlink()
        self.assertEqual(self.client.get(self.route(self.first) + "file/").status_code, 409)

    def test_storage_path_outside_root_rejected(self):
        outside = self.root / "external.pdf"
        outside.write_bytes(self.first_bytes)
        with self.registry.connection() as db:
            db.execute("UPDATE versions SET stored_path=? WHERE id=?",
                       (str(outside), self.first["version_id"]))
        self.assertEqual(self.client.get(self.route(self.first)).status_code, 409)

    def test_legacy_index_sources_have_no_invented_version(self):
        hit = SimpleNamespace(metadata={"source": "Old.pdf", "page_number": 1}, page_content="old")
        self.assertNotIn("version_id", evidence([hit])[0])
