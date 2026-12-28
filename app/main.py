from pathlib import Path
from app.api.documents import document_router
from app.core.document_registry import DocumentRegistry
from app.core.security import LOCAL_ORIGINS, add_local_guards
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import logging

from app.core.rag_pipeline import RAGPipeline
from app.models.chat import ChatRequest, ChatResponse

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="RAG Chatbot API",
    description="A Retrieval-Augmented Generation chatbot for technical documentation",
    version="1.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(LOCAL_ORIGINS),
    allow_credentials=False,
    allow_methods=["GET", "POST"], 
    allow_headers=["Content-Type"],  
)

add_local_guards(app)

# Initialize RAG pipeline
rag_pipeline = None
registry = DocumentRegistry(Path("app/data/documents.sqlite3"))
app.include_router(document_router(registry, lambda: rag_pipeline))

@app.on_event("startup")
async def startup_event():
    global rag_pipeline
    registry.initialize()
    try:
        rag_pipeline = RAGPipeline()
        logger.info("RAG pipeline initialized successfully")
    except Exception as e:
        logger.error("RAG initialization failed (%s)", type(e).__name__)
        raise

@app.get("/")
async def root():
    return {"message": "Welcome to the RAG Chatbot API"}

@app.post("/chat/", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """
    Chat with the RAG-powered chatbot
    """
    try:
        if not rag_pipeline:
            raise HTTPException(status_code=500, detail="RAG pipeline not initialized")
        
        answer, sources = await rag_pipeline.answer_with_sources(request.message, request.chat_history)
        return ChatResponse(response=answer, sources=sources)
    except Exception as e:
        logger.error("RAG request failed (%s)", type(e).__name__)
        raise HTTPException(status_code=500, detail="The assistant could not respond. Check the service and retry.")

@app.post("/general-chat/", response_model=ChatResponse)
async def general_chat(request: ChatRequest):
    """
    Chat with the general-purpose chatbot (not using RAG)
    """
    try:
        if not rag_pipeline:
            raise HTTPException(status_code=500, detail="RAG pipeline not initialized")
        
        # Get response from general chat
        response = await rag_pipeline.generate_general_response(request.message, request.chat_history)
        
        return ChatResponse(
            response=response,
            sources=[]  # No sources for general chat
        )
    except Exception as e:
        logger.error("RAG request failed (%s)", type(e).__name__)
        raise HTTPException(status_code=500, detail="The assistant could not respond. Check the service and retry.")

if __name__ == "__main__":
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True) 