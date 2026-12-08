from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import case, func
from sqlalchemy.orm import Session, joinedload, selectinload
from ..core.dependencies import get_current_user
from ..database import get_db
from ..models import Message, Ticket, TicketPriority, TicketStatus, User, UserRole
from ..schemas.ticket import TicketPublic
from ..services.ticket_service import ticket_access_query

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])

@router.get("/stats")
def stats(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    query = ticket_access_query(db,user).with_entities(Ticket.status,func.count(Ticket.id)).group_by(Ticket.status)
    counts = {status.value: count for status,count in query.all()}
    scoped=ticket_access_query(db,user)
    urgent,escalated=scoped.with_entities(func.coalesce(func.sum(case((Ticket.priority==TicketPriority.urgent,1),else_=0)),0),func.coalesce(func.sum(case((Ticket.is_escalated.is_(True),1),else_=0)),0)).first()
    customers=db.query(func.count(User.id)).filter_by(organization_id=user.organization_id,role=UserRole.customer).scalar()
    active_agents=db.query(func.count(User.id)).filter_by(organization_id=user.organization_id,role=UserRole.agent,is_active=True).scalar()
    return {"total": sum(counts.values()), "open": counts.get("open",0), "pending": counts.get("pending",0), "resolved": counts.get("resolved",0), "closed": counts.get("closed",0),"urgent":int(urgent or 0),"escalated":int(escalated or 0),"customers":int(customers or 0),"active_agents":int(active_agents or 0)}

@router.get("/recent-tickets", response_model=list[TicketPublic])
def recent_tickets(limit: int = 10, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    limit=max(1,min(limit,50))
    return ticket_access_query(db,user).options(joinedload(Ticket.customer),joinedload(Ticket.assigned_agent),joinedload(Ticket.team),selectinload(Ticket.messages).joinedload(Message.sender)).order_by(Ticket.updated_at.desc()).limit(limit).all()

@router.get("/agent-performance")
def agent_performance(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if user.role == UserRole.customer: raise HTTPException(status_code=403,detail="Support staff only")
    query=db.query(User.id,User.full_name,func.count(Ticket.id).label("ticket_count"),func.sum(case((Ticket.status==TicketStatus.resolved,1),else_=0)).label("resolved_count")).outerjoin(Ticket,(Ticket.assigned_agent_id==User.id)&(Ticket.organization_id==user.organization_id)).filter(User.role==UserRole.agent,User.organization_id==user.organization_id)
    if user.role != UserRole.admin: query=query.filter(User.id==user.id)
    return [{"agent_id":row.id,"full_name":row.full_name,"ticket_count":row.ticket_count,"resolved_count":row.resolved_count or 0} for row in query.group_by(User.id,User.full_name).all()]
