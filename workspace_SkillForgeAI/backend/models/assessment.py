"""Database models for Caliber Domain Tests and AI Adaptive Assessment Agent reports."""
from datetime import datetime
from sqlalchemy import Column, DateTime, ForeignKey, Integer, JSON, String, Text

from core.database import Base


class DomainTestAttempt(Base):
    """Persisted Caliber domain assessment attempt for an authenticated student."""
    __tablename__ = "domain_test_attempts"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    domain_id = Column(String(64), nullable=False, index=True)
    domain_name = Column(String(120), nullable=False)
    scope = Column(String(32), nullable=False)  # balanced | full | beginner | intermediate | advanced
    feedback_mode = Column(String(20), nullable=False)  # instant | exam
    timed = Column(Integer, default=0, nullable=False)
    duration_seconds = Column(Integer, default=0, nullable=False)

    total_questions = Column(Integer, nullable=False)
    correct_count = Column(Integer, nullable=False)
    score_pct = Column(Integer, nullable=False)
    placed_tier = Column(String(20), nullable=False)  # l1 | l2 | l3

    difficulty_breakdown_json = Column(JSON, default=dict)
    skill_breakdown_json = Column(JSON, default=list)
    strengths_json = Column(JSON, default=list)
    weak_areas_json = Column(JSON, default=list)
    answer_review_json = Column(JSON, default=list)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class AiAssessmentReport(Base):
    """Persisted AI Adaptive Interview or Analyze Work assessment report."""
    __tablename__ = "ai_assessment_reports"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    mode = Column(String(32), nullable=False)  # interview | code | profile | transcript
    scope_type = Column(String(32), nullable=False)  # skill | domain | role | work
    target_label = Column(String(160), nullable=False)
    domain_id = Column(String(64), nullable=True)
    skill_id = Column(String(80), nullable=True)
    target_role = Column(String(140), nullable=True)

    placed_tier = Column(String(20), nullable=False)  # l1 | l2 | l3 | l4
    industry_level = Column(String(80), nullable=False)
    sfia_level = Column(String(40), nullable=False)
    readiness_score = Column(Integer, default=0, nullable=False)
    confidence_pct = Column(Integer, default=0, nullable=False)

    report_json = Column(JSON, default=dict)
    transcript_json = Column(JSON, default=list)
    submitted_text = Column(Text, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
