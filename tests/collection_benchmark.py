"""Synthetic collection benchmark: catalogue and real SQLite vector storage with local embeddings."""
import json
from concurrent.futures import ThreadPoolExecutor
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


def vector(root, count=1000, chunks=20, dimensions=1536):
    from hashlib import shake_256
    from app.core.vector_store import SQLiteVectorStore
    from app.core.retrieval import DocumentIndex
    class SyntheticEmbeddings:
        def embed_query(self, text):
            digest = shake_256(text.encode()).digest(dimensions)
            return [(b-127.5)/127.5 for b in digest]
        def embed_documents(self, texts):
            return [self.embed_query(text) for text in texts]
    store = SQLiteVectorStore(root / "vector.sqlite", SyntheticEmbeddings(), "synthetic")
    index = DocumentIndex(store, SimpleNamespace(split_text=lambda text: [text]))
    start = perf_counter()
    def pages(i):
        return [{"source": f"record-{i:04}.pdf", "page_number": j+1,
                 "text": f"synthetic item {i} page {j}"} for j in range(chunks)]
    for i in range(count):
        index.replace(pages(i))
    elapsed = perf_counter()-start
    assert store.count() == count*chunks
    times = []
    for i in range(100):
        query = f"synthetic item {(i * 997) % count} page {i % chunks}"
        start = perf_counter()
        results = index.search(query)
        times.append(perf_counter()-start)
        assert results and results[0].page_content == query, "Exact synthetic vector not returned"
    # Four simultaneous callers use the production index lock and local embeddings.
    def concurrent_query(i):
        query = f"synthetic item {(i * 991) % count} page {i % chunks}"
        start = perf_counter()
        results = index.search(query)
        duration = perf_counter() - start
        assert results and results[0].page_content == query
        return duration
    concurrent_start = perf_counter()
    with ThreadPoolExecutor(max_workers=4) as pool:
        concurrent_times = list(pool.map(concurrent_query, range(40)))
    concurrent_elapsed = perf_counter() - concurrent_start
    database_bytes = store.path.stat().st_size
    replacement_start = perf_counter()
    index.replace([{"source": "record-0000.pdf", "page_number": 1, "text": "replacement item zero"}])
    assert store.count() == (count-1)*chunks+1
    result = {"documents":count,"passages":count*chunks,"dimensions":dimensions,"indexing_seconds":round(elapsed,2),
              "search":stats(times), "concurrent_4_callers": {**stats(concurrent_times), "queries_per_second": round(40/concurrent_elapsed, 2)}, "database_bytes": database_bytes, "replace_ms":round((perf_counter()-replacement_start)*1000,2)}
    print("VECTOR", json.dumps(result), flush=True)
    return result


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        result = {"catalogue": catalogue(root), "vector": vector(root)}
        output = Path("test-artifacts/collection-benchmark.json")
        output.parent.mkdir(exist_ok=True)
        output.write_text(json.dumps(result, indent=2)+"\n")
