from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from ..core.dependencies import get_current_user
from ..core.security import create_access_token
from ..database import get_db
from ..models import User
from ..schemas.auth import LoginRequest, TokenResponse
from ..schemas.user import UserRegister, UserPublic
from ..services.auth_service import authenticate, register_customer

router = APIRouter(prefix="/api/auth", tags=["auth"])

@router.post("/register", response_model=TokenResponse, status_code=201)
def register(payload: UserRegister, db: Session = Depends(get_db)):
    if db.query(User.id).filter(User.email == payload.email.lower()).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    try:
        user = register_customer(db, payload.full_name, payload.email, payload.password)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    return TokenResponse(access_token=create_access_token(str(user.id)), user=user)

@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = authenticate(db, payload.email, payload.password)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect email or password", headers={"WWW-Authenticate": "Bearer"})
    return TokenResponse(access_token=create_access_token(str(user.id)), user=user)

@router.get("/me", response_model=UserPublic)
def me(user: User = Depends(get_current_user)):
    return user
