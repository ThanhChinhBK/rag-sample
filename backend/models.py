from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from datetime import datetime

class FileUploadResponse(BaseModel):
    file_id: str
    filename: str
    message: str
    status: str

class DocumentChunk(BaseModel):
    id: Optional[int] = None
    file_id: str
    chunk_text: str
    embedding: List[float]
    metadata: Dict[str, Any]

class ChatMessage(BaseModel):
    message: str

class ChatResponse(BaseModel):
    response: str
    sources: List[Dict[str, Any]]

class ProcessingStatus(BaseModel):
    file_id: str
    status: str  # pending, processing, completed, failed
    message: Optional[str] = None
    processed_at: Optional[datetime] = None

class SearchResult(BaseModel):
    id: Optional[str] = None
    file_id: str
    filename: str
    chunk_text: str
    similarity_score: float
    search_type: Optional[str] = None  # 'vector', 'text', 'hybrid'
