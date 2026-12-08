from fastapi import APIRouter, Depends, HTTPException
from datetime import datetime
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session
from ..core.dependencies import get_current_user
from ..database import get_db
from ..models import Notification, User

class NotificationPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    ticket_id: int
    title: str
    message: str
    is_read: bool
    created_at: datetime

router = APIRouter(prefix="/api/notifications", tags=["notifications"])

@router.patch("/read-all")
def mark_all_read(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    count = db.query(Notification).filter(Notification.user_id == user.id, Notification.is_read.is_(False)).update({Notification.is_read: True}, synchronize_session=False)
    db.commit()
    return {"updated": count}

@router.get("", response_model=list[NotificationPublic])
def list_notifications(unread_only: bool = False, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    query = db.query(Notification).filter(Notification.user_id == user.id)
    if unread_only: query = query.filter(Notification.is_read.is_(False))
    return query.order_by(Notification.created_at.desc()).limit(100).all()

@router.patch("/{notification_id}/read", response_model=NotificationPublic)
def mark_read(notification_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    item = db.query(Notification).filter(Notification.id == notification_id, Notification.user_id == user.id).first()
    if not item: raise HTTPException(status_code=404, detail="Notification not found")
    item.is_read = True
    db.commit(); db.refresh(item)
    return item
