from fastapi import HTTPException
from sqlalchemy.orm import Session
from ..models import Message, MessageType, Notification, Ticket, User, UserRole
from .realtime_service import publish_notification, ticket_connections

def create_message(db: Session, ticket: Ticket, sender: User, text: str, attachment_url: str | None, requested_type: MessageType | None = None, commit: bool = True) -> Message:
    if requested_type == MessageType.internal_note and sender.role == UserRole.customer:
        raise HTTPException(status_code=403, detail="Customers cannot create internal notes")
    if sender.role == UserRole.customer:
        message_type = MessageType.customer
    elif requested_type == MessageType.internal_note:
        message_type = MessageType.internal_note
    elif requested_type == MessageType.AI:
        if sender.role not in (UserRole.admin, UserRole.agent):
            raise HTTPException(status_code=403, detail="Only support staff may submit AI messages")
        message_type = MessageType.AI
    else:
        message_type = MessageType.agent
    message = Message(ticket_id=ticket.id, sender_id=sender.id, message_text=text.strip(), message_type=message_type, attachment_url=attachment_url)
    db.add(message)
    if sender.role in (UserRole.agent, UserRole.admin) and message_type == MessageType.agent:
        ticket.ai_enabled=False
    if sender.role == UserRole.customer:
        recipients = [ticket.assigned_agent_id] if ticket.assigned_agent_id else []
        if not recipients and ticket.team:
            recipients = [member.id for member in ticket.team.members if member.role in (UserRole.agent, UserRole.admin)]
    else:
        recipients = [ticket.customer_id] if message_type != MessageType.internal_note else []
    created_notifications=[]
    for user_id in set(recipients):
        if user_id != sender.id:
            notification=Notification(user_id=user_id, ticket_id=ticket.id, title=f"New message on #{ticket.id}", message=text.strip()[:500])
            db.add(notification);created_notifications.append(notification)
    if commit:
        db.commit()
        db.refresh(message)
        ticket_connections.publish(ticket.id, {"type": "message_created", "ticket_id": ticket.id, "message_id": message.id})
        for notification in created_notifications:
            db.refresh(notification)
            publish_notification(notification)
    else:
        db.flush()
    return message
