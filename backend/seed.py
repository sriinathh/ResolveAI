"""Seed local development accounts and inbox fixtures. Never use these passwords in production."""
from app.database import Base, SessionLocal, engine
from app.models import Message, MessageType, Organization, Team, Ticket, TicketPriority, TicketStatus, User, UserRole
from app.core.security import hash_password

USERS = [
    ("ResolveAI Admin", "admin@resolveai.com", "ResolveAI-dev-Admin-2026!", UserRole.admin),
    ("Maya Chen", "maya@resolveai.com", "ResolveAI-dev-Maya-2026!", UserRole.agent),
    ("Leo Park", "leo@resolveai.com", "ResolveAI-dev-Leo-2026!", UserRole.agent),
    ("Olivia Rhye", "olivia@example.com", "ResolveAI-dev-Olivia-2026!", UserRole.customer),
    ("James Okafor", "james@example.com", "ResolveAI-dev-James-2026!", UserRole.customer),
    ("Sofia Chen", "sofia@example.com", "ResolveAI-dev-Sofia-2026!", UserRole.customer),
]

def seed():
    Base.metadata.create_all(bind=engine)
    db=SessionLocal()
    if not db.query(Organization).filter_by(id=1).first(): db.add(Organization(id=1,name="ResolveAI")); db.commit()
    try:
        team_map={}
        for name in ("Sales","Developers","Customer Success"):
            team=db.query(Team).filter_by(name=name).first()
            if not team:
                team=Team(name=name,description=f"{name} support queue")
                db.add(team); db.flush()
            team_map[name]=team
        user_map={}
        for full_name,email,password,role in USERS:
            user=db.query(User).filter_by(email=email).first()
            if not user:
                user=User(full_name=full_name,email=email,hashed_password=hash_password(password),role=role)
                db.add(user); db.flush()
            user_map[email]=user
        for user in (user_map["admin@resolveai.com"],user_map["maya@resolveai.com"]):
            for team in team_map.values():
                if team not in user.teams: user.teams.append(team)
        user_map["leo@resolveai.com"].teams.extend([team for team in [team_map["Developers"],team_map["Customer Success"]] if team not in user_map["leo@resolveai.com"].teams])
        db.flush()
        if db.query(Ticket).count()==0:
            examples=[
                ("Getting started with Resolve","Hi! I just signed up and need help setting up our workspace.","olivia@example.com","maya@resolveai.com","Customer Success",TicketPriority.high),
                ("API connection error","I am seeing an error when syncing my account.","james@example.com","leo@resolveai.com","Developers",TicketPriority.medium),
                ("Requesting an invoice","Could you send me an invoice for last month?","sofia@example.com","maya@resolveai.com","Sales",TicketPriority.low),
            ]
            for subject,description,customer_email,agent_email,team_name,priority in examples:
                ticket=Ticket(subject=subject,description=description,customer_id=user_map[customer_email].id,assigned_agent_id=user_map[agent_email].id,team_id=team_map[team_name].id,priority=priority,status=TicketStatus.open,category=team_name)
                db.add(ticket); db.flush()
                db.add(Message(ticket_id=ticket.id,sender_id=user_map[customer_email].id,message_text=description,message_type=MessageType.customer))
        db.commit()
        print("Development data ready. Log in with one of the credentials in backend/README.md.")
    finally:
        db.close()

if __name__=="__main__": seed()

