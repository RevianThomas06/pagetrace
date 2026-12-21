"""Smoke-test the supplied PyMuPDF extraction with a synthetic document."""
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import fitz

from app.core.pdf_processor import extract_text_from_pdf, process_pdf


class FakeIndex:
    def __init__(self):
        self.pages = []

    async def add_documents(self, pages):
        self.pages.extend(pages)


class PdfIngestionTest(unittest.TestCase):
    def test_extraction_and_index_handoff(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "synthetic-pump.pdf"
            doc = fitz.open()
            doc.new_page().insert_text((55, 55), "Inspect Test Pump A every 30 days.")
            doc.new_page()
            doc.new_page().insert_text((55, 55), "Check Test Pump B for leaks.")
            doc.save(path)
            doc.close()
            pages = asyncio.run(extract_text_from_pdf(str(path)))
            self.assertEqual([p["page_number"] for p in pages], [1, 3])
            self.assertEqual(pages[0]["source"], path.name)
            self.assertIn("30 days", pages[0]["text"])
            index = FakeIndex()
            self.assertTrue(asyncio.run(process_pdf(str(path), index)))
            self.assertEqual(index.pages, pages)


if __name__ == "__main__":
    unittest.main()
