"""Skill Games API router (Nightgrid 68-skill mastery engine & progression)."""
from typing import Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from core.database import get_db
from api.auth import get_current_student
from models.student import Student
from app.games_service import (
    DEFAULT_PASS_THRESHOLD,
    get_student_games_dashboard,
    get_recommended_games_for_student,
    get_game_mastery_summary,
    verify_and_submit_mission,
    verify_and_submit_drill,
    save_mission_code,
    migrate_local_progress,
)

router = APIRouter(prefix="/games", tags=["Skill Games"])


class MissionSubmitIn(BaseModel):
    code: str
    used_hint: bool = False


class MissionSaveIn(BaseModel):
    code: str
    hint_used: bool = False


class DrillSubmitIn(BaseModel):
    selected_index: int
    pass_threshold: int = DEFAULT_PASS_THRESHOLD
    used_hint: bool = False


class LocalMigrateIn(BaseModel):
    completedMissionIds: List[str] = []
    savedCode: Dict[str, str] = {}


@router.get("/catalog")
async def get_games_catalog(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    """Return all 10 domains, 68 skills, 21 coding missions, and student's persistent progress."""
    return get_student_games_dashboard(db, current_student.id)


@router.get("/recommendations")
async def get_games_recommendations(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    """Return personalized game recommendations connected to Student Intelligence & Skill Gap Analysis."""
    return get_recommended_games_for_student(db, current_student.id)


@router.get("/mastery-summary")
async def get_mastery_summary(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    """Return XP, level, streak, badges, and distinction between Game Learning vs Demonstrated Mastery."""
    return get_game_mastery_summary(db, current_student.id)


@router.post("/missions/{mission_id}/save-code")
async def save_code(
    mission_id: str,
    body: MissionSaveIn,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    try:
        return save_mission_code(db, current_student.id, mission_id, body.code, hint_used=body.hint_used)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/missions/{mission_id}/submit")
async def submit_mission(
    mission_id: str,
    body: MissionSubmitIn,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    """Verify coding mission with Nightgrid regex checks, award XP once, and unlock next stage."""
    try:
        return verify_and_submit_mission(
            db, current_student.id, mission_id, body.code, used_hint=body.used_hint
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@router.post("/drills/{skill_id}/{difficulty}/submit")
async def submit_drill(
    skill_id: str,
    difficulty: str,
    body: DrillSubmitIn,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    """Verify blueprint skill drill, award XP once, and unlock next stage."""
    try:
        return verify_and_submit_drill(
            db,
            current_student.id,
            skill_id,
            difficulty,
            body.selected_index,
            pass_threshold=body.pass_threshold,
            used_hint=body.used_hint,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@router.post("/migrate-local")
async def migrate_local(
    body: LocalMigrateIn,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    """Migrate nightgrid_standalone_v1 localStorage progress into authenticated DB without duplicating XP."""
    return migrate_local_progress(db, current_student.id, body.completedMissionIds, body.savedCode)
