from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.models.user import User
from app.schemas.user import UserCreate

def get_user_by_email(db: Session, email: str) -> User | None:
    query = select(User).where(User.email == email.lower())

    return db.scalar(query)

def create_user(db: Session, user_in: UserCreate) -> User:
    hashed_pw = hash_password(user_in.password)

    db_user = User(
        full_name=user_in.full_name,
        email=user_in.email.lower(),
        hashed_password=hashed_pw,
    )

    db.add(db_user)
    db.commit()
    db.refresh(db_user)

    return db_user

def authenticate_user(db: Session, email: str, password: str) -> User | None:
    user = get_user_by_email(db, email)
    if not user:
        return None

    if not verify_password(password, user.hashed_password):
        return None

    return user

def get_user_by_id(db: Session, user_id: int) -> User | None:
    return db.get(User, user_id)

def mark_verified(db: Session, user: User) -> User:
    user.is_verified = True

    db.commit()
    db.refresh(user)

    return user

def update_password(db: Session, user: User, new_password: str) -> User:
    user.hashed_password = hash_password(new_password)
    db.commit()
    db.refresh(user)

    return user
