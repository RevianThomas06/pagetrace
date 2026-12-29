"use client";
import { FormEvent, useState, useEffect, useRef } from "react";
import { Send, FileText, Trash2, Square } from "lucide-react";
import DocumentViewer, { ViewerTarget } from "./DocumentViewer";
import { API_ENDPOINTS, apiFetch } from "../app/api/config";
type Source = { file_name: string; page_number?: number | null; text: string; document_id?: string | null; version_id?: string | null; evidence_id?: string | null };
type Entry = {
  role: "user" | "assistant";
  content: string;
  sources?: Source[];
};
type Mode = "Documents" | "General" | "Sample";
const examples: Source[] = [
  {
    file_name: "Field guide.pdf",
    page_number: 4,
    text: "Inspect the demonstration pump every 30 days. Record the inspection date in the maintenance log.",
  },
  {
    file_name: "Field guide.pdf",
    page_number: 7,
    text: "The shift lead reviews the maintenance log each Friday and signs off on incomplete entries.",
  },
  {
    file_name: "Field guide.pdf",
    page_number: 9,
    text: "Keep the equipment serial number and the inspection date together in each report.",
  },
];
function sample(q: string) {
  const terms = q
    .toLowerCase()
    .split(/[^a-z0-9]+/)
    .filter((t) => t.length > 3);
  const sources = examples.filter((s) =>
    terms.some((t) => s.text.toLowerCase().includes(t)),
  );
  return {
    sources,
    response:
      sources.map((s, i) => s.text + " [" + (i + 1) + "]").join("\n\n") ||
      "No match in the three sample excerpts. Try “maintenance log”.",
  };
}
function valid(s: any): s is Source {
  return (
    typeof s?.file_name === "string" &&
    typeof s?.text === "string" &&
    (s.page_number == null || (Number.isInteger(s.page_number) && s.page_number > 0)) &&
    (s.document_id == null || typeof s.document_id === "string") &&
    (s.version_id == null || typeof s.version_id === "string") &&
    (s.evidence_id == null || typeof s.evidence_id === "string")
  );
}
export default function ChatInterface({ mode, persistHistory = true }: { mode: Mode; persistHistory?: boolean }) {
  const demo = mode === "Sample",
    key = mode === "Documents" ? "rag-chatbot-history" : "cara-general-v2";
  const [viewer, setViewer] = useState<ViewerTarget | null>(null);
  const [entries, setEntries] = useState<Entry[]>([]),
    [input, setInput] = useState(""),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [ready, setReady] = useState(false),
    [memory, setMemory] = useState(false);
  const cancel = useRef<AbortController | null>(null),
    stream = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!demo && persistHistory) {
      try {
        const raw = JSON.parse(localStorage.getItem(key) || "[]");
        if (
          !Array.isArray(raw) ||
          !raw.every(
            (v) =>
              ["user", "assistant"].includes(v?.role) &&
              typeof v.content === "string" &&
              (!v.sources ||
                (Array.isArray(v.sources) && v.sources.every(valid))),
          )
        )
          throw Error();
        setEntries(raw);
      } catch {
        setMemory(true);
      }
    }
    setReady(true);
  }, [key, demo, persistHistory]);
  useEffect(() => {
    if (!demo && persistHistory && ready && !memory)
      try {
        localStorage.setItem(key, JSON.stringify(entries));
      } catch {
        setMemory(true);
      }
    if (stream.current) stream.current.scrollTop = stream.current.scrollHeight;
  }, [entries, demo, persistHistory, ready, key, memory]);
  async function ask(question: string) {
    const q = question.trim();
    if (!q || busy) return;
    const task = new AbortController();
    cancel.current = task;
    setBusy(true);
    setError("");
    try {
      let result: { response: string; sources: Source[] };
      if (demo) result = sample(q);
      else {
        const res = await apiFetch(
          mode === "General" ? API_ENDPOINTS.GENERAL_CHAT : API_ENDPOINTS.CHAT,
          {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            signal: task.signal,
            body: JSON.stringify({
              message: q,
              chat_history: entries
                .slice(-12)
                .map(({ role, content }) => ({ role, content })),
            }),
          },
        );
        if (!res.ok) throw Error();
        result = await res.json();
      }
      if (
        typeof result.response !== "string" ||
        !Array.isArray(result.sources) ||
        !result.sources.every(valid)
      )
        throw Error();
      setEntries((prev) => [
        ...prev,
        { role: "user", content: q },
        {
          role: "assistant",
          content: result.response,
          sources: result.sources,
        },
      ]);
      setInput("");
    } catch {
      setError(
        task.signal.aborted
          ? "Request cancelled. Your question is still here."
          : "Could not get an answer. Check the local API and try again. Sample mode works offline.",
      );
    } finally {
      setBusy(false);
      cancel.current = null;
    }
  }
  const sources = entries[entries.length - 1]?.sources || [];
  function openSource(source: Source) {
    if (source.document_id && source.version_id) {
      setViewer({ documentId: source.document_id, versionId: source.version_id, page: source.page_number ?? 1, filename: source.file_name });
    }
  }
  function sourceAction(source: Source) {
    return source.document_id && source.version_id ? (
      <button className="source-link" type="button" onClick={(event) => { event.currentTarget.focus(); openSource(source); }}>Open original page</button>
    ) : !demo && mode === "Documents" ? <small className="legacy-source">Original revision not recorded</small> : null;
  }
  function renderAnswer(entry: Entry) {
    return entry.content.split(/(\[\d+\])/g).map((part, index) => {
      const match = /^\[(\d+)\]$/.exec(part);
      const source = match && entry.sources?.[Number(match[1]) - 1];
      if (source && source.document_id && source.version_id) {
        return <button key={index} type="button" className="inline-citation" aria-label={`Open citation ${match?.[1]}: ${source.file_name}, page ${source.page_number ?? 1}`} onClick={(event) => { event.currentTarget.focus(); openSource(source); }}>{part}</button>;
      }
      return part;
    });
  }
  return (
    <>
      <div className="heading">
        <div>
          <small>
            {demo
              ? "FICTIONAL SAMPLE · LOCAL SEARCH"
              : mode === "Documents"
                ? "PDF RETRIEVAL"
                : "GENERAL CHAT"}
          </small>
          <h1>
            {demo
              ? "Explore a field guide"
              : mode === "Documents"
                ? "Ask your documents"
                : "General conversation"}
          </h1>
        </div>
        <button
          disabled={busy || !entries.length}
          onClick={() => {
            if (confirm("Clear this conversation?")) {
              setEntries([]);
              setError("");
            }
          }}
        >
          <Trash2 size={16} /> Clear chat
        </button>
      </div>
      <div className="desk">
        <section>
          <div className="stream" ref={stream} role="log" aria-label="Conversation" tabIndex={0}>
            {!entries.length && (
              <div className="blank">
                <BookMark />
                <h2>
                  {demo ? "Try a sample question" : "Start a conversation"}
                </h2>
                <p>
                  {demo
                    ? "Search three embedded excerpts without an API key."
                    : mode === "General"
                      ? "Ask without searching the document index."
                      : "Upload a PDF, then ask a question. Sample works without a backend."}
                </p>
              </div>
            )}
            {entries.map((e, i) => (
              <article className={e.role} key={i}>
                <small>{e.role === "user" ? "You" : "PageTrace"}</small>
                <p>{e.role === "assistant" ? renderAnswer(e) : e.content}</p>
                {e.sources?.length && i < entries.length - 1 ? (
                  <details>
                    <summary>Retrieved passages ({e.sources.length})</summary>
                    {e.sources.map((s, j) => (
                      <p key={j}>
                        [{j + 1}] {s.file_name} · p. {s.page_number || "—"} —{" "}
                        {s.text}
                        {sourceAction(s)}
                      </p>
                    ))}
                  </details>
                ) : null}
              </article>
            ))}
          </div>
          {demo && (
            <div className="suggest">
              {[
                "How often is the pump inspected?",
                "Who reviews the log?",
                "What goes in a report?",
              ].map((q) => (
                <button key={q} disabled={busy} onClick={() => ask(q)}>
                  {q}
                </button>
              ))}
            </div>
          )}
          {error && <p role="alert">{error}</p>}
          <form
            onSubmit={(e: FormEvent) => {
              e.preventDefault();
              ask(input);
            }}
          >
            <input
              aria-label="Question"
              maxLength={4000}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              disabled={busy}
              placeholder={busy ? "Looking for an answer…" : "Ask a question…"}
            />
            {busy ? (
              <button
                type="button"
                aria-label="Cancel request"
                onClick={() => cancel.current?.abort()}
              >
                <Square size={16} />
              </button>
            ) : (
              <button
                aria-label="Send question"
                type="submit"
                disabled={!input.trim()}
              >
                <Send size={18} />
              </button>
            )}
          </form>
        </section>
        <aside>
          <h2>
            {mode === "General" ? "About this mode" : "Retrieved passages"}
          </h2>
          {mode === "General" ? (
            <p>General chat uses the model without PDF retrieval.</p>
          ) : !sources.length ? (
            <p>Document references for your latest answer will appear here.</p>
          ) : (
            sources.map((s, i) => (
              <details key={i} open={i === 0}>
                <summary>
                  [{i + 1}] {s.file_name} · p. {s.page_number ?? "—"}
                </summary>
                <p>{s.text}</p>
                {sourceAction(s)}
              </details>
            ))
          )}
          <div className="note">
            {demo
              ? "Local keyword search. The answers quote sample text."
              : !persistHistory
                ? "This conversation stays in memory and is cleared when you sign out. The local API uses OpenAI services."
                : memory
                ? "History unavailable. This conversation stays in memory."
                : "History is saved in this browser. The local API uses OpenAI services."}
          </div>
        </aside>
      </div>
      {viewer && <DocumentViewer key={viewer.versionId + ":" + viewer.page} target={viewer} onClose={() => setViewer(null)} />}
    </>
  );
}
function BookMark() {
  return <FileText size={34} />;
}
