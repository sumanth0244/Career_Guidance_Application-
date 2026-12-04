"""Resume Builder, Career-Targeted Resume Updater, and Version Management API."""
from __future__ import annotations

import base64
from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from core.database import get_db
from api.auth import get_current_student
from models.student import Student
from models.profile import StudentProfile, ProfileSource
from models.resume import ResumeVersion
from app.resume_service import (
    RESUME_TEMPLATES,
    RESUME_TYPES,
    build_resume_content_from_profile,
    build_targeted_updated_resume,
    extract_uploaded_resume_bytes,
    extract_jd_bytes,
    enhance_project_descriptions,
    analyze_resume_readiness,
    analyze_jd_match,
    render_resume_pdf,
    render_resume_docx,
    _extract_goal_keywords,
)
from app.profile_bridge import student_profile_to_skillforge_input
from app.engine import run_agent

router = APIRouter(prefix="/resumes", tags=["Resume Builder"])


class ResumeGenerateIn(BaseModel):
    template_id: str = "ats_minimal"
    resume_type: str = "General Profile Resume"
    career_goal: Optional[str] = None
    title: Optional[str] = None


class ResumeUpdateExistingIn(BaseModel):
    file_name: Optional[str] = None
    file_base64: Optional[str] = None
    source_resume_version_id: Optional[int] = None
    career_goal: str = Field(..., min_length=2)
    target_job_title: Optional[str] = None
    target_company: Optional[str] = None
    job_description: Optional[str] = None
    jd_file_name: Optional[str] = None
    jd_file_base64: Optional[str] = None
    preferred_industry: Optional[str] = None
    template_id: str = "technical_swe"


class ResumeEditIn(BaseModel):
    title: Optional[str] = None
    template_id: Optional[str] = None
    content_json: Dict[str, Any]


class SectionRegenerateIn(BaseModel):
    section: str


class RoleCompareIn(BaseModel):
    role_id: Optional[str] = None


def _next_version_number(db: Session, student_id: int) -> int:
    latest = (
        db.query(ResumeVersion)
        .filter(ResumeVersion.student_id == student_id)
        .order_by(ResumeVersion.version_number.desc())
        .first()
    )
    return (latest.version_number + 1) if latest else 1


def _serialize_version(v: ResumeVersion) -> dict:
    return {
        "id": v.id,
        "student_id": v.student_id,
        "profile_id": v.profile_id,
        "version_number": v.version_number,
        "title": v.title,
        "version_type": v.version_type,
        "template_id": v.template_id,
        "career_goal": v.career_goal,
        "target_job_title": v.target_job_title,
        "target_company": v.target_company,
        "job_description": v.job_description,
        "preferred_industry": v.preferred_industry,
        "source_resume_version_id": v.source_resume_version_id,
        "content_json": v.content_json,
        "raw_text": v.raw_text,
        "comparison_json": v.comparison_json,
        "profile_snapshot_updated_at": v.profile_snapshot_updated_at,
        "created_at": v.created_at.isoformat() if v.created_at else None,
        "updated_at": v.updated_at.isoformat() if v.updated_at else None,
    }


@router.get("/templates")
async def get_templates():
    """Return available resume templates and resume types."""
    return {"templates": RESUME_TEMPLATES, "resume_types": RESUME_TYPES}


