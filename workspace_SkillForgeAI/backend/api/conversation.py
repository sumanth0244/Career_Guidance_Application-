"""Conversation API routes."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified
from typing import Any, List, Optional
from datetime import datetime, timezone

from core.database import get_db
from api.auth import get_current_student
from models.student import Student
from models.profile import StudentProfile, ProfileField, ProfileSection, SourceType, VerificationStatus
from models.conversation import ConversationSession, ConversationMessage, ConversationStatus, MessageRole
from schemas.conversation import (
    ConversationStartRequest, ConversationStartResponse,
    ConversationMessageRequest, ConversationMessageResponse,
    ConversationHistoryResponse, ConversationMessageHistory,
    ConversationResumeRequest
)
from agents.supervisor_agent import SupervisorAgent

router = APIRouter(prefix="/conversation", tags=["Conversation"])
import structlog
logger = structlog.get_logger(__name__)


@router.post("/start", response_model=ConversationStartResponse)
async def start_conversation(
    request: ConversationStartRequest,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    """Start a new conversation session for profile completion."""
    # Verify profile exists and belongs to student
    profile = db.query(StudentProfile).filter(
        StudentProfile.id == request.profile_id,
        StudentProfile.student_id == current_student.id
    ).first()

    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    # Check if conversation already exists and is active
    existing = db.query(ConversationSession).filter(
        ConversationSession.profile_id == request.profile_id,
        ConversationSession.status == ConversationStatus.ACTIVE
    ).first()

    if existing:
        # Resume existing conversation
        return await resume_conversation(existing.id, current_student, db)

    # Get missing fields dynamically from profile
    missing_fields = get_missing_fields(profile)

    # Create conversation session
    session = ConversationSession(
        student_id=current_student.id,
        profile_id=request.profile_id,
        status=ConversationStatus.ACTIVE if missing_fields else ConversationStatus.COMPLETED,
        missing_fields=[f["field"] for f in missing_fields],
        questions_asked=[],
        turn_count=0
    )
    db.add(session)
    current_student.onboarding_status = "clarification_in_progress" if missing_fields else "profile_review_pending"
    current_student.active_profile_id = profile.id
    db.commit()
    db.refresh(session)

    # Get first question
    first_question = None
    first_q = missing_fields[0] if missing_fields else None
    if first_q:
        first_question = first_q.get("question", "Let's start with your basic information.")

    # Add AI message
    ai_message = ConversationMessage(
        session_id=session.id,
        role=MessageRole.AI,
        content=first_question or "Your profile looks complete! You can review and approve it now.",
        field_addressed=first_q.get("field") if first_q else None
    )
    db.add(ai_message)
    db.commit()

    return ConversationStartResponse(
        session_id=session.id,
        profile_id=profile.id,
        first_question=first_question,
        missing_fields=[f["field"] for f in missing_fields],
        total_missing=len(missing_fields),
        is_essential=first_q.get("is_essential", True) if first_q else False,
        skippable=not first_q.get("is_essential", True) if first_q else False,
        extracted_context={
            "name": (profile.personal_info or {}).get("name"),
            "college": get_college(profile),
            "degree": get_degree(profile),
            "skills_count": sum(len(v) for v in (profile.technical_skills or {}).values() if isinstance(v, list)),
            "projects_count": len(profile.projects or []),
        },
        message="Conversation started. Answer the questions to complete your profile."
    )


async def resume_conversation(
    session_id: int,
    current_student: Student,
    db: Session
) -> ConversationStartResponse:
    """Resume an existing conversation."""
    session = db.query(ConversationSession).filter(
        ConversationSession.id == session_id,
        ConversationSession.student_id == current_student.id
    ).first()

    if not session:
        raise HTTPException(status_code=404, detail="Conversation session not found")

    # Get last AI question
    last_ai = db.query(ConversationMessage).filter(
        ConversationMessage.session_id == session_id,
        ConversationMessage.role == MessageRole.AI
    ).order_by(ConversationMessage.created_at.desc()).first()

    # Count remaining missing fields
    asked_fields = session.questions_asked or []
    all_missing = session.missing_fields or []
    remaining = [f for f in all_missing if f not in asked_fields]

    next_question = None
    if remaining and last_ai:
        next_question = last_ai.content

    return ConversationStartResponse(
        session_id=session.id,
        profile_id=session.profile_id,
        first_question=next_question,
        missing_fields=remaining,
        total_missing=len(remaining),
        message="Conversation resumed."
    )


@router.post("/message", response_model=ConversationMessageResponse)
async def send_message(
    request: ConversationMessageRequest,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    """Send a message in the conversation."""
    # Verify session
    session = db.query(ConversationSession).filter(
        ConversationSession.id == request.session_id,
        ConversationSession.student_id == current_student.id
    ).first()

    if not session:
        raise HTTPException(status_code=404, detail="Conversation session not found")

    if session.status != ConversationStatus.ACTIVE:
        raise HTTPException(status_code=400, detail="Conversation is not active")

    # Save student message
    student_msg = ConversationMessage(
        session_id=session.id,
        role=MessageRole.STUDENT,
        content=request.content,
        field_addressed=request.field_addressed,
        is_skip=request.is_skip
    )
    db.add(student_msg)

    # Update session
    session.turn_count += 1
    session.last_activity_at = datetime.now(timezone.utc)
    db.commit()

    # Get current profile data
    profile = db.query(StudentProfile).filter(StudentProfile.id == session.profile_id).first()

    # Get pending questions (exclude already-asked fields)
    all_missing = session.missing_fields or []
    asked = list(session.questions_asked or [])
    pending = [f for f in all_missing if f not in asked]

    # Get current question being answered
    current_q = None
    if request.field_addressed:
        current_q = {"field": request.field_addressed}

    # Process turn
    response_data = await process_conversation_turn(
        session, request, profile, pending, current_q, db
    )

    # Mark field as asked only if there was no validation error
    if request.field_addressed and not response_data.get("validation_error"):
        if request.field_addressed not in asked:
            asked.append(request.field_addressed)
            session.questions_asked = asked
            flag_modified(session, "questions_asked")
        response_data["progress"] = calculate_progress(session, pending)

    # Save AI response
    ai_msg = ConversationMessage(
        session_id=session.id,
        role=MessageRole.AI,
        content=response_data.get("message", "Thank you!"),
        field_addressed=response_data.get("field_addressed"),
        validation_error=response_data.get("validation_error")
    )
    db.add(ai_msg)

    # Check if conversation is complete
    if response_data.get("is_complete"):
        session.status = ConversationStatus.COMPLETED
        session.completed_at = datetime.now(timezone.utc)
        profile.is_complete = True
        current_student.onboarding_status = "profile_review_pending"

    db.commit()

    next_field = response_data.get("next_field")
    optional_fields = {
        "personal_info.phone", "personal_info.location",
        "academic_info.semester", "academic_info.cgpa",
        "career_preferences.preferred_locations",
    }
    is_essential = bool(next_field and next_field not in optional_fields)

    return ConversationMessageResponse(
        message=response_data.get("message", "Thank you!"),
        field_addressed=response_data.get("field_addressed"),
        validation_error=response_data.get("validation_error"),
        is_complete=response_data.get("is_complete", False),
        next_question=response_data.get("next_question"),
        next_field=next_field,
        is_essential=is_essential,
        skippable=not is_essential and not response_data.get("is_complete", False),
        progress=response_data.get("progress", 0),
        missing_remaining=response_data.get("missing_remaining", 0)
    )


async def process_conversation_turn(
    session: ConversationSession,
    request: ConversationMessageRequest,
    profile: StudentProfile,
    pending_questions: List[str],
    current_question: Optional[dict],
    db: Session
) -> dict:
    """Process a conversation turn using the conversational agent."""
    # This is a simplified version - in production, use the actual ConversationalAgent
    # For now, we'll handle basic validation and generate next question

    # Handle skip
    if request.is_skip:
        remaining = [f for f in pending_questions if f != request.field_addressed]
        next_field = remaining[0] if remaining else None
        next_q = get_next_question(remaining, profile)
        return {
            "message": "No problem! Let's move to the next question." + (f" {next_q}" if next_q else " Your profile is now complete!"),
            "field_addressed": request.field_addressed,
            "is_complete": next_q is None,
            "next_question": next_q,
            "next_field": next_field,
            "progress": calculate_progress(session, pending_questions),
            "missing_remaining": len(remaining)
        }

    # Validate based on field
    validation_error = validate_answer(request.content, request.field_addressed)
    if validation_error:
        return {
            "message": validation_error,
            "field_addressed": request.field_addressed,
            "validation_error": validation_error,
            "is_complete": False,
            "next_question": None,
            "next_field": request.field_addressed,
            "progress": calculate_progress(session, pending_questions),
            "missing_remaining": len(pending_questions)
        }

    # Update profile with answer
    update_profile_field(profile, request.field_addressed, request.content, db)

    # Get next question
    remaining = [f for f in pending_questions if f != request.field_addressed]
    next_field = remaining[0] if remaining else None
    next_q = get_next_question(remaining, profile)

    return {
        "message": "Got it!" + (f" {next_q}" if next_q else " Your profile is now complete! You can review and approve it."),
        "field_addressed": request.field_addressed,
        "is_complete": next_q is None,
        "next_question": next_q,
        "next_field": next_field,
        "progress": calculate_progress(session, pending_questions),
        "missing_remaining": len(remaining)
    }


def validate_answer(answer: str, field: Optional[str]) -> Optional[str]:
    """Validate answer based on field type."""
    if not field:
        return None

    if "email" in field and answer:
        import re
        if not re.match(r"^[^@]+@[^@]+\.[^@]+$", answer):
            return "Please provide a valid email address."

    if "phone" in field and answer:
        import re
        if not re.match(r"^[\+]?[\d\s\-\(\)]{10,}$", answer):
            return "Please provide a valid phone number."

    if "cgpa" in field and answer:
        try:
            val = float(answer)
            if val < 0 or val > 10:
                return "CGPA must be between 0 and 10."
        except ValueError:
            return "Please enter a valid number for CGPA."

    if "graduation_year" in field and answer:
        try:
            val = int(answer)
            if val < 2020 or val > 2030:
                return "Please enter a valid graduation year (2020-2030)."
        except ValueError:
            return "Please enter a valid year."

    if "programming_languages" in field and answer:
        items = [i.strip() for i in answer.split(",") if i.strip()]
        if len(items) == 0:
            return "Please provide at least one programming language."

    return None


SECTION_ENUM_MAP = {
    "personal_info": ProfileSection.PERSONAL,
    "personal": ProfileSection.PERSONAL,
    "academic_info": ProfileSection.ACADEMIC,
    "academic": ProfileSection.ACADEMIC,
    "technical_skills": ProfileSection.TECHNICAL_SKILLS,
    "projects": ProfileSection.PROJECTS,
    "experience": ProfileSection.EXPERIENCE,
    "certifications": ProfileSection.CERTIFICATIONS,
    "achievements": ProfileSection.ACHIEVEMENTS,
    "career_preferences": ProfileSection.CAREER_PREFERENCES,
    "additional_info": ProfileSection.ADDITIONAL,
    "additional": ProfileSection.ADDITIONAL,
}


def update_profile_field(profile: StudentProfile, field_path: Optional[str], value: str, db: Session):
    """Update a profile field with student's answer."""
    if not field_path or not value or "." not in field_path:
        return

    # Navigate to section
    parts = field_path.split(".")
    section_attr = parts[0]
    section_enum = SECTION_ENUM_MAP.get(section_attr)
    if not section_enum or not hasattr(profile, section_attr):
        return

    section_data = getattr(profile, section_attr, {})
    section_data = dict(section_data) if isinstance(section_data, dict) else {}

    current = section_data
    for part in parts[1:-1]:
        if part not in current or not isinstance(current[part], dict):
            current[part] = {}
        current = current[part]

    list_fields = {
        "technical_skills.programming_languages",
        "technical_skills.frameworks",
        "technical_skills.tools",
        "career_preferences.preferred_roles",
        "career_preferences.interested_domains",
        "career_preferences.preferred_locations",
    }
    stored_value: Any = (
        [item.strip() for item in value.split(",") if item.strip()]
        if field_path in list_fields
        else value
    )
    current[parts[-1]] = stored_value

    setattr(profile, section_attr, section_data)
    flag_modified(profile, section_attr)

    # Update field record
    field = db.query(ProfileField).filter(
        ProfileField.profile_id == profile.id,
        ProfileField.field_path == field_path
    ).first()

    if field:
        field.student_value = value
        field.student_confirmed = True
        field.student_modified = True
        field.verification_status = VerificationStatus.VERIFIED
        field.verified_at = datetime.now(timezone.utc)
    else:
        field = ProfileField(
            profile_id=profile.id,
            section=section_enum,
            field_name=parts[-1],
            field_path=field_path,
            value=value,
            source_type=SourceType.STUDENT,
            verification_status=VerificationStatus.VERIFIED,
            student_confirmed=True,
            student_modified=True,
            student_value=value,
            verified_at=datetime.now(timezone.utc)
        )
        db.add(field)

    db.commit()


