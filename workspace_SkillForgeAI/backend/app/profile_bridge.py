"""Bridge mapping an approved StudentProfile into SkillForge's deterministic career engine."""
from __future__ import annotations

from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from models.profile import StudentProfile, ProfileSource, ProfileField, SourceType
from models.games import SkillGameProgress
from models.assessment import DomainTestAttempt, AiAssessmentReport
from app.knowledge import SKILLS, resolve_skill
from app.engine import resolve_role


def _infer_evidence_and_level(
    skill_name: str,
    skill_id: str,
    project_text: str,
    exp_text: str,
    cert_names: List[str],
    confirmed_levels: Dict[str, str],
) -> tuple[str, str]:
    """Determine SkillForge level & evidence without inventing proficiency."""
    if skill_id in confirmed_levels:
        return confirmed_levels[skill_id], "student"
    lower = skill_name.lower()
    if any(lower in c.lower() for c in cert_names):
        return "intermediate", "certification"
    if lower in exp_text:
        return "intermediate", "work"
    if lower in project_text:
        return "intermediate", "project"
    # Extracted from resume/LinkedIn/GitHub without deeper proof -> beginner (conservative)
    return "beginner", "self-reported"


def student_profile_to_skillforge_input(
    profile: StudentProfile,
    db: Session,
    overrides: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Convert canonical StudentProfile + sources into SkillForge ProfileIn dict."""
    overrides = overrides or {}
    personal = profile.personal_info if isinstance(profile.personal_info, dict) else {}
    career = profile.career_preferences if isinstance(profile.career_preferences, dict) else {}
    tech = profile.technical_skills if isinstance(profile.technical_skills, dict) else {}
    projects = profile.projects if isinstance(profile.projects, list) else []
    experience = profile.experience if isinstance(profile.experience, list) else []
    certs_list = profile.certifications if isinstance(profile.certifications, list) else []

    sources = db.query(ProfileSource).filter(ProfileSource.profile_id == profile.id).all()
    fields = db.query(ProfileField).filter(ProfileField.profile_id == profile.id).all()

    confirmed_levels: Dict[str, str] = {}
    for f in fields:
        if f.student_confirmed and f.field_path.startswith("skill_level.") and f.student_value:
            confirmed_levels[f.field_name] = f.student_value

    github_url = personal.get("github") or ""
    linkedin_url = personal.get("linkedin") or ""
    for src in sources:
        if src.source_type == SourceType.GITHUB and src.source_url and not github_url:
            github_url = src.source_url
        if src.source_type == SourceType.LINKEDIN and src.source_url and not linkedin_url:
            linkedin_url = src.source_url

    cert_names = [c.get("name", "").strip() for c in certs_list if isinstance(c, dict) and c.get("name")]

    project_text = " ".join(
        f"{p.get('title', '')} {p.get('description', '')} {' '.join(p.get('technologies', []) or [])}"
        for p in projects if isinstance(p, dict)
    ).lower()
    exp_text = " ".join(
        f"{e.get('role', '')} {e.get('company', '')} {e.get('description', '')}"
        for e in experience if isinstance(e, dict)
    ).lower()

    # Collect all skills from technical_skills dict
    raw_skill_names: List[str] = []
    for cat_vals in tech.values():
        if isinstance(cat_vals, list):
            for s in cat_vals:
                if isinstance(s, str) and s.strip() and s.strip() not in raw_skill_names:
                    raw_skill_names.append(s.strip())

    mapped_skills: List[Dict[str, Any]] = []
    seen_ids: set[str] = set()
    for sname in raw_skill_names:
        sid = resolve_skill(sname)
        if sid and sid not in seen_ids:
            seen_ids.add(sid)
            lvl, ev = _infer_evidence_and_level(sname, sid, project_text, exp_text, cert_names, confirmed_levels)
            mapped_skills.append({
                "id": sid,
                "name": SKILLS[sid]["name"],
                "level": lvl,
                "evidence": ev,
            })
        elif not sid:
            mapped_skills.append({
                "name": sname,
                "level": "beginner",
                "evidence": "self-reported",
            })

    # Incorporate verified Intermediate/Advanced Nightgrid assessments (never Beginner-only)
    if profile.student_id:
        game_rows = db.query(SkillGameProgress).filter(
            SkillGameProgress.student_id == profile.student_id,
            SkillGameProgress.completed.is_(True),
            SkillGameProgress.difficulty.in_(["Intermediate", "Advanced"]),
        ).all()
        rank = {"beginner": 1, "intermediate": 2, "advanced": 3}
        by_sid = {m["id"]: m for m in mapped_skills if m.get("id")}
        for gr in game_rows:
            # Map skill_id (e.g. 'frontend-react', 'programming-python') to SkillForge skill ID
            candidates = [
                gr.skill_id,
                gr.skill_id.split("-", 1)[-1] if "-" in gr.skill_id else gr.skill_id,
                gr.skill_id.replace("frontend-", "").replace("programming-", "").replace("backend-", "").replace("ai-ml-", "").replace("cloud-devops-", "").replace("data-science-", ""),
            ]
            sf_sid = next((resolve_skill(c) for c in candidates if resolve_skill(c)), None)
            if not sf_sid:
                continue
            target_lvl = "advanced" if gr.difficulty == "Advanced" else "intermediate"
            if sf_sid in by_sid:
                if rank.get(by_sid[sf_sid]["level"], 1) < rank[target_lvl]:
                    by_sid[sf_sid]["level"] = target_lvl
                    by_sid[sf_sid]["evidence"] = "nightgrid-assessment"
            else:
                entry = {
                    "id": sf_sid,
                    "name": SKILLS[sf_sid]["name"],
                    "level": target_lvl,
                    "evidence": "nightgrid-assessment",
                }
                mapped_skills.append(entry)
                by_sid[sf_sid] = entry

        # Incorporate verified Caliber Domain Test attempts (independent assessment evidence)
        domain_attempts = db.query(DomainTestAttempt).filter(
            DomainTestAttempt.student_id == profile.student_id,
        ).all()
        for att in domain_attempts:
            for sb in (att.skill_breakdown_json or []):
                if not isinstance(sb, dict):
                    continue
                sname = sb.get("skillName") or sb.get("skillId") or ""
                sf_sid = resolve_skill(sname)
                if not sf_sid:
                    continue
                pt = sb.get("placedTier") or "l1"
                target_lvl = "advanced" if pt in ("l3", "l4") else ("intermediate" if pt == "l2" else "beginner")
                if target_lvl == "beginner":
                    continue
                if sf_sid in by_sid:
                    if rank.get(by_sid[sf_sid]["level"], 1) < rank[target_lvl]:
                        by_sid[sf_sid]["level"] = target_lvl
                        by_sid[sf_sid]["evidence"] = "caliber-assessment"
                else:
                    entry = {
                        "id": sf_sid,
                        "name": SKILLS[sf_sid]["name"],
                        "level": target_lvl,
                        "evidence": "caliber-assessment",
                    }
                    mapped_skills.append(entry)
                    by_sid[sf_sid] = entry

    # Determine target role from overrides or career_preferences.preferred_roles
    target_role = overrides.get("role") or ""
    if not target_role:
        pref_roles = career.get("preferred_roles") or []
        if isinstance(pref_roles, str):
            pref_roles = [r.strip() for r in pref_roles.split(",") if r.strip()]
        for pr in pref_roles:
            resolved = resolve_role(pr)
            if resolved:
                target_role = resolved
                break
    if not target_role:
        target_role = "data-scientist"

    # Determine experience bracket
    exp_bracket = overrides.get("experience")
    if not exp_bracket:
        if len(experience) == 0:
            exp_bracket = "student"
        elif len(experience) == 1:
            exp_bracket = "0-1"
        else:
            exp_bracket = "1-3"

    # Determine goal
    goal = overrides.get("goal") or ""
    if not goal:
        domains = career.get("interested_domains") or []
        if isinstance(domains, list) and domains:
            goal = f"Build readiness in {', '.join(str(d) for d in domains[:3])}"
        elif personal.get("headline"):
            goal = str(personal["headline"])[:200]

    current_role = personal.get("headline") or ""
    if not current_role and experience and isinstance(experience[0], dict):
        current_role = f"{experience[0].get('role', '')} at {experience[0].get('company', '')}".strip(" at")

    return {
        "name": personal.get("name") or (profile.student.full_name if profile.student else "Learner"),
        "role": target_role,
        "currentRole": current_role[:60],
        "experience": exp_bracket,
        "goal": goal[:200],
        "skills": mapped_skills,
        "certifications": cert_names,
        "hoursPerWeek": int(overrides.get("hoursPerWeek") or 10),
        "weeks": int(overrides.get("weeks") or 12),
        "learningStyle": overrides.get("learningStyle") or "mixed",
        "projects": len(projects),
        "location": (personal.get("location") or personal.get("address") or "")[:60],
        "github": github_url[:200],
        "linkedin": linkedin_url[:200],
        "linkedinHeadline": (personal.get("headline") or "")[:160],
        "linkedinConnections": overrides.get("linkedinConnections"),
        "linkedinPosts": overrides.get("linkedinPosts"),
    }
