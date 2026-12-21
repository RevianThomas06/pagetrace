"""PageTrace: an offline, local PDF evidence desk."""
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
from threading import Lock
from urllib.parse import unquote, urlsplit
from uuid import uuid4
import argparse
import json
import math
import re

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent
MAX_PDF = 5 * 1024 * 1024
MAX_PAGES = 100
MAX_DOCS = 12
MAX_TEXT = 300_000
STOP = frozenset('a an and are as at be can do does for from how i in is it me of on or should that the to what when where which who with you your'.split())
WORD = re.compile(r"[\w]+", re.UNICODE)


def terms(s):
    return {w for w in WORD.findall(s.casefold()) if len(w) > 1 and w not in STOP}


@dataclass(frozen=True)
class Document:
    id: str
    title: str
    pages: tuple[str, ...]


class InputError(ValueError):
    pass


def extract_pdf(name, data):
    if len(data) > MAX_PDF:
        raise InputError("PDFs are limited to 5 MB.")
    if not name.lower().endswith(".pdf") or not data.startswith(b"%PDF-"):
        raise InputError("Choose a valid .pdf file.")
    try:
        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted:
            raise InputError("Password-protected PDFs aren’t supported.")
        if len(reader.pages) > MAX_PAGES:
            raise InputError("PDFs are limited to 100 pages.")
        pages, budget = [], MAX_TEXT
        for page in reader.pages:
            value = " ".join((page.extract_text() or "").split())
            if len(value) > budget:
                raise InputError("The PDF contains too much text. Try a smaller document.")
            budget -= len(value)
            pages.append(value)
    except InputError:
        raise
    except Exception as exc:
        raise InputError("This PDF couldn’t be read.") from exc
    if not any(pages):
        raise InputError("No selectable text found. OCR scanned PDFs first.")
    clean = re.split(r"[/\\]", name)[-1]
    clean = re.sub(r"[\x00-\x1f\x7f]", "", clean)[:140]
    return Document(uuid4().hex, clean, tuple(pages))


def search(documents, question, scope=None):
    keys = terms(question)
    if not keys:
        return []
    ranked = []
    for doc in documents:
        if scope and doc.id != scope:
            continue
        for page, value in enumerate(doc.pages, 1):
            if not value:
                continue
            sentences = re.split(r"(?<=[.!?])\s+", value)
            for ix, sentence in enumerate(sentences):
                overlap = keys & terms(sentence)
                if not overlap:
                    continue
                # Exact terms only. Favor coverage, then concentrated evidence.
                rank = (len(overlap) / len(keys), len(overlap) / math.sqrt(max(1, len(terms(sentence)))))
                excerpt = sentence[:470]
                ranked.append((rank, doc, page, ix, excerpt))
    ranked.sort(key=lambda r: (-r[0][0], -r[0][1], r[1].title.casefold(), r[2], r[3]))
    results, used = [], set()
    for rank, doc, page, _, excerpt in ranked:
        key = (doc.id, page)
        if key in used:
            continue
        used.add(key)
        results.append({"id":doc.id, "document":doc.title, "page":page, "excerpt":excerpt,
                        "coverage":round(rank[0]*100), "source":f"/api/source/{doc.id}/{page}"})
        if len(results) == 3:
            break
    return results


class Workspace:
    def __init__(self, demo=True):
        self.lock = Lock()
        self.docs = []
        if demo:
            for p in sorted((ROOT / "demo").glob("*.pdf")):
                self.docs.append(extract_pdf(p.name, p.read_bytes()))

    def snapshot(self):
        with self.lock:
            return list(self.docs)

    def add(self, name, content):
        doc = extract_pdf(name, content)
        with self.lock:
            if len(self.docs) >= MAX_DOCS:
                raise InputError("Workspace is full. Restart to clear uploaded documents.")
            self.docs.append(doc)
        return doc


def summary(doc):
    return {"id":doc.id,"title":doc.title,"pages":len(doc.pages)}


def make_handler(workspace):
    class Handler(BaseHTTPRequestHandler):
        def send(self, status, data, mime="application/json; charset=utf-8"):
            body = json.dumps(data, ensure_ascii=False).encode() if isinstance(data, (list, dict)) else data
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path = urlsplit(self.path).path
            static = {"/":("index.html","text/html"),"/style.css":("style.css","text/css"),"/app.js":("app.js","application/javascript")}
            if path in static:
                name, mime = static[path]
                return self.send(200, (ROOT / "web" / name).read_bytes(), mime+"; charset=utf-8")
            docs = workspace.snapshot()
            if path == "/api/documents":
                return self.send(200, [summary(d) for d in docs])
            match = re.fullmatch(r"/api/source/([a-f0-9]{32})/([0-9]{1,3})",path)
            if match:
                key, num = match[1], int(match[2])
                doc = next((d for d in docs if d.id == key), None)
                if doc and 1 <= num <= len(doc.pages):
                    return self.send(200, {"title":doc.title,"page":num,"text":doc.pages[num-1]})
            return self.send(404, {"error":"Not found."})

        def do_POST(self):
            path = urlsplit(self.path).path
            try:
                if path not in {"/api/documents","/api/search"}:
                    return self.send(404, {"error":"Not found."})
                limit = MAX_PDF if path == "/api/documents" else 3000
                size = int(self.headers.get("Content-Length","0"))
                if not 0 < size <= limit:
                    raise InputError("Request is empty or too large.")
                body = self.rfile.read(size)
                if path == "/api/documents":
                    if self.headers.get_content_type() != "application/pdf":
                        raise InputError("Send a PDF file.")
                    doc = workspace.add(unquote(self.headers.get("X-Filename","document.pdf")),body)
                    return self.send(201, summary(doc))
                query = json.loads(body)
                if not isinstance(query,dict) or not isinstance(query.get("question"),str):
                    raise InputError("Enter a question.")
                q = query["question"].strip()
                if not 1 <= len(q) <= 240:
                    raise InputError("Enter a question of up to 240 characters.")
                docs = workspace.snapshot()
                scope = query.get("document")
                if scope is not None and not any(scope == d.id for d in docs):
                    raise InputError("That document is not in this workspace.")
                results = search(docs,q,scope)
                return self.send(200, {"answer":results[0]["excerpt"] if results else None,"sources":results})
            except (ValueError, UnicodeError) as exc:
                return self.send(400, {"error":str(exc) if isinstance(exc,InputError) else "Invalid request."})
    return Handler


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port",type=int,default=8047)
    parser.add_argument("--empty",action="store_true",help="Start without fictional sample PDFs.")
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1",args.port), make_handler(Workspace(not args.empty))) as server:
        print(f"PageTrace: http://127.0.0.1:{args.port}",flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
