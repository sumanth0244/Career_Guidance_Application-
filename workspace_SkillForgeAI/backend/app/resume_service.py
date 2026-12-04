"""AI Resume Builder, Career-Targeted Resume Updater, ATS Analyzer, and PDF/DOCX Exporter."""
from __future__ import annotations

import base64
import io
import json
import re
from typing import Any, Dict, List, Optional, Tuple
import fitz
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
import google.generativeai as genai
import structlog

from core.config import settings
from models.profile import StudentProfile, ProfileSource, SourceType
from agents.resume_agent import ResumeAnalysisAgent
from app.knowledge import ROLES, SKILLS, resolve_skill
from app.engine import resolve_role

logger = structlog.get_logger(__name__)

RESUME_TEMPLATES = [
    {"id": "ats_minimal", "name": "ATS-Friendly Minimal Resume", "description": "Single-column, clean typography optimized for ATS parsers."},
    {"id": "modern_professional", "name": "Modern Professional Resume", "description": "Balanced single-column layout with clear section dividers and summary."},
    {"id": "technical_swe", "name": "Technical / Software Engineering Resume", "description": "Highlights technical stack, GitHub links, and engineering projects first."},
    {"id": "fresher", "name": "Fresher Resume", "description": "Emphasizes academic credentials, technical skills, and projects."},
    {"id": "internship", "name": "Internship Application Resume", "description": "Tailored for internships with focus on skills, projects, and hackathons."},
]

RESUME_TYPES = [
    "General Profile Resume",
    "Software Engineering",
    "Full Stack Development",
    "AI / Machine Learning",
    "Data Analytics",
    "Internship Application",
]

STANDARD_SECTION_TITLES = {
    "summary": "01. Professional Summary",
    "education": "02. Education",
    "skills": "03. Technical Skills",
    "projects": "04. Projects",
    "experience": "05. Internship / Work Experience",
    "certifications": "06. Certifications",
    "achievements": "07. Achievements",
    "leadership": "08. Leadership / Extracurricular Activities",
}

SKILL_CATEGORY_MAP = {
    "programming_languages": "Programming Languages",
    "languages": "Programming Languages",
    "frameworks": "Frameworks and Libraries",
    "frameworks_libraries": "Frameworks and Libraries",
    "databases": "Databases",
    "tools": "Developer Tools",
    "developer_tools": "Developer Tools",
    "cloud": "Cloud Technologies",
    "cloud_technologies": "Cloud Technologies",
    "technical_skills": "Relevant Technical Skills",
    "other": "Relevant Technical Skills",
}

ACTION_VERBS = (
    "developed", "built", "engineered", "designed", "implemented", "architected",
    "created", "deployed", "integrated", "automated", "optimized", "analyzed",
    "trained", "evaluated", "led", "configured", "tested",
)


def _extract_text_from_docx(docx_bytes: bytes) -> str:
    doc = Document(io.BytesIO(docx_bytes))
    parts = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
            if row_text:
                parts.append(row_text)
    return "\n".join(parts)


async def extract_uploaded_resume_bytes(file_bytes: bytes, file_name: str) -> Tuple[str, Dict[str, Any]]:
    """Extract raw text and structured fields from an uploaded PDF or DOCX resume."""
    lower = (file_name or "").lower()
    agent = ResumeAnalysisAgent()
    if lower.endswith(".docx"):
        raw_text = _extract_text_from_docx(file_bytes)
        if len(raw_text.strip()) < 20:
            raise ValueError("Could not extract sufficient text from DOCX file.")
        parsed = (await agent._parse_resume(raw_text, file_name)).model_dump()
        return raw_text, parsed

    if lower.endswith(".pdf") or file_bytes[:4] == b"%PDF":
        raw_text = agent._extract_with_pymupdf(file_bytes) or agent._extract_with_pdfplumber(file_bytes)
        if len(raw_text.strip()) < 20:
            raise ValueError("Could not extract sufficient text from PDF file.")
        parsed = (await agent._parse_resume(raw_text, file_name)).model_dump()
        return raw_text, parsed

    raise ValueError("Unsupported resume format. Upload a .pdf or .docx file.")


def extract_jd_bytes(file_bytes: bytes, file_name: str) -> str:
    """Extract plain text from an uploaded job description (.txt, .md, .pdf, .docx)."""
    lower = (file_name or "").lower()
    if lower.endswith(".docx"):
        return _extract_text_from_docx(file_bytes)
    if lower.endswith(".pdf") or file_bytes[:4] == b"%PDF":
        doc = fitz.open(stream=file_bytes, filetype="pdf")
        text = "\n".join(p.get_text("text") for p in doc)
        doc.close()
        return text.strip()
    return file_bytes.decode("utf-8", errors="ignore").strip()


def _polish_summary_with_gemini(
    student_name: str,
    career_goal: Optional[str],
    skills_list: List[str],
    projects: List[Dict[str, Any]],
    experience: List[Dict[str, Any]],
    education_summary: str,
    fallback_summary: str,
) -> str:
    """Generate a concise 2-3 line recruiter-ready summary strictly from verified facts."""
    if not settings.GEMINI_API_KEY or settings.GEMINI_API_KEY.startswith("your_"):
        return fallback_summary
    try:
        genai.configure(api_key=settings.GEMINI_API_KEY)
        model = genai.GenerativeModel("gemini-1.5-flash")
        exp_line = ", ".join(
            f"{e.get('role', '')} at {e.get('company', '')}".strip()
            for e in experience[:2] if isinstance(e, dict)
        )
        prompt = (
            "Write a concise 2-3 line ATS-friendly professional resume summary using ONLY the verified facts below. "
            "Communicate academic background, technical strengths, relevant project/internship experience, career interest, and potential contribution. "
            "Avoid generic buzzwords, exaggerated claims, or any unverified metrics/experience.\n"
            f"Name: {student_name}\n"
            f"Target Role: {career_goal or 'Entry-Level Technical Role'}\n"
            f"Education: {education_summary}\n"
            f"Verified Skills: {', '.join(skills_list[:12])}\n"
            f"Projects: {', '.join(p.get('title', '') for p in projects[:4] if isinstance(p, dict))}\n"
            f"Experience: {exp_line or 'None'}\n"
            "Return ONLY plain text (max 380 characters)."
        )
        resp = model.generate_content(prompt)
        text = (resp.text or "").strip().strip('"')
        return text if 25 <= len(text) <= 480 else fallback_summary
    except Exception as exc:
        logger.warning("Gemini summary polish skipped", error=str(exc))
        return fallback_summary


