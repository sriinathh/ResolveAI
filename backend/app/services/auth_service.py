from sqlalchemy.orm import Session
from ..models import User, UserRole
from ..core.security import hash_password, verify_password

def register_customer(db: Session, full_name: str, email: str, password: str) -> User:
    user = User(full_name=full_name.strip(), email=email.lower(), hashed_password=hash_password(password), role=UserRole.customer)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user

def authenticate(db: Session, email: str, password: str) -> User | None:
    user = db.query(User).filter(User.email == email.lower()).first()
    if not user or not user.is_active or not verify_password(password, user.hashed_password):
        return None
    return user