def get_next_question(pending: List[str], profile: StudentProfile) -> Optional[str]:
    """Get the next question to ask."""
    if not pending:
        return None

    field = pending[0]
    questions = {
        "personal_info.name": "What is your full name?",
        "personal_info.email": "I could not find your email address in your LinkedIn data or resume. Could you provide it?",
        "personal_info.phone": "I could not find your phone number in your LinkedIn data or resume. Could you provide it?",
        "personal_info.location": "I could not find your address or location in your LinkedIn data or resume. What is your current city and state?",
        "academic_info.college": "Which college/university are you attending or did you graduate from?",
        "academic_info.degree": "What degree are you pursuing or have you completed?",
        "academic_info.branch": "What is your current academic branch/specialization?",
        "academic_info.semester": "What is your current semester or year of study? (optional - type 'skip' to skip)",
        "academic_info.graduation_year": "What is your expected or actual graduation year?",
        "academic_info.cgpa": "I could not find your CGPA in your LinkedIn data or resume. What is your current CGPA? (optional - type 'skip' to skip)",
        "technical_skills.programming_languages": "Which programming languages are you proficient in? (comma-separated, e.g., Python, JavaScript, Java)",
        "technical_skills.frameworks": "Which frameworks do you have experience with? (comma-separated, optional)",
        "technical_skills.tools": "What development tools are you familiar with? (comma-separated, optional)",
        "projects.projects": "Tell me about your key projects. For each: title, brief description, technologies used, and GitHub link if available.",
        "experience.experience": "Do you have any internships or work experience? Please describe: company, role, duration, and key responsibilities. (optional)",
        "career_preferences.preferred_roles": "What type of roles are you looking for? (e.g., Software Engineer, Data Scientist, Frontend Developer)",
        "career_preferences.interested_domains": "Which technical domains interest you most? (e.g., AI/ML, Web Development, Cloud, Embedded Systems)",
        "career_preferences.preferred_locations": "Which cities/regions would you prefer to work in? (optional)",
    }

    return questions.get(field, f"Please provide your {field.replace('_', ' ')}:")


