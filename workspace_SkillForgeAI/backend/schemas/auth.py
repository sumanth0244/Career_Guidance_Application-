"""Authentication schemas."""
from pydantic import BaseModel, EmailStr, Field, ConfigDict
from typing import Optional
from datetime import datetime


class StudentCreate(BaseModel):
    """Student registration request."""
    email: EmailStr = Field(..., description="Student email address")
    password: str = Field(..., min_length=8, max_length=100, description="Password (min 8 chars)")
    full_name: str = Field(..., min_length=1, max_length=255, description="Full name")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "email": "student@university.edu",
                "password": "securepassword123",
                "full_name": "John Doe"
            }
        }
    )


class StudentLogin(BaseModel):
    """Student login request."""
    email: EmailStr = Field(..., description="Student email address")
    password: str = Field(..., description="Password")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "email": "student@university.edu",
                "password": "securepassword123"
            }
        }
    )


class Token(BaseModel):
    """Token response."""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class TokenData(BaseModel):
    """Token payload data."""
    sub: Optional[str] = None
    exp: Optional[int] = None
    type: str = "access"


class StudentResponse(BaseModel):
    """Student profile response."""
    id: int
    email: str
    full_name: str
    is_active: bool
    is_verified: bool
    onboarding_status: str = "account_created"
    active_task_id: Optional[str] = None
    active_profile_id: Optional[int] = None
    created_at: datetime
    last_login: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)