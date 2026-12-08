from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from ..core.dependencies import get_current_user
from ..database import get_db
from ..core.security import hash_password
from ..models import User, UserRole
from ..schemas.user import AgentCreate, AgentPublic, UserPublic, UserUpdate

router = APIRouter(prefix="/api/users", tags=["users"])

@router.get("/agents", response_model=list[AgentPublic])
def agents(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    return db.query(User).filter(User.organization_id == _user.organization_id, User.role.in_([UserRole.agent, UserRole.admin]), User.is_active.is_(True)).order_by(User.full_name).all()

def _require_admin(user: User) -> None:
    if user.role != UserRole.admin:
        raise HTTPException(status_code=403, detail="Admin access is required")

@router.get("", response_model=list[UserPublic])
def list_users(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _require_admin(user)
    return db.query(User).filter(User.organization_id == user.organization_id).order_by(User.created_at.desc()).all()

@router.post("", response_model=UserPublic, status_code=status.HTTP_201_CREATED)
def create_agent(payload: AgentCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _require_admin(user)
    email = str(payload.email).lower()
    if db.query(User.id).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    agent = User(full_name=payload.full_name.strip(), email=email, hashed_password=hash_password(payload.password), role=UserRole.agent, organization_id=user.organization_id)
    db.add(agent)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="An account with this email already exists") from exc
    db.refresh(agent)
    return agent

@router.get("/customers", response_model=list[AgentPublic])
def customers(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if user.role == UserRole.customer:
        raise HTTPException(status_code=403, detail="Support staff only")
    return db.query(User).filter(User.organization_id == user.organization_id, User.role == UserRole.customer, User.is_active.is_(True)).order_by(User.full_name).all()

@router.get("/{user_id}", response_model=UserPublic)
def get_user(user_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if user.role != UserRole.admin and user.id != user_id:
        raise HTTPException(status_code=403, detail="You can only view your own profile")
    target = db.query(User).filter_by(id=user_id, organization_id=user.organization_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found")
    return target

@router.patch("/{user_id}", response_model=UserPublic)
def update_user(user_id: int, payload: UserUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if user.role != UserRole.admin and user.id != user_id:
        raise HTTPException(status_code=403, detail="You can only update your own profile")
    target = db.query(User).filter_by(id=user_id, organization_id=user.organization_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found")
    changes = payload.model_dump(exclude_unset=True, exclude_none=True)
    if "is_active" in changes and user.role != UserRole.admin:
        raise HTTPException(status_code=403, detail="Only admins can change account activation")
    if changes.get("is_active") is False:
        if target.id == user.id:
            raise HTTPException(status_code=409, detail="An admin cannot deactivate their own account")
        if target.role == UserRole.admin:
            active_admins = db.query(User.id).filter_by(organization_id=user.organization_id, role=UserRole.admin, is_active=True).count()
            if active_admins <= 1:
                raise HTTPException(status_code=409, detail="The organization must keep at least one active admin")
    for key, value in changes.items():
        setattr(target, key, value.strip() if key == "full_name" else value)
    db.commit()
    db.refresh(target)
    return target