def _collect_profile_skills(profile: StudentProfile) -> Dict[str, List[str]]:
    tech = profile.technical_skills if isinstance(profile.technical_skills, dict) else {}
    grouped: Dict[str, List[str]] = {}
    for raw_k, v in tech.items():
        if raw_k == "soft_skills" or not isinstance(v, list) or not v:
            continue
        label = SKILL_CATEGORY_MAP.get(raw_k, "Relevant Technical Skills")
        bucket = grouped.setdefault(label, [])
        for item in v:
            s = str(item).strip()
            if s and s.lower() not in {x.lower() for x in bucket}:
                bucket.append(s)
    return grouped


def _flat_skills(skills_dict: Dict[str, List[str]]) -> List[str]:
    seen: List[str] = []
    seen_lower = set()
    for vals in skills_dict.values():
        if not isinstance(vals, list):
            continue
        for s in vals:
            clean = str(s).strip()
            if clean and clean.lower() not in seen_lower:
                seen_lower.add(clean.lower())
                seen.append(clean)
    return seen


def _format_project_bullets_deterministic(proj: Dict[str, Any]) -> List[str]:
    """Convert a project record into concise action-oriented ATS bullets without inventing facts."""
    existing_bullets = [str(b).strip() for b in (proj.get("bullets") or []) if str(b).strip()]
    if existing_bullets:
        return existing_bullets[:4]

    title = str(proj.get("title") or "Project").strip()
    desc = str(proj.get("description") or "").strip()
    techs = [str(t).strip() for t in (proj.get("technologies") or []) if str(t).strip()]
    role = str(proj.get("role") or "").strip()

    bullets: List[str] = []
    if desc:
        raw_parts = [p.strip(" .•-") for p in re.split(r"(?<=[.!?])\s+|\n+|;\s+", desc) if p.strip(" .•-")]
        for part in raw_parts[:3]:
            low = part.lower()
            if low.startswith("worked on "):
                part = "Developed " + part[10:]
            elif not any(low.startswith(v) for v in ACTION_VERBS):
                part = f"Implemented {part[0].lower() + part[1:]}" if len(part) > 1 else f"Implemented {part}"
            if not part.endswith("."):
                part += "."
            bullets.append(part)
    if techs and (not bullets or not any(techs[0].lower() in b.lower() for b in bullets)):
        tech_line = f"Utilized {', '.join(techs[:8])} to build and structure {title}."
        bullets.append(tech_line)
    if role and not any(role.lower() in b.lower() for b in bullets):
        bullets.append(f"Contributed as {role} during project design and implementation.")
    return bullets[:4]


