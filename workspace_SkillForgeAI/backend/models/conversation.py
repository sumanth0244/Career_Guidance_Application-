"""Conversation models for student interaction."""
import enum
from datetime import datetime
from typing import Optional
from sqlalchemy import String, Text, DateTime, Integer, ForeignKey, Enum as SQLEnum, JSON, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from core.database import Base


class MessageRole(str, enum.Enum):
    """Role of the message sender."""
    AI = "ai"
    STUDENT = "student"
    SYSTEM = "system"


class ConversationStatus(str, enum.Enum):
    """Status of the conversation session."""
    ACTIVE = "active"
    COMPLETED = "completed"
    PAUSED = "paused"
    ABANDONED = "abandoned"


class ConversationSession(Base):
    """Conversation session for profile completion."""
    __tablename__ = "conversation_sessions"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), nullable=False, index=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("student_profiles.id"), nullable=False, index=True)

    # Session state
    status: Mapped[ConversationStatus] = mapped_column(
        SQLEnum(ConversationStatus), default=ConversationStatus.ACTIVE, index=True
    )
    current_question_field: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    questions_asked: Mapped[list] = mapped_column(JSON, default=list)  # Track asked questions
    missing_fields: Mapped[list] = mapped_column(JSON, default=list)  # Fields still needed
    turn_count: Mapped[int] = mapped_column(Integer, default=0)

    # Timestamps
    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    last_activity_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    student: Mapped["Student"] = relationship("Student", back_populates="conversation_sessions")
    profile: Mapped["StudentProfile"] = relationship("StudentProfile")
    messages: Mapped[list["ConversationMessage"]] = relationship(
        "ConversationMessage", back_populates="session", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_sessions_student_status", "student_id", "status"),
    )

    def __repr__(self) -> str:
        return f"<ConversationSession(id={self.id}, student={self.student_id}, status={self.status})>"


class ConversationMessage(Base):
    """Individual message in a conversation."""
    __tablename__ = "conversation_messages"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("conversation_sessions.id"), nullable=False, index=True)

    role: Mapped[MessageRole] = mapped_column(SQLEnum(MessageRole), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)

    # Metadata
    field_addressed: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    is_skip: Mapped[bool] = mapped_column(default=False)
    validation_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # Relationships
    session: Mapped["ConversationSession"] = relationship("ConversationSession", back_populates="messages")

    __table_args__ = (
        Index("ix_messages_session_created", "session_id", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<ConversationMessage(id={self.id}, session={self.session_id}, role={self.role})>"