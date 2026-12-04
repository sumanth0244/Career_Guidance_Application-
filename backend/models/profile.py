"""Student profile models with source attribution."""
import enum
from datetime import datetime
from typing import Optional, List
from sqlalchemy import (
    String, Text, DateTime, Boolean, Integer, Float, ForeignKey,
    Enum as SQLEnum, JSON, Index, UniqueConstraint
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from core.database import Base


class SourceType(str, enum.Enum):
    """Source of profile information."""
    LINKEDIN = "linkedin"
    GITHUB = "github"
    RESUME = "resume"
    STUDENT = "student"


class VerificationStatus(str, enum.Enum):
    """Verification status of a profile field."""
    PENDING = "pending"
    VERIFIED = "verified"
    CONFLICT = "conflict"
    REJECTED = "rejected"


class ConfidenceLevel(str, enum.Enum):
    """Confidence level of extracted information."""
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class ProfileSection(str, enum.Enum):
    """Sections of the student profile."""
    PERSONAL = "personal"
    ACADEMIC = "academic"
    TECHNICAL_SKILLS = "technical_skills"
    PROJECTS = "projects"
    EXPERIENCE = "experience"
    CERTIFICATIONS = "certifications"
    ACHIEVEMENTS = "achievements"
    CAREER_PREFERENCES = "career_preferences"
    ADDITIONAL = "additional"


class StudentProfile(Base):
    """Main student profile."""
    __tablename__ = "student_profiles"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), nullable=False, index=True)

    # Profile status
    is_complete: Mapped[bool] = mapped_column(Boolean, default=False)
    is_approved: Mapped[bool] = mapped_column(Boolean, default=False)
    completion_percentage: Mapped[int] = mapped_column(Integer, default=0)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    approved_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)

    # Structured profile data (JSON)
    personal_info: Mapped[dict] = mapped_column(JSON, default=dict)
    academic_info: Mapped[dict] = mapped_column(JSON, default=dict)
    technical_skills: Mapped[dict] = mapped_column(JSON, default=dict)
    projects: Mapped[list] = mapped_column(JSON, default=list)
    experience: Mapped[list] = mapped_column(JSON, default=list)
    certifications: Mapped[list] = mapped_column(JSON, default=list)
    achievements: Mapped[list] = mapped_column(JSON, default=list)
    career_preferences: Mapped[dict] = mapped_column(JSON, default=dict)
    additional_info: Mapped[dict] = mapped_column(JSON, default=dict)

    # Relationships
    student: Mapped["Student"] = relationship("Student", back_populates="profiles")
    sources: Mapped[List["ProfileSource"]] = relationship(
        "ProfileSource", back_populates="profile", cascade="all, delete-orphan"
    )
    fields: Mapped[List["ProfileField"]] = relationship(
        "ProfileField", back_populates="profile", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("student_id", name="uq_student_profile"),
        Index("ix_profiles_student_complete", "student_id", "is_complete"),
    )

    def __repr__(self) -> str:
        return f"<StudentProfile(id={self.id}, student_id={self.student_id}, complete={self.is_complete})>"


class ProfileSource(Base):
    """Source documents/URLs used for profile generation."""
    __tablename__ = "profile_sources"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("student_profiles.id"), nullable=False, index=True)

    source_type: Mapped[SourceType] = mapped_column(SQLEnum(SourceType), nullable=False)
    source_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    source_file_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    source_file_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    # Extraction metadata
    extracted_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    extraction_status: Mapped[str] = mapped_column(String(50), default="pending")
    extraction_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    raw_data: Mapped[dict] = mapped_column(JSON, default=dict)

    # Relationships
    profile: Mapped["StudentProfile"] = relationship("StudentProfile", back_populates="sources")

    __table_args__ = (
        Index("ix_sources_profile_type", "profile_id", "source_type"),
    )

    def __repr__(self) -> str:
        return f"<ProfileSource(id={self.id}, type={self.source_type}, status={self.extraction_status})>"


class ProfileField(Base):
    """Individual profile fields with source attribution and verification."""
    __tablename__ = "profile_fields"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("student_profiles.id"), nullable=False, index=True)

    # Field identification
    section: Mapped[ProfileSection] = mapped_column(SQLEnum(ProfileSection), nullable=False, index=True)
    field_name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    field_path: Mapped[str] = mapped_column(String(200), nullable=False)  # e.g., "personal_info.name"

    # Value and source
    value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source_type: Mapped[SourceType] = mapped_column(SQLEnum(SourceType), nullable=False)
    source_id: Mapped[Optional[int]] = mapped_column(ForeignKey("profile_sources.id"), nullable=True)

    # Verification
    confidence: Mapped[ConfidenceLevel] = mapped_column(SQLEnum(ConfidenceLevel), default=ConfidenceLevel.MEDIUM)
    verification_status: Mapped[VerificationStatus] = mapped_column(
        SQLEnum(VerificationStatus), default=VerificationStatus.PENDING
    )
    conflict_details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Student interaction
    student_confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    student_modified: Mapped[bool] = mapped_column(Boolean, default=False)
    student_value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Relationships
    profile: Mapped["StudentProfile"] = relationship("StudentProfile", back_populates="fields")
    source: Mapped[Optional["ProfileSource"]] = relationship("ProfileSource")

    __table_args__ = (
        Index("ix_fields_profile_section", "profile_id", "section"),
        Index("ix_fields_verification", "profile_id", "verification_status"),
        UniqueConstraint("profile_id", "section", "field_name", "source_type", name="uq_profile_field_source"),
    )

    def __repr__(self) -> str:
        return f"<ProfileField(profile={self.profile_id}, section={self.section}, field={self.field_name}, status={self.verification_status})>"