def calculate_progress(session: ConversationSession, pending: List[str]) -> int:
    """Calculate conversation progress percentage."""
    total = len(session.missing_fields or [])
    if total == 0:
        return 100
    answered = len(session.questions_asked or [])
    return int((answered / total) * 100)


def get_missing_fields(profile: StudentProfile) -> List[dict]:
    """Get missing fields from profile (skipping fields already extracted)."""
    missing = []

    checks = [
        ("personal_info.name", profile.personal_info.get("name"), "personal_info.name", True, "Full name",
         "I could not find your full name in your LinkedIn data or resume. What is your full name?"),
        ("personal_info.email", profile.personal_info.get("email"), "personal_info.email", True, "Email",
         "I could not find your email address in your LinkedIn data or resume. Could you provide it?"),
        ("personal_info.phone", profile.personal_info.get("phone"), "personal_info.phone", False, "Phone number",
         "I could not find your phone number in your LinkedIn data or resume. Could you provide it?"),
        ("personal_info.location", profile.personal_info.get("location") or profile.personal_info.get("address"),
         "personal_info.location", False, "Address/location",
         "I could not find your address or location in your LinkedIn data or resume. Could you provide it?"),
        ("academic_info.college", get_college(profile), "academic_info.college", True, "College",
         "Which college/university are you attending or did you graduate from?"),
        ("academic_info.degree", get_degree(profile), "academic_info.degree", True, "Degree",
         "What degree are you pursuing or have you completed?"),
        ("academic_info.branch", get_branch(profile), "academic_info.branch", True, "Branch",
         "What is your current academic branch/specialization?"),
        ("academic_info.semester", profile.academic_info.get("semester"), "academic_info.semester", False, "Current semester",
         "What is your current semester or year of study? (optional - type 'skip' to skip)"),
        ("academic_info.graduation_year", get_graduation_year(profile), "academic_info.graduation_year", True, "Graduation year",
         "What is your expected or actual graduation year?"),
        ("academic_info.cgpa", get_cgpa(profile), "academic_info.cgpa", False, "CGPA",
         "I could not find your CGPA in your LinkedIn data or resume. What is your current CGPA? (optional - type 'skip' to skip)"),
        ("technical_skills.programming_languages", get_languages(profile), "technical_skills.programming_languages", True, "Programming languages",
         "Which programming languages are you comfortable with? (comma-separated, e.g., Python, JavaScript, Java)"),
        ("career_preferences.preferred_roles", profile.career_preferences.get("preferred_roles"), "career_preferences.preferred_roles", True, "Preferred roles",
         "What type of role are you targeting? (e.g., Software Engineer, Data Scientist, Backend Developer)"),
        ("career_preferences.interested_domains", profile.career_preferences.get("interested_domains"), "career_preferences.interested_domains", True, "Interested domains",
         "Which technical domains interest you most? (e.g., AI/ML, Web Development, Cloud, Embedded Systems)"),
        ("career_preferences.preferred_locations", profile.career_preferences.get("preferred_locations"), "career_preferences.preferred_locations", False, "Preferred locations",
         "Which locations would you prefer for internships or jobs? (optional - type 'skip' to skip)"),
    ]

    for field_name, value, field_path, essential, desc, question in checks:
        if not value or (isinstance(value, list) and len(value) == 0) or (isinstance(value, str) and not value.strip()):
            missing.append({
                "field": field_path,
                "description": desc,
                "is_essential": essential,
                "question": question,
            })

    return missing


