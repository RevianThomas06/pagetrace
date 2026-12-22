# PageTrace · Document workspace

The Next.js frontend has four workspaces. The [project tour](../README.md#ask-a-question) illustrates the workflow in the previous layout. The refreshed interface uses a sidebar on desktop and a compact navigation grid on mobile.

## Start locally

From this directory, run the following commands.

```bash
npm ci
npm run dev
```

Open [Sample](http://localhost:3000/#sample) to try PageTrace without a backend. Select **How often is the pump inspected?** and then **What goes in a report?** The reference panel moves from page 4 to page 9. The earlier answer retains its own passages.

| Ask a question | Follow the evidence | Add documents |
| --- | --- | --- |
| [![Question with page 4](../docs/workspace.jpg)](../docs/workspace.jpg) | [![Follow-up with page 9](../docs/evidence.jpg)](../docs/evidence.jpg) | [![Upload PDF](../docs/upload.jpg)](../docs/upload.jpg) |

## Workspaces

| Local view | What it does |
| --- | --- |
| [Documents](http://localhost:3000/#documents) | Searches indexed PDFs and shows retrieved text with filenames and page numbers. This is the default view. |
| [General](http://localhost:3000/#general) | Sends a question without PDF retrieval. Its history is separate from Documents. |
| [Sample](http://localhost:3000/#sample) | Searches three fictional excerpts in memory. Reloading clears the sample conversation. |
| [Upload PDF](http://localhost:3000/#upload) | Accepts text PDFs up to 20 MiB each. A matching filename updates that document in the index. Rename it to keep both editions searchable. |

Use [the backend setup](../README.md#local-setup) for uploads and live chat. The frontend expects the API at `http://localhost:8000`. Keep the OpenAI key on the server. Use only documents approved for API processing.

The interface uses Next.js, TypeScript, React and react-dropzone. To check the production build locally, run `npm run build` and then `npm start`.
