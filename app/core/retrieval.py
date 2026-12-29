"""Document replacement and query handling, independent of the model provider."""
import asyncio
import logging
import re
from threading import Lock

from app.core.evidence import chunk_id, context, evidence, page_chunks

logger = logging.getLogger(__name__)


class DocumentIndex:
    """Serialize searches and replacements for one local vector store."""

    def __init__(self, store, splitter):
        self.store = store
        self.splitter = splitter
        self.lock = Lock()

    def replace(self, pages):
        chunks = {chunk_id(text, meta): (text, meta)
                  for text, meta in page_chunks(pages, self.splitter)}
        if not chunks:
            raise ValueError("No text to index")
        names = {meta["source"] for _, meta in chunks.values()}
        if len(names) != 1:
            raise ValueError("Expected one PDF per replacement")
        name = names.pop()
        with self.lock:
            if hasattr(self.store, "replace_document"):
                return self.store.replace_document(name, chunks)
            old = set(self.store.get(where={"source": name}, include=["metadatas"])["ids"])
            added = [key for key in chunks if key not in old]
            stale = list(old.difference(chunks))
            try:
                if added:
                    texts, metadata = zip(*(chunks[key] for key in added))
                    self.store.add_texts(list(texts), metadatas=list(metadata), ids=added)
                if stale:
                    self.store.delete(ids=stale)
            except Exception:
                # A failed upsert may have written some of this revision.
                if added:
                    try:
                        self.store.delete(ids=added)
                    except Exception:
                        logger.exception("Index cleanup failed. Rebuild the affected index.")
                raise
        return len(chunks)

    def search(self, question):
        with self.lock:
            return self.store.similarity_search(question, k=6)


def checked_answer(answer, count):
    """Accept only single numbered references into this response's evidence."""
    if answer.strip() == "INSUFFICIENT_EVIDENCE":
        return "The retrieved passages don’t contain enough information to answer this question."
    valid = {str(i) for i in range(1, count + 1)}
    refs = re.findall(r"\[([^\[\]]*)\]", answer)
    if (refs and answer.count("[") == answer.count("]") == len(refs)
            and all(ref in valid for ref in refs)):
        return answer
    return ("I couldn’t verify the references for this answer. "
            "Review the retrieved passages or try a more specific question.")


async def document_answer(query, history, index, rewrite, make_chain):
    question = query
    if history and rewrite:
        try:
            rewritten = await asyncio.wait_for(rewrite(query, history), timeout=8)
            question = rewritten.strip() or query
        except Exception:
            logger.warning("Follow-up rewrite unavailable. Searching the original question.")
    sources = evidence(await asyncio.to_thread(index.search, question))
    if not sources:
        return "No matching passages. Upload a text-based PDF first.", []
    response = await make_chain().ainvoke({
        "context": context(sources), "history": history, "question": query,
    })
    return checked_answer(response, len(sources)), sources
