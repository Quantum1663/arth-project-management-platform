from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    # unique=True also creates an index, so login lookups by email are fast
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    # We only ever store the bcrypt hash, never the real password
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
