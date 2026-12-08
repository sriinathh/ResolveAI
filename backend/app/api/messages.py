from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload
from ..core.dependencies import get_current_user
from ..database import get_db
from ..models import Message, User
from ..schemas.message import MessageCreate, MessagePublic
from ..services.message_service import create_message
from ..services.ticket_service import require_ticket

router = APIRouter(prefix="/api/tickets/{ticket_id}/messages", tags=["messages"])

@router.get("", response_model=list[MessagePublic])
def list_messages(ticket_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    ticket = require_ticket(db,user,ticket_id)
    query = db.query(Message).options(joinedload(Message.sender)).filter(Message.ticket_id == ticket.id)
    if user.role.value == "customer": query = query.filter(Message.message_type != "internal_note")
    return query.order_by(Message.created_at, Message.id).all()

@router.post("", response_model=MessagePublic, status_code=201)
def post_message(ticket_id: int, payload: MessageCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    ticket = require_ticket(db,user,ticket_id)
    message = create_message(db,ticket,user,payload.message_text,payload.attachment_url,payload.message_type)
    return db.query(Message).options(joinedload(Message.sender)).filter(Message.id == message.id).first()
