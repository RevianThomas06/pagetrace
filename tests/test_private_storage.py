import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from app.core.private_storage import private_database


class PrivateStorageTests(TestCase):
    @skipUnless(os.name == "posix", "POSIX permission test")
    def test_private_and_symlink_rejection(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            db = root / "private" / "index.sqlite"
            private_database(db)
            self.assertEqual(db.stat().st_mode & 0o777, 0o600)
            self.assertEqual(db.parent.stat().st_mode & 0o777, 0o700)
            alias = root / "alias.sqlite"
            alias.symlink_to(db)
            with self.assertRaises(ValueError):
                private_database(alias)
