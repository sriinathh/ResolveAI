from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..core.dependencies import get_current_user
from ..database import get_db
from ..models import Ticket, User, UserRole
from ..schemas.ai import AIChatRequest, AIChatResponse, EscalationRequest, SuggestedReplies, TicketClassification, TicketSummary
from ..services.ai_chat_service import AIRateLimitError, enforce_ai_rate_limit, respond_to_customer
from ..services.escalation_service import escalate_ticket
from ..services.groq_service import GroqServiceError
from ..services.summarization_service import summarize_ticket
from ..services.suggested_reply_service import suggest_replies
from ..services.ticket_classification_service import classify_ticket
from ..services.ticket_service import require_ticket

router=APIRouter(prefix="/api/ai",tags=["ai"])

def _limit(user: User) -> None:
    try: enforce_ai_rate_limit(user.id)
    except AIRateLimitError:
        raise HTTPException(status_code=429,detail="AI request limit reached. Please retry shortly.",headers={"Retry-After":"60"})

def _handle_provider_error(error: GroqServiceError):
    headers={"Retry-After":str(error.retry_after)} if error.retry_after else None
    raise HTTPException(status_code=error.status_code,detail=error.public_message,headers=headers) from error

def _staff_ticket(db: Session,user: User,ticket_id: int) -> Ticket:
    if user.role not in (UserRole.agent,UserRole.admin):
        raise HTTPException(status_code=403,detail="Support staff only")
    return require_ticket(db,user,ticket_id)

@router.post("/chat",response_model=AIChatResponse)
def customer_ai_chat(payload: AIChatRequest,db: Session=Depends(get_db),user: User=Depends(get_current_user)):
    if user.role != UserRole.customer:
        raise HTTPException(status_code=403,detail="AI customer chat is available to customer accounts")
    ticket=require_ticket(db,user,payload.ticket_id)
    try: return respond_to_customer(db,ticket,user,payload.message.strip())
    except AIRateLimitError:
        raise HTTPException(status_code=429,detail="AI request limit reached. Please retry shortly.",headers={"Retry-After":"60"})
    except GroqServiceError as error: _handle_provider_error(error)

@router.post("/classify-ticket/{ticket_id}",response_model=TicketClassification)
def classify(ticket_id: int,db: Session=Depends(get_db),user: User=Depends(get_current_user)):
    ticket=_staff_ticket(db,user,ticket_id);_limit(user)
    try: return classify_ticket(db,ticket)
    except GroqServiceError as error: _handle_provider_error(error)

@router.post("/suggest-reply/{ticket_id}",response_model=SuggestedReplies)
def suggestions(ticket_id: int,db: Session=Depends(get_db),user: User=Depends(get_current_user)):
    ticket=_staff_ticket(db,user,ticket_id);_limit(user)
    try: return suggest_replies(db,ticket)
    except GroqServiceError as error: _handle_provider_error(error)

@router.post("/summarize/{ticket_id}",response_model=TicketSummary)
def summarize(ticket_id: int,db: Session=Depends(get_db),user: User=Depends(get_current_user)):
    ticket=_staff_ticket(db,user,ticket_id);_limit(user)
    try: return summarize_ticket(db,ticket)
    except GroqServiceError as error: _handle_provider_error(error)

@router.post("/escalate/{ticket_id}")
def escalate(ticket_id: int,payload: EscalationRequest,db: Session=Depends(get_db),user: User=Depends(get_current_user)):
    if user.role not in (UserRole.agent,UserRole.admin,UserRole.customer):
        raise HTTPException(status_code=403,detail="Not permitted")
    ticket=require_ticket(db,user,ticket_id)
    if ticket.is_escalated:
        return {"ticket_id":ticket.id,"is_escalated":True,"ai_enabled":False,"status":ticket.status.value,"assigned_agent_id":ticket.assigned_agent_id}
    escalate_ticket(db,ticket,user,payload.reason)
    return {"ticket_id":ticket.id,"is_escalated":ticket.is_escalated,"ai_enabled":ticket.ai_enabled,"status":ticket.status.value,"assigned_agent_id":ticket.assigned_agent_id}
