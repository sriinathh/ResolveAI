from enum import Enum
from typing import Literal
from pydantic import BaseModel, Field

class AIChatRequest(BaseModel):
    ticket_id: int = Field(gt=0)
    message: str = Field(min_length=1, max_length=4000)

class AIChatResponse(BaseModel):
    answer: str
    conversation_id: int
    suggested_actions: list[str] = Field(default_factory=list, max_length=4)
    escalation_required: bool = False
    ai_status: Literal["generated", "escalated", "human_takeover"]

class TicketCategory(str, Enum):
    billing = "Billing"
    technical_support = "Technical Support"
    account = "Account"
    payment = "Payment"
    delivery = "Delivery"
    general_inquiry = "General Inquiry"
    other = "Other"

class TicketSentiment(str, Enum):
    positive = "Positive"
    neutral = "Neutral"
    negative = "Negative"
    frustrated = "Frustrated"

class TicketClassification(BaseModel):
    category: TicketCategory
    priority: Literal["Low", "Medium", "High", "Urgent"]
    sentiment: TicketSentiment
    summary: str = Field(min_length=1, max_length=500)
    explanation: str = Field(min_length=1, max_length=1000)
    suggested_next_action: str = Field(min_length=1, max_length=500)

class SuggestedReplies(BaseModel):
    professional: str = Field(min_length=1, max_length=1500)
    friendly: str = Field(min_length=1, max_length=1500)
    short: str = Field(min_length=1, max_length=800)

class TicketSummary(BaseModel):
    problem_description: str = Field(min_length=1, max_length=1000)
    important_customer_information: list[str] = Field(max_length=8)
    previous_troubleshooting_steps: list[str] = Field(max_length=10)
    current_ticket_status: str = Field(min_length=1, max_length=100)
    recommended_next_action: str = Field(min_length=1, max_length=500)

class EscalationRequest(BaseModel):
    reason: str = Field(default="Customer requested a human agent", min_length=1, max_length=500)
