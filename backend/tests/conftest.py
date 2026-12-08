import os
os.environ.setdefault("JWT_SECRET_KEY","test-only-secret-key-with-more-than-32-bytes")
os.environ.setdefault("DATABASE_URL","sqlite://")
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app
from app.core.security import hash_password, create_access_token
from app.models import Organization, Team, Ticket, TicketPriority, TicketStatus, User, UserRole

@pytest.fixture()
def client():
    engine=create_engine("sqlite://",connect_args={"check_same_thread":False},poolclass=StaticPool)
    TestingSession=sessionmaker(bind=engine,autoflush=False,autocommit=False,expire_on_commit=False)
    Base.metadata.create_all(engine)
    db=TestingSession()
    org=Organization(id=1,name="ResolveAI")
    db.add(org);db.flush()
    sales=Team(name="Sales"); engineering=Team(name="Developers")
    admin=User(full_name="Admin Person",email="admin@example.com",hashed_password=hash_password("Admin-password-123!"),role=UserRole.admin)
    agent=User(full_name="Agent One",email="agent@example.com",hashed_password=hash_password("Agent-password-123!"),role=UserRole.agent)
    customer=User(full_name="Customer One",email="customer@example.com",hashed_password=hash_password("Customer-password-123!"),role=UserRole.customer)
    other=User(full_name="Other Customer",email="other@example.com",hashed_password=hash_password("Other-password-123!"),role=UserRole.customer)
    agent.teams.append(sales)
    db.add_all([sales,engineering,admin,agent,customer,other]);db.flush()
    ticket=Ticket(subject="Initial request",description="Initial description",customer_id=customer.id,assigned_agent_id=agent.id,team_id=sales.id,priority=TicketPriority.medium,status=TicketStatus.open,category="billing")
    other_ticket=Ticket(subject="Private request",description="Other description",customer_id=other.id,team_id=engineering.id,priority=TicketPriority.high,status=TicketStatus.pending)
    db.add_all([ticket,other_ticket]);db.commit()
    ids={"admin":admin.id,"agent":agent.id,"customer":customer.id,"other":other.id,"ticket":ticket.id,"other_ticket":other_ticket.id,"sales":sales.id,"engineering":engineering.id}
    db.close()
    def override_get_db():
        session=TestingSession()
        try: yield session
        finally: session.close()
    app.dependency_overrides[get_db]=override_get_db
    with TestClient(app) as test_client:
        test_client.test_ids=ids
        test_client.headers_by_role={role:{"Authorization":f"Bearer {create_access_token(str(user_id))}"} for role,user_id in [("admin",ids["admin"]),("agent",ids["agent"]),("customer",ids["customer"]),("other",ids["other"])]}
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine);engine.dispose()

def auth(client, role="customer"):
    return client.headers_by_role[role]


