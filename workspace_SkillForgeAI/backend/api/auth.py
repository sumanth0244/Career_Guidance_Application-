"""Authentication API routes (Email OTP + JWT)."""
import hashlib
import hmac
import secrets
from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordBearer
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session
from datetime import datetime, timedelta, timezone
from typing import Optional

from core.config import settings
from core.database import get_db
from core.security import (
    get_password_hash, create_access_token,
    create_refresh_token, verify_token
)
from models.student import Student
from models.otp import EmailOTP
from schemas.auth import Token, StudentResponse
from app.email_service import send_otp_email

router = APIRouter(prefix="/auth", tags=["Authentication"])

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/otp/verify")


async def get_current_student(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
) -> Student:
    """Get current authenticated student."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    student_id = verify_token(token)
    if student_id is None:
        raise credentials_exception

    student = db.query(Student).filter(Student.id == int(student_id)).first()
    if student is None:
        raise credentials_exception

    return student


async def get_current_student_optional(
    request: Request,
    db: Session = Depends(get_db)
) -> Optional[Student]:
    """Get current student if authenticated, otherwise None."""
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        return None

    token = auth_header.split(" ")[1]
    student_id = verify_token(token)
    if student_id is None:
        return None

    return db.query(Student).filter(Student.id == int(student_id)).first()


class OTPRequestIn(BaseModel):
    email: EmailStr
    purpose: str = Field(..., pattern="^(register|login)$")
    full_name: Optional[str] = None


class OTPVerifyIn(BaseModel):
    email: EmailStr
    otp: str = Field(..., min_length=6, max_length=6, pattern=r"^\d{6}$")
    purpose: str = Field(..., pattern="^(register|login)$")


def _hash_otp(email: str, purpose: str, otp: str) -> str:
    msg = f"{email.strip().lower()}:{purpose}:{otp}".encode("utf-8")
    return hmac.new(settings.SECRET_KEY.encode("utf-8"), msg, hashlib.sha256).hexdigest()


@router.post("/otp/request")
async def request_email_otp(body: OTPRequestIn, db: Session = Depends(get_db)):
    """Send a single-use 6-digit OTP to the student's email via real SMTP."""
    email = body.email.strip().lower()
    purpose = body.purpose

    existing = db.query(Student).filter(Student.email == email).first()
    if purpose == "register":
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email is already registered. Please sign in with Email OTP.",
            )
        if not body.full_name or not body.full_name.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Full name is required for registration.",
            )
    else:
        if not existing:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No account found for this email. Please create an account first.",
            )
        if not existing.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Account is deactivated.",
            )

    now = datetime.utcnow()
    latest = (
        db.query(EmailOTP)
        .filter(EmailOTP.email == email, EmailOTP.purpose == purpose, EmailOTP.used.is_(False))
        .order_by(EmailOTP.created_at.desc())
        .first()
    )
    if latest and latest.resend_available_at > now:
        wait_sec = max(1, int((latest.resend_available_at - now).total_seconds()))
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Please wait {wait_sec}s before requesting another OTP.",
        )

    db.query(EmailOTP).filter(
        EmailOTP.email == email,
        EmailOTP.purpose == purpose,
        EmailOTP.used.is_(False),
    ).update({"used": True})

    otp_code = f"{secrets.randbelow(1_000_000):06d}"
    record = EmailOTP(
        email=email,
        purpose=purpose,
        full_name=body.full_name.strip() if body.full_name else (existing.full_name if existing else None),
        otp_hash=_hash_otp(email, purpose, otp_code),
        attempts=0,
        used=False,
        expires_at=now + timedelta(minutes=settings.OTP_EXPIRE_MINUTES),
        resend_available_at=now + timedelta(seconds=settings.OTP_RESEND_COOLDOWN_SECONDS),
    )

    try:
        send_otp_email(email, otp_code, purpose, record.full_name)
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to send verification email: {exc}",
        ) from exc

    db.add(record)
    db.commit()

    return {
        "message": f"A 6-digit verification code has been sent to {email}.",
        "email": email,
        "purpose": purpose,
        "expires_in_seconds": settings.OTP_EXPIRE_MINUTES * 60,
        "resend_cooldown_seconds": settings.OTP_RESEND_COOLDOWN_SECONDS,
    }


