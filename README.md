# <picture><source media="(prefers-color-scheme: dark)" srcset="docs/logo-on-dark.svg"><img src="docs/logo-on-light.svg" alt="" width="34" height="34" align="absmiddle"></picture> PageTrace · PDF Document Assistant

<!-- release -->
**Can a reader check an answer without searching the whole PDF again?** PageTrace puts the answer beside the passage that supports it. Each reference includes the original filename, page number and text, so a reader can check the wording before using it.

[Ask a question](#ask-a-question) · [Follow the evidence](#follow-the-evidence) · [Add documents](#add-documents) · [Run the sample](#run-the-sample) · [Read the full case study](docs/case-study.md)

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

FastAPI extracts text with PyMuPDF and keeps each page number when LangChain divides the text into overlapping passages. An embedding search retrieves passages from a local Chroma index. PageTrace removes duplicates and numbers the results once. The model prompt and the reference panel use that same list in the same order. This lets the reader inspect the evidence behind a specific response, even after another search.

![PageTrace architecture showing PDF text extraction, retrieval and the answer with its sources](docs/architecture.svg)


## Use case

A support engineer needs to locate a maintenance interval or explain an error in several manuals. They upload approved documents and ask PageTrace a specific question. The app returns a generated answer and related source snippets to guide verification.

**Illustrative example (not a live model result):** Upload a synthetic pump manual and ask, “What is the inspection interval for Pump A?” A useful response identifies the interval, names the manual, and provides the relevant excerpt so the engineer can verify it before acting.

## Problems it addresses

| Problem | What PageTrace adds |
| --- | --- |
| Information is spread across PDFs | Upload documents into one searchable collection |
| The question uses different wording than the manual | Vector retrieval can surface semantically related passages |
| An answer without evidence is hard to trust | Show related filenames, page numbers, and excerpts |
| Not every question needs the document index | A separate general-chat mode bypasses retrieval |
| Reopening the browser interrupts a session | The frontend stores chat history in browser local storage |

## Workflow

1. **Upload:** The Next.js interface sends a multipart request to FastAPI. The backend accepts PDF files up to 20 MiB, checks the filename and header, and stores each successful upload in a separate directory under `app/data/pdfs/`. Failed indexing removes the staged PDF.
2. **Extract:** PyMuPDF reads text from non-empty pages. Image-only pages are not OCRed.
3. **Index:** LangChain creates overlapping chunks within each page. OpenAI embeddings are stored in the local Chroma index under `app/data/vector_store/`.
4. **Retrieve and answer:** Document chat retrieves similar chunks, adds them to the model prompt, and generates an answer. The response includes the same numbered passages used for that request.
5. **Read and verify:** The UI presents the answer and available source references. General chat uses the chat model without document retrieval and has no source list.

**Stack:** Python, FastAPI, Uvicorn, PyMuPDF, LangChain, Chroma, OpenAI API; Next.js 14, React 18, TypeScript, Tailwind CSS, Axios and react-dropzone.

## Local setup

Use an isolated Python environment and a Node.js/npm setup compatible with this historical dependency set. From the `pagetrace` directory:

```bash
python -m venv .venv
# Activate the virtual environment for your OS, then:
python -m pip install -r requirements.txt
python -c "from pathlib import Path; Path('app/data/pdfs').mkdir(parents=True, exist_ok=True)"
```

Copy `.env.example` to `.env` and enter your own `OPENAI_API_KEY`. Keep it out of Git. Use only synthetic documents or documents approved for API processing. The index and uploaded files live on disk, but the embedding and chat calls send relevant inputs to OpenAI; **this is not an offline chatbot**. The configured model is `gpt-4`; availability depends on your account and provider configuration.

Start the backend from the project root:

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a second terminal from the project root:

```bash
cd frontend
npm ci
npm run dev
```

Open `http://localhost:3000`. Use that exact hostname: the backend's development CORS allowlist is configured for `http://localhost:3000`.

### API

| Method | Route | Purpose |
| --- | --- | --- |
| GET | `/` | API welcome response |
| POST | `/upload-pdf/` | Accept and index an approved PDF |
| POST | `/chat/` | Ask a question with document retrieval |
| POST | `/general-chat/` | Ask a question without document retrieval |

## Verification and limitations

Run `python -m unittest discover -s tests -v` with PyMuPDF installed. The offline tests cover PDF extraction, chunk attribution, source ordering and upload handling. The Next.js production build and local sample were tested. Live model responses and end-to-end Chroma integration remain unverified.

If you indexed documents with an earlier version, back up the index and re-index the PDFs into a fresh directory before relying on page numbers. Verify answers against the originals. The index is shared across clients, so use a trusted local environment and non-sensitive files.

## Future scope

- Add per-user document collections and citation evaluation.
- Isolate documents and source tracking per user or request, and add access controls.
- Harden PDF validation, add ingestion limits and add OCR for scanned documents.
- Pin and update dependencies, make the model configurable, and add automated evaluation for retrieval and citation quality.
- Add document management and a viewer that opens the source at the referenced page.

## What was excluded

Original PDFs, the generated vector index, the temporary audio file, editor configuration, cached builds, dependency folders and credentials are not included. The app source, dependency manifests, lockfile, and startup scripts are included.

<details>
<summary>Internship archive · Earlier interface and architecture</summary>

The internship presentation documents the earlier keyword-search version of CARA. That version used JSON storage. The three screenshots above show the current Next.js interface.

![Early CARA chat and upload interface from the internship presentation](docs/presentation-chat-demo.jpg)

![Presentation workflow from PDF upload to an answer with a source](docs/presentation-workflow.png)

![Original architecture with a chat frontend, PDF parser and JSON storage](docs/presentation-architecture.png)

</details>
