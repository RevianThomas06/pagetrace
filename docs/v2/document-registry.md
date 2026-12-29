# Local document registry

## Behaviour

The 2.0 development branch adds a local SQLite catalogue at
`app/data/documents.sqlite3` (ignored by Git). SQLite is a staged single-user
implementation; the eventual PostgreSQL migration is still planned. The
catalogue has stable documents, immutable successful revisions and ingestion
attempts. A document is identified by exact filename, matching the current
vector replacement behaviour. Revisions are identified by SHA-256 of the PDF
bytes within that document.

- Uploading new content under the same filename creates the next revision.
- Re-uploading identical content reuses its revision (including reactivating a
  previous revision after successful indexing).
- A failed indexing attempt does not change the last registered current revision.
- The original upload endpoint and response message remain compatible.
- Only the active indexed revision is searchable. Old revisions are catalogued;
  revision-scoped retrieval is not implemented yet. Original-PDF viewing and
  versioned citations are available for PDFs indexed after the viewer upgrade.
- Physical upload storage is not deduplicated; duplicate originals are still
  retained according to the existing upload pipeline.
- No local filesystem paths are returned by the catalogue API.

## Cross-store failures

SQLite transactions cover catalogue writes, not the separate SQLite vector index.
An upload attempt is recorded before the index call; its successful revision
is finalized only after indexing returns successfully. A storage error after
indexing preserves both the original PDF and pending attempt, and returns 503.
A pending attempt may therefore indicate an active operation or an interrupted
one. The library does not claim that every pending operation is running.

For failed or interrupted attempts, keep a backup of the PDF directory,
SQLite database and vector index. Re-upload the intended current PDF and verify
the latest index result and important answers against the source. If the index
is inconsistent, rebuild it from explicitly chosen current originals; do not
assume that filesystem modification time identifies the correct revision.
The automatic reconciliation/repair workflow is a later milestone.

## Upgrade and testing

The initial schema is created on backend startup and uses SQLite
`user_version = 1`; a newer unknown schema is rejected. Existing PDFs and
vectors are not migrated or deleted automatically. Re-upload the intended
current originals to register them. Use one backend process. This is a trusted
local application, not a tenant-isolated deployment.

`requirements-test.txt` provides the dependencies required for offline
unit and stubbed HTTP tests. Live OpenAI integration, PostgreSQL and the
browser build are separate validation gates.

## Revision viewer and evidence identifiers

The ingest route reserves the successful revision identity before extraction
(existing revision ID or deterministic UUID derived from the document ID and
content hash). The indexed chunks include both the document and revision ID.
The returned evidence identifier includes that provenance, original page
number and passage text. Legacy index entries retain their existing citations
but do not acquire inferred revision links; re-upload the intended current PDF
to populate version-aware evidence. A changed revision re-embeds unchanged
passages as well, so their identity cannot point to a different original.

The revision detail, page PNG and original-download routes resolve both
document and revision IDs, verify the path is inside the PDF storage directory,
and verify the original's SHA-256 and byte length. Missing or modified files
fail closed; the viewer never substitutes a newer file. Page raster dimensions
are bounded and the original downloads as an attachment. The PDF viewer uses
server-rendered page images, so PDF text selection and annotation search are
not implemented. Existing citations without provenance remain read-only
excerpts. A reported citation is a source reference, not proof of claim support.

The current application is intended for a trusted local workstation. The
viewer is not a multi-tenant authorization boundary and PDF rendering does not
yet run in an isolated worker.
