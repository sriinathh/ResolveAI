from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from ..core.dependencies import get_current_user
from ..database import get_db
from ..models import User
from ..schemas.knowledge_base import UploadResponse
from ..services.document_management_service import (
    DuplicateDocumentError,
    UploadValidationError,
    create_upload,
)
from ..services.document_processor import process_document
from ..config import settings
from .knowledge_base import _admin, _public

router = APIRouter(prefix="/api/knowledge-base", tags=["knowledge-base"])
MAX_FILES_PER_REQUEST = 10


@router.post("/upload", response_model=UploadResponse, status_code=202)
async def upload_documents(
    background_tasks: BackgroundTasks,
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _admin(user)
    if not files:
        raise HTTPException(status_code=400, detail="Choose at least one document")
    if len(files) > MAX_FILES_PER_REQUEST:
        raise HTTPException(status_code=413, detail=f"Upload at most {MAX_FILES_PER_REQUEST} files at once")
    documents = []
    errors = []
    for upload in files:
        filename = upload.filename or "document"
        try:
            content = await upload.read(settings.max_upload_bytes + 1)
            doc = create_upload(db, user.organization_id, user.id, filename, content)
            documents.append(doc)
            background_tasks.add_task(process_document, doc.id)
        except (UploadValidationError, DuplicateDocumentError) as exc:
            errors.append({"filename": filename, "error": str(exc)})
        finally:
            await upload.close()
    if not documents and errors:
        raise HTTPException(status_code=400, detail=errors)
    return UploadResponse(documents=[_public(doc) for doc in documents], errors=errors)
