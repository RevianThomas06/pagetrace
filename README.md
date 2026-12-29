# <picture><source media="(prefers-color-scheme: dark)" srcset="docs/logo-on-dark.svg"><img src="docs/logo-on-light.svg" alt="" width="34" height="34" align="absmiddle"></picture> PageTrace · PDF Document Assistant


**Can a reader check an answer without searching the whole PDF again?** PageTrace puts the answer beside the passage that supports it. Each reference includes the original filename, page number and text, so a reader can check the wording before using it.

[Ask a question](#ask-a-question) · [Follow the evidence](#follow-the-evidence) · [Add documents](#add-documents) · [Run the sample](#run-the-sample) · [Read the full project overview](docs/project-overview.md)

## Version 2 development

The development branch introduces an experimental offline BM25 baseline and retrieval scoring (recall, precision, reciprocal rank, and nDCG). These are not yet connected to the live chat pipeline. See [architecture decisions](docs/v2/architecture.md) and [workspace interface standards](docs/v2/interface.md). The stable branch remains the existing PDF assistant.

Version 2 also adds a persistent local document library at `/#library`. New uploads are tracked by filename and content hash. Uploading changed content adds an immutable registry revision; uploading the same content reuses its existing revision. Only the most recently indexed content remains searchable through the existing chat pipeline. Pre-v2 PDFs are not imported automatically. See [registry and recovery notes](docs/v2/document-registry.md). The revision viewer opens exact originals and provides page navigation and original downloads. Newly indexed citations include immutable revision and evidence identifiers; legacy citations are not retroactively linked.

## What changed

- **Follow-up questions** use up to 12 recent messages. In Documents, PageTrace can turn “How often should I check it?” into a search about the pump you just discussed. If the rewrite fails, returns blank text or takes longer than eight seconds, search uses the original question.
- **Revised PDFs** replace the searchable passages for that exact filename. Repeated uploads reuse unchanged passages. To keep two editions searchable, give them different filenames.
- **Citation checks** withhold generated answers with missing, malformed or out-of-range bracket references. The passages stay visible for review. A valid reference number alone cannot establish that the passage supports the claim.
- **The reading workspace** has a sidebar, a separate source panel and highlighted passage headings. On smaller screens, the references move below the chat.

The three screenshots below illustrate the earlier layout. The questions and sample page numbers still work in the updated workspace.

## Ask a question

In the fictional field guide, the pump inspection interval is 30 days. Select **How often is the pump inspected?** in Sample. PageTrace quotes the instruction and shows page 4 of *Field guide.pdf* in the reference panel. The same passage also tells the reader where to record the inspection.

[![PageTrace showing the pump inspection question, its answer and the quoted passage from page 4](docs/workspace.jpg)](docs/workspace.jpg)

## Follow the evidence

Ask **What goes in a report?** The reference panel switches to page 9, which lists the equipment serial number and inspection date. Expand **Retrieved passages** under the first answer to compare it with page 4 without losing the current question.

[![A follow-up question about a report with the previous conversation visible and page 9 selected](docs/evidence.jpg)](docs/evidence.jpg)

## Add documents

Open **Upload PDF** to choose one or more text-based PDFs. Each file has its own indexing result, so a reader can identify a failed upload in a batch. The Documents and General workspaces keep separate conversation histories.

[![The PageTrace upload workspace with a drop zone and the per-file size limit](docs/upload.jpg)](docs/upload.jpg)

## Run the sample

From the repository root, start the Next.js frontend.

```bash
cd frontend
npm ci
npm run dev
```

Open [Sample](http://localhost:3000/#sample) and select the two questions above. The sample searches three fictional excerpts in the browser and works without a backend or API key. [Upload PDF](http://localhost:3000/#upload) opens the third screen. Indexing files and asking questions outside Sample require the [backend setup](#local-setup).

## How PageTrace keeps citations aligned

FastAPI extracts text with PyMuPDF and keeps each page number when PageTrace divides the text into overlapping passages. An embedding search retrieves passages from a local SQLite vector index. PageTrace removes duplicates and numbers the results once. The model prompt and the reference panel use that same list in the same order. This lets the reader inspect the evidence behind a specific response, even after another search.

![PageTrace architecture showing PDF text extraction, retrieval and the answer with its sources](docs/architecture.svg)


## How revisions work

Uploading a corrected `Guide.pdf` with an inspection interval of 60 days replaces the old 30-day passage in the shared index. PageTrace identifies each passage by its filename, original page number and exact text. It adds changed passages before removing obsolete ones. Successful uploads keep separate PDF copies on disk, including repeated uploads.

Use one local server process. A lock coordinates updates and searches within that process. Index writes span multiple operations, so a crash can require rebuilding the index. Old chat answers and their saved excerpts remain in browser history. Start a fresh conversation when checking a revised manual.

## Workspaces

| Workspace | Behavior |
| --- | --- |
| Documents | Retrieve up to six passages per question and show the numbered evidence alongside the answer. |
| General | Chat without retrieval. This mode has a separate browser history. |
| Sample | Search three fictional passages locally without a model or API key. |
| Upload PDF | Index text-based PDFs up to 20 MiB each and show individual results. Scans require external OCR. |

## Local setup

Use Python 3.10 or newer and a Node.js installation compatible with Next.js 14. From the repository root, create a virtual environment and activate it.

```bash
python -m venv .venv
# macOS or Linux
source .venv/bin/activate
# Windows PowerShell users can instead run .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Copy `.env.example` to `.env` in the project root. Keep your credentials out of Git.

| Variable | Default | Purpose |
| --- | --- | --- |
| `OPENAI_API_KEY` | Required for the backend | Embeddings and chat requests |
| `OPENAI_MODEL` | `gpt-4` | Choose a chat model available to your account |
| `REWRITE_FOLLOWUPS` | `true` | Set to `false` to skip the extra model request for follow-up searches |

Run `python run.py` to start the local API at `127.0.0.1:8000`. Start the frontend in a second terminal using the [sample instructions](#run-the-sample). Open [Documents](http://localhost:3000/#documents). The development CORS allowlist uses this exact hostname.

**Data handling** — Files and the SQLite vector index are stored in `app/data/pdfs/` and `app/data/vector_store/`. The index belongs to one local workspace. Optional single-user access requires a private PAGETRACE_ACCESS_TOKEN; it is not tenant isolation. Embedding and chat requests send document text, questions and relevant conversation history to OpenAI. Use approved documents in a trusted local environment.

### API

| Method | Route | Purpose |
| --- | --- | --- |
| GET | `/` | API welcome response |
| GET | `/documents/` | List catalogued PDFs and their last indexing status |
| GET | `/documents/{document_id}/versions/` | List successful revisions and the current revision |
| GET | `/documents/{document_id}/versions/{version_id}/` | Verified revision metadata and page count |
| GET | `/documents/{document_id}/versions/{version_id}/pages/{page}/` | Render a verified page as PNG (1-based) |
| GET | `/documents/{document_id}/versions/{version_id}/file/` | Download the verified original PDF |
| POST | `/upload-pdf/` | Accept and index an approved PDF |
| POST | `/chat/` | Ask a question with document retrieval |
| POST | `/general-chat/` | Ask a question without document retrieval |

## Verification and limitations

From the repository root, install the offline test dependencies (in addition to application dependencies if they are already installed) and run the tests.

```bash
python -m pip install -r requirements-test.txt
python -m unittest discover -s tests -v
cd frontend
npm ci
npm run build
```

The offline tests cover page numbering, upload cleanup, source order, repeated uploads, revisions, partial writes, follow-up fallback, citation checks, retrieval metrics and document-registry/API revision handling. The retrieval tests use an in-memory store and simulated model responses. The real SQLite vector index is verified with deterministic embeddings; live OpenAI still needs a separate check.

If you have an index from an earlier release, back it up and rebuild it from the latest PDFs in a fresh index directory. Verify important answers against the original pages.

## Future scope

- Evaluate retrieval quality and whether each citation supports its claim.
- Add isolated collections, access controls and a viewer that opens the cited page.
- Support OCR for scanned pages and version selection for uploaded documents.

## What was excluded

Original PDFs, the generated vector index, the temporary audio file, editor configuration, cached builds, dependency folders and credentials are not included. The app source, dependency manifests, lockfile, and startup scripts are included.

<details>
<summary>Internship archive · Earlier interface and architecture</summary>

The internship presentation documents the earlier keyword-search version of CARA. That version used JSON storage. The three screenshots above show the current Next.js interface.

![Early CARA chat and upload interface from the internship presentation](docs/presentation-chat-demo.jpg)

![Presentation workflow from PDF upload to an answer with a source](docs/presentation-workflow.png)

![Original architecture with a chat frontend, PDF parser and JSON storage](docs/presentation-architecture.png)

</details>


### PageTrace 2.0 index migration and optional access
The development branch no longer installs ChromaDB or LangChain. It uses the direct OpenAI SDK and a separate SQLite cosine index. Existing Chroma indexes are not opened or modified. If a legacy index is detected, stop the backend, back up `app/data`, and follow [the migration and access guide](docs/v2/index-migration.md) before starting. Rebuilding sends registered PDF text to OpenAI and requires explicit confirmation.

To enable local sign-in, generate a high-entropy access token and configure `PAGETRACE_ACCESS_TOKEN` in the ignored local .env. The frontend will prompt for the token. Protected chat history is kept in memory, not persisted to browser local storage.
