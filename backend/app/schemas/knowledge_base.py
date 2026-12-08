from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field
from ..models import DocumentStatus

class DocumentPublic(BaseModel):
    id: str
    organization_id: int
    uploaded_by: int
    original_filename: str
    stored_filename: str
    file_type: str
    file_size: int
    processing_status: DocumentStatus
    chunk_count: int
    processing_error: str|None
    created_at: datetime
    updated_at: datetime
    preview: str|None = None
    model_config=ConfigDict(from_attributes=True)

class UploadError(BaseModel):
    filename: str
    error: str
class UploadResponse(BaseModel):
    documents: list[DocumentPublic]
    errors: list[UploadError] = Field(default_factory=list)

class KnowledgeStats(BaseModel):
    documents: int
    ready: int
    processing: int
    failed: int
    chunks: int
    vector_store_healthy: bool

class RAGChatRequest(BaseModel):
    ticket_id: int = Field(gt=0)
    message: str = Field(min_length=1,max_length=4000)

class SourceReference(BaseModel):
    document_id: str
    filename: str
    page_number: int|None = None
    chunk_index: int
    excerpt: str = Field(max_length=800)

class RAGChatResponse(BaseModel):
    answer: str
    sources: list[SourceReference] = Field(max_length=5)
    grounded: bool
    escalation_required: bool
    conversation_id: int
    ai_status: str
