"""Authentication business logic: register, login, logout."""
import logging
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, UnauthorizedError
from app.core.security import create_access_token, hash_password, verify_password
from app.models import RevokedToken, User
from app.schemas.user import UserLogin, UserRegister

logger = logging.getLogger(__name__)


def register(db: Session, data: UserRegister) -> User:
    if db.scalar(select(User).where(User.email == data.email)):
        raise ConflictError("An account with this email already exists")

    user = User(name=data.name, email=data.email, password_hash=hash_password(data.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    logger.info("Registered user id=%s", user.id)
    return user


def login(db: Session, data: UserLogin) -> tuple[User, str, datetime]:
    user = db.scalar(select(User).where(User.email == data.email))
    # Same message for "no such email" and "wrong password", so an attacker
    # cannot use the login form to discover which emails are registered.
    if user is None or not verify_password(data.password, user.password_hash):
        raise UnauthorizedError("Invalid email or password")

    token, expires_at = create_access_token(user.id)
    return user, token, expires_at


def logout(db: Session, token_payload: dict) -> None:
    expires_at = datetime.fromtimestamp(token_payload["exp"], tz=UTC)
    db.merge(RevokedToken(jti=token_payload["jti"], expires_at=expires_at))
    db.commit()
