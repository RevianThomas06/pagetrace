"""Compatibility upload route and local catalogue API."""
import asyncio
import logging
import sqlite3
from fastapi import APIRouter, File, HTTPException, UploadFile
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
                        if not await index_pdf(str(path), pipeline):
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
