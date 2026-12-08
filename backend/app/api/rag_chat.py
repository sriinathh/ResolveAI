from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..core.dependencies import get_current_user
from ..database import get_db
from ..models import DocumentStatus, KnowledgeDocument, Message, MessageType, Ticket, User
from ..schemas.knowledge_base import RAGChatRequest,RAGChatResponse
from ..services.escalation_service import escalate_ticket
from ..services.message_service import create_message
from ..services.rag_service import RAGServiceError, answer_question
from ..services.ticket_service import require_ticket
from ..services.realtime_service import ticket_connections

router=APIRouter(prefix="/api/ai",tags=["rag"])

@router.post("/rag-chat",response_model=RAGChatResponse)
def rag_chat(payload: RAGChatRequest,db: Session=Depends(get_db),user: User=Depends(get_current_user)):
    if user.role.value != "customer":raise HTTPException(status_code=403,detail="RAG customer chat is available to customer accounts")
    ticket=require_ticket(db,user,payload.ticket_id)
    if ticket.customer.organization_id!=user.organization_id:raise HTTPException(status_code=404,detail="Ticket not found")
    last=db.query(Message).filter(Message.ticket_id==ticket.id).order_by(Message.created_at.desc(),Message.id.desc()).first()
    retry=last is not None and last.sender_id==user.id and last.message_type==MessageType.customer and last.message_text==payload.message.strip()
    if not retry:create_message(db,ticket,user,payload.message.strip(),None)
    if not ticket.ai_enabled or ticket.is_escalated:
        return RAGChatResponse(answer="",sources=[],grounded=False,escalation_required=False,conversation_id=ticket.id,ai_status="human_takeover")
    ready_document_ids=[row.id for row in db.query(KnowledgeDocument.id).filter_by(organization_id=user.organization_id,processing_status=DocumentStatus.ready).all()]
    try:result=answer_question(payload.message.strip(),user.organization_id,ticket,ready_document_ids=ready_document_ids)
    except RAGServiceError as exc:raise HTTPException(status_code=503,detail="Knowledge-based support is temporarily unavailable. Your message was saved; please retry.") from exc
    if result.escalation_required and result.ai_status=="no_context":
        escalate_ticket(db,ticket,user,"No sufficiently relevant organization documents were found for the customer question.")
    db.add(Message(ticket_id=ticket.id,sender_id=user.id,message_text=result.answer,message_type=MessageType.AI,source_references=[source.model_dump() for source in result.sources]))
    db.commit()
    ticket_connections.publish(ticket.id, {"type":"message_created","ticket_id":ticket.id})
    return result
