# PageTrace

[Repository guide](../README.md) · [All projects](https://github.com/RevianThomas06/data-analytics-portfolio)

**Checking a PDF answer against the original page**

I built a Next.js workspace for asking questions about PDFs. The FastAPI backend splits text within each page, then retrieves passages from Chroma. The same passages go to the model and appear beside its answer, so a reader can check the file, page and wording.

Python · FastAPI · Next.js · PyMuPDF · Chroma · OpenAI · Keyword search

## Can a reader check the source without searching a whole PDF again?

Finding an answer in a PDF and the page that supports it.

## Project tour

Application screenshots.

### Ask a question

The fictional field guide says to inspect a pump every 30 days. The passage beside the chat lets the reader check that the instruction came from page four.

[![Ask a question](workspace.jpg)](workspace.jpg)

### Follow the evidence

A second question asks what belongs in a report. The displayed passage changes with the question, while the earlier exchange remains in the conversation.

[![Follow the evidence](evidence.jpg)](evidence.jpg)

### Add documents

The upload screen accepts text-based PDFs and reports an outcome for each file. Document chat and general chat keep separate histories.

[![Add documents](upload.jpg)](upload.jpg)

## From PDF to searchable passages

An early version extracted text with pypdf and used keyword matching over JSON. It was easy to inspect, but a useful passage could be missed when the reader used different vocabulary. In the repository version, PyMuPDF keeps the original page numbers and the splitter works within each page. Chroma stores the embeddings alongside that source information.

## Designing the reading experience

I kept document questions, general conversation and the local sample in separate workspaces. Uploading several PDFs gives a result for each file, so a rejected file does not hide a successful one. A reader can stop a pending response, compare the returned snippets and decide whether to rephrase the question.

## Why the source list matters

A second search can return a different set of excerpts from the ones that shaped the answer. PageTrace retrieves once per question, removes duplicate passages and numbers the resulting evidence. The model prompt and the source panel use that same order. A citation still needs a human check against the PDF.

## What I tested

I checked page numbering across blank pages, repeated passages, duplicate filenames and failed uploads. The local sample uses three short excerpts and keyword search. It lets a reviewer explore the interface without an API key. The OpenAI document path needs credentials and a separate live evaluation. Scans without selectable text need OCR before indexing.
