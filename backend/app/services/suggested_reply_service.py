from pydantic import ValidationError
from sqlalchemy.orm import Session
from ..models import Ticket
from ..schemas.ai import SuggestedReplies
from .groq_service import GroqInvalidResponseError, GroqService, get_groq_service
from .prompt_service import compact_ticket_context, format_messages, history_payload, object_schema, reply_suggestion_system_prompt

REPLY_SCHEMA=object_schema({"professional":{"type":"string"},"friendly":{"type":"string"},"short":{"type":"string"}},["professional","friendly","short"])

def suggest_replies(db: Session,ticket: Ticket,service: GroqService | None=None) -> SuggestedReplies:
    context=compact_ticket_context(ticket,history_payload(db,ticket,include_internal=True))
    result=(service or get_groq_service()).complete_json("suggest_replies",reply_suggestion_system_prompt(),f"Draft three editable replies for this ticket. Do not send them.\n{context}",REPLY_SCHEMA,max_tokens=1000)
    try: return SuggestedReplies.model_validate(result)
    except ValidationError as exc: raise GroqInvalidResponseError("Groq returned invalid reply suggestions") from exc
