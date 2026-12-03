"""Auth endpoints. Routers stay thin: validate input, call a service, shape the response."""
from fastapi import APIRouter, status

from app.core.deps import CurrentUser, DbSession, TokenPayload
from app.schemas.common import ApiResponse, ok
from app.schemas.user import LogoutIn, RefreshIn, TokenOut, UserLogin, UserOut, UserRegister
from app.services import auth_service

router = APIRouter(prefix="/api/auth", tags=["Auth"])


@router.post("/register", status_code=status.HTTP_201_CREATED, response_model=ApiResponse[UserOut])
def register(data: UserRegister, db: DbSession):
    user = auth_service.register(db, data)
    return ok(UserOut.model_validate(user), "Registration successful")


@router.post("/login", response_model=ApiResponse[TokenOut])
def login(data: UserLogin, db: DbSession):
    user, tokens = auth_service.login(db, data)
    return ok(TokenOut(**tokens, user=UserOut.model_validate(user)), "Login successful")


@router.post("/refresh", response_model=ApiResponse[TokenOut])
def refresh(data: RefreshIn, db: DbSession):
    """Exchange a refresh token for a new token pair. The old refresh token stops working."""
    user, tokens = auth_service.refresh(db, data.refresh_token)
    return ok(TokenOut(**tokens, user=UserOut.model_validate(user)), "Token refreshed")


@router.post("/logout", response_model=ApiResponse[None])
def logout(payload: TokenPayload, db: DbSession, data: LogoutIn | None = None):
    auth_service.logout(db, payload, data.refresh_token if data else None)
    return ok(None, "Logged out")


@router.get("/me", response_model=ApiResponse[UserOut])
def me(current_user: CurrentUser):
    return ok(UserOut.model_validate(current_user))
