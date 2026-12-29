"""Explicit migration from the legacy vector index; original files are untouched."""
import argparse
import asyncio
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.document_registry import DocumentRegistry
from app.core.document_viewer import verified_revision
from app.core.pdf_processor import process_pdf
from app.core.rag_pipeline import RAGPipeline


async def rebuild(data: Path):
    registry_path = data / "documents.sqlite3"
    destination = data / "vector_store" / "pagetrace.sqlite3"
    if not registry_path.is_file():
        raise RuntimeError("No document registry; re-upload legacy PDFs manually into a fresh data directory")
    if destination.exists():
        raise RuntimeError("Destination already exists; refusing to overwrite an active index")
    registry = DocumentRegistry(registry_path)
    registry.initialize()
    docs = registry.list_documents()
    current = [doc for doc in docs if doc["current_version_id"]]
    if not current:
        raise RuntimeError("No registered original PDFs available; legacy unregistered passages require manual re-upload")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as tmp:
        root = Path(tmp)
        pipeline = RAGPipeline(root / "index")
        for doc in current:
            row = registry.get_version(doc["id"], doc["current_version_id"])
            if row is None:
                raise RuntimeError("Missing registered revision")
            raw = verified_revision(row, data / "pdfs")
            filename = row["filename"]
            if Path(filename).name != filename or filename in (".", ".."):
                raise RuntimeError("Invalid registered filename")
            original = root / filename
            original.write_bytes(raw)
            if not await process_pdf(str(original), pipeline,
                                     {"document_id": doc["id"], "version_id": doc["current_version_id"]}):
                raise RuntimeError("Rebuild failed; prior index remains untouched")
            original.unlink()
        # Atomic, exclusive publication. No overwrite if another index appeared.
        os.link(root / "index" / "pagetrace.sqlite3", destination)
        print(f"Rebuilt {len(current)} current registered documents; original index and PDFs retained.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("app/data"))
    parser.add_argument("--confirm-openai-processing", action="store_true",
                        help="Confirm all registered original PDFs are approved for OpenAI embedding")
    args = parser.parse_args()
    if not args.confirm_openai_processing:
        parser.error("Explicit confirmation is required before sending registered document text to OpenAI")
    asyncio.run(rebuild(args.data))
