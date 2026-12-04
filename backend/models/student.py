"""Student user model."""
from datetime import datetime
from sqlalchemy import String, DateTime, Boolean, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from core.database import Base


class Student(Base):
    """Student user account."""
    __tablename__ = "students"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_login: Mapped[datetime] = mapped_column(DateTime, nullable=True)

    # Relationships
    profiles: Mapped[list["StudentProfile"]] = relationship(
        "StudentProfile", back_populates="student", cascade="all, delete-orphan"
    )
    conversation_sessions: Mapped[list["ConversationSession"]] = relationship(
        "ConversationSession", back_populates="student", cascade="all, delete-orphan"
    )

    # Indexes
    __table_args__ = (
        Index("ix_students_email_active", "email", "is_active"),
    )

    def __repr__(self) -> str:
        return f"<Student(id={self.id}, email={self.email}, name={self.full_name})>"