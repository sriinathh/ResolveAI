from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, Enum, ForeignKey, Integer, String, Text, BigInteger, UniqueConstraint
from sqlalchemy.orm import relationship
from ..database import Base
import enum

class DocumentStatus(str, enum.Enum):
    pending = "pending"
    processing = "processing"
    ready = "ready"
    failed = "failed"

class KnowledgeDocument(Base):
    __tablename__ = "knowledge_documents"
    __table_args__ = (UniqueConstraint("organization_id", "sha256", name="uq_knowledge_document_org_sha256"),)
    id = Column(String(36), primary_key=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    uploaded_by = Column(Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    original_filename = Column(String(255), nullable=False)
    stored_filename = Column(String(80), nullable=False, unique=True)
    file_type = Column(String(12), nullable=False)
    file_size = Column(BigInteger, nullable=False)
    sha256 = Column(String(64), nullable=False)
    processing_status = Column(Enum(DocumentStatus, native_enum=False, length=20, name="document_status"), nullable=False, default=DocumentStatus.pending, index=True)
    chunk_count = Column(Integer, nullable=False, default=0)
    processing_error = Column(Text)
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    organization = relationship("Organization", back_populates="documents")
    uploader = relationship("User")
