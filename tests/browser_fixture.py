"""Synthetic browser-test API. Never use this fixture as a deployed service."""
import asyncio
import os
from pathlib import Path
import sys
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

from app.api.documents import document_router
from app.core.document_registry import DocumentRegistry
from app.core.evidence import evidence
from app.core.retrieval import DocumentIndex
from app.models.chat import ChatRequest, ChatResponse
from test_retrieval import MemoryStore


def create_app(root: Path):
    registry = DocumentRegistry(root / "catalogue.sqlite")
    registry.initialize()
    index = DocumentIndex(MemoryStore(), SimpleNamespace(split_text=lambda text: [text]))

    class Pipeline:
        async def add_documents(self, pages):
            index.replace(pages)

    pipeline = Pipeline()
    app = FastAPI()
    app.add_middleware(
        CORSMiddleware, allow_origins=["http://localhost:3000"],
        allow_methods=["*"], allow_headers=["*"],
    )
    app.include_router(document_router(registry, lambda: pipeline, root / "pdfs"))

    @app.get("/health")
    async def health():
        return {"status": "ready"}

    @app.post("/chat/", response_model=ChatResponse)
    async def chat(request: ChatRequest):
        # Deterministic test stand-in for generation; real index/evidence API.
        sources = evidence(await asyncio.to_thread(index.search, request.message))
        answer = sources[0]["text"].strip() + " [1]" if sources else "No documents indexed."
        return ChatResponse(response=answer, sources=sources)

    return app


if __name__ == "__main__":
    uvicorn.run(create_app(Path(os.environ["PAGETRACE_FIXTURE_DIR"])),
                host="127.0.0.1", port=8000, log_level="warning")
