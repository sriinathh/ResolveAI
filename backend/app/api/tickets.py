from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload, selectinload
from ..core.dependencies import get_current_user, require_roles
from ..database import get_db
from ..models import Message, Notification, Team, Ticket, TicketPriority, TicketStatus, User, UserRole
from ..schemas.ticket import TicketCreate, TicketPage, TicketPublic, TicketUpdate
from ..services.message_service import create_message
from ..services.ticket_service import require_ticket, ticket_access_query
from ..services.realtime_service import publish_notification, ticket_connections
from ..services.notification_service import notify_support_team

router = APIRouter(prefix="/api/tickets", tags=["tickets"])

@router.get("", response_model=TicketPage)
def list_tickets(search: str | None = Query(default=None, max_length=200), page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100), status_filter: TicketStatus | None = Query(default=None, alias="status"), priority: TicketPriority | None = None, assigned_agent_id: int | None = Query(default=None, gt=0), team_id: int | None = Query(default=None, gt=0), unassigned: bool = False, created_by_me: bool = False, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    query = ticket_access_query(db, user)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(or_(Ticket.subject.ilike(term), Ticket.description.ilike(term), Ticket.category.ilike(term)))
    if status_filter: query = query.filter(Ticket.status == status_filter)
    if priority: query = query.filter(Ticket.priority == priority)
    if assigned_agent_id is not None: query = query.filter(Ticket.assigned_agent_id == assigned_agent_id)
    if team_id is not None: query = query.filter(Ticket.team_id == team_id)
    if unassigned: query = query.filter(Ticket.assigned_agent_id.is_(None))
    if created_by_me: query = query.filter(Ticket.created_by_id == user.id)
    total = query.count()
    items = query.options(joinedload(Ticket.customer), joinedload(Ticket.assigned_agent), joinedload(Ticket.team), selectinload(Ticket.messages).joinedload(Message.sender)).order_by(Ticket.updated_at.desc(), Ticket.id.desc()).offset((page-1)*page_size).limit(page_size).all()
    return {"items": items, "total": total, "page": page, "page_size": page_size}

@router.post("", response_model=TicketPublic, status_code=201)
def create_ticket(payload: TicketCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if user.role == UserRole.customer:
        customer_id = user.id
    else:
        customer_id = payload.customer_id
        if customer_id is None:
            raise HTTPException(status_code=422, detail="customer_id is required for staff-created tickets")
        customer = db.query(User).filter_by(id=customer_id, organization_id=user.organization_id).first()
        if not customer or customer.role != UserRole.customer:
            raise HTTPException(status_code=422, detail="customer_id must belong to an existing customer")
    team = db.query(Team).filter_by(id=payload.team_id, organization_id=user.organization_id).first() if payload.team_id else None
    if payload.team_id and not team: raise HTTPException(status_code=422, detail="Team not found")
    ticket = Ticket(organization_id=user.organization_id, created_by_id=user.id, subject=payload.subject.strip(), description=payload.description.strip(), customer_id=customer_id, assigned_agent_id=user.id if user.role in (UserRole.agent,UserRole.admin) else None, priority=payload.priority, category=payload.category, team_id=payload.team_id, status=TicketStatus.open)
    db.add(ticket); db.flush()
    first_message=create_message(db,ticket,user,payload.description.strip(),None,commit=False)
    creation_notifications=[]
    if user.role==UserRole.customer:
        creation_notifications=notify_support_team(db,ticket,f"New ticket #{ticket.id}",payload.subject.strip(),exclude_user_id=user.id)
    db.commit(); db.refresh(ticket); db.refresh(first_message)
    for notification in creation_notifications:
        db.refresh(notification);publish_notification(notification)
    ticket_connections.publish(ticket.id, {"type":"message_created","ticket_id":ticket.id,"message_id":first_message.id})
    return db.query(Ticket).options(joinedload(Ticket.customer), joinedload(Ticket.assigned_agent), joinedload(Ticket.team), selectinload(Ticket.messages).joinedload(Message.sender)).filter(Ticket.id == ticket.id).first()

@router.get("/{ticket_id}", response_model=TicketPublic)
def get_ticket(ticket_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return db.query(Ticket).options(joinedload(Ticket.customer), joinedload(Ticket.assigned_agent), joinedload(Ticket.team)).filter(Ticket.id == require_ticket(db,user,ticket_id).id).first()

@router.patch("/{ticket_id}", response_model=TicketPublic)
def update_ticket(ticket_id: int, payload: TicketUpdate, db: Session = Depends(get_db), user: User = Depends(require_roles(UserRole.admin, UserRole.agent))):
    ticket = require_ticket(db,user,ticket_id)
    previous_assignment=(ticket.assigned_agent_id,ticket.team_id)
    for key,value in payload.model_dump(exclude_unset=True).items():
        if key == "assigned_agent_id" and value is not None:
            agent = db.query(User).filter_by(id=value, organization_id=user.organization_id).first()
            if not agent or agent.role not in (UserRole.agent,UserRole.admin): raise HTTPException(status_code=422,detail="assigned_agent_id must belong to a support agent")
        if key == "team_id" and value is not None and not db.query(Team.id).filter_by(id=value, organization_id=user.organization_id).first(): raise HTTPException(status_code=422,detail="Team not found")
        setattr(ticket,key,value)
    customer_notification=Notification(user_id=ticket.customer_id,ticket_id=ticket.id,title=f"Ticket #{ticket.id} updated",message="Your support ticket has been updated.")
    db.add(customer_notification)
    assignment_notifications=[]
    if previous_assignment!=(ticket.assigned_agent_id,ticket.team_id):
        assignment_notifications=notify_support_team(db,ticket,f"Ticket #{ticket.id} assigned", "A ticket was assigned or moved to your queue.",exclude_user_id=user.id)
    db.commit()
    db.refresh(customer_notification);publish_notification(customer_notification)
    for notification in assignment_notifications:
        db.refresh(notification);publish_notification(notification)
    ticket_connections.publish(ticket.id, {"type":"ticket_updated","ticket_id":ticket.id})
    return db.query(Ticket).options(joinedload(Ticket.customer), joinedload(Ticket.assigned_agent), joinedload(Ticket.team), selectinload(Ticket.messages).joinedload(Message.sender)).populate_existing().filter(Ticket.id==ticket.id).first()

@router.delete("/{ticket_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_ticket(ticket_id: int, db: Session = Depends(get_db), user: User = Depends(require_roles(UserRole.admin))):
    ticket = require_ticket(db,user,ticket_id)
    db.delete(ticket); db.commit()
