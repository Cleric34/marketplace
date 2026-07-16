"""Schemas for BYOK AI configuration."""

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator


class AISettingsUpdate(BaseModel):
    provider: Optional[str] = Field(default=None, description="openai | gemini")
    model: Optional[str] = Field(default=None, max_length=80)
    api_key: Optional[str] = Field(default=None, max_length=500)
    temperature: Optional[float] = Field(default=None, ge=0, le=1.5)
    max_tokens: Optional[int] = Field(default=None, ge=128, le=4000)
    enabled: Optional[bool] = None
    clear_api_key: bool = False

    @field_validator("provider")
    @classmethod
    def normalize_provider(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v = v.lower().strip()
        if v not in {"openai", "gemini"}:
            raise ValueError("provider must be openai or gemini")
        return v


class AISettingsPublic(BaseModel):
    provider: str
    model: str
    temperature: float
    max_tokens: int
    enabled: bool
    api_key_set: bool
    api_key_masked: str
    supported_providers: Dict[str, Any] = {}


class AIQueryIn(BaseModel):
    question: str = Field(min_length=3, max_length=2000)


class AIInsightOut(BaseModel):
    insight: str
    confidence: float
    recommended_actions: List[str]
    metrics: dict = {}
    model: str
    provider: Optional[str] = None
    llm: bool = True
