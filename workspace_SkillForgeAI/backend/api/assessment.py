"""Skill Assessment API router (Caliber 10-Domain Tests & AI Adaptive Assessment Agent)."""
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from core.database import get_db
from api.auth import get_current_student
from models.student import Student
from app.assessment_service import (
    get_domains_overview,
    start_domain_test,
    score_and_save_domain_attempt,
    list_domain_history,
    run_adaptive_interview_step,
    run_analyze_work,
    list_ai_history,
)

router = APIRouter(prefix="/assessment", tags=["Skill Assessment"])


class DomainTestStartIn(BaseModel):
    scope: str = "balanced"
    feedback_mode: str = "exam"
    timed: bool = True


class DomainTestSubmitIn(BaseModel):
    scope: str = "balanced"
    feedback_mode: str = "exam"
    timed: bool = True
    duration_seconds: int = 0
    question_ids: List[str]
    answers: Dict[str, int]


class InterviewStepIn(BaseModel):
    skill_id: Optional[str] = None
    domain_id: Optional[str] = None
    role_focus: Optional[str] = None
    experience_level: Optional[str] = None
    force_finalize: bool = False
    history: List[Dict[str, Any]] = []


class AnalyzeWorkIn(BaseModel):
    mode: str = "code"
    text: str
    target_role: Optional[str] = None


@router.get("/domains")
async def get_domains(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    return get_domains_overview(db, current_student.id)


@router.post("/domains/{domain_id}/start")
async def start_domain(
    domain_id: str,
    body: DomainTestStartIn,
    current_student: Student = Depends(get_current_student),
):
    try:
        return start_domain_test(
            domain_id,
            scope=body.scope,
            feedback_mode=body.feedback_mode,
            timed=body.timed,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/domains/{domain_id}/submit")
async def submit_domain(
    domain_id: str,
    body: DomainTestSubmitIn,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    try:
        return score_and_save_domain_attempt(
            db=db,
            student_id=current_student.id,
            domain_id=domain_id,
            scope=body.scope,
            feedback_mode=body.feedback_mode,
            timed=body.timed,
            duration_seconds=body.duration_seconds,
            question_ids=body.question_ids,
            answers=body.answers,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/domains/history")
async def domain_history(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    return {"attempts": list_domain_history(db, current_student.id)}


@router.post("/agent/interview")
async def agent_interview(
    body: InterviewStepIn,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    try:
        return run_adaptive_interview_step(
            db,
            current_student.id,
            skill_id=body.skill_id,
            domain_id=body.domain_id,
            role_focus=body.role_focus,
            experience_level=body.experience_level,
            history=body.history,
            force_finalize=body.force_finalize,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"AI assessment error: {exc}") from exc


@router.post("/agent/analyze")
async def agent_analyze(
    body: AnalyzeWorkIn,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    try:
        return run_analyze_work(
            db,
            current_student.id,
            mode=body.mode,
            text=body.text,
            target_role=body.target_role,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"AI analysis error: {exc}") from exc


@router.get("/agent/history")
async def agent_history(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    return {"reports": list_ai_history(db, current_student.id)}
