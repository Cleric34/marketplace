"""Shared schema primitives."""

from datetime import datetime
from typing import Generic, List, Optional, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class MessageOut(BaseModel):
    success: bool = True
    message: str
    data: Optional[dict] = None


class PageMeta(BaseModel):
    page: int
    page_size: int
    total: int
    pages: int


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    roles: List[str] = []
    user_id: int
    full_name: str
    email: str


class HealthOut(BaseModel):
    status: str
    app: str
    version: str
    time: datetime
    database: str