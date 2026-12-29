"""Durable, local document catalogue and immutable successful revisions.

The catalogue and external search index are separate stores. Pending attempts
are deliberately retained on crashes rather than reported as successful.
"""
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sqlite3
from uuid import UUID, uuid4, uuid5
from app.core.private_storage import private_database

SCHEMA_VERSION = 1
SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    filename TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL,
    current_version_id TEXT REFERENCES versions(id)
);
CREATE TABLE IF NOT EXISTS versions (
    id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL REFERENCES documents(id),
    revision INTEGER NOT NULL CHECK(revision > 0),
    sha256 TEXT NOT NULL,
    size_bytes INTEGER NOT NULL CHECK(size_bytes >= 0),
    stored_path TEXT NOT NULL,
    indexed_at TEXT NOT NULL,
    UNIQUE(document_id, revision),
    UNIQUE(document_id, sha256)
);
CREATE TABLE IF NOT EXISTS ingestion_attempts (
    id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL REFERENCES documents(id),
    sha256 TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    staged_path TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('indexing', 'indexed', 'failed')),
    started_at TEXT NOT NULL,
    finished_at TEXT,
    version_id TEXT REFERENCES versions(id)
);
CREATE INDEX IF NOT EXISTS attempts_document ON ingestion_attempts(document_id, started_at);
"""


def now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def fingerprint(path: Path):
    digest = sha256()
    size = 0
    with path.open("rb") as source:
        while chunk := source.read(128 * 1024):
            digest.update(chunk)
            size += len(chunk)
    return digest.hexdigest(), size


class DocumentRegistry:
    def __init__(self, path: Path):
        self.path = Path(path)

    @contextmanager
    def connection(self):
        private_database(self.path)
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys = ON")
            with db:
                yield db
        finally:
            db.close()

    def initialize(self):
        with self.connection() as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version > SCHEMA_VERSION:
                raise RuntimeError("Document registry requires a newer PageTrace version")
            if version == 0:
                db.executescript("BEGIN IMMEDIATE;\n" + SCHEMA + "\nPRAGMA user_version = 1;\nCOMMIT;")

    def begin(self, path: Path):
        digest, size = fingerprint(path)
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            timestamp = now()
            db.execute(
                "INSERT OR IGNORE INTO documents(id, filename, created_at) VALUES (?, ?, ?)",
                (str(uuid4()), path.name, timestamp),
            )
            document_id = db.execute(
                "SELECT id FROM documents WHERE filename = ?", (path.name,)
            ).fetchone()["id"]
            attempt = str(uuid4())
            db.execute(
                """INSERT INTO ingestion_attempts
                   (id, document_id, sha256, size_bytes, staged_path, status, started_at)
                   VALUES (?, ?, ?, ?, ?, 'indexing', ?)""",
                (attempt, document_id, digest, size, str(path), timestamp),
            )
            return attempt

    def attempt_identity(self, attempt_id: str):
        """Reserve a stable revision ID before handing text to the index."""
        with self.connection() as db:
            attempt = db.execute(
                "SELECT * FROM ingestion_attempts WHERE id = ?", (attempt_id,)
            ).fetchone()
            if attempt is None or attempt["status"] != "indexing":
                raise ValueError("Attempt is not pending")
            doc = attempt["document_id"]
            existing = db.execute(
                "SELECT id FROM versions WHERE document_id = ? AND sha256 = ?",
                (doc, attempt["sha256"]),
            ).fetchone()
            version_id = existing["id"] if existing else str(uuid5(UUID(doc), attempt["sha256"]))
            return {"document_id": doc, "version_id": version_id}

    def get_version(self, document_id: str, version_id: str):
        """Internal lookup only; callers must not serialize storage paths."""
        with self.connection() as db:
            row = db.execute("""
                SELECT v.*, d.filename FROM versions v
                JOIN documents d ON d.id = v.document_id
                WHERE v.document_id = ? AND v.id = ?
            """, (document_id, version_id)).fetchone()
            return dict(row) if row else None

    def complete(self, attempt_id: str):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            attempt = db.execute(
                "SELECT * FROM ingestion_attempts WHERE id = ?", (attempt_id,)
            ).fetchone()
            if attempt is None or attempt["status"] != "indexing":
                raise ValueError("Attempt is not pending")
            doc = attempt["document_id"]
            existing = db.execute(
                "SELECT id, revision FROM versions WHERE document_id = ? AND sha256 = ?",
                (doc, attempt["sha256"]),
            ).fetchone()
            timestamp = now()
            if existing:
                version_id, revision = existing["id"], existing["revision"]
            else:
                version_id = str(uuid5(UUID(doc), attempt["sha256"]))
                revision = db.execute(
                    "SELECT COALESCE(MAX(revision), 0) + 1 FROM versions WHERE document_id = ?",
                    (doc,),
                ).fetchone()[0]
                db.execute(
                    """INSERT INTO versions
                       (id, document_id, revision, sha256, size_bytes, stored_path, indexed_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (version_id, doc, revision, attempt["sha256"], attempt["size_bytes"],
                     attempt["staged_path"], timestamp),
                )
            db.execute("UPDATE documents SET current_version_id = ? WHERE id = ?", (version_id, doc))
            db.execute(
                """UPDATE ingestion_attempts SET status = 'indexed', finished_at = ?, version_id = ?
                   WHERE id = ?""", (timestamp, version_id, attempt_id)
            )
            return {"document_id": doc, "version_id": version_id, "revision": revision,
                    "reused_revision": existing is not None}

    def fail(self, attempt_id: str):
        with self.connection() as db:
            db.execute(
                """UPDATE ingestion_attempts SET status = 'failed', finished_at = ?
                   WHERE id = ? AND status = 'indexing'""", (now(), attempt_id)
            )

    def list_documents(self):
        with self.connection() as db:
            rows = db.execute("""
                SELECT d.id, d.filename, d.created_at, d.current_version_id,
                       v.revision, v.size_bytes, v.indexed_at,
                       (SELECT COUNT(*) FROM versions WHERE document_id = d.id) AS version_count,
                       a.status AS index_status, a.started_at AS last_attempt_at
                FROM documents d
                LEFT JOIN versions v ON v.id = d.current_version_id
                LEFT JOIN ingestion_attempts a ON a.id = (
                    SELECT id FROM ingestion_attempts WHERE document_id = d.id
                    ORDER BY started_at DESC, rowid DESC LIMIT 1
                )
                ORDER BY a.started_at DESC, d.filename, d.id
            """).fetchall()
            return [dict(row) for row in rows]

    def list_versions(self, document_id: str):
        with self.connection() as db:
            doc = db.execute("SELECT * FROM documents WHERE id = ?", (document_id,)).fetchone()
            if doc is None:
                return None
            versions = db.execute(
                """SELECT id, revision, sha256, size_bytes, indexed_at,
                          id = ? AS is_current
                   FROM versions WHERE document_id = ? ORDER BY revision DESC""",
                (doc["current_version_id"], document_id),
            ).fetchall()
            return {"document_id": document_id, "filename": doc["filename"],
                    "versions": [dict(row, is_current=bool(row["is_current"])) for row in versions]}
