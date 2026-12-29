"use client";

import { useEffect, useMemo, useState } from "react";
import { FileText, RefreshCw, Search, Upload, ChevronRight } from "lucide-react";
import DocumentViewer, { ViewerTarget } from "./DocumentViewer";
import { API_ENDPOINTS, apiFetch } from "../app/api/config";

type DocumentRow = {
  id: string;
  filename: string;
  revision: number | null;
  current_version_id: string | null;
  size_bytes: number | null;
  indexed_at: string | null;
  version_count: number;
  index_status: "indexed" | "indexing" | "failed";
  last_attempt_at: string | null;
};
type Revision = {
  id: string;
  revision: number;
  sha256: string;
  size_bytes: number;
  indexed_at: string;
  is_current: boolean;
};

function sizeLabel(bytes: number | null) {
  if (bytes === null) return "—";
  if (bytes < 1024) return bytes + " B";
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " KB";
  return (bytes / (1024 * 1024)).toFixed(1) + " MB";
}
function dateLabel(date: string | null) {
  if (!date) return "—";
  return new Intl.DateTimeFormat(undefined, {
    day: "numeric", month: "short", year: "numeric",
  }).format(new Date(date));
}
function statusLabel(status: DocumentRow["index_status"]) {
  return status === "indexed" ? "Indexed" : status === "failed" ? "Needs review" : "Pending index";
}

