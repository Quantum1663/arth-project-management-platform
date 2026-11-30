"""
Consistent response envelope used by every endpoint.

Success:   {"success": true, "message": "...", "data": ...}
Paginated: data = {"items": [...], "page": 1, "page_size": 10, "total": 42, "total_pages": 5}
"""
from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    success: bool = True
    message: str | None = None
    data: T | None = None


class Page(BaseModel, Generic[T]):
    items: list[T]
    page: int
    page_size: int
    total: int
    total_pages: int


def ok(data=None, message: str | None = None) -> dict:
    return {"success": True, "message": message, "data": data}
