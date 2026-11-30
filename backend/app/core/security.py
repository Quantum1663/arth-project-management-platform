"""
Password hashing and JWT helpers.

- bcrypt adds a random salt to every hash and is deliberately slow,
  which makes brute-forcing stolen hashes expensive.
- JWTs are signed with JWT_SECRET_KEY, so the server can detect tampering.
"""
import uuid
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from app.core.config import settings


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=settings.BCRYPT_ROUNDS)).decode()


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode(), password_hash.encode())


def create_access_token(user_id: int) -> tuple[str, datetime]:
    now = datetime.now(UTC)
    expires_at = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": str(user_id),      # subject: who the token belongs to
        "iat": now,               # issued at
        "exp": expires_at,        # expiry — PyJWT rejects the token after this
        "jti": uuid.uuid4().hex,  # unique token id, used for logout
        "type": "access",
    }
    token = jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return token, expires_at


def decode_access_token(token: str) -> dict:
    """Verifies signature and expiry. Raises jwt.PyJWTError if invalid."""
    return jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM],  # pin the algorithm (prevents "alg: none" attacks)
        options={"require": ["sub", "exp", "iat", "jti"]},
    )