def get_college(profile: StudentProfile) -> Optional[str]:
    if profile.academic_info.get("college"):
        return profile.academic_info.get("college")
    edu = profile.academic_info.get("education", [])
    if edu and isinstance(edu, list) and len(edu) > 0:
        return edu[0].get("institution")
    return None


def get_degree(profile: StudentProfile) -> Optional[str]:
    if profile.academic_info.get("degree"):
        return profile.academic_info.get("degree")
    edu = profile.academic_info.get("education", [])
    if edu and isinstance(edu, list) and len(edu) > 0:
        return edu[0].get("degree")
    return None


def get_branch(profile: StudentProfile) -> Optional[str]:
    if profile.academic_info.get("branch"):
        return profile.academic_info.get("branch")
    edu = profile.academic_info.get("education", [])
    if edu and isinstance(edu, list) and len(edu) > 0:
        return edu[0].get("field_of_study")
    return None


def get_graduation_year(profile: StudentProfile) -> Optional[str]:
    if profile.academic_info.get("graduation_year"):
        return str(profile.academic_info.get("graduation_year"))
    edu = profile.academic_info.get("education", [])
    if edu and isinstance(edu, list) and len(edu) > 0:
        end = edu[0].get("end_date")
        if end:
            return end.split("-")[0]
    return None