@router.get("/versions")
async def list_versions(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    """List all saved resume versions for the authenticated student."""
    rows = (
        db.query(ResumeVersion)
        .filter(ResumeVersion.student_id == current_student.id)
        .order_by(ResumeVersion.version_number.desc())
        .all()
    )
    return {"versions": [_serialize_version(r) for r in rows]}


@router.get("/versions/{version_id}")
async def get_version(
    version_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    """Retrieve a specific resume version owned by the student."""
    v = (
        db.query(ResumeVersion)
        .filter(ResumeVersion.id == version_id, ResumeVersion.student_id == current_student.id)
        .first()
    )
    if not v:
        raise HTTPException(status_code=404, detail="Resume version not found")
    return _serialize_version(v)


@router.post("/generate")
async def generate_resume(
    body: ResumeGenerateIn,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    """Generate a resume directly from the student's approved/saved StudentProfile."""
    profile = db.query(StudentProfile).filter(StudentProfile.student_id == current_student.id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Student profile not found. Complete onboarding first.")

    sources = db.query(ProfileSource).filter(ProfileSource.profile_id == profile.id).all()
    content = build_resume_content_from_profile(
        profile=profile,
        sources=sources,
        template_id=body.template_id,
        resume_type=body.resume_type,
        career_goal=body.career_goal,
    )

    ver_num = _next_version_number(db, current_student.id)
    title = body.title or (
        f"{body.career_goal} Resume" if body.career_goal else "General AI-generated resume"
    )
    version = ResumeVersion(
        student_id=current_student.id,
        profile_id=profile.id,
        version_number=ver_num,
        title=title,
        version_type="generated",
        template_id=body.template_id,
        career_goal=body.career_goal or body.resume_type,
        content_json=content,
        comparison_json={},
        profile_snapshot_updated_at=profile.updated_at.isoformat() if profile.updated_at else None,
    )
    db.add(version)
    db.commit()
    db.refresh(version)
    return _serialize_version(version)


@router.post("/update-existing")
async def update_existing_resume(
    body: ResumeUpdateExistingIn,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    """Upload an existing PDF/DOCX resume (or reuse a saved original) and generate a career-targeted version."""
    profile = db.query(StudentProfile).filter(StudentProfile.student_id == current_student.id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Student profile not found. Complete onboarding first.")

    sources = db.query(ProfileSource).filter(ProfileSource.profile_id == profile.id).all()

    original_version: Optional[ResumeVersion] = None
    uploaded_parsed: Dict[str, Any] = {}

    if body.file_base64:
        b64 = body.file_base64
        if "," in b64 and b64.strip().startswith("data:"):
            b64 = b64.split(",", 1)[1]
        try:
            file_bytes = base64.b64decode(b64)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Invalid base64 resume file: {exc}") from exc
        if len(file_bytes) > 10 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="File size exceeds 10MB limit")

        try:
            raw_text, uploaded_parsed = await extract_uploaded_resume_bytes(file_bytes, body.file_name or "resume.pdf")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        orig_num = _next_version_number(db, current_student.id)
        original_version = ResumeVersion(
            student_id=current_student.id,
            profile_id=profile.id,
            version_number=orig_num,
            title=f"Original uploaded resume ({body.file_name or 'resume'})",
            version_type="original_upload",
            template_id=body.template_id,
            content_json=uploaded_parsed,
            raw_text=raw_text,
            comparison_json={},
            profile_snapshot_updated_at=profile.updated_at.isoformat() if profile.updated_at else None,
        )
        db.add(original_version)
        db.commit()
        db.refresh(original_version)
    elif body.source_resume_version_id:
        original_version = (
            db.query(ResumeVersion)
            .filter(
                ResumeVersion.id == body.source_resume_version_id,
                ResumeVersion.student_id == current_student.id,
            )
            .first()
        )
        if not original_version:
            raise HTTPException(status_code=404, detail="Source resume version not found")
        uploaded_parsed = original_version.content_json or {}
    else:
        raise HTTPException(status_code=400, detail="Upload an existing PDF/DOCX resume or select a saved version.")

    jd_text = body.job_description or ""
    if body.jd_file_base64:
        jb64 = body.jd_file_base64
        if "," in jb64 and jb64.strip().startswith("data:"):
            jb64 = jb64.split(",", 1)[1]
        try:
            jd_bytes = base64.b64decode(jb64)
            extracted_jd = extract_jd_bytes(jd_bytes, body.jd_file_name or "jd.txt")
            jd_text = f"{jd_text}\n{extracted_jd}".strip()
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Invalid job description file: {exc}") from exc

    updated_content, comparison = build_targeted_updated_resume(
        uploaded_parsed=uploaded_parsed,
        profile=profile,
        sources=sources,
        career_goal=body.career_goal,
        template_id=body.template_id,
        target_job_title=body.target_job_title,
        target_company=body.target_company,
        job_description=jd_text or None,
        preferred_industry=body.preferred_industry,
    )

    new_num = _next_version_number(db, current_student.id)
    new_version = ResumeVersion(
        student_id=current_student.id,
        profile_id=profile.id,
        version_number=new_num,
        title=f"{body.career_goal} targeted resume",
        version_type="targeted_update",
        template_id=body.template_id,
        career_goal=body.career_goal,
        target_job_title=body.target_job_title,
        target_company=body.target_company,
        job_description=body.job_description,
        preferred_industry=body.preferred_industry,
        source_resume_version_id=original_version.id,
        content_json=updated_content,
        comparison_json=comparison,
        profile_snapshot_updated_at=profile.updated_at.isoformat() if profile.updated_at else None,
    )
    db.add(new_version)
    db.commit()
    db.refresh(new_version)

    return {
        "original_version": _serialize_version(original_version),
        "updated_version": _serialize_version(new_version),
        "comparison": comparison,
    }


@router.put("/versions/{version_id}")
async def edit_version(
    version_id: int,
    body: ResumeEditIn,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    """Save edits to a generated or updated resume version (original uploads remain immutable)."""
    v = (
        db.query(ResumeVersion)
        .filter(ResumeVersion.id == version_id, ResumeVersion.student_id == current_student.id)
        .first()
    )
    if not v:
        raise HTTPException(status_code=404, detail="Resume version not found")
    if v.version_type == "original_upload":
        raise HTTPException(status_code=400, detail="Original uploaded resumes cannot be overwritten.")

    if body.title is not None:
        v.title = body.title
    if body.template_id is not None:
        v.template_id = body.template_id
    v.content_json = body.content_json
    flag_modified(v, "content_json")
    db.commit()
    db.refresh(v)
    return _serialize_version(v)


@router.post("/versions/{version_id}/regenerate-section")
async def regenerate_section(
    version_id: int,
    body: SectionRegenerateIn,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    """Regenerate an individual resume section using the student's current verified profile."""
    v = (
        db.query(ResumeVersion)
        .filter(ResumeVersion.id == version_id, ResumeVersion.student_id == current_student.id)
        .first()
    )
    if not v:
        raise HTTPException(status_code=404, detail="Resume version not found")
    profile = db.query(StudentProfile).filter(StudentProfile.id == v.profile_id).first()
    sources = db.query(ProfileSource).filter(ProfileSource.profile_id == v.profile_id).all()

    fresh = build_resume_content_from_profile(
        profile=profile,
        sources=sources,
        template_id=v.template_id,
        resume_type=v.career_goal or "General Profile Resume",
        career_goal=v.career_goal,
    )
    sec = body.section
    if sec not in fresh:
        raise HTTPException(status_code=400, detail=f"Unsupported section: {sec}")

    content = dict(v.content_json or {})
    content[sec] = fresh[sec]
    v.content_json = content
    flag_modified(v, "content_json")
    db.commit()
    db.refresh(v)
    return _serialize_version(v)


@router.post("/versions/{version_id}/enhance-projects")
async def enhance_version_projects(
    version_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    """Rewrite project descriptions into concise, action-oriented ATS bullets from verified facts."""
    v = (
        db.query(ResumeVersion)
        .filter(ResumeVersion.id == version_id, ResumeVersion.student_id == current_student.id)
        .first()
    )
    if not v:
        raise HTTPException(status_code=404, detail="Resume version not found")
    if v.version_type == "original_upload":
        raise HTTPException(status_code=400, detail="Original uploaded resumes cannot be overwritten.")

    content = dict(v.content_json or {})
    projects = list(content.get("projects") or [])
    for p in projects:
        if isinstance(p, dict):
            p.pop("bullets", None)
    content["projects"] = enhance_project_descriptions(projects, career_goal=v.career_goal)
    v.content_json = content
    flag_modified(v, "content_json")
    db.commit()
    db.refresh(v)
    return _serialize_version(v)


@router.post("/versions/{version_id}/analyze")
async def analyze_version(
    version_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    """Run the 12-point ATS Readiness Checklist and JD Match Analysis on a resume version."""
    v = (
        db.query(ResumeVersion)
        .filter(ResumeVersion.id == version_id, ResumeVersion.student_id == current_student.id)
        .first()
    )
    if not v:
        raise HTTPException(status_code=404, detail="Resume version not found")

    content = v.content_json or {}
    readiness_checklist = analyze_resume_readiness(
        content,
        career_goal=v.career_goal,
        job_description=v.job_description,
    )
    jd_match = analyze_jd_match(
        content,
        career_goal=v.career_goal,
        job_description=v.job_description,
        target_job_title=v.target_job_title,
    )
    return {
        "version_id": v.id,
        "readiness_checklist": readiness_checklist,
        "jd_match": jd_match,
    }


@router.post("/versions/{version_id}/compare-role")
async def compare_with_skillforge_role(
    version_id: int,
    body: RoleCompareIn,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    """Compare a resume version against SkillForge's deterministic career engine for a target role."""
    v = (
        db.query(ResumeVersion)
        .filter(ResumeVersion.id == version_id, ResumeVersion.student_id == current_student.id)
        .first()
    )
    if not v:
        raise HTTPException(status_code=404, detail="Resume version not found")
    profile = db.query(StudentProfile).filter(StudentProfile.id == v.profile_id).first()
    _, matched_role, _, _ = _extract_goal_keywords(v.career_goal or "", v.target_job_title, v.job_description)
    role_id = body.role_id or matched_role or "data-scientist"
    sf_payload = student_profile_to_skillforge_input(profile, db, overrides={"role": role_id})
    result = run_agent(sf_payload)
    return {
        "role": result["role"],
        "readiness": result["analysis"]["readiness"],
        "projectedReadiness": result["analysis"]["projectedReadiness"],
        "gaps": result["analysis"]["gaps"],
        "strengths": result["analysis"]["strengths"],
    }


@router.get("/versions/{version_id}/download/pdf")
async def download_pdf(
    version_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    """Download a resume version as a formatted PDF."""
    v = (
        db.query(ResumeVersion)
        .filter(ResumeVersion.id == version_id, ResumeVersion.student_id == current_student.id)
        .first()
    )
    if not v:
        raise HTTPException(status_code=404, detail="Resume version not found")
    pdf_bytes = render_resume_pdf(v.content_json or {})
    filename = f"resume_v{v.version_number}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/versions/{version_id}/download/docx")
async def download_docx(
    version_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    """Download a resume version as an editable DOCX."""
    v = (
        db.query(ResumeVersion)
        .filter(ResumeVersion.id == version_id, ResumeVersion.student_id == current_student.id)
        .first()
    )
    if not v:
        raise HTTPException(status_code=404, detail="Resume version not found")
    docx_bytes = render_resume_docx(v.content_json or {})
    filename = f"resume_v{v.version_number}.docx"
    return Response(
        content=docx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
