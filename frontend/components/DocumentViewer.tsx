"use client";

import { useEffect, useRef, useState } from "react";
import { ChevronLeft, ChevronRight, Download, X } from "lucide-react";
import { API_ENDPOINTS, apiFetch } from "../app/api/config";

export type ViewerTarget = {
  documentId: string;
  versionId: string;
  page?: number;
  filename: string;
};
type RevisionDetail = {
  filename: string;
  revision: number;
  page_count: number;
};

export default function DocumentViewer({ target, onClose }: { target: ViewerTarget; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [detail, setDetail] = useState<RevisionDetail | null>(null);
  const [page, setPage] = useState(target.page ?? 1);
  const [image, setImage] = useState("");
  const [metaError, setMetaError] = useState("");
  const [pageError, setPageError] = useState("");
  const [loading, setLoading] = useState(true);
  const [textMode, setTextMode] = useState(false);
  const [pageText, setPageText] = useState("");
  const [textError, setTextError] = useState("");
  const [textLoading, setTextLoading] = useState(false);
  const [zoom, setZoom] = useState(100);
  const [retry, setRetry] = useState(0);
  const base = API_ENDPOINTS.DOCUMENT_VERSION(target.documentId, target.versionId);

  useEffect(() => {
    const node = dialog.current;
    const previousFocus = document.activeElement;
    node?.showModal();
    return () => {
      if (node?.open) node.close();
      if (previousFocus instanceof HTMLElement && previousFocus.isConnected) previousFocus.focus();
    };
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    setDetail(null);
    setMetaError("");
    apiFetch(base, { signal: controller.signal })
      .then(async (res) => {
        if (!res.ok) throw Error("Original unavailable");
        const result = await res.json();
        if (!Number.isInteger(result.page_count) || result.page_count < 1) throw Error("Invalid document");
        if (!controller.signal.aborted) {
          if (target.page != null && (target.page < 1 || target.page > result.page_count)) {
            setMetaError("The cited page is not present in this revision. No different page has been substituted.");
            return;
          }
          setDetail(result);
          setPage(target.page ?? 1);
        }
      })
      .catch(() => { if (!controller.signal.aborted) setMetaError("This exact PDF revision is unavailable. The viewer will not substitute a different revision."); });
    return () => controller.abort();
  }, [base, retry, target.page]);

  useEffect(() => {
    if (!detail) return;
    const controller = new AbortController();
    let url = "";
    setLoading(true);
    setPageError("");
    setImage("");
    apiFetch(base + "pages/" + page + "/", { signal: controller.signal })
      .then(async (res) => {
        if (!res.ok) throw Error("Page unavailable");
        const blob = await res.blob();
        if (!controller.signal.aborted) {
          url = URL.createObjectURL(blob);
          setImage(url);
        }
      })
      .catch(() => { if (!controller.signal.aborted) setPageError("This page could not be rendered."); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => {
      controller.abort();
      if (url) URL.revokeObjectURL(url);
    };
  }, [base, detail, page, retry]);

  useEffect(() => {
    if (!detail || !textMode) return;
    const controller = new AbortController();
    setTextLoading(true);
    setTextError("");
    setPageText("");
    apiFetch(base + "pages/" + page + "/text/", {signal: controller.signal})
      .then(async res => { if (!res.ok) throw Error(); return res.json(); })
      .then(data => { if (!controller.signal.aborted) setPageText(data.text); })
      .catch(() => { if (!controller.signal.aborted) setTextError("Extracted text could not be loaded."); })
      .finally(() => { if (!controller.signal.aborted) setTextLoading(false); });
    return () => controller.abort();
  }, [base, detail, page, textMode, retry]);

  return (
    <dialog ref={dialog} className="revision-viewer" aria-labelledby="viewer-title" onCancel={(event) => { event.preventDefault(); onClose(); }}>
      <div className="viewer-header">
        <div>
          <h2 id="viewer-title">{detail?.filename ?? target.filename}</h2>
          {detail && <small>Revision {detail.revision}</small>}
        </div>
        <div className="viewer-actions">
          {detail && <a className="viewer-download" href={base + "file/"}><Download aria-hidden="true" size={16} /> Original PDF</a>}
          <button type="button" className="outline-action" aria-label="Close document viewer" onClick={onClose}><X aria-hidden="true" size={18} /></button>
        </div>
      </div>
      {detail && <div className="viewer-toolbar">
        <button type="button" className="outline-action" aria-label="Previous page" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}><ChevronLeft aria-hidden="true" size={18} /></button>
        <span aria-live="polite">Page {page} of {detail.page_count}</span>
        <button type="button" className="outline-action" aria-label="Next page" disabled={page >= detail.page_count} onClick={() => setPage((p) => p + 1)}><ChevronRight aria-hidden="true" size={18} /></button>
      </div>}
      {detail && <div className="viewer-zoom" aria-label="Page zoom">
        <button type="button" className="outline-action" aria-pressed={textMode} onClick={() => setTextMode(v => !v)}>Read text</button>
        <button type="button" className="outline-action" aria-label="Zoom out" disabled={textMode || zoom <= 100} onClick={() => setZoom(v => v - 25)}>−</button>
        <button type="button" className="outline-action" disabled={textMode} onClick={() => setZoom(100)}>Fit page</button>
        <span aria-live="polite">{zoom}%</span>
        <button type="button" className="outline-action" aria-label="Zoom in" disabled={textMode || zoom >= 250} onClick={() => setZoom(v => v + 25)}>+</button>
      </div>}
      <div className="viewer-canvas" tabIndex={0} role="region" aria-label="Scrollable PDF page" aria-busy={!metaError && (!detail || (textMode ? textLoading : loading))}>
        {detail && textMode ? (textError ? <p role="alert">{textError}</p> : textLoading ? <p role="status">Loading extracted text…</p> : <div className="viewer-text"><p className="note">Extracted text may omit images, tables or reading order. Original page remains available.</p><p>{pageText || "No extractable text on this page."}</p></div>) : metaError || pageError ? (
          <div className="viewer-error"><p role="alert">{metaError || pageError}</p><button type="button" className="outline-action" onClick={() => setRetry((value) => value + 1)}>Retry</button></div>
        ) : !detail || loading ? <p role="status">Loading original page…</p> :
          image ? <div className="viewer-sheet" style={{width: zoom + "%"}}><img src={image} alt={`Page ${page} of ${detail.filename}, revision ${detail.revision}`} /></div> : null}
      </div>
    </dialog>
  );
}