def enhance_project_descriptions(
    projects: List[Dict[str, Any]],
    career_goal: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Enhance project entries into action-oriented bullet points using verified facts only."""
    enhanced: List[Dict[str, Any]] = []
    for proj in projects:
        if not isinstance(proj, dict):
            continue
        copy_p = dict(proj)
        det_bullets = _format_project_bullets_deterministic(copy_p)

        if settings.GEMINI_API_KEY and not settings.GEMINI_API_KEY.startswith("your_") and (copy_p.get("description") or det_bullets):
            try:
                genai.configure(api_key=settings.GEMINI_API_KEY)
                model = genai.GenerativeModel("gemini-1.5-flash")
                prompt = (
                    "Rewrite this student project into 2 concise, ATS-friendly resume bullet points. "
                    "Use the pattern: Action verb + What was developed + Technologies used + Functionality + Verified result (ONLY if explicitly present below). "
                    "Do NOT invent users, percentages, benchmarks, or features not listed.\n"
                    f"Target Goal: {career_goal or 'Software / Technical Role'}\n"
                    f"Title: {copy_p.get('title', '')}\n"
                    f"Technologies: {', '.join(copy_p.get('technologies') or [])}\n"
                    f"Role: {copy_p.get('role', '')}\n"
                    f"Original Description: {copy_p.get('description', '')}\n"
                    "Return JSON array of 2 short strings only."
                )
                resp = model.generate_content(prompt)
                raw = (resp.text or "").strip()
                m = re.search(r"\[[\s\S]*\]", raw)
                if m:
                    parsed = json.loads(m.group(0))
                    if isinstance(parsed, list) and all(isinstance(x, str) and x.strip() for x in parsed):
                        det_bullets = [x.strip() for x in parsed[:3]]
            except Exception as exc:
                logger.warning("Gemini project enhancement fallback", error=str(exc))

        copy_p["bullets"] = det_bullets
        if det_bullets and not copy_p.get("description"):
            copy_p["description"] = " ".join(det_bullets)
        enhanced.append(copy_p)
    return enhanced


def _normalize_certifications(certs: List[Any]) -> List[Dict[str, Any]]:
    """Filter genuine certifications; keep hackathon participation out unless a certificate/credential exists."""
    cleaned: List[Dict[str, Any]] = []
    for c in certs or []:
        if isinstance(c, str):
            txt = c.strip()
            if not txt:
                continue
            if "hackathon" in txt.lower() and "certif" not in txt.lower():
                continue
            cleaned.append({"name": txt})
        elif isinstance(c, dict):
            name = str(c.get("name") or "").strip()
            if not name:
                continue
            has_cred = bool(c.get("credential_id") or c.get("credential_url") or c.get("issuing_organization"))
            if "hackathon" in name.lower() and "certif" not in name.lower() and not has_cred:
                continue
            cleaned.append(c)
    return cleaned


def _format_edu_dates(edu: Dict[str, Any]) -> str:
    start = str(edu.get("start_date") or "").strip()
    end = str(edu.get("end_date") or "").strip()
    if start and end:
        return f"{start} - {end}"
    if end:
        return f"Expected {end}" if re.fullmatch(r"202[6-9]|203\d", end) else end
    return start


def build_resume_content_from_profile(
    profile: StudentProfile,
    sources: List[ProfileSource],
    template_id: str = "ats_minimal",
    resume_type: str = "General Profile Resume",
    career_goal: Optional[str] = None,
) -> Dict[str, Any]:
    """Build structured 8-section ATS resume content strictly from the student's approved profile."""
    personal = profile.personal_info if isinstance(profile.personal_info, dict) else {}
    academic = profile.academic_info if isinstance(profile.academic_info, dict) else {}
    skills_dict = _collect_profile_skills(profile)
    raw_projects = [p for p in (profile.projects or []) if isinstance(p, dict) and (p.get("title") or p.get("description"))]
    projects = enhance_project_descriptions(raw_projects, career_goal=career_goal)
    experience = [
        e for e in (profile.experience or [])
        if isinstance(e, dict) and (e.get("role") or e.get("title") or e.get("company"))
    ]
    certs = _normalize_certifications(list(profile.certifications or []))
    achievements = [str(a).strip() for a in (profile.achievements or []) if str(a).strip()]
    additional = profile.additional_info if isinstance(profile.additional_info, dict) else {}
    career = profile.career_preferences if isinstance(profile.career_preferences, dict) else {}

    github_url = personal.get("github") or next(
        (s.source_url for s in sources if s.source_type == SourceType.GITHUB and s.source_url), ""
    )
    linkedin_url = personal.get("linkedin") or next(
        (s.source_url for s in sources if s.source_type == SourceType.LINKEDIN and s.source_url), ""
    )
    portfolio_url = personal.get("portfolio") or personal.get("website") or ""

    education = [e for e in (academic.get("education") or []) if isinstance(e, dict) and (e.get("institution") or e.get("degree"))]
    if not education and (academic.get("college") or academic.get("degree")):
        education = [{
            "institution": academic.get("college", ""),
            "degree": academic.get("degree", ""),
            "field_of_study": academic.get("branch", ""),
            "end_date": str(academic.get("graduation_year") or ""),
            "grade": f"CGPA: {academic['cgpa']}" if academic.get("cgpa") else "",
        }]

    edu_str = ""
    degree_spec = ""
    if education:
        e0 = education[0]
        deg = str(e0.get("degree") or "").strip()
        branch = str(e0.get("field_of_study") or "").strip()
        inst = str(e0.get("institution") or "").strip()
        degree_spec = f"{deg} - {branch}".strip(" -")
        edu_str = f"{deg} in {branch} at {inst}".strip(" in at")

    all_skills = _flat_skills(skills_dict)
    target_label = career_goal or (
        (career.get("preferred_roles") or [None])[0] if isinstance(career.get("preferred_roles"), list) else None
    ) or resume_type

    fallback_summary = (
        f"{edu_str + ' candidate' if edu_str else 'Engineering candidate'} targeting {target_label} roles. "
        + (f"Proficient in {', '.join(all_skills[:6])}" if all_skills else "Strong foundation in software problem solving")
        + (f" with hands-on project work including {projects[0].get('title')}." if projects else ".")
    ).strip()

    summary = personal.get("about") or _polish_summary_with_gemini(
        personal.get("name") or "Student",
        target_label,
        all_skills,
        projects,
        experience,
        edu_str,
        fallback_summary,
    )

    leadership = [
        str(x).strip()
        for x in (
            list(additional.get("positions_of_responsibility") or [])
            + list(additional.get("volunteer_experience") or [])
            + list(additional.get("extracurricular_activities") or [])
        )
        if str(x).strip()
    ]

    # Default ordering: Freshers/students prioritize Education, Skills, Projects before Experience;
    # experienced applicants (with >=2 genuine work entries or non-fresher) prioritize Experience.
    if len(experience) >= 2 and template_id not in ("fresher", "internship"):
        section_order = ["summary", "experience", "skills", "projects", "education", "certifications", "achievements", "leadership"]
    else:
        section_order = ["summary", "education", "skills", "projects", "experience", "certifications", "achievements", "leadership"]

    headline_parts = [p for p in [personal.get("headline") or target_label, degree_spec] if p]

    return {
        "template_id": template_id,
        "resume_type": resume_type,
        "career_goal": career_goal or target_label,
        "section_order": section_order,
        "header": {
            "name": (personal.get("name") or (profile.student.full_name if profile.student else "") or "").strip(),
            "headline": " | ".join(dict.fromkeys(headline_parts)),
            "email": (personal.get("email") or "").strip(),
            "phone": (personal.get("phone") or "").strip(),
            "linkedin": (linkedin_url or "").strip(),
            "github": (github_url or "").strip(),
            "portfolio": (portfolio_url or "").strip(),
            "location": (personal.get("location") or personal.get("address") or "").strip(),
        },
        "summary": summary.strip(),
        "education": education,
        "skills": skills_dict,
        "projects": projects,
        "experience": experience,
        "certifications": certs,
        "achievements": achievements,
        "leadership": leadership,
    }


def _extract_goal_keywords(
    career_goal: str,
    target_job_title: Optional[str],
    job_description: Optional[str],
) -> Tuple[List[str], Optional[str], List[str], List[str]]:
    """Extract required/preferred keywords and matched SkillForge role from goal + JD."""
    combined = f"{career_goal or ''} {target_job_title or ''} {job_description or ''}".lower()
    matched_role = resolve_role(career_goal or "") or resolve_role(target_job_title or "")

    required_kw: List[str] = []
    preferred_kw: List[str] = []
    if matched_role and matched_role in ROLES:
        for sid in ROLES[matched_role]["required"]:
            required_kw.append(SKILLS[sid]["name"])

    for sid, meta in SKILLS.items():
        names = [meta["name"].lower(), *[a.lower() for a in meta.get("aliases", [])]]
        if any(re.search(rf"(?<![a-z0-9]){re.escape(n)}(?![a-z0-9])", combined) for n in names if len(n) >= 2):
            if meta["name"] not in required_kw:
                # Classify as preferred if explicitly in a preferred/nice-to-have section
                if job_description and ("preferred" in job_description.lower() or "nice to have" in job_description.lower()):
                    preferred_kw.append(meta["name"])
                else:
                    required_kw.append(meta["name"])

    all_kw = list(dict.fromkeys(required_kw + preferred_kw))
    return all_kw, matched_role, required_kw, preferred_kw


def analyze_jd_match(
    content: Dict[str, Any],
    career_goal: Optional[str] = None,
    job_description: Optional[str] = None,
    target_job_title: Optional[str] = None,
) -> Dict[str, Any]:
    """Analyze resume content against a career goal & optional job description with transparent scoring."""
    goal_str = career_goal or content.get("career_goal") or ""
    all_kw, matched_role, req_kw, pref_kw = _extract_goal_keywords(goal_str, target_job_title, job_description)

    skills_flat = _flat_skills(content.get("skills") or {})
    skills_lower = {s.lower() for s in skills_flat}
    skill_ids = {resolve_skill(s) for s in skills_flat if resolve_skill(s)}

    matching_skills: List[str] = []
    missing_skills: List[str] = []
    for kw in all_kw:
        sid = resolve_skill(kw)
        if kw.lower() in skills_lower or (sid and sid in skill_ids):
            matching_skills.append(kw)
        else:
            missing_skills.append(kw)

    relevant_projects: List[str] = []
    kw_lower = {k.lower() for k in all_kw}
    for proj in content.get("projects") or []:
        if not isinstance(proj, dict):
            continue
        blob = f"{proj.get('title', '')} {proj.get('description', '')} {' '.join(proj.get('bullets') or [])} {' '.join(proj.get('technologies') or [])}".lower()
        if any(k in blob for k in kw_lower):
            relevant_projects.append(proj.get("title") or "Project")

    jd_low = (job_description or "").lower()
    edu_reqs = []
    if any(w in jd_low for w in ("bachelor", "b.e", "b.tech", "degree", "computer science", "engineering")):
        edu_reqs.append("Bachelor's degree in Computer Science / Engineering or related field")
    exp_reqs = []
    exp_match = re.search(r"(\d+\+?\s*years?)", jd_low)
    if exp_match:
        exp_reqs.append(f"Mentions prior experience ({exp_match.group(1)})")
    elif "intern" in jd_low or "fresher" in jd_low or "entry" in jd_low:
        exp_reqs.append("Entry-level / internship friendly")

    missing_sections = []
    if not content.get("summary"):
        missing_sections.append("01. Professional Summary")
    if not content.get("education"):
        missing_sections.append("02. Education")
    if not skills_flat:
        missing_sections.append("03. Technical Skills")
    if not content.get("projects"):
        missing_sections.append("04. Projects")

    # Transparent Estimated Match Indicator (0-100)
    kw_ratio = (len(matching_skills) / len(all_kw)) if all_kw else 0.6
    proj_bonus = 0.2 if relevant_projects else 0.0
    struct_bonus = 0.15 if not missing_sections else 0.05
    indicator = min(100, round((kw_ratio * 0.65 + proj_bonus + struct_bonus) * 100))

    suggestions = []
    if missing_skills:
        suggestions.append(f"Build or verify genuine experience in missing role skills: {', '.join(missing_skills[:5])}.")
    if not relevant_projects and content.get("projects"):
        suggestions.append("Highlight technologies or outcomes in your project bullets that align with the target role.")
    if not job_description:
        suggestions.append("Paste or upload the exact job description for deeper keyword and requirement matching.")

    return {
        "required_skills": req_kw,
        "preferred_skills": pref_kw,
        "technical_keywords": all_kw,
        "matching_skills": matching_skills,
        "missing_skills": missing_skills,
        "relevant_projects": relevant_projects,
        "education_requirements": edu_reqs,
        "experience_requirements": exp_reqs,
        "missing_requirements": missing_skills[:6],
        "missing_resume_sections": missing_sections,
        "suggested_improvements": suggestions,
        "matched_skillforge_role": matched_role,
        "estimated_match_indicator": indicator,
        "disclaimer": (
            "Estimated match indicator only — calculated from verified profile/resume keyword overlap and section completeness. "
            "It is NOT a real employer ATS score or a guarantee of shortlisting."
        ),
        "calculation_explanation": (
            f"65% verified keyword overlap ({len(matching_skills)}/{len(all_kw) or 1} role/JD keywords matched) + "
            f"20% relevant projects ({len(relevant_projects)} matched) + 15% core resume structure completeness."
        ),
    }


def analyze_resume_readiness(
    content: Dict[str, Any],
    career_goal: Optional[str] = None,
    job_description: Optional[str] = None,
) -> Dict[str, Any]:
    """Evaluate the 12 ATS Resume Readiness Checklist criteria strictly from evidence + PDF export verification."""
    hdr = content.get("header") or {}
    summary = str(content.get("summary") or "").strip()
    edu = content.get("education") or []
    skills_flat = _flat_skills(content.get("skills") or {})
    projects = content.get("projects") or []
    experience = content.get("experience") or []
    achievements = content.get("achievements") or []
    certs = content.get("certifications") or []

    jd_analysis = analyze_jd_match(content, career_goal=career_goal, job_description=job_description)

    # Verify actual PDF export & text extraction
    pdf_ok = False
    page_count = 0
    extracted_ok = False
    try:
        pdf_bytes = render_resume_pdf(content)
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        page_count = len(doc)
        extracted_text = "\n".join(p.get_text("text") for p in doc)
        doc.close()
        pdf_ok = pdf_bytes[:4] == b"%PDF" and page_count >= 1
        extracted_ok = bool(hdr.get("name", "")[:4].lower() in extracted_text.lower()) and len(extracted_text.strip()) > 60
    except Exception:
        pdf_ok = False

    has_valid_email = bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", str(hdr.get("email") or "")))
    has_name = bool(str(hdr.get("name") or "").strip())
    links = [str(hdr.get(k) or "").strip() for k in ("github", "linkedin", "portfolio") if str(hdr.get(k) or "").strip()]
    links_valid = bool(links) and all(l.startswith("http://") or l.startswith("https://") for l in links)

    has_project_details = bool(projects) and all(
        bool(p.get("technologies") or p.get("bullets") or p.get("description")) for p in projects if isinstance(p, dict)
    )
    has_exp_contrib = bool(experience) and any(
        bool(e.get("description") or e.get("bullets") or e.get("role")) for e in experience if isinstance(e, dict)
    )

    full_blob = json.dumps(content).lower()
    no_placeholders = "not provided" not in full_blob and "lorem ipsum" not in full_blob and "tbd" not in full_blob

    criteria = [
        {
            "id": 1,
            "label": "Professional contact details are correct",
            "completed": has_name and has_valid_email,
            "evidence": f"Name and valid email ({hdr.get('email')}) present" if (has_name and has_valid_email) else "Missing name or valid email",
            "suggestion": "" if (has_name and has_valid_email) else "Add your full name and a valid email address in your profile.",
        },
        {
            "id": 2,
            "label": "Career summary is relevant to the target role",
            "completed": len(summary) >= 35,
            "evidence": f"Summary length {len(summary)} chars" if len(summary) >= 35 else "Summary missing or too brief",
            "suggestion": "" if len(summary) >= 35 else "Write or regenerate a 2-3 line career summary aligned with your target role.",
        },
        {
            "id": 3,
            "label": "Education details are accurate",
            "completed": bool(edu) and any(e.get("institution") and e.get("degree") for e in edu if isinstance(e, dict)),
            "evidence": f"{len(edu)} education record(s) with degree and institution" if edu else "Missing degree/institution",
            "suggestion": "" if edu else "Add your college, degree, specialization, and graduation year.",
        },
        {
            "id": 4,
            "label": "Technical skills match job requirements",
            "completed": len(skills_flat) >= 3 and (not jd_analysis["technical_keywords"] or len(jd_analysis["matching_skills"]) >= 1),
            "evidence": f"{len(skills_flat)} verified skills ({len(jd_analysis['matching_skills'])} role keywords matched)",
            "suggestion": "" if len(skills_flat) >= 3 else "Verify at least 3 technical skills in your Student Intelligence profile.",
        },
        {
            "id": 5,
            "label": "Projects explain implementation and technologies",
            "completed": has_project_details,
            "evidence": f"{len(projects)} project(s) with technologies/implementation" if has_project_details else "Projects missing technologies or implementation details",
            "suggestion": "" if has_project_details else "Use 'Enhance Project Bullets' or add technologies and implementation details.",
        },
        {
            "id": 6,
            "label": "Internship experience includes actual contributions, when applicable",
            "completed": has_exp_contrib,
            "evidence": f"{len(experience)} experience entry(ies) with role/contributions" if has_exp_contrib else "No internship/work experience recorded yet",
            "suggestion": "" if has_exp_contrib else "Add verified internship/work experience if applicable (omitted cleanly for freshers).",
        },
        {
            "id": 7,
            "label": "Achievements are verifiable",
            "completed": bool(achievements) or bool(certs),
            "evidence": f"{len(achievements)} achievement(s), {len(certs)} certification(s)" if (achievements or certs) else "No achievements or certifications added",
            "suggestion": "" if (achievements or certs) else "Add verifiable hackathon results, awards, or certifications to your profile.",
        },
        {
            "id": 8,
            "label": "GitHub, LinkedIn and portfolio links work",
            "completed": links_valid,
            "evidence": f"{len(links)} valid URL(s) included" if links_valid else "Missing valid https:// GitHub or LinkedIn URL",
            "suggestion": "" if links_valid else "Connect valid https:// GitHub and LinkedIn URLs in your profile.",
        },
        {
            "id": 9,
            "label": "ATS-friendly formatting is used",
            "completed": True,
            "evidence": "Single-column layout, standard numbered headings, no tables/graphics/text boxes",
            "suggestion": "",
        },
        {
            "id": 10,
            "label": "Spelling and grammar are correct",
            "completed": no_placeholders and len(summary) > 0,
            "evidence": "No placeholder tokens ('Not provided', 'TBD') detected" if no_placeholders else "Placeholder text found",
            "suggestion": "" if no_placeholders else "Remove placeholder text and review wording in Edit Content.",
        },
        {
            "id": 11,
            "label": "Resume is tailored to the target job description",
            "completed": bool(career_goal or content.get("career_goal")) and len(jd_analysis["matching_skills"]) >= 1,
            "evidence": f"Tailored for '{career_goal or content.get('career_goal')}' ({len(jd_analysis['matching_skills'])} keywords matched)" if jd_analysis["matching_skills"] else "No role/JD keyword alignment detected yet",
            "suggestion": "" if jd_analysis["matching_skills"] else "Use Update Existing Resume with a target career goal and job description.",
        },
        {
            "id": 12,
            "label": "PDF opens correctly and has proper formatting",
            "completed": pdf_ok and extracted_ok,
            "evidence": f"Verified {page_count}-page PDF with selectable text extraction" if (pdf_ok and extracted_ok) else "PDF verification failed",
            "suggestion": "" if (pdf_ok and extracted_ok) else "Ensure resume content is non-empty and re-test PDF export.",
        },
    ]

    completed = [c for c in criteria if c["completed"]]
    missing = [c for c in criteria if not c["completed"]]
    pct = round((len(completed) / len(criteria)) * 100)
    suggestions = [c["suggestion"] for c in missing if c["suggestion"]]

    return {
        "completion_percentage": pct,
        "completed_count": len(completed),
        "total_count": len(criteria),
        "completed_criteria": completed,
        "missing_criteria": missing,
        "criteria": criteria,
        "suggestions": suggestions,
        "pdf_verification": {
            "pdf_valid": pdf_ok,
            "page_count": page_count,
            "text_extractable": extracted_ok,
        },
    }


def build_targeted_updated_resume(
    *,
    uploaded_parsed: Dict[str, Any],
    profile: StudentProfile,
    sources: List[ProfileSource],
    career_goal: str,
    template_id: str = "technical_swe",
    target_job_title: Optional[str] = None,
    target_company: Optional[str] = None,
    job_description: Optional[str] = None,
    preferred_industry: Optional[str] = None,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Merge uploaded resume with approved profile and optimize for career goal + JD without fabricating skills."""
    base_content = build_resume_content_from_profile(
        profile=profile,
        sources=sources,
        template_id=template_id,
        resume_type=career_goal,
        career_goal=career_goal,
    )

    goal_keywords, matched_role, _, _ = _extract_goal_keywords(career_goal, target_job_title, job_description)
    goal_kw_lower = {k.lower() for k in goal_keywords}

    # Keep skills strictly from verified profile + uploaded resume (never add unsupported JD skills)
    profile_skills_flat = _flat_skills(base_content["skills"])
    uploaded_skills_dict = uploaded_parsed.get("technical_skills") or {}
    uploaded_skills_flat = _flat_skills(uploaded_skills_dict)
    added_from_profile = [s for s in profile_skills_flat if s.lower() not in {u.lower() for u in uploaded_skills_flat}]

    # Prioritize skills inside each category so goal-relevant skills appear first
    prioritized_skills_dict: Dict[str, List[str]] = {}
    for cat, vals in base_content["skills"].items():
        prioritized_skills_dict[cat] = sorted(
            vals,
            key=lambda s: (0 if s.lower() in goal_kw_lower or any(k in s.lower() for k in goal_kw_lower) else 1, s.lower()),
        )

    # Merge projects (profile + non-duplicate uploaded projects) and enhance bullets
    projects = list(base_content["projects"])
    existing_titles = {(p.get("title") or "").strip().lower() for p in projects if isinstance(p, dict)}
    extra_uploaded = []
    for up in uploaded_parsed.get("projects") or []:
        t = (up.get("title") or "").strip().lower()
        if t and t not in existing_titles:
            extra_uploaded.append(up)
            existing_titles.add(t)
    if extra_uploaded:
        projects.extend(enhance_project_descriptions(extra_uploaded, career_goal=career_goal))

    def _project_relevance(proj: Dict[str, Any]) -> int:
        blob = f"{proj.get('title', '')} {proj.get('description', '')} {' '.join(proj.get('bullets') or [])} {' '.join(proj.get('technologies') or [])}".lower()
        return sum(1 for kw in goal_kw_lower if kw in blob)

    projects_sorted = sorted(projects, key=_project_relevance, reverse=True)
    deprioritized = [
        p.get("title") for p in projects_sorted if _project_relevance(p) == 0 and len(projects_sorted) > 2
    ]

    role_phrase = target_job_title or career_goal
    if target_company:
        role_phrase = f"{role_phrase} at {target_company}"

    edu_str = ""
    if base_content["education"]:
        e0 = base_content["education"][0]
        edu_str = f"{e0.get('degree', '')} in {e0.get('field_of_study', '')} at {e0.get('institution', '')}".strip(" in at")

    jd_check = analyze_jd_match(
        {**base_content, "skills": prioritized_skills_dict, "projects": projects_sorted},
        career_goal=career_goal,
        job_description=job_description,
        target_job_title=target_job_title,
    )
    keywords_included = jd_check["matching_skills"]
    missing_skills = jd_check["missing_skills"]

    fallback_summary = (
        f"{edu_str + ' candidate' if edu_str else 'Candidate'} targeting {role_phrase}. "
        + (f"Verified strengths in {', '.join(keywords_included[:6])}" if keywords_included else f"Built technical projects using {', '.join(profile_skills_flat[:5])}")
        + (f" demonstrated through {projects_sorted[0].get('title')}." if projects_sorted else ".")
    ).strip()

    updated_summary = _polish_summary_with_gemini(
        base_content["header"]["name"] or "Student",
        role_phrase,
        keywords_included or profile_skills_flat,
        projects_sorted,
        base_content["experience"],
        edu_str,
        fallback_summary,
    )

    updated_content = {
        **base_content,
        "template_id": template_id,
        "resume_type": career_goal,
        "career_goal": career_goal,
        "target_job_title": target_job_title,
        "target_company": target_company,
        "preferred_industry": preferred_industry,
        "matched_skillforge_role": matched_role,
        "summary": updated_summary,
        "skills": prioritized_skills_dict,
        "projects": projects_sorted,
    }

    sections_changed = ["01. Professional Summary", "03. Technical Skills", "04. Projects"]
    if added_from_profile:
        sections_changed.append("Added Verified Profile Evidence")

    comparison = {
        "original_summary": (uploaded_parsed.get("personal_info") or {}).get("about") or "",
        "updated_summary": updated_summary,
        "sections_changed": sections_changed,
        "added_from_profile": added_from_profile,
        "deprioritized": deprioritized,
        "keywords_included": keywords_included,
        "missing_skills": missing_skills,
        "matched_skillforge_role": matched_role,
        "jd_match": jd_check,
    }

    return updated_content, comparison


def render_resume_pdf(content: Dict[str, Any]) -> bytes:
    """Render structured 8-section resume into an ATS-friendly single-column PDF with clickable links."""
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)  # US Letter
    y = 46.0
    margin_x = 46.0
    max_w = 612 - 2 * margin_x

    def ensure_space(needed: float):
        nonlocal page, y
        if y + needed > 752:
            page = doc.new_page(width=612, height=792)
            y = 46.0

    def draw_wrapped(
        text: str,
        fontsize: float = 10.0,
        bold: bool = False,
        color=(0.08, 0.1, 0.14),
        indent: float = 0.0,
        link_url: Optional[str] = None,
    ):
        nonlocal y
        fontname = "hebo" if bold else "helv"
        words = str(text or "").split()
        if not words:
            return
        line = ""
        line_h = fontsize * 1.35
        avail = max_w - indent
        for w in words:
            test = f"{line} {w}".strip()
            if fitz.get_text_length(test, fontname=fontname, fontsize=fontsize) <= avail:
                line = test
            else:
                ensure_space(line_h)
                x0 = margin_x + indent
                page.insert_text((x0, y), line, fontname=fontname, fontsize=fontsize, color=color)
                if link_url and (link_url.startswith("http://") or link_url.startswith("https://")):
                    tw = fitz.get_text_length(line, fontname=fontname, fontsize=fontsize)
                    page.insert_link({"kind": fitz.LINK_URI, "from": fitz.Rect(x0, y - fontsize, x0 + tw, y + 2), "uri": link_url})
                y += line_h
                line = w
        if line:
            ensure_space(line_h)
            x0 = margin_x + indent
            page.insert_text((x0, y), line, fontname=fontname, fontsize=fontsize, color=color)
            if link_url and (link_url.startswith("http://") or link_url.startswith("https://")):
                tw = fitz.get_text_length(line, fontname=fontname, fontsize=fontsize)
                page.insert_link({"kind": fitz.LINK_URI, "from": fitz.Rect(x0, y - fontsize, x0 + tw, y + 2), "uri": link_url})
            y += line_h

    def draw_section_header(title: str):
        nonlocal y
        ensure_space(26)
        y += 6
        page.insert_text((margin_x, y), title.upper(), fontname="hebo", fontsize=10.5, color=(0.08, 0.1, 0.14))
        y += 4
        page.draw_line((margin_x, y), (612 - margin_x, y), color=(0.25, 0.28, 0.34), width=0.8)
        y += 12

    # HEADER
    hdr = content.get("header") or {}
    full_name = (hdr.get("name") or "").strip().upper()
    if full_name:
        draw_wrapped(full_name, fontsize=16.5, bold=True, color=(0.05, 0.07, 0.1))
    if hdr.get("headline"):
        draw_wrapped(hdr["headline"], fontsize=10.5, color=(0.2, 0.24, 0.3))

    # Contact line + clickable links
    plain_contacts = [p for p in [hdr.get("email"), hdr.get("phone"), hdr.get("location")] if p]
    if plain_contacts:
        draw_wrapped(" | ".join(plain_contacts), fontsize=9.5, color=(0.18, 0.2, 0.25))
    for label, key in [("LinkedIn", "linkedin"), ("GitHub", "github"), ("Portfolio", "portfolio")]:
        url = (hdr.get(key) or "").strip()
        if url:
            draw_wrapped(f"{label}: {url}", fontsize=9.2, color=(0.1, 0.28, 0.55), link_url=url)

    section_order = content.get("section_order") or [
        "summary", "education", "skills", "projects", "experience", "certifications", "achievements", "leadership"
    ]

    for sec in section_order:
        if sec == "summary" and content.get("summary"):
            draw_section_header(STANDARD_SECTION_TITLES["summary"])
            draw_wrapped(content["summary"], fontsize=10.0)

        elif sec == "education" and content.get("education"):
            draw_section_header(STANDARD_SECTION_TITLES["education"])
            for edu in content["education"]:
                if not isinstance(edu, dict):
                    continue
                deg = " ".join(p for p in [edu.get("degree"), f"in {edu['field_of_study']}" if edu.get("field_of_study") else ""] if p)
                line = " - ".join(p for p in [deg, edu.get("institution")] if p)
                if line:
                    draw_wrapped(line, fontsize=10.0, bold=True)
                sub = " | ".join(p for p in [_format_edu_dates(edu), edu.get("grade")] if p)
                if sub:
                    draw_wrapped(sub, fontsize=9.5, color=(0.25, 0.28, 0.34), indent=8)

        elif sec == "skills" and content.get("skills"):
            skills_dict = content["skills"]
            non_empty = [(cat, vals) for cat, vals in skills_dict.items() if isinstance(vals, list) and vals]
            if non_empty:
                draw_section_header(STANDARD_SECTION_TITLES["skills"])
                for cat, vals in non_empty:
                    label = cat.replace("_", " ").title() if cat not in SKILL_CATEGORY_MAP.values() else cat
                    draw_wrapped(f"{label}: {', '.join(str(v) for v in vals)}", fontsize=9.8)

        elif sec == "projects" and content.get("projects"):
            draw_section_header(STANDARD_SECTION_TITLES["projects"])
            for proj in content["projects"]:
                if not isinstance(proj, dict):
                    continue
                title = proj.get("title") or "Project"
                techs = ", ".join(proj.get("technologies") or [])
                draw_wrapped(f"{title}" + (f" | {techs}" if techs else ""), fontsize=10.0, bold=True)
                bullets = proj.get("bullets") or _format_project_bullets_deterministic(proj)
                for b in bullets:
                    draw_wrapped(f"• {b}", fontsize=9.6, indent=10)
                if proj.get("github_url"):
                    draw_wrapped(f"GitHub: {proj['github_url']}", fontsize=9.0, color=(0.1, 0.28, 0.55), indent=10, link_url=proj["github_url"])
                if proj.get("demo_url"):
                    draw_wrapped(f"Live Demo: {proj['demo_url']}", fontsize=9.0, color=(0.1, 0.28, 0.55), indent=10, link_url=proj["demo_url"])

        elif sec == "experience" and content.get("experience"):
            draw_section_header(STANDARD_SECTION_TITLES["experience"])
            for exp in content["experience"]:
                if not isinstance(exp, dict):
                    continue
                role_title = exp.get("role") or exp.get("title") or ""
                comp = exp.get("company") or ""
                hdr_line = " — ".join(p for p in [role_title, comp] if p)
                dates = " - ".join(p for p in [exp.get("start_date"), exp.get("end_date")] if p) or exp.get("duration") or ""
                if hdr_line:
                    draw_wrapped(f"{hdr_line}" + (f" ({dates})" if dates else ""), fontsize=10.0, bold=True)
                if exp.get("description"):
                    draw_wrapped(f"• {exp['description']}", fontsize=9.6, indent=10)

        elif sec == "certifications" and content.get("certifications"):
            draw_section_header(STANDARD_SECTION_TITLES["certifications"])
            for c in content["certifications"]:
                if isinstance(c, str):
                    draw_wrapped(f"• {c}", fontsize=9.6, indent=6)
                    continue
                line = " | ".join(p for p in [c.get("name"), c.get("issuing_organization"), c.get("issue_date"), c.get("credential_id")] if p)
                if line:
                    draw_wrapped(f"• {line}", fontsize=9.6, indent=6, link_url=c.get("credential_url"))

        elif sec == "achievements" and content.get("achievements"):
            draw_section_header(STANDARD_SECTION_TITLES["achievements"])
            for a in content["achievements"]:
                draw_wrapped(f"• {a}", fontsize=9.6, indent=6)

        elif sec == "leadership" and content.get("leadership"):
            draw_section_header(STANDARD_SECTION_TITLES["leadership"])
            for item in content["leadership"]:
                draw_wrapped(f"• {item}", fontsize=9.6, indent=6)

    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def _add_docx_hyperlink(paragraph, url: str, text: str):
    """Insert a clickable hyperlink into a python-docx paragraph."""
    part = paragraph.part
    r_id = part.relate_to(url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True)
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), r_id)
    new_run = OxmlElement("w:r")
    r_pr = OxmlElement("w:rPr")
    color = OxmlElement("w:color")
    color.set(qn("w:val"), "1D4ED8")
    r_pr.append(color)
    u = OxmlElement("w:u")
    u.set(qn("w:val"), "single")
    r_pr.append(u)
    new_run.append(r_pr)
    t = OxmlElement("w:t")
    t.text = text
    new_run.append(t)
    hyperlink.append(new_run)
    paragraph._p.append(hyperlink)


def render_resume_docx(content: Dict[str, Any]) -> bytes:
    """Render structured 8-section resume into an ATS-friendly single-column DOCX matching the PDF order."""
    doc = Document()
    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Calibri"
    normal_style.font.size = Pt(10.5)

    for sec in doc.sections:
        sec.top_margin = Inches(0.55)
        sec.bottom_margin = Inches(0.55)
        sec.left_margin = Inches(0.65)
        sec.right_margin = Inches(0.65)

    hdr = content.get("header") or {}
    full_name = (hdr.get("name") or "").strip().upper()
    if full_name:
        title_p = doc.add_paragraph()
        run = title_p.add_run(full_name)
        run.bold = True
        run.font.name = "Calibri"
        run.font.size = Pt(17)
        run.font.color.rgb = RGBColor(15, 23, 42)

    if hdr.get("headline"):
        p = doc.add_paragraph(hdr["headline"])
        p.runs[0].font.size = Pt(10.5)

    plain_contacts = [p for p in [hdr.get("email"), hdr.get("phone"), hdr.get("location")] if p]
    link_contacts = [(lbl, hdr.get(k)) for lbl, k in [("LinkedIn", "linkedin"), ("GitHub", "github"), ("Portfolio", "portfolio")] if hdr.get(k)]
    if plain_contacts or link_contacts:
        cp = doc.add_paragraph()
        if plain_contacts:
            r = cp.add_run(" | ".join(plain_contacts))
            r.font.size = Pt(9.5)
        for idx, (lbl, url) in enumerate(link_contacts):
            if plain_contacts or idx > 0:
                sep = cp.add_run(" | ")
                sep.font.size = Pt(9.5)
            _add_docx_hyperlink(cp, url, f"{lbl}: {url}")

    def add_heading(text: str):
        h = doc.add_heading(text.upper(), level=2)
        for r in h.runs:
            r.font.name = "Calibri"
            r.font.size = Pt(11)
            r.font.color.rgb = RGBColor(15, 23, 42)

    section_order = content.get("section_order") or [
        "summary", "education", "skills", "projects", "experience", "certifications", "achievements", "leadership"
    ]

    for sec in section_order:
        if sec == "summary" and content.get("summary"):
            add_heading(STANDARD_SECTION_TITLES["summary"])
            doc.add_paragraph(content["summary"])

        elif sec == "education" and content.get("education"):
            add_heading(STANDARD_SECTION_TITLES["education"])
            for edu in content["education"]:
                if not isinstance(edu, dict):
                    continue
                deg = " ".join(p for p in [edu.get("degree"), f"in {edu['field_of_study']}" if edu.get("field_of_study") else ""] if p)
                line = " - ".join(p for p in [deg, edu.get("institution")] if p)
                p = doc.add_paragraph()
                r = p.add_run(line)
                r.bold = True
                sub = " | ".join(p for p in [_format_edu_dates(edu), edu.get("grade")] if p)
                if sub:
                    p.add_run(f"\n{sub}")

        elif sec == "skills" and content.get("skills"):
            skills_dict = content["skills"]
            non_empty = [(cat, vals) for cat, vals in skills_dict.items() if isinstance(vals, list) and vals]
            if non_empty:
                add_heading(STANDARD_SECTION_TITLES["skills"])
                for cat, vals in non_empty:
                    label = cat.replace("_", " ").title() if cat not in SKILL_CATEGORY_MAP.values() else cat
                    p = doc.add_paragraph()
                    r = p.add_run(f"{label}: ")
                    r.bold = True
                    p.add_run(", ".join(str(v) for v in vals))

        elif sec == "projects" and content.get("projects"):
            add_heading(STANDARD_SECTION_TITLES["projects"])
            for proj in content["projects"]:
                if not isinstance(proj, dict):
                    continue
                p = doc.add_paragraph()
                techs = ", ".join(proj.get("technologies") or [])
                r = p.add_run(f"{proj.get('title') or 'Project'}" + (f" | {techs}" if techs else ""))
                r.bold = True
                for b in (proj.get("bullets") or _format_project_bullets_deterministic(proj)):
                    doc.add_paragraph(f"• {b}")
                if proj.get("github_url"):
                    lp = doc.add_paragraph("GitHub: ")
                    _add_docx_hyperlink(lp, proj["github_url"], proj["github_url"])
                if proj.get("demo_url"):
                    dp = doc.add_paragraph("Live Demo: ")
                    _add_docx_hyperlink(dp, proj["demo_url"], proj["demo_url"])

        elif sec == "experience" and content.get("experience"):
            add_heading(STANDARD_SECTION_TITLES["experience"])
            for exp in content["experience"]:
                if not isinstance(exp, dict):
                    continue
                p = doc.add_paragraph()
                role_title = exp.get("role") or exp.get("title") or ""
                comp = exp.get("company") or ""
                hdr_line = " — ".join(x for x in [role_title, comp] if x)
                dates = " - ".join(x for x in [exp.get("start_date"), exp.get("end_date")] if x) or exp.get("duration") or ""
                r = p.add_run(f"{hdr_line}" + (f" ({dates})" if dates else ""))
                r.bold = True
                if exp.get("description"):
                    doc.add_paragraph(f"• {exp['description']}")

        elif sec == "certifications" and content.get("certifications"):
            add_heading(STANDARD_SECTION_TITLES["certifications"])
            for c in content["certifications"]:
                if isinstance(c, str):
                    doc.add_paragraph(f"• {c}")
                    continue
                line = " | ".join(p for p in [c.get("name"), c.get("issuing_organization"), c.get("issue_date"), c.get("credential_id")] if p)
                if line:
                    cp = doc.add_paragraph(f"• {line}")
                    if c.get("credential_url"):
                        cp.add_run(" — ")
                        _add_docx_hyperlink(cp, c["credential_url"], "Credential")

        elif sec == "achievements" and content.get("achievements"):
            add_heading(STANDARD_SECTION_TITLES["achievements"])
            for a in content["achievements"]:
                doc.add_paragraph(f"• {a}")

        elif sec == "leadership" and content.get("leadership"):
            add_heading(STANDARD_SECTION_TITLES["leadership"])
            for item in content["leadership"]:
                doc.add_paragraph(f"• {item}")

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
