from datetime import datetime

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class RevokedToken(Base):
    """Token denylist used for logout.

    A JWT stays valid until it expires, so on logout we store its unique id
    (the "jti" claim). Every protected request checks this table.
    Rows can be cleaned up after `expires_at` because the token is dead anyway.
    """

    __tablename__ = "revoked_tokens"

    jti: Mapped[str] = mapped_column(String(64), primary_key=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
