"""Compatibility upload route and local catalogue API."""
import asyncio
import logging
import sqlite3
from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import Response
from pathlib import Path
from urllib.parse import quote
from app.core.document_viewer import RevisionUnavailable, verified_revision, pdf_metadata, render_page, page_text
from app.core.document_registry import DocumentRegistry
from app.core.pdf_processor import process_pdf
from app.core.uploads import staged_pdf, InvalidPDF, TooLarge

logger = logging.getLogger(__name__)


def document_router(registry: DocumentRegistry, get_pipeline, upload_root=None, index_pdf=process_pdf):
    router = APIRouter()
    # The existing vector store is single-process. Serialize registration and
    # index updates so two uploads cannot reverse the current revision pointer.
    upload_lock = asyncio.Lock()

    @router.get("/documents/")
    async def list_documents():
        return {"documents": await asyncio.to_thread(registry.list_documents)}

    @router.get("/documents/{document_id}/versions/")
    async def list_versions(document_id: str):
        result = await asyncio.to_thread(registry.list_versions, document_id)
        if result is None:
            raise HTTPException(404, "Document not found.")
        return result

    def revision_bytes(document_id: str, version_id: str):
        row = registry.get_version(document_id, version_id)
        if row is None:
            raise HTTPException(404, "Document revision not found.")
        try:
            return row, verified_revision(row, Path(upload_root or "app/data/pdfs"))
        except RevisionUnavailable as exc:
            raise HTTPException(409, "The original PDF is missing or no longer matches this revision.") from exc

    @router.get("/documents/{document_id}/versions/{version_id}/")
    async def revision_detail(document_id: str, version_id: str):
        row, data = await asyncio.to_thread(revision_bytes, document_id, version_id)
        try:
            page_count = await asyncio.to_thread(pdf_metadata, data)
        except RevisionUnavailable as exc:
            raise HTTPException(422, "This PDF cannot be opened.") from exc
        return {"document_id": document_id, "version_id": version_id,
                "filename": row["filename"], "revision": row["revision"],
                "page_count": page_count, "size_bytes": row["size_bytes"]}

    @router.get("/documents/{document_id}/versions/{version_id}/pages/{page}/")
    async def revision_page(document_id: str, version_id: str, page: int):
        _, data = await asyncio.to_thread(revision_bytes, document_id, version_id)
        try:
            png = await asyncio.to_thread(render_page, data, page)
        except IndexError as exc:
            raise HTTPException(404, "Page not found.") from exc
        except RevisionUnavailable as exc:
            raise HTTPException(422, "This PDF page cannot be rendered.") from exc
        return Response(png, media_type="image/png", headers={
            "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
        })

    @router.get("/documents/{document_id}/versions/{version_id}/pages/{page}/text/")
    async def revision_page_text(document_id: str, version_id: str, page: int):
        _, data = await asyncio.to_thread(revision_bytes, document_id, version_id)
        try:
            text = await asyncio.to_thread(page_text, data, page)
        except IndexError as exc:
            raise HTTPException(404, "Page not found.") from exc
        except RevisionUnavailable as exc:
            raise HTTPException(422, "Page text unavailable.") from exc
        return {"text": text}

    @router.get("/documents/{document_id}/versions/{version_id}/file/")
    async def revision_file(document_id: str, version_id: str):
        row, data = await asyncio.to_thread(revision_bytes, document_id, version_id)
        return Response(data, media_type="application/pdf", headers={
            "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
            "Content-Disposition": "attachment; filename*=UTF-8''" + quote(row["filename"], safe=""),
        })

    @router.post("/upload-pdf/")
    async def upload_pdf(file: UploadFile = File(...)):
        bookkeeping_failed = False
        try:
            pipeline = get_pipeline()
            if pipeline is None:
                raise HTTPException(503, "Indexing service is unavailable.")
            options = {"root": upload_root} if upload_root is not None else {}
            async with staged_pdf(file, **options) as path:
                async with upload_lock:
                    attempt = await asyncio.to_thread(registry.begin, path)
                    try:
                        provenance = await asyncio.to_thread(registry.attempt_identity, attempt)
                        if not await index_pdf(str(path), pipeline, provenance):
                            raise HTTPException(422, "Could not index the PDF. Check the text and indexing service.")
                    except Exception:
                        await asyncio.to_thread(registry.fail, attempt)
                        raise
                    try:
                        result = await asyncio.to_thread(registry.complete, attempt)
                    except (sqlite3.Error, OSError):
                        # Index already changed. Keep the original and pending
                        # attempt for explicit recovery rather than deleting it.
                        logger.exception("Index updated, catalogue finalization failed")
                        bookkeeping_failed = True
            if bookkeeping_failed:
                raise HTTPException(503, "Index updated but document catalogue needs recovery. Retry this PDF.")
            return {"message": f"PDF '{file.filename}' uploaded and processed successfully", **result}
        except TooLarge as exc:
            raise HTTPException(413, str(exc)) from exc
        except InvalidPDF as exc:
            raise HTTPException(400, str(exc)) from exc
        except (sqlite3.Error, OSError) as exc:
            logger.exception("Document storage unavailable")
            raise HTTPException(503, "Document storage is unavailable.") from exc
        finally:
            await file.close()

    return router
