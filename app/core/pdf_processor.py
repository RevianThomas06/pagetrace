import os
import fitz  # PyMuPDF
import logging
from typing import List, Dict, Any, Optional
import asyncio

logger = logging.getLogger(__name__)

MAX_PAGES = 500
MAX_EXTRACTED_CHARS = 2_000_000


def _extract(file_path: str) -> List[Dict[str, Any]]:
    pages = []
    characters = 0
    with fitz.open(file_path) as document:
        if document.needs_pass or document.page_count > MAX_PAGES:
            raise ValueError("Encrypted or oversized PDF")
        for page_num, page in enumerate(document):
            text = page.get_text()
            characters += len(text)
            if characters > MAX_EXTRACTED_CHARS:
                raise ValueError("Extracted text exceeds the indexing limit")
            if text.strip():
                pages.append({"page_number": page_num + 1, "text": text,
                              "source": os.path.basename(file_path)})
    return pages


async def extract_text_from_pdf(file_path: str) -> List[Dict[str, Any]]:
    return await asyncio.to_thread(_extract, file_path)


async def process_pdf(file_path: str, rag_pipeline, provenance=None) -> bool:
    """
    Process a PDF file and add it to the RAG pipeline
    
    Args:
        file_path: Path to the PDF file
        rag_pipeline: RAG pipeline instance
        
    Returns:
        True if successful, False otherwise
    """
    try:
        # Extract text from PDF
        pages = await extract_text_from_pdf(file_path)
        
        if not pages:
            logger.warning("No text extracted from PDF")
            return False
        
        # Provenance must come from the registered upload, never from the model
        # or a later filename lookup.
        if provenance:
            pages = [dict(page, document_id=provenance["document_id"],
                          version_id=provenance["version_id"]) for page in pages]
        await rag_pipeline.add_documents(pages)
        
        logger.info("PDF indexed successfully")
        return True
    except Exception as e:
        logger.error("PDF processing failed (%s)", type(e).__name__)
        return False 