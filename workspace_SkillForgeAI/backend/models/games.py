"""Database models for Nightgrid Skill Games progress, XP, streaks, and badges."""
from datetime import datetime
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, JSON, String, Text, UniqueConstraint

from core.database import Base


class SkillGameProgress(Base):
    """Per-student, per-skill, per-difficulty/mission progress record."""
    __tablename__ = "skill_game_progress"
    __table_args__ = (
        UniqueConstraint("student_id", "skill_id", "difficulty", "mission_id", name="uq_student_skill_diff_mission"),
    )

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    domain_id = Column(String(100), nullable=False, index=True)
    skill_id = Column(String(120), nullable=False, index=True)
    game_id = Column(String(120), nullable=False)
    difficulty = Column(String(30), nullable=False)  # Beginner | Intermediate | Advanced
    mission_id = Column(String(120), nullable=False)

    completed = Column(Boolean, default=False, nullable=False)
    xp_awarded = Column(Integer, default=0, nullable=False)
    assessment_result = Column(JSON, default=dict)
    attempts = Column(Integer, default=0, nullable=False)
    hints_used = Column(Integer, default=0, nullable=False)
    best_score = Column(Integer, default=0, nullable=False)
    unlocked_level = Column(String(30), default="Beginner", nullable=False)
    saved_code = Column(Text, nullable=True)

    last_played_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)


class StudentGameStats(Base):
    """Aggregate gamification stats (XP, level, streak, badges) per student."""
    __tablename__ = "student_game_stats"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    total_xp = Column(Integer, default=0, nullable=False)
    level = Column(Integer, default=1, nullable=False)
    streak_days = Column(Integer, default=0, nullable=False)
    last_activity_date = Column(String(20), nullable=True)  # YYYY-MM-DD
    badges_json = Column(JSON, default=list)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
