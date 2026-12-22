from app.core.uploads import staged_pdf, InvalidPDF, TooLarge
from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import logging

from app.core.pdf_processor import process_pdf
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
    allow_origins=["http://localhost:3000"],  
    allow_credentials=True,
    allow_methods=["*"], 
    allow_headers=["*"],  
)

# Initialize RAG pipeline
rag_pipeline = None

@app.on_event("startup")
async def startup_event():
    global rag_pipeline
    try:
        rag_pipeline = RAGPipeline()
        logger.info("RAG pipeline initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize RAG pipeline: {str(e)}")
        raise

@app.get("/")
async def root():
    return {"message": "Welcome to the RAG Chatbot API"}

@app.post("/upload-pdf/")
async def upload_pdf(file: UploadFile = File(...)):
    """
    Upload a PDF file to be processed and added to the knowledge base
    """
    try:
        async with staged_pdf(file) as path:
            if not await process_pdf(str(path), rag_pipeline):
                raise HTTPException(status_code=422, detail="Could not index the PDF. Check the text and the indexing service.")
            return {"message": f"PDF '{path.name}' uploaded and processed successfully"}
    except TooLarge as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except InvalidPDF as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except HTTPException:
        raise
    except OSError as exc:
        logger.exception("PDF storage failed")
        raise HTTPException(status_code=500, detail="File storage is unavailable.") from exc
    finally:
        await file.close()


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
        logger.error(f"Error generating response: {str(e)}")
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
        logger.error(f"Error generating response: {str(e)}")
        raise HTTPException(status_code=500, detail="The assistant could not respond. Check the service and retry.")

if __name__ == "__main__":
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True) 