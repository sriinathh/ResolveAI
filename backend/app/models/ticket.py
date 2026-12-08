import enum
from datetime import datetime, timezone
from sqlalchemy import Boolean, CheckConstraint, Column, DateTime, Enum, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import relationship
from ..database import Base

class TicketPriority(str, enum.Enum):
    low = "low"
    medium = "medium"
    high = "high"
    urgent = "urgent"

class TicketStatus(str, enum.Enum):
    open = "open"
    pending = "pending"
    resolved = "resolved"
    closed = "closed"

class Ticket(Base):
    __tablename__ = "tickets"
    __table_args__ = (Index("ix_tickets_status_updated", "status", "updated_at"), CheckConstraint("length(subject) > 0", name="ck_tickets_subject_nonempty"), CheckConstraint("length(description) > 0", name="ck_tickets_description_nonempty"))
    id = Column(Integer, primary_key=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, default=1, server_default="1", index=True)
    created_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    subject = Column(String(240), nullable=False)
    description = Column(Text, nullable=False)
    customer_id = Column(Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    assigned_agent_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), index=True)
    team_id = Column(Integer, ForeignKey("teams.id", ondelete="SET NULL"), index=True)
    priority = Column(Enum(TicketPriority, native_enum=False, length=20, create_constraint=True, name="ticket_priority"), nullable=False, default=TicketPriority.medium, index=True)
    status = Column(Enum(TicketStatus, native_enum=False, length=20, create_constraint=True, name="ticket_status"), nullable=False, default=TicketStatus.open, index=True)
    category = Column(String(100))
    ai_enabled = Column(Boolean, nullable=False, default=True, server_default="true")
    is_escalated = Column(Boolean, nullable=False, default=False, server_default="false")
    ai_failure_count = Column(Integer, nullable=False, default=0, server_default="0")
    escalation_reason = Column(String(500))
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    customer = relationship("User", foreign_keys=[customer_id])
    assigned_agent = relationship("User", foreign_keys=[assigned_agent_id], back_populates="assigned_tickets")
    team = relationship("Team", back_populates="tickets")
    messages = relationship("Message", back_populates="ticket", cascade="all, delete-orphan", order_by="Message.created_at")

    @property
    def latest_message(self):
        return next((message for message in reversed(self.messages) if message.message_type.value != "internal_note"), None)
