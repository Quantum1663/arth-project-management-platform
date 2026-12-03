"""
Password hashing and JWT helpers.

- bcrypt adds a random salt to every hash and is deliberately slow,
  which makes brute-forcing stolen hashes expensive.
- JWTs are signed with JWT_SECRET_KEY, so the server can detect tampering.
- Two kinds of token:
    access  - short-lived (15 min), sent with every API request
    refresh - long-lived (7 days), only used to get a new access token
  The "type" claim stops one being used in place of the other.
"""
import uuid
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from app.core.config import settings

ACCESS = "access"
REFRESH = "refresh"


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=settings.BCRYPT_ROUNDS)).decode()


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode(), password_hash.encode())


def _create_token(user_id: int, token_type: str, lifetime: timedelta, extra: dict | None = None) -> dict:
    now = datetime.now(UTC)
    expires_at = now + lifetime
    jti = uuid.uuid4().hex
    payload = {
        "sub": str(user_id),      # subject: who the token belongs to
        "iat": now,               # issued at
        "exp": expires_at,        # expiry: PyJWT rejects the token after this
        "jti": jti,               # unique token id, used for logout / rotation
        "type": token_type,
        **(extra or {}),
    }
    token = jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return {"token": token, "jti": jti, "expires_at": expires_at}


def create_access_token(user_id: int) -> tuple[str, datetime]:
    t = _create_token(user_id, ACCESS, timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    return t["token"], t["expires_at"]


def create_refresh_token(user_id: int, family_id: str) -> dict:
    return _create_token(
        user_id, REFRESH, timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS), {"fam": family_id}
    )


def decode_token(token: str, expected_type: str) -> dict:
    """Verifies signature, expiry and token type. Raises jwt.PyJWTError if invalid."""
    payload = jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM],  # pin the algorithm (prevents "alg: none" attacks)
        options={"require": ["sub", "exp", "iat", "jti", "type"]},
    )
    if payload["type"] != expected_type:
        raise jwt.InvalidTokenError(f"Expected a {expected_type} token")
    return payload


def decode_access_token(token: str) -> dict:
    return decode_token(token, ACCESS)
