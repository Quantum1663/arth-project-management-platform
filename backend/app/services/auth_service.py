"""Authentication business logic: register, login, refresh, logout."""
import logging
import uuid
from datetime import UTC, datetime

import jwt
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, UnauthorizedError
from app.core.security import (
    REFRESH,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models import RefreshToken, RevokedToken, User
from app.schemas.user import UserLogin, UserRegister
from app.services import activity_service as activity

logger = logging.getLogger(__name__)


def register(db: Session, data: UserRegister) -> User:
    if db.scalar(select(User).where(User.email == data.email)):
        raise ConflictError("An account with this email already exists")

    user = User(name=data.name, email=data.email, password_hash=hash_password(data.password))
    db.add(user)
    db.flush()
    activity.record(db, user, "auth.registered", "created an account", entity_type="auth", entity_id=user.id)
    db.commit()
    db.refresh(user)
    logger.info("Registered user id=%s", user.id)
    return user


def _issue_tokens(db: Session, user: User, family_id: str) -> dict:
    """Create an access + refresh pair and remember the refresh token's id."""
    access, access_exp = create_access_token(user.id)
    refresh = create_refresh_token(user.id, family_id)
    db.add(RefreshToken(jti=refresh["jti"], family_id=family_id, user_id=user.id, expires_at=refresh["expires_at"]))
    return {
        "access_token": access,
        "expires_at": access_exp,
        "refresh_token": refresh["token"],
        "refresh_expires_at": refresh["expires_at"],
    }


def login(db: Session, data: UserLogin) -> tuple[User, dict]:
    user = db.scalar(select(User).where(User.email == data.email))
    # Same message for "no such email" and "wrong password", so an attacker
    # cannot use the login form to discover which emails are registered.
    if user is None or not verify_password(data.password, user.password_hash):
        # Audit failed attempts (useful for spotting password guessing)
        activity.record(db, user, "auth.login_failed", f"failed sign-in attempt for {data.email}",
                        entity_type="auth", details={"email": data.email})
        db.commit()
        raise UnauthorizedError("Invalid email or password")

    tokens = _issue_tokens(db, user, family_id=uuid.uuid4().hex)  # a new login starts a new family
    activity.record(db, user, "auth.login", "signed in", entity_type="auth", entity_id=user.id)
    db.commit()
    return user, tokens


def _revoke_family(db: Session, family_id: str) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )


def refresh(db: Session, refresh_token: str) -> tuple[User, dict]:
    """Exchange a valid refresh token for a new access + refresh pair (rotation)."""
    try:
        payload = decode_token(refresh_token, REFRESH)
    except jwt.ExpiredSignatureError:
        raise UnauthorizedError("Refresh token has expired, please log in again") from None
    except jwt.PyJWTError:
        raise UnauthorizedError("Invalid refresh token") from None

    stored = db.scalar(select(RefreshToken).where(RefreshToken.jti == payload["jti"]))
    if stored is None:
        raise UnauthorizedError("Invalid refresh token")

    if stored.revoked_at is not None:
        # This token was already used or revoked. If it shows up again, a copy
        # may have been stolen, so kill every token in its family.
        _revoke_family(db, stored.family_id)
        activity.record(db, db.get(User, stored.user_id), "auth.refresh_reuse_detected",
                        "a reused refresh token was blocked and all sessions from that sign-in were ended",
                        entity_type="auth", entity_id=stored.user_id)
        db.commit()
        logger.warning("Refresh token reuse detected for user=%s family=%s", stored.user_id, stored.family_id)
        raise UnauthorizedError("Refresh token has already been used, please log in again")

    user = db.get(User, stored.user_id)
    if user is None:
        raise UnauthorizedError("User no longer exists")

    stored.revoked_at = datetime.now(UTC)                   # one-time use
    tokens = _issue_tokens(db, user, stored.family_id)      # same family
    db.commit()
    return user, tokens


def logout(db: Session, token_payload: dict, refresh_token: str | None = None) -> None:
    # 1. Kill the current access token immediately
    expires_at = datetime.fromtimestamp(token_payload["exp"], tz=UTC)
    db.merge(RevokedToken(jti=token_payload["jti"], expires_at=expires_at))

    # 2. Kill the refresh token's whole family, so it can't mint new access tokens
    if refresh_token:
        try:
            payload = decode_token(refresh_token, REFRESH)
            stored = db.scalar(select(RefreshToken).where(RefreshToken.jti == payload["jti"]))
            if stored and str(stored.user_id) == token_payload["sub"]:
                _revoke_family(db, stored.family_id)
        except jwt.PyJWTError:
            pass  # an invalid refresh token is already useless
    user = db.get(User, int(token_payload["sub"]))
    activity.record(db, user, "auth.logout", "signed out", entity_type="auth", entity_id=user.id if user else None)
    db.commit()
