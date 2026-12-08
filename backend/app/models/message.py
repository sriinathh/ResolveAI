import enum
from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, Enum, ForeignKey, Integer, String, Text, Index, JSON
from sqlalchemy.orm import relationship
from ..database import Base

class MessageType(str, enum.Enum):
    customer = "customer"
    agent = "agent"
    AI = "AI"
    internal_note = "internal_note"

class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (Index("ix_messages_ticket_created", "ticket_id", "created_at"),)
    id = Column(Integer, primary_key=True)
    ticket_id = Column(Integer, ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True)
    sender_id = Column(Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    message_text = Column(Text, nullable=False)
    message_type = Column(Enum(MessageType, native_enum=False, length=20, create_constraint=True, name="message_type"), nullable=False)
    attachment_url = Column(String(1000))
    source_references = Column(JSON, nullable=False, default=list)
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc), index=True)
    ticket = relationship("Ticket", back_populates="messages")
    sender = relationship("User")


