from fastapi import HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session
from ..models import Ticket, User, UserRole

def ticket_access_query(db: Session, user: User):
    query = db.query(Ticket).filter(Ticket.organization_id == user.organization_id)
    if user.role == UserRole.admin:
        return query
    if user.role == UserRole.customer:
        return query.filter(Ticket.customer_id == user.id)
    team_ids = [team.id for team in user.teams]
    return query.filter(or_(Ticket.assigned_agent_id == user.id, Ticket.team_id.in_(team_ids)))

def require_ticket(db: Session, user: User, ticket_id: int) -> Ticket:
    ticket = ticket_access_query(db, user).filter(Ticket.id == ticket_id).first()
    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return ticket