@router.post("/otp/verify", response_model=Token)
async def verify_email_otp(body: OTPVerifyIn, db: Session = Depends(get_db)):
    """Verify 6-digit OTP (5-min expiry, max 5 attempts, single-use) and issue JWT tokens."""
    email = body.email.strip().lower()
    purpose = body.purpose
    now = datetime.utcnow()

    record = (
        db.query(EmailOTP)
        .filter(EmailOTP.email == email, EmailOTP.purpose == purpose, EmailOTP.used.is_(False))
        .order_by(EmailOTP.created_at.desc())
        .first()
    )
    if not record:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No active OTP found. Please request a new verification code.",
        )

    if now > record.expires_at:
        record.used = True
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="OTP has expired (5-minute limit). Please request a new code.",
        )

    if record.attempts >= settings.OTP_MAX_ATTEMPTS:
        record.used = True
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Maximum incorrect attempts reached. Please request a new OTP.",
        )

    expected_hash = _hash_otp(email, purpose, body.otp)
    if not hmac.compare_digest(record.otp_hash, expected_hash):
        record.attempts += 1
        remaining = max(0, settings.OTP_MAX_ATTEMPTS - record.attempts)
        if remaining == 0:
            record.used = True
        db.commit()
        if remaining == 0:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Maximum incorrect attempts reached. Please request a new OTP.",
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid OTP code. {remaining} attempt(s) remaining.",
        )

    record.used = True

    if purpose == "register":
        existing = db.query(Student).filter(Student.email == email).first()
        if existing:
            db.commit()
            raise HTTPException(status_code=400, detail="Email already registered.")
        student = Student(
            email=email,
            hashed_password=get_password_hash(secrets.token_urlsafe(24)),
            full_name=record.full_name or email.split("@")[0],
            is_verified=True,
            onboarding_status="account_created",
            last_login=datetime.now(timezone.utc),
        )
        db.add(student)
        db.commit()
        db.refresh(student)
    else:
        student = db.query(Student).filter(Student.email == email).first()
        if not student or not student.is_active:
            db.commit()
            raise HTTPException(status_code=404, detail="Account not found or inactive.")
        student.is_verified = True
        student.last_login = datetime.now(timezone.utc)
        db.commit()
        db.refresh(student)

    access_token = create_access_token(data={"sub": str(student.id)})
    refresh_token = create_refresh_token(data={"sub": str(student.id)})
    return Token(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


@router.post("/refresh", response_model=Token)
async def refresh_token(refresh_token: str, db: Session = Depends(get_db)):
    """Refresh access token using refresh token."""
    student_id = verify_token(refresh_token, token_type="refresh")
    if student_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token"
        )

    student = db.query(Student).filter(Student.id == int(student_id)).first()
    if not student or not student.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Student not found or inactive"
        )

    access_token = create_access_token(data={"sub": str(student.id)})
    new_refresh_token = create_refresh_token(data={"sub": str(student.id)})

    return Token(
        access_token=access_token,
        refresh_token=new_refresh_token,
        expires_in=30 * 60
    )


@router.get("/me", response_model=StudentResponse)
async def get_me(current_student: Student = Depends(get_current_student)):
    """Get current student profile."""
    return current_student


@router.post("/logout")
async def logout():
    """Logout (client-side token removal)."""
    return {"message": "Successfully logged out"}


@router.post("/onboarding-status", response_model=StudentResponse)
async def update_onboarding_status(
    status_value: str,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    """Update persisted onboarding status for the authenticated student."""
    allowed = {
        "account_created",
        "onboarding_started",
        "sources_submitted",
        "extraction_in_progress",
        "extraction_completed",
        "clarification_in_progress",
        "profile_review_pending",
        "profile_approved",
        "onboarding_completed",
    }
    if status_value not in allowed:
        raise HTTPException(status_code=400, detail="Invalid onboarding status")
    current_student.onboarding_status = status_value
    db.commit()
    db.refresh(current_student)
    return current_student