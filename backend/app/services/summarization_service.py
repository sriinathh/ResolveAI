from pydantic import ValidationError
from sqlalchemy.orm import Session
from ..models import Ticket
from ..schemas.ai import TicketSummary
from .groq_service import GroqInvalidResponseError, GroqService, get_groq_service
from .prompt_service import compact_ticket_context, history_payload, object_schema, summary_system_prompt

SUMMARY_SCHEMA=object_schema({
    "problem_description":{"type":"string"},
    "important_customer_information":{"type":"array","items":{"type":"string"}},
    "previous_troubleshooting_steps":{"type":"array","items":{"type":"string"}},
    "current_ticket_status":{"type":"string"},
    "recommended_next_action":{"type":"string"},
},["problem_description","important_customer_information","previous_troubleshooting_steps","current_ticket_status","recommended_next_action"])

def summarize_ticket(db: Session,ticket: Ticket,service: GroqService | None=None) -> TicketSummary:
    context=compact_ticket_context(ticket,history_payload(db,ticket,include_internal=True))
    result=(service or get_groq_service()).complete_json("ticket_summary",summary_system_prompt(),f"Summarize this ticket for an authorized support agent.\n{context}",SUMMARY_SCHEMA,max_tokens=800)
    try: return TicketSummary.model_validate(result)
    except ValidationError as exc: raise GroqInvalidResponseError("Groq returned invalid summary fields") from exc
