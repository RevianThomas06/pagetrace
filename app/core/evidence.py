"""Keep source attribution and retrieved passages request-local."""
from hashlib import sha256


def chunk_id(text, meta):
    key = f"{meta['source']}\0{meta['page_number']}\0{text}"
    if meta.get("document_id") and meta.get("version_id"):
        key = f"{meta['document_id']}\0{meta['version_id']}\0{key}"
    return sha256(key.encode()).hexdigest()


def page_chunks(pages, splitter):
    for page in pages:
        for text in splitter.split_text(page["text"]):
            if text.strip():
                metadata = {"source": page["source"], "page_number": page["page_number"]}
                if page.get("document_id") and page.get("version_id"):
                    metadata.update(document_id=page["document_id"], version_id=page["version_id"])
                yield text, metadata


def evidence(documents):
    seen=set()
    sources=[]
    for doc in documents:
        name=doc.metadata.get("source","Unknown")
        page=doc.metadata.get("page_number")
        text=doc.page_content.strip()
        document_id = doc.metadata.get("document_id")
        version_id = doc.metadata.get("version_id")
        ref=(name,page,text,document_id,version_id)
        if not text or name=="initialization" or ref in seen:
            continue
        seen.add(ref)
        source = {"file_name":name,"page_number":page,"text":text}
        if document_id and version_id:
            source.update(document_id=document_id, version_id=version_id,
                          evidence_id=chunk_id(doc.page_content, doc.metadata))
        sources.append(source)
    return sources


def context(sources):
    return "\n\n".join(
        f"[{i}] {s['file_name']} (page {s['page_number'] or '?'})\n{s['text']}"
        for i,s in enumerate(sources,1)
    )
