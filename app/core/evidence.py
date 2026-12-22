"""Keep source attribution and retrieved passages request-local."""
from hashlib import sha256


def chunk_id(text, meta):
    key = f"{meta['source']}\0{meta['page_number']}\0{text}"
    return sha256(key.encode()).hexdigest()


def page_chunks(pages, splitter):
    for page in pages:
        for text in splitter.split_text(page["text"]):
            if text.strip():
                yield text, {"source":page["source"],"page_number":page["page_number"]}


def evidence(documents):
    seen=set()
    sources=[]
    for doc in documents:
        name=doc.metadata.get("source","Unknown")
        page=doc.metadata.get("page_number")
        text=doc.page_content.strip()
        ref=(name,page,text)
        if not text or name=="initialization" or ref in seen:
            continue
        seen.add(ref)
        sources.append({"file_name":name,"page_number":page,"text":text})
    return sources


def context(sources):
    return "\n\n".join(
        f"[{i}] {s['file_name']} (page {s['page_number'] or '?'})\n{s['text']}"
        for i,s in enumerate(sources,1)
    )