def get_cgpa(profile: StudentProfile) -> Optional[Any]:
    if profile.academic_info.get("cgpa"):
        return profile.academic_info.get("cgpa")
    edu = profile.academic_info.get("education", [])
    if edu and isinstance(edu, list) and len(edu) > 0:
        return edu[0].get("grade")
    return None


def get_languages(profile: StudentProfile) -> Optional[List]:
    return (
        profile.technical_skills.get("programming_languages")
        or profile.technical_skills.get("linkedin_technical_skills")
        or profile.technical_skills.get("linkedin_skills")
    )


@router.get("/history/{session_id}", response_model=ConversationHistoryResponse)
async def get_conversation_history(
    session_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    """Get conversation history."""
    session = db.query(ConversationSession).filter(
        ConversationSession.id == session_id,
        ConversationSession.student_id == current_student.id
    ).first()

    if not session:
        raise HTTPException(status_code=404, detail="Conversation session not found")

    messages = db.query(ConversationMessage).filter(
        ConversationMessage.session_id == session_id
    ).order_by(ConversationMessage.created_at).all()

    return ConversationHistoryResponse(
        session_id=session.id,
        profile_id=session.profile_id,
        status=session.status,
        messages=[
            ConversationMessageHistory(
                id=m.id,
                role=m.role,
                content=m.content,
                field_addressed=m.field_addressed,
                is_skip=m.is_skip,
                validation_error=m.validation_error,
                created_at=m.created_at
            ) for m in messages
        ],
        turn_count=session.turn_count,
        missing_fields=session.missing_fields or [],
        started_at=session.started_at,
        completed_at=session.completed_at
    )


@router.post("/resume", response_model=ConversationStartResponse)
async def resume_conversation_endpoint(
    request: ConversationResumeRequest,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    """Resume a paused conversation."""
    return await resume_conversation(request.session_id, current_student, db)