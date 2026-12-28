from pydantic import BaseModel, Field
from typing import List, Optional, Literal
from pydantic import field_validator

class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=16000)

class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    chat_history: Optional[List[Message]] = Field(default_factory=list, max_length=12)

    @field_validator("message")
    @classmethod
    def non_blank(cls, value: str):
        if not value.strip():
            raise ValueError("Question cannot be blank")
        return value.strip()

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