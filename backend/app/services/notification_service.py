from sqlalchemy.orm import Session

from ..models import Notification, Ticket, User, UserRole


def notify_support_team(db: Session, ticket: Ticket, title: str, message: str, exclude_user_id: int | None = None) -> list[Notification]:
    recipients=set()
    if ticket.assigned_agent_id:
        recipients.add(ticket.assigned_agent_id)
    if ticket.team:
        recipients.update(member.id for member in ticket.team.members if member.role in (UserRole.agent,UserRole.admin) and member.is_active)
    if not recipients:
        recipients.update(row.id for row in db.query(User.id).filter(User.organization_id==ticket.organization_id,User.role.in_([UserRole.agent,UserRole.admin]),User.is_active.is_(True)).all())
    notifications=[]
    for user_id in recipients:
        if user_id==exclude_user_id:continue
        notification=Notification(user_id=user_id,ticket_id=ticket.id,title=title,message=message[:500])
        db.add(notification);notifications.append(notification)
    return notifications
