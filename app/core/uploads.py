"""Stage each PDF in a private directory, retaining only successfully indexed files."""
from contextlib import asynccontextmanager
from pathlib import Path
from tempfile import mkdtemp
from shutil import rmtree

MAX_PDF_BYTES = 20 * 1024 * 1024


class InvalidPDF(ValueError):
    pass


class TooLarge(InvalidPDF):
    pass


@asynccontextmanager
async def staged_pdf(upload, root=Path("app/data/pdfs"), limit=MAX_PDF_BYTES):
    name = upload.filename or ""
    if (not name.lower().endswith(".pdf") or len(name.encode()) > 240
            or any(ch in name for ch in ("/", "\\", ":"))
            or any(ord(ch) < 32 for ch in name)):
        raise InvalidPDF("Choose a PDF with a valid filename.")

    root.mkdir(parents=True, mode=0o700, exist_ok=True)
    folder = Path(mkdtemp(dir=root))
    path = folder / name
    keep = False
    try:
        size = 0
        with path.open("xb") as output:
            while chunk := await upload.read(64 * 1024):
                size += len(chunk)
                if size > limit:
                    raise TooLarge("This PDF exceeds the size limit.")
                output.write(chunk)
        with path.open("rb") as source:
            if not source.read(5) == b"%PDF-":
                raise InvalidPDF("This file does not have a PDF header.")
        yield path
        keep = True
    finally:
        if not keep:
            rmtree(folder, ignore_errors=True)
