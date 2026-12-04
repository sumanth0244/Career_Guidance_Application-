"""Profile generation API routes."""
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified
from typing import Any, Optional, List
from datetime import datetime, timezone
import base64
import structlog
from uuid import uuid4

from core.database import get_db, get_db_context
from api.auth import get_current_student
from api.agent_status import task_store, supervisor_instances
from models.student import Student
from models.profile import StudentProfile, ProfileSource, ProfileField, ProfileSection, SourceType, VerificationStatus, ConfidenceLevel
from models.conversation import ConversationSession, ConversationMessage, ConversationStatus
from schemas.profile import (
    ProfileGenerateRequest, ProfileGenerateResponse, ProcessingStatusResponse,
    ProfileResponse, ProfileUpdateRequest, ProfileApprovalRequest
)
from schemas.conversation import ConversationStartRequest
from agents.supervisor_agent import SupervisorAgent

router = APIRouter(prefix="/profile", tags=["Profile Generation"])
logger = structlog.get_logger(__name__)


@router.post("/generate", response_model=ProfileGenerateResponse)
async def generate_profile(
    request: ProfileGenerateRequest,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    """Start profile generation from provided sources."""
    # Reuse existing profile for student (unique constraint uq_student_profile) or create new
    profile = db.query(StudentProfile).filter(
        StudentProfile.student_id == current_student.id
    ).first()
    if profile:
        profile.is_complete = False
        profile.is_approved = False
        profile.completion_percentage = 0
        profile.approved_at = None
        profile.personal_info = {}
        profile.academic_info = {}
        profile.technical_skills = {}
        profile.projects = []
        profile.experience = []
        profile.certifications = []
        profile.achievements = []
        profile.career_preferences = {}
        profile.additional_info = {}
        db.query(ProfileField).filter(ProfileField.profile_id == profile.id).delete()
        db.query(ProfileSource).filter(ProfileSource.profile_id == profile.id).delete()
    else:
        profile = StudentProfile(
            student_id=current_student.id,
            is_complete=False,
            is_approved=False,
            completion_percentage=0,
            personal_info={},
            academic_info={},
            technical_skills={},
            projects=[],
            experience=[],
            certifications=[],
            achievements=[],
            career_preferences={},
            additional_info={}
        )
        db.add(profile)
    db.commit()
    db.refresh(profile)

    # Create source records
    sources = {}
    if (
        request.linkedin_url
        or request.linkedin_data
        or request.linkedin_file_base64
        or request.linkedin_access_token
    ):
        source = ProfileSource(
            profile_id=profile.id,
            source_type=SourceType.LINKEDIN,
            source_url=str(request.linkedin_url) if request.linkedin_url else None,
            source_file_name=request.linkedin_file_name,
            raw_data={"linkedin_data": request.linkedin_data} if request.linkedin_data else {},
            extraction_status="pending"
        )
        db.add(source)
        sources["linkedin_url"] = str(request.linkedin_url) if request.linkedin_url else None
        sources["linkedin_data"] = request.linkedin_data
        sources["linkedin_file_base64"] = request.linkedin_file_base64
        sources["linkedin_file_name"] = request.linkedin_file_name
        sources["linkedin_access_token"] = request.linkedin_access_token

    if request.github_username or request.github_url:
        source = ProfileSource(
            profile_id=profile.id,
            source_type=SourceType.GITHUB,
            source_url=str(request.github_url) if request.github_url else None,
            extraction_status="pending"
        )
        db.add(source)
        sources["github_username"] = request.github_username
        sources["github_url"] = str(request.github_url) if request.github_url else None
        sources["github_token"] = request.github_token

    if request.resume_file_base64:
        source = ProfileSource(
            profile_id=profile.id,
            source_type=SourceType.RESUME,
            source_file_name=request.resume_file_name or "resume.pdf",
            raw_data={"resume_file_base64": request.resume_file_base64},
            extraction_status="pending"
        )
        db.add(source)
        sources["resume_file_base64"] = request.resume_file_base64
        sources["resume_file_name"] = request.resume_file_name

    # Create task ID and persist onboarding state
    task_id = str(uuid4())
    current_student.onboarding_status = "extraction_in_progress"
    current_student.active_task_id = task_id
    current_student.active_profile_id = profile.id
    db.commit()

    # Initialize supervisor and start workflow
    supervisor = SupervisorAgent()
    supervisor_instances[task_id] = supervisor

    # Run workflow in background (in production, use Celery or similar)
    import asyncio
    asyncio.create_task(run_profile_generation(task_id, profile.id, current_student.id, sources))

    return ProfileGenerateResponse(
        task_id=task_id,
        profile_id=profile.id,
        message="Profile generation started. Check status endpoint for progress.",
        status="started"
    )


async def run_profile_generation(task_id: str, profile_id: int, student_id: int, sources: dict):
    """Background task to run profile generation."""
    try:
        supervisor = supervisor_instances.get(task_id)
        if not supervisor:
            return

        result = await supervisor.execute({
            "task_id": task_id,
            "profile_id": profile_id,
            "student_id": student_id,
            "sources": sources
        })

        task_store[task_id] = {
            "status": "waiting_for_conversation",
            "result": result,
            "profile_id": profile_id,
            "student_id": student_id,
            "created_at": datetime.now(timezone.utc).isoformat()
        }

        # Persist extracted and merged profile data
        verification = result.get("verification_result", {})
        extraction_results = result.get("extraction_results", {})
        merged = verification.get("merged_profile", {})
        linkedin_res = next(
            (v for k, v in extraction_results.items() if k.startswith("linkedin")), {}
        )
        github_res = next(
            (v for k, v in extraction_results.items() if k.startswith("github")), {}
        )
        resume_res = next(
            (v for k, v in extraction_results.items() if k.startswith("resume")), {}
        )

        with get_db_context() as db:
            profile = db.query(StudentProfile).filter(StudentProfile.id == profile_id).first()
            if profile and merged:
                profile.personal_info = merged.get("personal_info", {})
                profile.academic_info = merged.get("academic_info", {})
                profile.technical_skills = merged.get("technical_skills", {})
                profile.projects = merged.get("projects", [])
                profile.experience = merged.get("experience", [])
                profile.certifications = merged.get("certifications", [])
                profile.achievements = merged.get("achievements", [])
                profile.career_preferences = merged.get("career_preferences", {})
                profile.additional_info = merged.get("additional_info", {})
                profile.completion_percentage = calculate_completion(profile)
                profile.is_complete = profile.completion_percentage >= 80

            now_utc = datetime.now(timezone.utc)
            source_rows = db.query(ProfileSource).filter(ProfileSource.profile_id == profile_id).all()
            source_id_by_type = {}
            for src in source_rows:
                source_id_by_type[src.source_type] = src.id
                src.extracted_at = now_utc
                if src.source_type == SourceType.LINKEDIN:
                    if linkedin_res.get("error"):
                        src.extraction_status = "failed"
                        src.extraction_error = linkedin_res.get("error")
                    else:
                        src.extraction_status = linkedin_res.get("extraction_status", "completed")
                        src.extraction_error = linkedin_res.get("status_message")
                elif src.source_type == SourceType.GITHUB:
                    src.extraction_status = "failed" if github_res.get("error") else "completed"
                    src.extraction_error = github_res.get("error")
                elif src.source_type == SourceType.RESUME:
                    src.extraction_status = "failed" if resume_res.get("error") else "completed"
                    src.extraction_error = resume_res.get("error")

            # Persist per-field verification metadata
            field_section_map = {
                "full_name": (ProfileSection.PERSONAL, "personal_info.name"),
                "email": (ProfileSection.PERSONAL, "personal_info.email"),
                "phone": (ProfileSection.PERSONAL, "personal_info.phone"),
                "address": (ProfileSection.PERSONAL, "personal_info.address"),
                "location": (ProfileSection.PERSONAL, "personal_info.location"),
                "headline": (ProfileSection.PERSONAL, "personal_info.headline"),
                "about": (ProfileSection.PERSONAL, "personal_info.about"),
                "education": (ProfileSection.ACADEMIC, "academic_info.education"),
                "skills": (ProfileSection.TECHNICAL_SKILLS, "technical_skills.linkedin_skills"),
                "technical_skills": (ProfileSection.TECHNICAL_SKILLS, "technical_skills.linkedin_technical_skills"),
                "soft_skills": (ProfileSection.TECHNICAL_SKILLS, "technical_skills.linkedin_soft_skills"),
                "projects": (ProfileSection.PROJECTS, "projects.projects"),
                "work_experience": (ProfileSection.EXPERIENCE, "experience.work_experience"),
                "internships": (ProfileSection.EXPERIENCE, "experience.internships"),
                "certifications": (ProfileSection.CERTIFICATIONS, "certifications.certifications"),
                "achievements": (ProfileSection.ACHIEVEMENTS, "achievements.achievements"),
                "professional_interests": (ProfileSection.CAREER_PREFERENCES, "career_preferences.interested_domains"),
                "volunteer_experience": (ProfileSection.ADDITIONAL, "additional_info.volunteer_experience"),
            }
            conf_map = {
                "high": ConfidenceLevel.HIGH,
                "medium": ConfidenceLevel.MEDIUM,
                "low": ConfidenceLevel.LOW,
            }
            for fname, meta in verification.get("field_metadata", {}).items():
                if meta.get("extraction_status") != "extracted":
                    continue
                sec, fpath = field_section_map.get(fname, (ProfileSection.ADDITIONAL, f"additional_info.{fname}"))
                existing_pf = db.query(ProfileField).filter(
                    ProfileField.profile_id == profile_id,
                    ProfileField.section == sec,
                    ProfileField.field_name == fname,
                    ProfileField.source_type == SourceType.LINKEDIN,
                ).first()
                if not existing_pf:
                    val = meta.get("value")
                    db.add(ProfileField(
                        profile_id=profile_id,
                        section=sec,
                        field_name=fname,
                        field_path=fpath,
                        value=str(val) if not isinstance(val, str) else val,
                        source_type=SourceType.LINKEDIN,
                        source_id=source_id_by_type.get(SourceType.LINKEDIN),
                        confidence=conf_map.get(meta.get("confidence", "medium"), ConfidenceLevel.MEDIUM),
                        verification_status=VerificationStatus.PENDING,
                    ))

            student_row = db.query(Student).filter(Student.id == student_id).first()
            if student_row:
                has_questions = bool(verification.get("questions_for_student"))
                student_row.onboarding_status = "clarification_in_progress" if has_questions else "profile_review_pending"
                student_row.active_profile_id = profile_id

            db.commit()

        logger.info(f"Profile generation completed for task {task_id}")

    except Exception as e:
        logger.error(f"Profile generation failed for task {task_id}", error=str(e))
        task_store[task_id] = {
            "status": "failed",
            "error": str(e),
            "profile_id": profile_id,
            "student_id": student_id,
            "created_at": datetime.now(timezone.utc).isoformat()
        }


@router.get("/status/{task_id}", response_model=ProcessingStatusResponse)
async def get_generation_status(
    task_id: str,
    current_student: Student = Depends(get_current_student)
):
    """Get profile generation status."""
    if task_id not in task_store:
        # Check if supervisor has status
        supervisor = supervisor_instances.get(task_id)
        if supervisor:
            status_data = supervisor.get_workflow_status()
            return ProcessingStatusResponse(
                task_id=task_id,
                profile_id=status_data.get("profile_id", 0),
                overall_status="processing",
                overall_progress=status_data.get("progress", 0),
                current_step=status_data.get("current_phase"),
                agents=status_data.get("agent_statuses", []),
                missing_fields_count=0,
                conflicting_fields_count=0
            )
        raise HTTPException(status_code=404, detail="Task not found")

    task_data = task_store[task_id]
    supervisor = supervisor_instances.get(task_id)

    agent_statuses = []
    if supervisor:
        agent_statuses = supervisor.get_agent_statuses()

    return ProcessingStatusResponse(
        task_id=task_id,
        profile_id=task_data["profile_id"],
        overall_status=task_data["status"],
        overall_progress=100 if task_data["status"] in ["completed", "waiting_for_conversation"] else 50,
        current_step=task_data["status"],
        agents=agent_statuses,
        missing_fields_count=len(task_data.get("result", {}).get("verification_result", {}).get("missing_fields", [])),
        conflicting_fields_count=len(task_data.get("result", {}).get("verification_result", {}).get("conflicting_fields", []))
    )


@router.get("/me", response_model=Optional[ProfileResponse])
async def get_my_profile(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    """Get the current student's profile if it exists, otherwise null."""
    profile = db.query(StudentProfile).filter(
        StudentProfile.student_id == current_student.id
    ).first()
    if not profile:
        return None
    sources = db.query(ProfileSource).filter(ProfileSource.profile_id == profile.id).all()
    fields = db.query(ProfileField).filter(ProfileField.profile_id == profile.id).all()
    sections = build_profile_sections(profile, fields)
    return ProfileResponse(
        id=profile.id,
        student_id=profile.student_id,
        is_complete=profile.is_complete,
        is_approved=profile.is_approved,
        completion_percentage=profile.completion_percentage,
        personal_info=profile.personal_info,
        academic_info=profile.academic_info,
        technical_skills=profile.technical_skills,
        projects=profile.projects,
        experience=profile.experience,
        certifications=profile.certifications,
        achievements=profile.achievements,
        career_preferences=profile.career_preferences,
        additional_info=profile.additional_info,
        sections=sections,
        sources=[{
            "id": s.id,
            "source_type": s.source_type.value,
            "source_url": s.source_url,
            "source_file_name": s.source_file_name,
            "extraction_status": s.extraction_status,
            "extraction_error": s.extraction_error,
            "extracted_at": s.extracted_at.isoformat() if s.extracted_at else None
        } for s in sources],
        created_at=profile.created_at,
        updated_at=profile.updated_at,
        approved_at=profile.approved_at
    )


@router.get("/{profile_id}", response_model=ProfileResponse)
async def get_profile(
    profile_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    """Get complete student profile."""
    profile = db.query(StudentProfile).filter(
        StudentProfile.id == profile_id,
        StudentProfile.student_id == current_student.id
    ).first()

    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    # Get sources
    sources = db.query(ProfileSource).filter(ProfileSource.profile_id == profile_id).all()

    # Get fields with metadata
    fields = db.query(ProfileField).filter(ProfileField.profile_id == profile_id).all()

    # Build sections
    sections = build_profile_sections(profile, fields)

    return ProfileResponse(
        id=profile.id,
        student_id=profile.student_id,
        is_complete=profile.is_complete,
        is_approved=profile.is_approved,
        completion_percentage=profile.completion_percentage,
        personal_info=profile.personal_info,
        academic_info=profile.academic_info,
        technical_skills=profile.technical_skills,
        projects=profile.projects,
        experience=profile.experience,
        certifications=profile.certifications,
        achievements=profile.achievements,
        career_preferences=profile.career_preferences,
        additional_info=profile.additional_info,
        sections=sections,
        sources=[{
            "id": s.id,
            "source_type": s.source_type.value,
            "source_url": s.source_url,
            "source_file_name": s.source_file_name,
            "extraction_status": s.extraction_status,
            "extracted_at": s.extracted_at.isoformat() if s.extracted_at else None
        } for s in sources],
        created_at=profile.created_at,
        updated_at=profile.updated_at,
        approved_at=profile.approved_at
    )


def build_profile_sections(profile: StudentProfile, fields: List[ProfileField]) -> List[dict]:
    """Build profile sections with field metadata."""
    from schemas.profile import ProfileSection

    sections = []
    for section in ProfileSection:
        section_fields = [f for f in fields if f.section == section]
        if not section_fields and section not in [ProfileSection.PERSONAL, ProfileSection.ACADEMIC]:
            continue

        field_responses = []
        for f in section_fields:
            field_responses.append({
                "field_name": f.field_name,
                "field_path": f.field_path,
                "value": f.value,
                "source_type": f.source_type.value,
                "confidence": f.confidence.value,
                "verification_status": f.verification_status.value,
                "conflict_details": f.conflict_details,
                "student_confirmed": f.student_confirmed,
                "student_modified": f.student_modified,
                "student_value": f.student_value
            })

        section_completions = calculate_section_completions(profile)
        completion = section_completions.get(section.value, 0)

        sections.append({
            "section": section.value,
            "fields": field_responses,
            "completion_percentage": completion
        })

    return sections


@router.put("/{profile_id}")
async def update_profile(
    profile_id: int,
    request: ProfileUpdateRequest,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    """Update profile fields."""
    profile = db.query(StudentProfile).filter(
        StudentProfile.id == profile_id,
        StudentProfile.student_id == current_student.id
    ).first()

    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    # Map ProfileSection enum value to StudentProfile column name
    section_column_map = {
        "personal": "personal_info",
        "academic": "academic_info",
        "additional": "additional_info",
    }
    section_attr = section_column_map.get(request.section.value, request.section.value)

    list_sections = {"projects", "experience", "certifications", "achievements"}
    if section_attr in list_sections and ("items" in request.field_updates or section_attr in request.field_updates):
        new_list = request.field_updates.get("items", request.field_updates.get(section_attr, []))
        if not isinstance(new_list, list):
            raise HTTPException(status_code=400, detail=f"{section_attr} must be a list")
        setattr(profile, section_attr, new_list)
        flag_modified(profile, section_attr)
    else:
        # Update the appropriate dict section
        section_data = getattr(profile, section_attr, {})
        section_data = dict(section_data) if isinstance(section_data, dict) else {}

        for field_path, value in request.field_updates.items():
            # Navigate and update nested field
            parts = field_path.split(".")
            current = section_data
            for part in parts[:-1]:
                if part not in current or not isinstance(current[part], dict):
                    current[part] = {}
                current = current[part]
            current[parts[-1]] = value

        setattr(profile, section_attr, section_data)
        flag_modified(profile, section_attr)

    # Update field metadata
    for field_path, value in request.field_updates.items():
        canonical_path = field_path if "." in field_path else f"{section_attr}.{field_path}"
        field = db.query(ProfileField).filter(
            ProfileField.profile_id == profile_id,
            ProfileField.field_path == canonical_path
        ).first()

        if field:
            field.student_value = str(value)
            field.student_modified = True
            field.student_confirmed = True
            field.verification_status = VerificationStatus.VERIFIED
            field.verified_at = datetime.now(timezone.utc)
        else:
            parts = canonical_path.split(".")
            field = ProfileField(
                profile_id=profile_id,
                section=request.section,
                field_name=parts[-1],
                field_path=canonical_path,
                value=str(value),
                source_type=request.source_type,
                verification_status=VerificationStatus.VERIFIED,
                student_confirmed=True,
                student_modified=True,
                student_value=str(value),
                verified_at=datetime.now(timezone.utc)
            )
            db.add(field)

    # Recalculate completion
    profile.completion_percentage = calculate_completion(profile)
    profile.is_complete = profile.completion_percentage >= 80

    db.commit()

    return {"message": "Profile updated successfully", "completion_percentage": profile.completion_percentage}


def _has_value(val: Any) -> bool:
    if val is None:
        return False
    if isinstance(val, str):
        return bool(val.strip())
    if isinstance(val, (list, dict)):
        return len(val) > 0
    return True


def calculate_section_completions(profile: StudentProfile) -> dict[str, int]:
    """Calculate meaningful completion percentage (0-100) for every profile section."""
    p = profile.personal_info if isinstance(profile.personal_info, dict) else {}
    personal_checks = [
        _has_value(p.get("name")),
        _has_value(p.get("email")),
        _has_value(p.get("phone")),
        _has_value(p.get("location") or p.get("address")),
        _has_value(p.get("headline") or p.get("about")),
    ]

    a = profile.academic_info if isinstance(profile.academic_info, dict) else {}
    edu0 = (a.get("education") or [{}])[0] if isinstance(a.get("education"), list) and a.get("education") else {}
    academic_checks = [
        _has_value(a.get("college") or edu0.get("institution")),
        _has_value(a.get("degree") or edu0.get("degree")),
        _has_value(a.get("branch") or edu0.get("field_of_study")),
        _has_value(a.get("graduation_year") or edu0.get("end_date")),
        _has_value(a.get("cgpa") or edu0.get("grade")),
    ]

    s = profile.technical_skills if isinstance(profile.technical_skills, dict) else {}
    skill_checks = [
        _has_value(s.get("programming_languages")),
        _has_value(s.get("frameworks")),
        _has_value(s.get("tools")),
        _has_value(s.get("databases")),
        _has_value(s.get("soft_skills") or s.get("linkedin_soft_skills")),
    ]

    projects = profile.projects if isinstance(profile.projects, list) else []
    complete_projects = [
        pr for pr in projects
        if isinstance(pr, dict) and _has_value(pr.get("title")) and _has_value(pr.get("description")) and _has_value(pr.get("technologies"))
    ]
    projects_pct = min(100, int((len(complete_projects) / 2) * 100)) if complete_projects else (35 if projects else 0)

    exp = profile.experience if isinstance(profile.experience, list) else []
    complete_exp = [
        ex for ex in exp
        if isinstance(ex, dict) and _has_value(ex.get("company")) and _has_value(ex.get("role"))
    ]
    exp_pct = min(100, int((len(complete_exp) / 2) * 100)) if complete_exp else (35 if exp else 0)

    certs = profile.certifications if isinstance(profile.certifications, list) else []
    complete_certs = [
        c for c in certs
        if isinstance(c, dict) and _has_value(c.get("name")) and _has_value(c.get("issuing_organization"))
    ]
    certs_pct = min(100, int((len(complete_certs) / 2) * 100)) if complete_certs else (40 if certs else 0)

    ach = profile.achievements if isinstance(profile.achievements, list) else []
    valid_ach = [item for item in ach if _has_value(item)]
    ach_pct = min(100, int((len(valid_ach) / 2) * 100)) if valid_ach else 0

    cp = profile.career_preferences if isinstance(profile.career_preferences, dict) else {}
    career_checks = [
        _has_value(cp.get("preferred_roles")),
        _has_value(cp.get("interested_domains")),
        _has_value(cp.get("preferred_locations")),
    ]

    add = profile.additional_info if isinstance(profile.additional_info, dict) else {}
    add_checks = [
        _has_value(add.get("positions_of_responsibility")),
        _has_value(add.get("volunteer_experience")),
        _has_value(add.get("extracurricular_activities")),
    ]

    return {
        "personal": int((sum(personal_checks) / len(personal_checks)) * 100),
        "academic": int((sum(academic_checks) / len(academic_checks)) * 100),
        "technical_skills": int((sum(skill_checks) / len(skill_checks)) * 100),
        "projects": projects_pct,
        "experience": exp_pct,
        "certifications": certs_pct,
        "achievements": ach_pct,
        "career_preferences": int((sum(career_checks) / len(career_checks)) * 100),
        "additional": int((sum(add_checks) / len(add_checks)) * 100),
    }


def calculate_completion(profile: StudentProfile) -> int:
    """Calculate weighted overall profile completion percentage based on meaningful fields."""
    section_pcts = calculate_section_completions(profile)
    weights = {
        "personal": 0.20,
        "academic": 0.20,
        "technical_skills": 0.15,
        "projects": 0.15,
        "experience": 0.10,
        "certifications": 0.05,
        "achievements": 0.05,
        "career_preferences": 0.05,
        "additional": 0.05,
    }
    total = sum(section_pcts[k] * w for k, w in weights.items())
    return min(100, max(0, int(round(total))))


@router.post("/{profile_id}/approve")
async def approve_profile(
    profile_id: int,
    request: ProfileApprovalRequest,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    """Approve or reject the final profile."""
    profile = db.query(StudentProfile).filter(
        StudentProfile.id == profile_id,
        StudentProfile.student_id == current_student.id
    ).first()

    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    if request.approve:
        profile.is_approved = True
        profile.is_complete = True
        profile.completion_percentage = 100
        profile.approved_at = datetime.now(timezone.utc)
        current_student.onboarding_status = "onboarding_completed"
        current_student.active_profile_id = profile.id

        # Mark all fields as verified
        db.query(ProfileField).filter(ProfileField.profile_id == profile_id).update({
            "verification_status": VerificationStatus.VERIFIED,
            "student_confirmed": True,
            "verified_at": datetime.now(timezone.utc)
        })

        message = "Profile approved and saved successfully."
    else:
        # Handle rejected fields
        if request.rejected_fields:
            for field_path in request.rejected_fields:
                field = db.query(ProfileField).filter(
                    ProfileField.profile_id == profile_id,
                    ProfileField.field_path == field_path
                ).first()
                if field:
                    field.verification_status = VerificationStatus.REJECTED

        message = "Profile rejected. You can continue editing."

    db.commit()

    return {"message": message, "is_approved": profile.is_approved}


@router.post("/upload-resume")
async def upload_resume(
    file: UploadFile = File(...),
    current_student: Student = Depends(get_current_student)
):
    """Upload and validate resume file."""
    # Validate file type
    if not file.filename.lower().endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed")

    # Validate file size (10MB max)
    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File size exceeds 10MB limit")

    # Encode to base64
    file_base64 = base64.b64encode(content).decode('utf-8')

    return {
        "file_name": file.filename,
        "file_base64": file_base64,
        "file_size": len(content),
        "message": "Resume uploaded successfully. Use this data in profile generation."
    }


@router.post("/upload-linkedin")
async def upload_linkedin_export(
    file: UploadFile = File(...),
    current_student: Student = Depends(get_current_student)
):
    """Upload and validate LinkedIn data export file (JSON, CSV, or ZIP)."""
    filename = (file.filename or "").lower()
    if not filename.endswith((".json", ".csv", ".zip")):
        raise HTTPException(
            status_code=400,
            detail="Only LinkedIn .json, .csv, or .zip export files are allowed"
        )

    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File size exceeds 10MB limit")

    file_base64 = base64.b64encode(content).decode("utf-8")
    return {
        "file_name": file.filename,
        "file_base64": file_base64,
        "file_size": len(content),
        "message": "LinkedIn export uploaded successfully."
    }


@router.get("/{profile_id}/skillforge-input")
async def get_skillforge_input(
    profile_id: int,
    role: Optional[str] = None,
    hoursPerWeek: Optional[int] = None,
    weeks: Optional[int] = None,
    learningStyle: Optional[str] = None,
    goal: Optional[str] = None,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    """Map an approved (or current) StudentProfile into SkillForge career engine input."""
    profile = db.query(StudentProfile).filter(
        StudentProfile.id == profile_id,
        StudentProfile.student_id == current_student.id
    ).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    from app.profile_bridge import student_profile_to_skillforge_input
    overrides = {
        k: v for k, v in {
            "role": role,
            "hoursPerWeek": hoursPerWeek,
            "weeks": weeks,
            "learningStyle": learningStyle,
            "goal": goal,
        }.items() if v is not None
    }
    return student_profile_to_skillforge_input(profile, db, overrides=overrides)


@router.post("/{profile_id}/sync")
async def sync_profile_sources(
    profile_id: int,
    request: Optional[ProfileGenerateRequest] = None,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    """Refresh profile using Supervisor/Planner/Specialist/Verification agents without re-uploading stored sources."""
    profile = db.query(StudentProfile).filter(
        StudentProfile.id == profile_id,
        StudentProfile.student_id == current_student.id
    ).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    sources = db.query(ProfileSource).filter(ProfileSource.profile_id == profile_id).all()
    fields = db.query(ProfileField).filter(ProfileField.profile_id == profile_id).all()
    confirmed = {
        f.field_path: (f.student_value if f.student_value is not None else f.value)
        for f in fields if f.student_confirmed
    }

    from agents.supervisor_agent import SupervisorAgent

    now_utc = datetime.now(timezone.utc)
    sync_sources: dict[str, Any] = {}
    sync_status: dict[str, Any] = {}
    failed_sources: list[dict[str, str]] = []

    # 1. GitHub: reuse stored GitHub URL/username or newly provided one
    gh_src = next((s for s in sources if s.source_type == SourceType.GITHUB), None)
    gh_url = (str(request.github_url) if request and request.github_url else None) or (
        gh_src.source_url if gh_src and gh_src.source_url else None
    ) or (profile.personal_info or {}).get("github")
    gh_user = request.github_username if request and request.github_username else None
    if gh_url or gh_user:
        sync_sources["github_username"] = gh_user
        sync_sources["github_url"] = gh_url
        if request and request.github_token:
            sync_sources["github_token"] = request.github_token
    else:
        sync_status["github"] = {"status": "skipped", "reason": "No GitHub username or URL connected"}

    # 2. LinkedIn: refresh only with authorized OAuth token or newly supplied export
    li_src = next((s for s in sources if s.source_type == SourceType.LINKEDIN), None)
    if request and (request.linkedin_access_token or request.linkedin_file_base64 or request.linkedin_data):
        sync_sources["linkedin_access_token"] = request.linkedin_access_token
        sync_sources["linkedin_file_base64"] = request.linkedin_file_base64
        sync_sources["linkedin_file_name"] = request.linkedin_file_name
        sync_sources["linkedin_data"] = request.linkedin_data
    elif li_src:
        sync_status["linkedin"] = {
            "status": "reconnect_required",
            "reason": "LinkedIn requires authorized OAuth 2.0 or a newly uploaded export to refresh",
        }
    else:
        sync_status["linkedin"] = {"status": "skipped", "reason": "No LinkedIn source connected"}

    # 3. Resume: reuse stored resume PDF or newly uploaded resume PDF (Replace Resume)
    res_src = next((s for s in sources if s.source_type == SourceType.RESUME), None)
    stored_resume_b64 = (res_src.raw_data or {}).get("resume_file_base64") if res_src else None
    resume_b64 = (request.resume_file_base64 if request and request.resume_file_base64 else None) or stored_resume_b64
    resume_name = (
        (request.resume_file_name if request and request.resume_file_name else None)
        or (res_src.source_file_name if res_src else None)
        or "resume.pdf"
    )
    if resume_b64:
        sync_sources["resume_file_base64"] = resume_b64
        sync_sources["resume_file_name"] = resume_name
        if request and request.resume_file_base64:
            if res_src:
                res_src.source_file_name = resume_name
                res_src.raw_data = {"resume_file_base64": resume_b64}
            else:
                db.add(ProfileSource(
                    profile_id=profile.id,
                    source_type=SourceType.RESUME,
                    source_file_name=resume_name,
                    raw_data={"resume_file_base64": resume_b64},
                    extraction_status="pending",
                ))
    else:
        sync_status["resume"] = {"status": "skipped", "reason": "No stored resume PDF found"}

    # Execute existing Supervisor -> Planner -> Specialists -> Verification pipeline
    supervisor = SupervisorAgent()
    sup_result = await supervisor.execute({
        "task_id": f"sync_{profile.id}_{int(now_utc.timestamp())}",
        "profile_id": profile.id,
        "student_id": current_student.id,
        "sources": sync_sources,
    })

    extraction_results = sup_result.get("extraction_results", {})
    ver_res = sup_result.get("verification_result", {})
    merged = ver_res.get("merged_profile", {})

    # Record per-source status
    gh_res = next((v for k, v in extraction_results.items() if k.startswith("github")), None)
    if gh_res is not None:
        if gh_res.get("error"):
            sync_status["github"] = {"status": "failed", "reason": gh_res["error"]}
            failed_sources.append({"source": "github", "reason": gh_res["error"]})
        else:
            sync_status["github"] = {"status": "synced", "repos": gh_res.get("public_repos", 0)}

    li_res = next((v for k, v in extraction_results.items() if k.startswith("linkedin")), None)
    if li_res is not None:
        if li_res.get("error"):
            sync_status["linkedin"] = {"status": "failed", "reason": li_res["error"]}
            failed_sources.append({"source": "linkedin", "reason": li_res["error"]})
        else:
            sync_status["linkedin"] = {"status": li_res.get("extraction_status", "synced")}

    res_res = next((v for k, v in extraction_results.items() if k.startswith("resume")), None)
    if res_res is not None:
        if res_res.get("error"):
            sync_status["resume"] = {"status": "failed", "reason": res_res["error"]}
            failed_sources.append({"source": "resume", "reason": res_res["error"]})
        else:
            sync_status["resume"] = {"status": "synced", "reused_stored": not bool(request and request.resume_file_base64)}

    # Merge new non-conflicting records without deleting existing data or overwriting confirmed fields
    from agents.verification_agent import VerificationAgent
    ver_helper = VerificationAgent()

    added = {"projects": 0, "skills": 0, "certifications": 0, "achievements": 0}
    updated = []

    existing_projects = list(profile.projects or [])
    for proj in merged.get("projects", []):
        if not ver_helper._is_duplicate_project(proj, existing_projects):
            existing_projects.append(proj)
            added["projects"] += 1
    profile.projects = existing_projects
    flag_modified(profile, "projects")

    existing_certs = list(profile.certifications or [])
    for cert in merged.get("certifications", []):
        if not ver_helper._is_duplicate_certification(cert, existing_certs):
            existing_certs.append(cert)
            added["certifications"] += 1
    profile.certifications = existing_certs
    flag_modified(profile, "certifications")

    existing_ach = list(profile.achievements or [])
    for ach in merged.get("achievements", []):
        if ach not in existing_ach:
            existing_ach.append(ach)
            added["achievements"] += 1
    profile.achievements = existing_ach
    flag_modified(profile, "achievements")

    existing_skills = dict(profile.technical_skills or {})
    for cat, vals in (merged.get("technical_skills") or {}).items():
        cur_list = list(existing_skills.get(cat, []))
        for item in vals:
            if item not in cur_list:
                cur_list.append(item)
                added["skills"] += 1
        existing_skills[cat] = cur_list
    profile.technical_skills = existing_skills
    flag_modified(profile, "technical_skills")

    for dict_col in ("personal_info", "academic_info", "career_preferences", "additional_info"):
        cur_d = dict(getattr(profile, dict_col) or {})
        for k, v in (merged.get(dict_col) or {}).items():
            if f"{dict_col}.{k}" in confirmed:
                continue
            if not cur_d.get(k) and v:
                cur_d[k] = v
                updated.append(f"{dict_col}.{k}")
        setattr(profile, dict_col, cur_d)
        flag_modified(profile, dict_col)

    for src in sources:
        st_key = src.source_type.value
        if st_key in sync_status and sync_status[st_key].get("status") == "synced":
            src.extracted_at = now_utc
            src.extraction_status = "completed"
            src.extraction_error = None

    profile.completion_percentage = calculate_completion(profile)
    profile.is_complete = profile.completion_percentage >= 80
    db.commit()

    overall_status = "completed" if not failed_sources else ("partial" if any(s.get("status") == "synced" for s in sync_status.values()) else "failed")

    return {
        "message": "Profile refreshed via Student Intelligence agents",
        "overall_status": overall_status,
        "last_synced_at": now_utc.isoformat(),
        "source_sync_status": sync_status,
        "added": added,
        "updated": updated,
        "failed_sources": failed_sources,
        "conflicts": ver_res.get("conflicting_fields", []),
        "completion_percentage": profile.completion_percentage,
    }