export default function DocumentLibrary({ active }: { active: boolean }) {
  const [viewer, setViewer] = useState<ViewerTarget | null>(null);
  const [rows, setRows] = useState<DocumentRow[]>([]);
  const [query, setQuery] = useState("");
  const [pageIndex, setPageIndex] = useState(0);
  const [filter, setFilter] = useState("all");
  const [refresh, setRefresh] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState<string | null>(null);
  const [revisions, setRevisions] = useState<Revision[]>([]);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyError, setHistoryError] = useState("");

  useEffect(() => {
    if (!active) return;
    const controller = new AbortController();
    setLoading(true);
    setError("");
    apiFetch(API_ENDPOINTS.DOCUMENTS, { signal: controller.signal })
      .then(async (res) => {
        if (!res.ok) throw new Error("Request failed");
        const data = await res.json();
        if (!Array.isArray(data.documents)) throw new Error("Unexpected response");
        if (!controller.signal.aborted) {
          setRows(data.documents);
          setSelected((previous) =>
            data.documents.some((row: DocumentRow) => row.id === previous) ? previous : null
          );
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) setError("Could not load the document library. Check the local API and refresh.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [active, refresh]);

  useEffect(() => {
    if (!active || !selected) return;
    const controller = new AbortController();
    setHistoryLoading(true);
    setHistoryError("");
    setRevisions([]);
    apiFetch(API_ENDPOINTS.DOCUMENT_VERSIONS(selected), { signal: controller.signal })
      .then(async (res) => {
        if (!res.ok) throw new Error("Request failed");
        const data = await res.json();
        if (!Array.isArray(data.versions)) throw new Error("Unexpected response");
        if (!controller.signal.aborted) setRevisions(data.versions);
      })
      .catch(() => {
        if (!controller.signal.aborted) setHistoryError("Revision history could not be loaded.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setHistoryLoading(false);
      });
    return () => controller.abort();
  }, [active, selected, refresh]);

  const visible = useMemo(() => rows.filter((doc) =>
    doc.filename.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()) &&
    (filter === "all" || doc.index_status === filter)
  ), [rows, query, filter]);
  const pageSize = 50;
  const lastPage = Math.max(0, Math.ceil(visible.length / pageSize) - 1);
  const currentPage = Math.min(pageIndex, lastPage);
  const pageRows = visible.slice(currentPage * pageSize, (currentPage + 1) * pageSize);
  const detail = rows.find((row) => row.id === selected);
  const openUpload = () => { window.location.hash = "upload"; };

  return (
    <>
      <div className="heading library-heading">
        <h1>Document library</h1>
        <div className="library-actions">
          <button type="button" className="outline-action" onClick={() => setRefresh((n) => n + 1)} disabled={loading} aria-label="Refresh library">
            <RefreshCw size={16} />
          </button>
          <button className="primary-action" type="button" onClick={openUpload}>
            <Upload size={16} /> Upload PDFs
          </button>
        </div>
      </div>
      <section className="library-surface" aria-label="Documents">
        <div className="library-toolbar">
          <label className="library-search">
            <Search size={17} aria-hidden="true" />
            <input type="search" aria-label="Search filenames" placeholder="Search filenames" value={query} onChange={(event) => {setQuery(event.target.value); setPageIndex(0);}} />
          </label>
          <label className="library-filter">
            <span>Status</span>
            <select aria-label="Status" value={filter} onChange={(event) => {setFilter(event.target.value); setPageIndex(0);}}>
              <option value="all">All</option>
              <option value="indexed">Indexed</option>
              <option value="indexing">Pending index</option>
              <option value="failed">Needs review</option>
            </select>
          </label>
          {!loading && !error && <span className="library-count" aria-live="polite">{visible.length} of {rows.length} documents</span>}
        </div>
        {loading ? <p role="status" className="library-message">Loading documents…</p> :
          error ? <p role="alert" className="library-message">{error}</p> :
          !rows.length ? <div className="library-empty">
            <FileText size={29} aria-hidden="true" />
            <h2>No registered documents</h2>
            <p>Upload a PDF to start building a revision history. Files indexed before version 2 are not listed automatically.</p>
            <button className="primary-action" type="button" onClick={openUpload}>Upload a PDF</button>
          </div> : !visible.length ? <p className="library-message" role="status">No documents match these filters.</p> :
          <div className="library-table-scroll">
            <table className="library-table" role="table">
              <thead role="rowgroup"><tr role="row"><th role="columnheader" scope="col">Document</th><th role="columnheader" scope="col">Status</th><th role="columnheader" scope="col">Current revision</th><th role="columnheader" scope="col">Size</th><th role="columnheader" scope="col">Last upload</th></tr></thead>
              <tbody role="rowgroup">{pageRows.map((doc) => (
                <tr role="row" key={doc.id} className={selected === doc.id ? "row-selected" : ""}>
                  <td role="cell" data-label="Document"><button className="document-name" type="button" aria-expanded={selected === doc.id} onClick={() => setSelected((id) => id === doc.id ? null : doc.id)}>
                    <FileText size={17} aria-hidden="true" /><span>{doc.filename}</span><ChevronRight size={15} aria-hidden="true" />
                  </button></td>
                  <td role="cell" data-label="Status"><span className={"library-status status-" + doc.index_status}>{statusLabel(doc.index_status)}</span></td>
                  <td role="cell" data-label="Current revision">{doc.revision === null ? "—" : "Rev " + doc.revision}<small>{doc.version_count} {doc.version_count === 1 ? "version" : "versions"}</small></td>
                  <td role="cell" data-label="Size">{sizeLabel(doc.size_bytes)}</td>
                  <td role="cell" data-label="Last upload">{dateLabel(doc.last_attempt_at)}</td>
                </tr>
              ))}</tbody>
            </table>
            {lastPage > 0 && <div className="library-pagination" aria-label="Document pages">
              <span aria-live="polite">{currentPage * pageSize + 1}–{Math.min((currentPage + 1) * pageSize, visible.length)} of {visible.length}</span>
              <button type="button" className="outline-action" disabled={currentPage === 0} onClick={() => setPageIndex(currentPage - 1)}>Previous</button>
              <button type="button" className="outline-action" disabled={currentPage >= lastPage} onClick={() => setPageIndex(currentPage + 1)}>Next</button>
            </div>}
          </div>}
      </section>
      {detail && !error && <section className="library-history" aria-label="Revision history">
        <div className="history-heading"><div><h2>Revision history</h2><p>{detail.filename}</p></div><button type="button" className="outline-action" onClick={() => setSelected(null)}>Close</button></div>
        {detail.index_status !== "indexed" && <p className="library-notice">The latest indexing attempt has not completed successfully. The previous registered revision, if any, is retained. Re-upload the intended PDF to retry.</p>}
        {historyLoading ? <p role="status">Loading history…</p> : historyError ? <p role="alert">{historyError}</p> :
          !revisions.length ? <p>No successfully indexed revisions yet.</p> :
          <ol className="revision-list">{revisions.map((version) => <li key={version.id}>
            <div><strong>Revision {version.revision}</strong>{version.is_current && <span className="current-revision">Current</span>}<small>{dateLabel(version.indexed_at)} · {sizeLabel(version.size_bytes)}</small></div>
            <div className="revision-actions">
              <code title={version.sha256}>{version.sha256.slice(0, 12)}</code>
              <button className="outline-action" type="button" onClick={(event) => { event.currentTarget.focus(); setViewer({ documentId: detail.id, versionId: version.id, filename: detail.filename }); }}>View PDF</button>
            </div>
          </li>)}</ol>}
        <p className="library-footnote">Only the current revision is searchable in the existing document assistant.</p>
      </section>}
      {active && viewer && <DocumentViewer key={viewer.versionId} target={viewer} onClose={() => setViewer(null)} />}
    </>
  );
}
