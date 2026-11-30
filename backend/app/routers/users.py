"""User lookup — used by the frontend to find people to add to a project."""
from fastapi import APIRouter, Query
from sqlalchemy import or_, select

from app.core.deps import CurrentUser, DbSession
from app.models import User
from app.schemas.common import ApiResponse, ok
from app.schemas.user import UserBrief

router = APIRouter(prefix="/api/users", tags=["Users"])


@router.get("", response_model=ApiResponse[list[UserBrief]])
def search_users(
    current_user: CurrentUser,
    db: DbSession,
    search: str = Query(min_length=2, max_length=100, description="Name or email fragment"),
):
    pattern = f"%{search.strip()}%"
    users = db.scalars(
        select(User)
        .where(or_(User.name.ilike(pattern), User.email.ilike(pattern)))
        .order_by(User.name)
        .limit(10)  # small, capped result so the API can't be used to dump all users
    ).all()
    return ok([UserBrief.model_validate(u) for u in users])
