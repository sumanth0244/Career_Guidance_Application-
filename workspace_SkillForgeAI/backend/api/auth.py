"""Authentication API routes."""
from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from datetime import timedelta
from typing import Optional

from core.database import get_db
from core.security import (
    verify_password, get_password_hash, create_access_token,
    create_refresh_token, verify_token
)
from models.student import Student
from schemas.auth import StudentCreate, StudentLogin, Token, StudentResponse

router = APIRouter(prefix="/auth", tags=["Authentication"])

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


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


@router.post("/register", response_model=StudentResponse, status_code=status.HTTP_201_CREATED)
async def register(student_data: StudentCreate, db: Session = Depends(get_db)):
    """Register a new student."""
    # Check if email exists
    existing = db.query(Student).filter(Student.email == student_data.email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )

    # Create student
    hashed_password = get_password_hash(student_data.password)
    student = Student(
        email=student_data.email,
        hashed_password=hashed_password,
        full_name=student_data.full_name,
        onboarding_status="account_created",
    )

    db.add(student)
    db.commit()
    db.refresh(student)

    return student


@router.post("/login", response_model=Token)
async def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """Login and get access token."""
    student = db.query(Student).filter(Student.email == form_data.username).first()

    if not student or not verify_password(form_data.password, student.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not student.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Account is deactivated"
        )

    # Update last login
    from datetime import datetime, timezone
    student.last_login = datetime.now(timezone.utc)
    db.commit()

    # Create tokens
    access_token = create_access_token(data={"sub": str(student.id)})
    refresh_token = create_refresh_token(data={"sub": str(student.id)})

    return Token(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=30 * 60  # 30 minutes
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