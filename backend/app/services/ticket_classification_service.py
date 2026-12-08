from pydantic import ValidationError
from sqlalchemy.orm import Session
from ..models import Ticket
from ..schemas.ai import TicketClassification
from .groq_service import GroqInvalidResponseError, GroqService, get_groq_service
from .prompt_service import classification_system_prompt, compact_ticket_context, history_payload, object_schema
from .sentiment_service import Sentiment

CATEGORIES=["Billing","Technical Support","Account","Payment","Delivery","General Inquiry","Other"]
PRIORITIES=["Low","Medium","High","Urgent"]
CLASSIFICATION_SCHEMA=object_schema({
    "category":{"type":"string","enum":CATEGORIES},
    "priority":{"type":"string","enum":PRIORITIES},
    "sentiment":{"type":"string","enum":[item.value for item in Sentiment]},
    "summary":{"type":"string"},
    "explanation":{"type":"string"},
    "suggested_next_action":{"type":"string"},
},["category","priority","sentiment","summary","explanation","suggested_next_action"])

def classify_ticket(db: Session,ticket: Ticket,service: GroqService | None=None) -> TicketClassification:
    context=compact_ticket_context(ticket,history_payload(db,ticket,include_internal=True))
    prompt=f"Classify this support request from the supplied information only. Do not update the ticket.\n{context}"
    result=(service or get_groq_service()).complete_json("ticket_classification",classification_system_prompt(),prompt,CLASSIFICATION_SCHEMA,max_tokens=700)
    try: return TicketClassification.model_validate(result)
    except ValidationError as exc: raise GroqInvalidResponseError("Groq returned invalid classification fields") from exc
