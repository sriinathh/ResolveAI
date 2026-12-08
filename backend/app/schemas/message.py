from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field
from ..models.message import MessageType
from .user import UserPublic

class MessageCreate(BaseModel):
    message_text: str = Field(min_length=1, max_length=20000)
    message_type: MessageType | None = None
    source_references: list[dict] = Field(default_factory=list)
    attachment_url: str | None = Field(default=None, max_length=1000)

class MessagePublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    ticket_id: int
    sender_id: int
    message_text: str
    message_type: MessageType
    source_references: list[dict] = Field(default_factory=list)
    attachment_url: str | None
    created_at: datetime
    sender: UserPublic



