from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field
from ..models.ticket import TicketPriority, TicketStatus
from .message import MessagePublic
from .user import UserPublic, TeamPublic

class TicketCreate(BaseModel):
    subject: str = Field(min_length=2, max_length=240)
    description: str = Field(min_length=1, max_length=20000)
    priority: TicketPriority = TicketPriority.medium
    category: str | None = Field(default=None, max_length=100)
    team_id: int | None = Field(default=None, gt=0)
    customer_id: int | None = Field(default=None, gt=0)

class TicketUpdate(BaseModel):
    subject: str | None = Field(default=None, min_length=2, max_length=240)
    description: str | None = Field(default=None, min_length=1, max_length=20000)
    priority: TicketPriority | None = None
    status: TicketStatus | None = None
    category: str | None = Field(default=None, max_length=100)
    assigned_agent_id: int | None = Field(default=None, gt=0)
    team_id: int | None = Field(default=None, gt=0)

class TicketPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    subject: str
    description: str
    customer_id: int
    created_by_id: int | None = None
    assigned_agent_id: int | None
    team_id: int | None
    priority: TicketPriority
    status: TicketStatus
    category: str | None
    created_at: datetime
    updated_at: datetime
    customer: UserPublic
    assigned_agent: UserPublic | None
    team: TeamPublic | None
    latest_message: MessagePublic | None = None
    ai_enabled: bool = True
    is_escalated: bool = False
    escalation_reason: str | None = None

class TicketPage(BaseModel):
    items: list[TicketPublic]
    total: int
    page: int
    page_size: int
