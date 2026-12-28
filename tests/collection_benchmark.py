"""Synthetic collection benchmark: catalogue and real Chroma with local embeddings."""
import json
import math
from pathlib import Path
import statistics
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.core.document_registry import DocumentRegistry


def stats(times):
    times = sorted(times)
    return {"median_ms": round(statistics.median(times)*1000, 2),
            "p95_ms": round(times[math.ceil(len(times)*0.95)-1]*1000, 2)}


def catalogue(root, count=1000):
    registry = DocumentRegistry(root / "registry.sqlite")
    registry.initialize()
    start = perf_counter()
    for i in range(count):
        path = root / f"record-{i:04}.pdf"
        path.write_bytes(f"%PDF-synthetic-{i}".encode())
        registry.complete(registry.begin(path))
    elapsed = perf_counter()-start
    times = []
    for _ in range(25):
        start = perf_counter()
        rows = registry.list_documents()
        times.append(perf_counter()-start)
        assert len(rows) == count
    result = {"documents": count, "indexing_seconds": round(elapsed,2), "list": stats(times)}
    print("CATALOGUE", json.dumps(result), flush=True)
    return result


def vector(root, count=250, chunks=20):
    from hashlib import sha256
    from langchain_core.embeddings import Embeddings
    from langchain_community.vectorstores import Chroma
    from app.core.retrieval import DocumentIndex
    class SyntheticEmbeddings(Embeddings):
        def embed_query(self, text):
            digest = sha256(text.encode()).digest()
            return [(b-127.5)/127.5 for b in digest]
        def embed_documents(self, texts):
            return [self.embed_query(text) for text in texts]
    store = Chroma(collection_name="bench", persist_directory=str(root / "vector"), embedding_function=SyntheticEmbeddings())
    index = DocumentIndex(store, SimpleNamespace(split_text=lambda text: [text]))
    start = perf_counter()
    def pages(i):
        return [{"source": f"record-{i:04}.pdf", "page_number": j+1,
                 "text": f"synthetic item {i} page {j}"} for j in range(chunks)]
    for i in range(count):
        index.replace(pages(i))
    elapsed = perf_counter()-start
    assert len(store.get(include=[])["ids"]) == count*chunks
    times = []
    for i in range(100):
        query = f"synthetic item {i % count} page {i % chunks}"
        start = perf_counter()
        results = index.search(query)
        times.append(perf_counter()-start)
        assert results and results[0].page_content == query, "Exact synthetic vector not returned"
    replacement_start = perf_counter()
    index.replace([{"source": "record-0000.pdf", "page_number": 1, "text": "replacement item zero"}])
    assert len(store.get(include=[])["ids"]) == (count-1)*chunks+1
    result = {"documents":count,"passages":count*chunks,"indexing_seconds":round(elapsed,2),
              "search":stats(times),"replace_ms":round((perf_counter()-replacement_start)*1000,2)}
    print("VECTOR", json.dumps(result), flush=True)
    return result


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        result = {"catalogue": catalogue(root), "vector": vector(root)}
        output = Path("test-artifacts/collection-benchmark.json")
        output.parent.mkdir(exist_ok=True)
        output.write_text(json.dumps(result, indent=2)+"\n")
