"""Pydantic schemas for internal bank analyst authentication & sample customer list."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str = Field(..., min_length=2, max_length=80)
    username: str = Field(..., min_length=3, max_length=40)
    password: str = Field(..., min_length=4, max_length=128)
    role: str = Field(default="analyst", max_length=32)

    @field_validator("display_name")
    @classmethod
    def clean_display_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Họ tên phải có ít nhất 2 ký tự.")
        return cleaned

    @field_validator("username")
    @classmethod
    def clean_username(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not cleaned or " " in cleaned:
            raise ValueError("Tên đăng nhập không được chứa khoảng trắng.")
        return cleaned

    @field_validator("role")
    @classmethod
    def clean_role(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in {"analyst", "admin"}:
            raise ValueError("Vai trò chỉ chấp nhận 'analyst' hoặc 'admin'.")
        return normalized


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str | None = Field(default=None, max_length=80)
    password: str | None = Field(default=None, max_length=128)
    demo_role: str | None = Field(default=None, max_length=32)
    demo_account_id: str | None = Field(default=None, max_length=128)


class AuthSessionResponse(BaseModel):
    token: str
    user_id: str
    username: str
    display_name: str
    role: str  # "analyst" | "admin"
    account_id: str  # Default sample customer account selected in workbench
    is_demo: bool
    history_count: int


class DemoAccountCard(BaseModel):
    account_id: str
    display_name: str
    subtitle: str
    badge: str
    history_count: int
    is_cold_start: bool


class DemoAccountsResponse(BaseModel):
    total: int
    items: list[DemoAccountCard]
