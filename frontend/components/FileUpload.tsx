"use client";
import { useState } from "react";
import { useDropzone } from "react-dropzone";
import { Upload } from "lucide-react";
import { API_ENDPOINTS, apiFetch } from "../app/api/config";
export default function FileUpload() {
  const [status, setStatus] = useState<string[]>([]),
    [busy, setBusy] = useState(false);
  const drop = useDropzone({
    accept: { "application/pdf": [".pdf"] },
    multiple: true,
    maxSize: 20 * 1024 * 1024,
    disabled: busy,
    async onDrop(files, rejected) {
      setBusy(true);
      setStatus(
        rejected.map((r) => r.file.name + " — select a PDF up to 20 MB."),
      );
      try {
        for (const file of files) {
          const data = new FormData();
          data.append("file", file);
          let message = "Indexed";
          try {
            const res = await apiFetch(API_ENDPOINTS.UPLOAD_PDF, {
              method: "POST",
              body: data,
            });
            if (res.ok) {
              const result = await res.json().catch(() => ({}));
              if (typeof result.revision === "number") {
                message = result.reused_revision ? `Indexed · revision ${result.revision} (existing content)` : `Indexed · revision ${result.revision}`;
              }
            } else {
              const error = await res.json().catch(() => ({}));
              message =
                typeof error.detail === "string"
                  ? error.detail
                  : "Could not index this PDF.";
            }
          } catch {
            message =
              "Upload failed. Check the API and whether the PDF contains text.";
          }
          setStatus((prev) => [...prev, file.name + " — " + message]);
        }
      } finally {
        setBusy(false);
      }
    },
  });
  return (
    <>
      <div className="heading">
        <div>
          <small>DOCUMENT INDEX</small>
          <h1>Upload PDFs</h1>
        </div>
      </div>
      <section>
        <div className="drop" {...drop.getRootProps({ role: "button", "aria-label": "Choose PDF files", "aria-disabled": busy })}>
          <input {...drop.getInputProps({ "aria-label": "PDF files" })} />
          <Upload aria-hidden="true" />
          <h2>{busy ? "Indexing…" : "Drop PDFs here or browse"}</h2>
          <p>
            Use text-based PDFs up to 20 MB approved for processing through
            OpenAI. Files are stored locally. Reusing a filename updates its searchable revision while preserving revision history. Rename the PDF first to keep both versions searchable.
          </p>
        </div>
        <div aria-live="polite">
          {status.map((msg, i) => (
            <p key={i}>{msg}</p>
          ))}
        </div>
        <button type="button" className="outline-action" onClick={() => { window.location.hash = "library"; }}>Open document library</button>
      </section>
    </>
  );
}
