import uvicorn
from app.utils.helpers import ensure_directory_exists
import os

if __name__ == "__main__":
    # Ensure necessary directories exist
    ensure_directory_exists("app/data/pdfs")
    ensure_directory_exists("app/data/vector_store")
    
    # Run the FastAPI application
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True) 