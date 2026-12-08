from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..core.dependencies import get_current_user
from ..database import get_db
from ..models import Ticket, TicketStatus, UserRole
from ..schemas.chat import ChatRequest
from ..services.message_service import create_message
from ..services.notification_service import notify_support_team
from ..services.realtime_service import publish_notification

router=APIRouter(prefix="/api/chat",tags=["chat"])

@router.post("")
def website_chat(payload: ChatRequest, db: Session=Depends(get_db), user=Depends(get_current_user)):
    if user.role != UserRole.customer:
        raise HTTPException(status_code=403,detail="Website chat is available to customer accounts")
    ticket=Ticket(subject="Website chat",description=payload.message.strip(),customer_id=user.id,status=TicketStatus.open,category="Website chat")
    db.add(ticket);db.flush()
    first_message=create_message(db,ticket,user,payload.message,None,commit=False)
    notifications=notify_support_team(db,ticket,f"New ticket #{ticket.id}","A customer started a website chat.",exclude_user_id=user.id)
    db.commit();db.refresh(ticket);db.refresh(first_message)
    for notification in notifications:
        db.refresh(notification);publish_notification(notification)
    return {"ticket_id":ticket.id,"message":"Your message has been sent. Our support team will follow up here."}
