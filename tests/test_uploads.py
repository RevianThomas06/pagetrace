import io
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import IsolatedAsyncioTestCase

from app.core.uploads import staged_pdf, InvalidPDF, TooLarge


class Upload(io.BytesIO):
    def __init__(self, name="Guide.PDF", data=b"%PDF-1.4"):
        super().__init__(data)
        self.filename = name

    async def read(self, size):
        return super().read(size)


class UploadTests(IsolatedAsyncioTestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    async def test_repeated_names_keep_separate_originals(self):
        async with staged_pdf(Upload(), self.root) as first:
            async with staged_pdf(Upload(data=b"%PDF-1.5"), self.root) as second:
                self.assertNotEqual(first, second)
                self.assertEqual(first.name, second.name)
        self.assertEqual(first.read_bytes(), b"%PDF-1.4")
        self.assertEqual(second.read_bytes(), b"%PDF-1.5")

    async def test_reject_invalid_names_and_content(self):
        for item in (Upload("a/b.pdf"), Upload("a\\b.pdf"), Upload("file.txt"),
                     Upload(data=b""), Upload(data=b"no PDF")):
            with self.assertRaises(InvalidPDF):
                async with staged_pdf(item, self.root):
                    self.fail("invalid file reached indexing")
        self.assertEqual(list(self.root.iterdir()), [])

    async def test_oversize_cleanup(self):
        with self.assertRaises(TooLarge):
            async with staged_pdf(Upload(), self.root, limit=7):
                self.fail("oversize file reached indexing")
        self.assertEqual(list(self.root.iterdir()), [])

    async def test_index_failure_cleanup(self):
        with self.assertRaises(RuntimeError):
            async with staged_pdf(Upload(), self.root) as path:
                self.assertTrue(path.is_file())
                raise RuntimeError("index offline")
        self.assertEqual(list(self.root.iterdir()), [])
