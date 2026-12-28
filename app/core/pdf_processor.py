import os
import fitz  # PyMuPDF
import logging
from typing import List, Dict, Any, Optional
import asyncio

logger = logging.getLogger(__name__)

async def extract_text_from_pdf(file_path: str) -> List[Dict[str, Any]]:
    """
    Extract text from a PDF file using PyMuPDF
    
    Args:
        file_path: Path to the PDF file
        
    Returns:
        List of dictionaries containing page number and text
    """
    try:
        logger.info(f"Extracting text from PDF: {file_path}")
        document = fitz.open(file_path)
        
        pages = []
        for page_num, page in enumerate(document):
            text = page.get_text()
            if text.strip():  # Only add non-empty pages
                pages.append({
                    "page_number": page_num + 1,
                    "text": text,
                    "source": os.path.basename(file_path)
                })
        
        document.close()
        logger.info(f"Successfully extracted text from {len(pages)} pages in {file_path}")
        return pages
    except Exception as e:
        logger.error(f"Error extracting text from PDF {file_path}: {str(e)}")
        raise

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
            logger.warning(f"No text extracted from PDF: {file_path}")
            return False
        
        # Provenance must come from the registered upload, never from the model
        # or a later filename lookup.
        if provenance:
            pages = [dict(page, document_id=provenance["document_id"],
                          version_id=provenance["version_id"]) for page in pages]
        await rag_pipeline.add_documents(pages)
        
        logger.info(f"Successfully processed PDF: {file_path}")
        return True
    except Exception as e:
        logger.error(f"Error processing PDF {file_path}: {str(e)}")
        return False 