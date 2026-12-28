from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any

class Message(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    message: str
    chat_history: Optional[List[Message]] = Field(default_factory=list)

class Source(BaseModel):
    file_name: str
    page_number: Optional[int] = None
    text: str
    document_id: Optional[str] = None
    version_id: Optional[str] = None
    evidence_id: Optional[str] = None

class ChatResponse(BaseModel):
    response: str
    sources: List[Source] = Field(default_factory=list) 