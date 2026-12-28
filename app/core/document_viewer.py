"""Read and render only registered, content-verified PDF revisions.

Files are never opened from a user-supplied filesystem path. Render images
instead of embedding PDF scripting or attachments in the application origin.
"""
import hashlib
from pathlib import Path

import fitz

from app.core.uploads import MAX_PDF_BYTES


class RevisionUnavailable(Exception):
    pass


def verified_revision(row, root: Path) -> bytes:
    try:
        base = root.resolve(strict=True)
        path = Path(row["stored_path"]).resolve(strict=True)
        if not path.is_relative_to(base) or not path.is_file():
            raise RevisionUnavailable("Original outside storage root")
        if row["size_bytes"] > MAX_PDF_BYTES:
            raise RevisionUnavailable("Original exceeds size limit")
        with path.open("rb") as source:
            data = source.read(MAX_PDF_BYTES + 1)
        if len(data) != row["size_bytes"] or hashlib.sha256(data).hexdigest() != row["sha256"]:
            raise RevisionUnavailable("Content mismatch")
        return data
    except OSError as exc:
        raise RevisionUnavailable("Original unavailable") from exc


def pdf_metadata(data: bytes) -> int:
    try:
        with fitz.open(stream=data, filetype="pdf") as document:
            if document.needs_pass:
                raise RevisionUnavailable("Encrypted PDF")
            return document.page_count
    except RevisionUnavailable:
        raise
    except Exception as exc:
        raise RevisionUnavailable("Invalid PDF") from exc


def render_page(data: bytes, page: int) -> bytes:
    try:
        with fitz.open(stream=data, filetype="pdf") as document:
            if document.needs_pass:
                raise RevisionUnavailable("Encrypted PDF")
            if not 1 <= page <= document.page_count:
                raise IndexError("Page outside document")
            source = document[page - 1]
            # Bound output pixels even for abnormally large page dimensions.
            extent = max(source.rect.width, source.rect.height)
            if not extent > 0:
                raise RevisionUnavailable("Invalid page geometry")
            scale = min(2.0, 1600 / extent)
            return source.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False).tobytes("png")
    except (IndexError, RevisionUnavailable):
        raise
    except Exception as exc:
        raise RevisionUnavailable("Cannot render PDF page") from exc


def page_text(data: bytes, page: int) -> str:
    try:
        with fitz.open(stream=data, filetype="pdf") as document:
            if document.needs_pass:
                raise RevisionUnavailable("Encrypted PDF")
            if not 1 <= page <= document.page_count:
                raise IndexError("Page outside document")
            text = document[page - 1].get_text(sort=True)
            if len(text) > 200_000:
                raise RevisionUnavailable("Page text exceeds limit")
            return text
    except (IndexError, RevisionUnavailable):
        raise
    except Exception as exc:
        raise RevisionUnavailable("Cannot extract page text") from exc
