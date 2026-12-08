import hashlib
import logging
import re
from pathlib import Path, PurePosixPath
from uuid import uuid4
from sqlalchemy.orm import Session
from ..config import settings
from ..models import DocumentStatus, KnowledgeDocument
from .document_loader import DocumentExtractionError, load_document
from .embedding_service import get_embedding_service
from .text_chunker import chunk_pages
from .vector_store import get_vector_store

logger=logging.getLogger("resolveai.knowledge")
ALLOWED={"pdf","docx","txt"}
class UploadValidationError(ValueError):pass
class DuplicateDocumentError(ValueError):pass

def safe_original_filename(filename: str|None) -> str:
    raw=(filename or "document").replace("\\","/")
    basename=PurePosixPath(raw).name
    basename=re.sub(r"[^\w.() -]","_",basename,flags=re.UNICODE).strip(" .")[:255]
    if not basename or basename in {".",".."}:raise UploadValidationError("The filename is invalid")
    return basename

def validate_upload(content: bytes,filename: str|None) -> tuple[str,str]:
    original=safe_original_filename(filename)
    ext=Path(original).suffix.lower().lstrip(".")
    if ext not in ALLOWED:raise UploadValidationError("Only PDF, DOCX, and TXT files are supported")
    if not content:raise UploadValidationError("The uploaded file is empty")
    if len(content)>settings.max_upload_bytes:raise UploadValidationError(f"File exceeds the {settings.max_upload_bytes//(1024*1024)} MB limit")
    if ext=="pdf" and not content.startswith(b"%PDF-"):raise UploadValidationError("The file content does not match a PDF")
    if ext=="docx":
        import io,zipfile
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as archive:
                if "word/document.xml" not in archive.namelist():raise UploadValidationError("The file content does not match a DOCX document")
        except zipfile.BadZipFile as exc:raise UploadValidationError("The file content does not match a DOCX document") from exc
    if ext=="txt":
        if b"\x00" in content:raise UploadValidationError("The TXT file contains binary data")
        try:content.decode("utf-8-sig")
        except UnicodeDecodeError:
            try:content.decode("cp1252")
            except UnicodeDecodeError as exc:raise UploadValidationError("The TXT file encoding is not supported") from exc
    return original,ext

def create_upload(db: Session,organization_id: int,user_id: int,filename: str,content: bytes) -> KnowledgeDocument:
    original,file_type=validate_upload(content,filename)
    digest=hashlib.sha256(content).hexdigest()
    if db.query(KnowledgeDocument.id).filter_by(organization_id=organization_id,sha256=digest).first():raise DuplicateDocumentError("This document has already been uploaded to this organization")
    document_id=str(uuid4());stored=f"{uuid4().hex}.{file_type}"
    settings.knowledge_upload_dir.mkdir(parents=True,exist_ok=True)
    path=settings.knowledge_upload_dir/stored
    path.write_bytes(content)
    doc=KnowledgeDocument(id=document_id,organization_id=organization_id,uploaded_by=user_id,original_filename=original,stored_filename=stored,file_type=file_type,file_size=len(content),sha256=digest,processing_status=DocumentStatus.processing)
    db.add(doc)
    try:db.commit();db.refresh(doc)
    except Exception:
        db.rollback();path.unlink(missing_ok=True);raise
    return doc

def process_document(document_id: str) -> None:
    from ..database import SessionLocal
    db=SessionLocal();doc=db.get(KnowledgeDocument,document_id)
    if not doc:db.close();return
    file_path=settings.knowledge_upload_dir/doc.stored_filename
    try:
        pages=load_document(file_path,doc.file_type)
        chunks=chunk_pages(pages)
        if not chunks:raise DocumentExtractionError("No text chunks were produced from this file")
        embeddings=get_embedding_service().embed([chunk.text for chunk in chunks])
        get_vector_store().upsert_document(doc.id,doc.organization_id,doc.original_filename,chunks,embeddings)
        doc.chunk_count=len(chunks);doc.processing_status=DocumentStatus.ready;doc.processing_error=None
        db.commit()
    except Exception as exc:
        try:get_vector_store().delete_document(doc.id)
        except Exception:logger.exception("Could not clear partial vectors document_id=%s",doc.id)
        doc.processing_status=DocumentStatus.failed;doc.chunk_count=0
        doc.processing_error=str(exc)[:1000] if isinstance(exc,(DocumentExtractionError,)) else "Document processing failed. Check local embedding and vector storage configuration."
        db.commit()
        logger.exception("Document processing failed document_id=%s",doc.id)
    finally:db.close()
