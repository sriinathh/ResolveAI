from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from ..core.dependencies import get_current_user
from ..database import get_db
from ..models import Team, Ticket, User, UserRole
from ..schemas.user import TeamCreate, TeamPublic, TeamUpdate

router = APIRouter(prefix="/api/teams", tags=["teams"])

@router.get("", response_model=list[TeamPublic])
def teams(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return db.query(Team).filter(Team.organization_id == user.organization_id).order_by(Team.name).all()

def _admin(user: User) -> None:
    if user.role != UserRole.admin:
        raise HTTPException(status_code=403, detail="Admin access is required")

@router.post("", response_model=TeamPublic, status_code=status.HTTP_201_CREATED)
def create_team(payload: TeamCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _admin(user)
    team = Team(name=payload.name.strip(), description=payload.description, organization_id=user.organization_id)
    db.add(team)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="A team with this name already exists") from exc
    db.refresh(team)
    return team

@router.patch("/{team_id}", response_model=TeamPublic)
def update_team(team_id: int, payload: TeamUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _admin(user)
    team = db.query(Team).filter_by(id=team_id, organization_id=user.organization_id).first()
    if not team:
        raise HTTPException(status_code=404, detail="Team not found")
    for key, value in payload.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(team, key, value.strip() if key == "name" else value)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="A team with this name already exists") from exc
    db.refresh(team)
    return team

@router.delete("/{team_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_team(team_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _admin(user)
    team = db.query(Team).filter_by(id=team_id, organization_id=user.organization_id).first()
    if not team:
        raise HTTPException(status_code=404, detail="Team not found")
    if db.query(Ticket.id).filter(Ticket.team_id == team.id).first():
        raise HTTPException(status_code=409, detail="Reassign this team's tickets before deleting it")
    db.delete(team)
    db.commit()
