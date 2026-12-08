from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session
from ..core.dependencies import get_current_user
from ..database import get_db
from ..config import settings
from ..models import DocumentStatus, KnowledgeDocument, User, UserRole
from ..schemas.knowledge_base import DocumentPublic, KnowledgeStats
from ..services.vector_store import VectorStoreError, get_vector_store

router=APIRouter(prefix="/api/knowledge-base",tags=["knowledge-base"])

def _admin(user: User):
    if user.role!=UserRole.admin:raise HTTPException(status_code=403,detail="Knowledge base administration requires an admin account")

def _document(db: Session,user: User,document_id: str) -> KnowledgeDocument:
    doc=db.query(KnowledgeDocument).filter_by(id=document_id,organization_id=user.organization_id).first()
    if not doc:raise HTTPException(status_code=404,detail="Document not found")
    return doc

def _public(doc: KnowledgeDocument,preview: str|None=None) -> DocumentPublic:
    return DocumentPublic.model_validate({**{key:getattr(doc,key) for key in ("id","organization_id","uploaded_by","original_filename","stored_filename","file_type","file_size","processing_status","chunk_count","processing_error","created_at","updated_at")},"preview":preview})

@router.get("/documents",response_model=list[DocumentPublic])
def list_documents(db: Session=Depends(get_db),user: User=Depends(get_current_user)):
    rows=db.query(KnowledgeDocument).filter_by(organization_id=user.organization_id).order_by(KnowledgeDocument.created_at.desc()).all()
    return [_public(doc) for doc in rows]

@router.get("/documents/{document_id}",response_model=DocumentPublic)
def get_document(document_id: str,db: Session=Depends(get_db),user: User=Depends(get_current_user)):
    doc=_document(db,user,document_id);preview=None
    if doc.processing_status==DocumentStatus.ready:
        try:preview=chr(10).join(get_vector_store().document_chunks(doc.id,user.organization_id))[:1800]

        except VectorStoreError as exc:raise HTTPException(status_code=503,detail="Document preview is temporarily unavailable") from exc
    return _public(doc,preview)

@router.delete("/documents/{document_id}",status_code=204)
def delete_document(document_id: str,db: Session=Depends(get_db),user: User=Depends(get_current_user)):
    _admin(user);doc=_document(db,user,document_id)
    try:get_vector_store().delete_document(doc.id)
    except VectorStoreError as exc:raise HTTPException(status_code=503,detail="Could not remove document vectors") from exc
    path=settings.knowledge_upload_dir/doc.stored_filename
    db.delete(doc);db.commit();path.unlink(missing_ok=True)

@router.post("/documents/{document_id}/reprocess",response_model=DocumentPublic,status_code=202)
def reprocess_document(document_id: str,background_tasks: BackgroundTasks,db: Session=Depends(get_db),user: User=Depends(get_current_user)):
    _admin(user);doc=_document(db,user,document_id)
    try:get_vector_store().delete_document(doc.id)
    except VectorStoreError as exc:raise HTTPException(status_code=503,detail="Could not reset indexed vectors") from exc
    doc.processing_status=DocumentStatus.processing;doc.processing_error=None;doc.chunk_count=0;db.commit();db.refresh(doc)
    background_tasks.add_task(process_document,doc.id)
    return _public(doc)

@router.get("/stats",response_model=KnowledgeStats)
def knowledge_stats(db: Session=Depends(get_db),user: User=Depends(get_current_user)):
    rows=db.query(KnowledgeDocument.processing_status,func.count(KnowledgeDocument.id),func.coalesce(func.sum(KnowledgeDocument.chunk_count),0)).filter_by(organization_id=user.organization_id).group_by(KnowledgeDocument.processing_status).all()
    counts={status.value:(count,chunks) for status,count,chunks in rows}
    try:healthy=get_vector_store().health()
    except VectorStoreError:healthy=False
    return KnowledgeStats(documents=sum(value[0] for value in counts.values()),ready=counts.get("ready",(0,0))[0],processing=sum(counts.get(s,(0,0))[0] for s in ("pending","processing")),failed=counts.get("failed",(0,0))[0],chunks=sum(value[1] for value in counts.values()),vector_store_healthy=healthy)



