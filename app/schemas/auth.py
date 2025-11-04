from __future__ import annotations
from datetime import datetime
from typing import Annotated
from pydantic import BaseModel, Field, StringConstraints, EmailStr, field_validator

LoginStr = Annotated[str, StringConstraints(min_length=3, max_length=50, strip_whitespace=True)]
PasswordStr = Annotated[str, StringConstraints(min_length=6, max_length=128)]

class UserCreate(BaseModel):
    login: LoginStr
    password: PasswordStr
    repeat_password: str
    email: EmailStr | None = None

    @field_validator("password", "repeat_password")
    @classmethod
    def password_max_72_bytes(cls, v: str):
        if len(v.encode("utf-8")) > 72:
            raise ValueError("Password must be at most 72 bytes (UTF-8)")
        return v

    @field_validator("repeat_password")
    @classmethod
    def passwords_match(cls, v: str, info):
        pw = info.data.get("password")
        if pw != v:
            raise ValueError("Passwords do not match")
        return v

class UserOut(BaseModel):
    id: str
    login: str
    email: EmailStr | None = None
    created_at: datetime

class LoginRequest(BaseModel):
    login: LoginStr
    password: PasswordStr

    @field_validator("password")
    @classmethod
    def password_max_72_bytes_login(cls, v: str):
        if len(v.encode("utf-8")) > 72:
            raise ValueError("Password must be at most 72 bytes (UTF-8)")
        return v

class Token(BaseModel):
    access_token: str
    token_type: str = Field(default="bearer")
    expires_in: int
