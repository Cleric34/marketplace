"""Auth schemas with strict validation."""

from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field, field_validator


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=200)
    phone: str = Field(default="", max_length=40)
    company_name: str = Field(default="", max_length=200)
    role: str = Field(default="buyer")

    @field_validator("role")
    @classmethod
    def validate_role(cls, v: str) -> str:
        allowed = {"buyer", "vendor", "logistics", "warehouse_manager", "finance"}
        v = v.lower().strip()
        if v not in allowed:
            raise ValueError(f"Self-registration role must be one of {sorted(allowed)}")
        return v

    @field_validator("password")
    @classmethod
    def strong_enough(cls, v: str) -> str:
        if v.isdigit() or v.isalpha():
            raise ValueError("Password must include letters and numbers")
        return v


class UserOut(BaseModel):
    id: int
    email: EmailStr
    full_name: str
    phone: str
    company_name: str
    is_active: bool
    roles: List[str] = []
    vendor_code: Optional[str] = None
    avg_rating: float = 0.0

    model_config = {"from_attributes": True}