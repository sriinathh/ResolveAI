import logging
import threading
import time
from collections import deque
from sqlalchemy.orm import Session
from ..models import Message, MessageType, Ticket, User
from ..schemas.ai import AIChatResponse
from .escalation_service import escalate_ticket, explicit_human_request, register_ai_failure, requires_human_approval
from .sentiment_service import is_seriously_frustrated
from .groq_service import GroqInvalidResponseError, GroqService, GroqServiceError, get_groq_service
from .prompt_service import chat_system_prompt, compact_ticket_context, history_payload, object_schema
from .realtime_service import ticket_connections

logger=logging.getLogger("resolveai.ai")
MAX_REQUESTS_PER_MINUTE=12
FAILURE_ESCALATION_THRESHOLD=3
LOW_CONFIDENCE_THRESHOLD=0.42
_requests: dict[int,deque[float]]={}
_request_lock=threading.Lock()

class AIRateLimitError(Exception):
    pass

def enforce_ai_rate_limit(user_id: int) -> None:
    now=time.monotonic()
    with _request_lock:
        user_requests=_requests.setdefault(user_id,deque())
        while user_requests and now-user_requests[0]>=60:
            user_requests.popleft()
        if len(user_requests)>=MAX_REQUESTS_PER_MINUTE:
            raise AIRateLimitError("AI request limit reached")
        user_requests.append(now)

def clear_rate_limits() -> None:
    with _request_lock: _requests.clear()

CHAT_SCHEMA=object_schema({
    "answer":{"type":"string"},
    "suggested_actions":{"type":"array","items":{"type":"string"}},
    "escalation_required":{"type":"boolean"},
    "confidence":{"type":"number"},
    "escalation_reason":{"type":"string"},
},["answer","suggested_actions","escalation_required","confidence","escalation_reason"])

def _validate_decision(data: dict) -> dict:
    required={"answer","suggested_actions","escalation_required","confidence","escalation_reason"}
    if set(data)!=required or not isinstance(data["answer"],str) or not isinstance(data["suggested_actions"],list) or not all(isinstance(item,str) for item in data["suggested_actions"]):
        raise ValueError("invalid response structure")
    confidence=data["confidence"]
    if not isinstance(confidence,(float,int)) or not 0<=confidence<=1:
        raise ValueError("invalid response confidence")
    if not isinstance(data["escalation_required"],bool) or not isinstance(data["escalation_reason"],str):
        raise ValueError("invalid escalation fields")
    answer=data["answer"].strip()
    if not answer or len(answer)>3000:
        raise ValueError("invalid answer length")
    return {**data,"answer":answer,"suggested_actions":[item.strip()[:160] for item in data["suggested_actions"][:4] if item.strip()]}

def _save_ai_message(db: Session,ticket: Ticket,customer: User,text: str) -> None:
    message=Message(ticket_id=ticket.id,sender_id=customer.id,message_text=text,message_type=MessageType.AI)
    db.add(message)
    db.commit()
    db.refresh(message)
    ticket_connections.publish(ticket.id, {"type":"message_created","ticket_id":ticket.id,"message_id":message.id})

def _escalated_response(db: Session,ticket: Ticket,customer: User,reason: str,answer: str) -> AIChatResponse:
    if not ticket.is_escalated:
        escalate_ticket(db,ticket,customer,reason)
    _save_ai_message(db,ticket,customer,answer)
    return AIChatResponse(answer=answer,conversation_id=ticket.id,suggested_actions=[],escalation_required=True,ai_status="escalated")

def respond_to_customer(db: Session,ticket: Ticket,customer: User,message: str,service: GroqService | None=None) -> AIChatResponse:
    enforce_ai_rate_limit(customer.id)
    if not ticket.ai_enabled or ticket.is_escalated:
        from .message_service import create_message
        create_message(db,ticket,customer,message,None)
        logger.info("AI skipped after human takeover ticket_id=%s user_id=%s",ticket.id,customer.id)
        return AIChatResponse(answer="",conversation_id=ticket.id,suggested_actions=[],escalation_required=False,ai_status="human_takeover")

    from .message_service import create_message
    last_message=db.query(Message).filter(Message.ticket_id==ticket.id).order_by(Message.created_at.desc(),Message.id.desc()).first()
    is_retry=ticket.ai_failure_count>0 and last_message is not None and last_message.sender_id==customer.id and last_message.message_type==MessageType.customer and last_message.message_text==message
    if not is_retry:
        create_message(db,ticket,customer,message,None)

    if explicit_human_request(message):
        return _escalated_response(db,ticket,customer,"Customer explicitly requested a human teammate.","Iâ€™ve notified the support team. A person will follow up with you here.")
    if requires_human_approval(message):
        return _escalated_response(db,ticket,customer,"Customer request requires human review.","This request needs review by a support teammate. Iâ€™ve sent it to the team for follow-up.")
    if is_seriously_frustrated(message):
        return _escalated_response(db,ticket,customer,"Customer expressed serious frustration.","Iâ€™m sorry this has been frustrating. Iâ€™ve notified the support team so a person can help.")

    context=compact_ticket_context(ticket,history_payload(db,ticket,include_internal=False))
    prompt=f"Use this ticket and recent customer-visible conversation as context. The latest customer message is included in the conversation.\n{context}"
    try:
        result=(service or get_groq_service()).complete_json("customer_chat",chat_system_prompt(),prompt,CHAT_SCHEMA,max_tokens=900)
        decision=_validate_decision(result)
    except GroqServiceError as error:
        escalated=register_ai_failure(db,ticket,customer,"AI support could not complete the response.",FAILURE_ESCALATION_THRESHOLD)
        logger.warning("AI chat failed ticket_id=%s user_id=%s failure_type=%s",ticket.id,customer.id,type(error).__name__)
        if escalated:
            answer="The support assistant is temporarily unavailable. Your message is saved, and the support team has been notified."
            _save_ai_message(db,ticket,customer,answer)
            return AIChatResponse(answer=answer,conversation_id=ticket.id,suggested_actions=[],escalation_required=True,ai_status="escalated")
        raise
    except (ValueError,TypeError) as cause:
        error=GroqInvalidResponseError("Groq returned an invalid chat response")
        escalated=register_ai_failure(db,ticket,customer,"AI support returned an invalid response.",FAILURE_ESCALATION_THRESHOLD)
        logger.warning("AI chat response invalid ticket_id=%s user_id=%s",ticket.id,customer.id)
        if escalated:
            answer="The support assistant is temporarily unavailable. Your message is saved, and the support team has been notified."
            _save_ai_message(db,ticket,customer,answer)
            return AIChatResponse(answer=answer,conversation_id=ticket.id,suggested_actions=[],escalation_required=True,ai_status="escalated")
        raise error from cause

    if decision["escalation_required"] or decision["confidence"]<LOW_CONFIDENCE_THRESHOLD:
        reason=decision["escalation_reason"].strip() or "AI confidence was too low to answer safely."
        return _escalated_response(db,ticket,customer,reason,"Iâ€™ve asked a support teammate to review this and follow up with you here.")

    ticket.ai_failure_count=0
    _save_ai_message(db,ticket,customer,decision["answer"])
    logger.info("AI response stored ticket_id=%s user_id=%s",ticket.id,customer.id)
    return AIChatResponse(answer=decision["answer"],conversation_id=ticket.id,suggested_actions=decision["suggested_actions"],escalation_required=False,ai_status="generated")


