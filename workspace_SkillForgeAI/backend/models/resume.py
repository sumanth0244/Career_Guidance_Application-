"""Resume version management model."""
from datetime import datetime
from typing import Optional
from sqlalchemy import String, Text, DateTime, Integer, ForeignKey, JSON, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from core.database import Base


class ResumeVersion(Base):
    """Persisted resume version (original upload, generated, or career-targeted update)."""
    __tablename__ = "resume_versions"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("student_profiles.id", ondelete="CASCADE"), nullable=False, index=True)

    version_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    version_type: Mapped[str] = mapped_column(String(50), nullable=False, default="generated")
    template_id: Mapped[str] = mapped_column(String(50), nullable=False, default="ats_minimal")

    career_goal: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    target_job_title: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    target_company: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    job_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    preferred_industry: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    source_resume_version_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    content_json: Mapped[dict] = mapped_column(JSON, default=dict)
    raw_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    comparison_json: Mapped[dict] = mapped_column(JSON, default=dict)
    profile_snapshot_updated_at: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    student = relationship("Student")
    profile = relationship("StudentProfile")

    __table_args__ = (
        Index("ix_resume_versions_student_ver", "student_id", "version_number"),
    )
