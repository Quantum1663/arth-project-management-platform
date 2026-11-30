"""
Shared FastAPI dependencies.

`get_current_user` is what makes an endpoint "protected": add
`current_user: CurrentUser` to any route and FastAPI will reject the request
with 401 unless it carries a valid, non-revoked Bearer token.
"""
from typing import Annotated

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.exceptions import UnauthorizedError
from app.core.security import decode_access_token
from app.database.connection import get_db
from app.models import RevokedToken, User

bearer_scheme = HTTPBearer(auto_error=False)

DbSession = Annotated[Session, Depends(get_db)]


def get_token_payload(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: DbSession,
) -> dict:
    if credentials is None:
        raise UnauthorizedError("Authentication required")
    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.ExpiredSignatureError:
        raise UnauthorizedError("Token has expired") from None
    except jwt.PyJWTError:
        raise UnauthorizedError("Invalid token") from None

    if db.get(RevokedToken, payload["jti"]) is not None:
        raise UnauthorizedError("Token has been revoked")
    return payload


def get_current_user(
    payload: Annotated[dict, Depends(get_token_payload)], db: DbSession
) -> User:
    user = db.get(User, int(payload["sub"]))
    if user is None:
        raise UnauthorizedError("User no longer exists")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
TokenPayload = Annotated[dict, Depends(get_token_payload)]
