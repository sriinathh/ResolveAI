import logging
import re
from sqlalchemy.orm import Session
from ..models import Message, MessageType, Notification, Ticket, TicketStatus, User, UserRole
from .realtime_service import publish_notification, ticket_connections

logger=logging.getLogger("resolveai.ai")
HUMAN_REQUEST=re.compile(r"\b(human|person|real agent|live agent|support agent|speak to (a )?(person|human|agent)|talk to (a )?(person|human|agent)|representative)\b",re.I)
APPROVAL_TERMS=("refund","chargeback","cancel my order","cancel my subscription","delete my account","change my email","change my password","close my account")

def explicit_human_request(text: str) -> bool:
    return bool(HUMAN_REQUEST.search(text))

def requires_human_approval(text: str) -> bool:
    lowered=text.casefold()
    return any(term in lowered for term in APPROVAL_TERMS)

def escalate_ticket(db: Session, ticket: Ticket, actor: User, reason: str) -> None:
    ticket.is_escalated=True
    ticket.ai_enabled=False
    ticket.escalation_reason=reason.strip()[:500]
    if ticket.status == TicketStatus.open:
        ticket.status=TicketStatus.pending
    db.add(Message(ticket_id=ticket.id,sender_id=actor.id,message_text=f"AI escalation: {ticket.escalation_reason}",message_type=MessageType.internal_note))
    recipients=set()
    if ticket.assigned_agent_id:
        recipients.add(ticket.assigned_agent_id)
    if ticket.team:
        recipients.update(member.id for member in ticket.team.members if member.role in (UserRole.agent,UserRole.admin) and member.is_active)
    if not recipients:
        recipients.update(row.id for row in db.query(User.id).filter(User.organization_id==ticket.organization_id,User.role.in_([UserRole.agent,UserRole.admin]),User.is_active.is_(True)).all())
    created_notifications=[]
    for user_id in recipients:
        notification=Notification(user_id=user_id,ticket_id=ticket.id,title=f"Human follow-up requested for #{ticket.id}",message=ticket.escalation_reason[:500])
        db.add(notification);created_notifications.append(notification)
    db.commit()
    db.refresh(ticket)
    for notification in created_notifications:
        db.refresh(notification)
        publish_notification(notification)
    ticket_connections.publish(ticket.id, {"type":"ticket_escalated","ticket_id":ticket.id})
    logger.info("AI escalation created ticket_id=%s actor_id=%s",ticket.id,actor.id)

def register_ai_failure(db: Session, ticket: Ticket, actor: User, reason: str, threshold: int = 3) -> bool:
    ticket.ai_failure_count += 1
    if ticket.ai_failure_count >= threshold:
        escalate_ticket(db,ticket,actor,reason)
        return True
    db.commit()
    db.refresh(ticket)
    return False
