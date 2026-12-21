# PageTrace · PDF Evidence Desk

PageTrace is an independent portfolio demo for finding an answer in a PDF and checking the page it came from. It runs locally and uses original, fictional PDFs. There is no account, API key, LLM, or external request.

PageTrace is a new portfolio recreation of my PDF-question-answering study at CY Tech. This edition was built separately with fictional documents and does not include internship code, documents, or presentation material.

[Case-study PDF](PageTrace-Project-Case-Study.pdf) · [Editable PowerPoint](docs/PageTrace-CY-Tech-Study.pptx)

## Try the workflow

With Python 3.10+ installed:

```sh
python -m venv .venv
# Activate .venv in your shell or select it in your editor.
python -m pip install -r requirements.txt
python server.py
```

Open http://127.0.0.1:8047. Click **How often should I inspect the weather mast?** The local result quotes “every 14 days”; selecting the source opens page 2 of the fictional Aster handbook. The second question shows the report requirements from page 3. Use the library buttons to limit search to one PDF. Add a text PDF with **Add a PDF**, then search it by keyword. Run `python server.py --empty` to start without samples.

## Actual demo screens

| Evidence search | Source page |
| --- | --- |
| ![Answer with source pages](docs/pagetrace-evidence.png) | ![Source page with extracted text](docs/pagetrace-source.png) |

## How it works

pypdf extracts selectable text by original page; empty pages remain in the count. Search ranks sentences by the proportion of distinct question terms they contain, with a density tie-breaker. It returns up to three distinct source pages and quotes the top result verbatim (long passages are capped). Select a citation to inspect all extracted text from that page. A coverage percentage is lexical term overlap, not confidence or factual accuracy.

| File | Purpose |
| --- | --- |
| `server.py` | Loopback HTTP service, PDF validation/extraction, ranking and API |
| `web/` | Accessible document library, question entry and source dialog |
| `demo/` | Fictional PDFs and optional ReportLab generation script |
| `tests/` | Retrieval, preservation of page numbers, input and real HTTP tests |

Run `python -m unittest discover -s tests -v`. Bundled demo files are ready to use; ReportLab is only needed to regenerate them with `python demo/generate.py`.

## Limits

Uploads stay in server memory until restart. The server binds only to loopback and is not hardened for public deployment. Use trusted PDFs or fictional material; the local server has no authentication, process isolation, storage encryption, or deep malware inspection. Imports are capped at 5 MB/file, 100 pages and 12 total documents. Scanned PDFs need OCR first, encrypted PDFs are rejected, and multi-column extraction may read out of order. Exact-term retrieval misses synonyms and does not synthesize across pages. Review the original PDF before relying on a passage.
