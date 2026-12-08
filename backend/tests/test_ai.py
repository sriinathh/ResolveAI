import json
from types import SimpleNamespace
import pytest
from app.services.ai_chat_service import clear_rate_limits

class FakeGroq:
    def __init__(self, content): self.content=content; self.chat=SimpleNamespace(completions=SimpleNamespace(create=self.create))
    def create(self, **kwargs):
        assert kwargs["response_format"]["json_schema"]["strict"] is True
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(self.content)))])

@pytest.fixture(autouse=True)
def reset_ai_limits():
    clear_rate_limits()


def test_customer_ai_chat_persists_customer_and_assistant_messages(client,monkeypatch):
    from app.services import ai_chat_service
    fake=FakeGroq({"answer":"I can help with the invoice.","suggested_actions":["Share invoice number"],"escalation_required":False,"confidence":0.95,"escalation_reason":""})
    monkeypatch.setattr(ai_chat_service,"get_groq_service",lambda:__import__("app.services.groq_service",fromlist=["GroqService"]).GroqService(fake,"mock-model"))
    ticket=client.test_ids["ticket"]
    response=client.post("/api/ai/chat",headers=auth(client),json={"ticket_id":ticket,"message":"I need help with billing"})
    assert response.status_code==200
    assert response.json()["answer"]=="I can help with the invoice."
    assert response.json()["suggested_actions"]==["Share invoice number"]
    rows=client.get(f"/api/tickets/{ticket}/messages",headers=auth(client)).json()
    assert [row["message_type"] for row in rows]==["customer","AI"]


def test_customer_ai_chat_escalates_explicit_human_request_without_provider(client):
    response=client.post("/api/ai/chat",headers=auth(client),json={"ticket_id":client.test_ids["ticket"],"message":"Please connect me to a human agent"})
    assert response.status_code==200 and response.json()["ai_status"]=="escalated"
    ticket=client.get(f"/api/tickets/{client.test_ids['ticket']}",headers=auth(client)).json()
    assert ticket["is_escalated"] is True and ticket["ai_enabled"] is False


def test_staff_ai_tools_return_reviewable_data(client,monkeypatch):
    from app.api import ai
    monkeypatch.setattr(ai,"classify_ticket",lambda *args: {"category":"Billing","priority":"High","sentiment":"Frustrated","summary":"Invoice charged twice.","explanation":"Customer reports duplicate billing.","suggested_next_action":"Review recent invoice."})
    monkeypatch.setattr(ai,"suggest_replies",lambda *args: {"professional":"We are checking this.","friendly":"Sorry about that!","short":"We will investigate."})
    monkeypatch.setattr(ai,"summarize_ticket",lambda *args: {"problem_description":"Duplicate invoice charge.","important_customer_information":[],"previous_troubleshooting_steps":[],"current_ticket_status":"open","recommended_next_action":"Review invoice."})
    ticket=client.test_ids["ticket"]; headers=auth(client,"agent")
    classify=client.post(f"/api/ai/classify-ticket/{ticket}",headers=headers)
    suggest=client.post(f"/api/ai/suggest-reply/{ticket}",headers=headers)
    summary=client.post(f"/api/ai/summarize/{ticket}",headers=headers)
    assert classify.status_code==200 and classify.json()["sentiment"]=="Frustrated"
    assert suggest.status_code==200 and suggest.json()["short"]=="We will investigate."
    assert summary.status_code==200 and summary.json()["problem_description"]=="Duplicate invoice charge."
    assert client.get(f"/api/tickets/{ticket}",headers=headers).json()["priority"]=="medium"


def test_customer_cannot_run_staff_ai_tools_and_invalid_ticket(client):
    assert client.post(f"/api/ai/classify-ticket/{client.test_ids['ticket']}",headers=auth(client)).status_code==403
    assert client.post("/api/ai/summarize/9999",headers=auth(client,"agent")).status_code==404




def auth(client, role='customer'):
    return client.headers_by_role[role]




def test_provider_failures_are_truthful_then_escalate(client,monkeypatch):
    from app.services import ai_chat_service
    from app.services.groq_service import GroqUnavailableError
    class Unavailable:
        def complete_json(self,*args,**kwargs): raise GroqUnavailableError("provider unavailable")
    monkeypatch.setattr(ai_chat_service,"get_groq_service",lambda:Unavailable())
    payload={"ticket_id":client.test_ids["ticket"],"message":"I have a question about my bill"}
    first=client.post("/api/ai/chat",headers=auth(client),json=payload)
    second=client.post("/api/ai/chat",headers=auth(client),json=payload)
    third=client.post("/api/ai/chat",headers=auth(client),json=payload)
    assert first.status_code==503 and "temporarily unavailable" in first.json()["detail"]
    assert second.status_code==503
    assert third.status_code==200 and third.json()["ai_status"]=="escalated"
    rows=client.get(f"/api/tickets/{client.test_ids['ticket']}/messages",headers=auth(client)).json()
    assert sum(row["message_type"]=="customer" for row in rows)==1
    assert rows[-1]["message_text"].startswith("The support assistant is temporarily unavailable")


def test_groq_service_requires_server_side_key(monkeypatch):
    from app.config import settings
    from app.services.groq_service import GroqConfigurationError, GroqService
    monkeypatch.setattr(settings,"groq_api_key","")
    with pytest.raises(GroqConfigurationError):
        GroqService()
