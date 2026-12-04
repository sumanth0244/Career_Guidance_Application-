"""Caliber Domain Assessment & AI Adaptive Assessment Agent Service."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional
import google.generativeai as genai
from sqlalchemy.orm import Session

from core.config import settings
from models.assessment import DomainTestAttempt, AiAssessmentReport
from models.profile import StudentProfile

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "caliber_questions.json"
CALIBER_DATA = json.loads(DATA_PATH.read_text(encoding="utf-8"))

DOMAINS: List[Dict[str, Any]] = sorted(
    CALIBER_DATA.get("domains", []), key=lambda d: d.get("order", 99)
)
DOMAINS_BY_ID: Dict[str, Dict[str, Any]] = {d["id"]: d for d in DOMAINS}
ALL_SKILLS: List[Dict[str, Any]] = CALIBER_DATA.get("skills", [])
SKILLS_BY_ID: Dict[str, Dict[str, Any]] = {s["id"]: s for s in ALL_SKILLS}
QUESTIONS_BY_ID: Dict[str, Dict[str, Any]] = {
    q["id"]: q for s in ALL_SKILLS for q in s.get("questions", [])
}

TIER_META = {
    "not-tested": {"label": "Unassessed", "shortLabel": "Not started", "sfia": "—"},
    "l1": {"label": "L1 · Beginner", "shortLabel": "L1 Beginner", "sfia": "SFIA 1–2"},
    "l2": {"label": "L2 · Intermediate", "shortLabel": "L2 Intermediate", "sfia": "SFIA 3"},
    "l3": {"label": "L3 · Advanced", "shortLabel": "L3 Advanced", "sfia": "SFIA 4–5"},
    "l4": {"label": "L4 · Capstone Ready", "shortLabel": "L4 Verified", "sfia": "SFIA 5–6"},
}


def get_skills_for_domain(domain_id: str) -> List[Dict[str, Any]]:
    return [s for s in ALL_SKILLS if s["domainId"] == domain_id]


def build_domain_questions(domain_id: str, scope: str = "balanced") -> List[Dict[str, Any]]:
    """Exact Python port of Caliber's buildDomainQuestions(domainId, scope)."""
    skills = get_skills_for_domain(domain_id)
    if scope == "balanced":
        result = []
        for sk in skills:
            qs = sk.get("questions", [])
            for lvl in ("beginner", "intermediate", "advanced"):
                match = next((q for q in qs if q["level"] == lvl), None)
                if match:
                    result.append(match)
        return result
    if scope == "full":
        return [q for sk in skills for q in sk.get("questions", [])]
    return [
        q for sk in skills for q in sk.get("questions", []) if q["level"] == scope
    ]


def compute_tier_breakdown(
    questions: List[Dict[str, Any]],
    answers: Dict[str, int],
) -> Dict[str, Dict[str, int]]:
    """Exact port of Caliber's computeTierBreakdown."""
    out: Dict[str, Dict[str, int]] = {}
    for lvl in ("beginner", "intermediate", "advanced"):
        qs = [q for q in questions if q["level"] == lvl]
        correct = sum(1 for q in qs if answers.get(q["id"]) == q["correctIndex"])
        out[lvl] = {
            "correct": correct,
            "total": len(qs),
            "pct": round((correct / len(qs)) * 100) if qs else 0,
        }
    return out


def calibrate_placed_level(
    breakdown: Dict[str, Dict[str, int]],
    total_correct: int,
    total_questions: int,
    scope: str,
) -> str:
    """Exact port of Caliber's calibratePlacedLevel."""
    if total_questions == 0:
        return "not-tested"
    pct = (total_correct / total_questions) * 100

    if scope == "beginner":
        return "l2" if pct >= 70 else "l1"
    if scope == "intermediate":
        return "l3" if pct >= 75 else ("l2" if pct >= 50 else "l1")
    if scope == "advanced":
        return "l3" if pct >= 75 else "l2"

    b_pct = breakdown["beginner"]["pct"] if breakdown["beginner"]["total"] else 100
    i_pct = breakdown["intermediate"]["pct"] if breakdown["intermediate"]["total"] else pct
    a_pct = breakdown["advanced"]["pct"] if breakdown["advanced"]["total"] else 0

    if a_pct >= 67 and i_pct >= 67 and pct >= 75:
        return "l3"
    if i_pct >= 60 and b_pct >= 60 and pct >= 60:
        return "l2"
    return "l1"


def get_domains_overview(db: Session, student_id: int) -> Dict[str, Any]:
    """Return all 10 Caliber domains with question counts and student's latest attempt status."""
    attempts = (
        db.query(DomainTestAttempt)
        .filter(DomainTestAttempt.student_id == student_id)
        .order_by(DomainTestAttempt.created_at.desc())
        .all()
    )
    latest_by_domain: Dict[str, DomainTestAttempt] = {}
    count_by_domain: Dict[str, int] = {}
    for a in attempts:
        count_by_domain[a.domain_id] = count_by_domain.get(a.domain_id, 0) + 1
        if a.domain_id not in latest_by_domain:
            latest_by_domain[a.domain_id] = a

    out = []
    for d in DOMAINS:
        skills = get_skills_for_domain(d["id"])
        total_q = sum(len(s.get("questions", [])) for s in skills)
        latest = latest_by_domain.get(d["id"])
        out.append({
            "id": d["id"],
            "name": d["name"],
            "shortName": d.get("shortName", d["name"]),
            "standardFramework": d.get("standardFramework", ""),
            "description": d.get("description", ""),
            "skillCount": len(skills),
            "questionCount": total_q,
            "skills": [
                {"id": s["id"], "name": s["name"], "standardRef": s.get("standardRef", "")}
                for s in skills
            ],
            "previousStatus": TIER_META.get(latest.placed_tier, {}).get("label") if latest else "Not Attempted",
            "lastScorePct": latest.score_pct if latest else None,
            "attemptCount": count_by_domain.get(d["id"], 0),
        })
    return {"domains": out}


def start_domain_test(
    domain_id: str,
    scope: str = "balanced",
    feedback_mode: str = "exam",
    timed: bool = True,
) -> Dict[str, Any]:
    """Build a Caliber domain test session payload without exposing answers in exam mode."""
    if domain_id not in DOMAINS_BY_ID:
        raise ValueError(f"Unknown domain: {domain_id}")
    if scope not in ("balanced", "full", "beginner", "intermediate", "advanced"):
        raise ValueError(f"Invalid scope: {scope}")

    raw_qs = build_domain_questions(domain_id, scope)
    questions_out = []
    for q in raw_qs:
        item = {
            "id": q["id"],
            "skillId": q["skillId"],
            "skillName": SKILLS_BY_ID.get(q["skillId"], {}).get("name", q["skillId"]),
            "level": q["level"],
            "competency": q.get("competency", ""),
            "prompt": q["prompt"],
            "snippet": q.get("snippet"),
            "snippetLabel": q.get("snippetLabel"),
            "options": q["options"],
        }
        if feedback_mode == "instant":
            item["correctIndex"] = q["correctIndex"]
            item["explanation"] = q["explanation"]
        questions_out.append(item)

    domain = DOMAINS_BY_ID[domain_id]
    return {
        "domainId": domain_id,
        "domainName": domain["name"],
        "scope": scope,
        "feedbackMode": feedback_mode,
        "timed": timed,
        "targetMinutes": max(5, round(len(questions_out) * 1.2)),
        "totalQuestions": len(questions_out),
        "questions": questions_out,
    }


def score_and_save_domain_attempt(
    db: Session,
    student_id: int,
    domain_id: str,
    scope: str,
    feedback_mode: str,
    timed: bool,
    duration_seconds: int,
    question_ids: List[str],
    answers: Dict[str, int],
) -> Dict[str, Any]:
    """Score submitted answers with Caliber's scoring engine and persist DomainTestAttempt."""
    if domain_id not in DOMAINS_BY_ID:
        raise ValueError(f"Unknown domain: {domain_id}")
    domain = DOMAINS_BY_ID[domain_id]
    questions = [QUESTIONS_BY_ID[qid] for qid in question_ids if qid in QUESTIONS_BY_ID]
    if not questions:
        raise ValueError("No valid questions supplied for scoring.")

    total_q = len(questions)
    correct_count = sum(1 for q in questions if answers.get(q["id"]) == q["correctIndex"])
    score_pct = round((correct_count / total_q) * 100)
    diff_breakdown = compute_tier_breakdown(questions, answers)
    placed_tier = calibrate_placed_level(diff_breakdown, correct_count, total_q, scope)

    # Per-skill breakdown
    skill_groups: Dict[str, List[Dict[str, Any]]] = {}
    for q in questions:
        skill_groups.setdefault(q["skillId"], []).append(q)

    skill_breakdown = []
    strengths = []
    weak_areas = []
    for sid, sqs in skill_groups.items():
        sc = sum(1 for q in sqs if answers.get(q["id"]) == q["correctIndex"])
        spct = round((sc / len(sqs)) * 100)
        sname = SKILLS_BY_ID.get(sid, {}).get("name", sid)
        s_tier = calibrate_placed_level(compute_tier_breakdown(sqs, answers), sc, len(sqs), scope)
        skill_breakdown.append({
            "skillId": sid,
            "skillName": sname,
            "correct": sc,
            "total": len(sqs),
            "pct": spct,
            "placedTier": s_tier,
            "placedLabel": TIER_META.get(s_tier, {}).get("shortLabel", s_tier),
        })
        if spct >= 70:
            strengths.append(f"{sname} ({spct}%)")
        else:
            weak_areas.append(f"{sname} ({spct}%)")

    answer_review = []
    for q in questions:
        chosen = answers.get(q["id"])
        answer_review.append({
            "questionId": q["id"],
            "skillName": SKILLS_BY_ID.get(q["skillId"], {}).get("name", q["skillId"]),
            "level": q["level"],
            "prompt": q["prompt"],
            "snippet": q.get("snippet"),
            "options": q["options"],
            "selectedIndex": chosen,
            "correctIndex": q["correctIndex"],
            "isCorrect": chosen == q["correctIndex"],
            "explanation": q["explanation"],
        })

    attempt = DomainTestAttempt(
        student_id=student_id,
        domain_id=domain_id,
        domain_name=domain["name"],
        scope=scope,
        feedback_mode=feedback_mode,
        timed=1 if timed else 0,
        duration_seconds=max(0, int(duration_seconds or 0)),
        total_questions=total_q,
        correct_count=correct_count,
        score_pct=score_pct,
        placed_tier=placed_tier,
        difficulty_breakdown_json=diff_breakdown,
        skill_breakdown_json=skill_breakdown,
        strengths_json=strengths,
        weak_areas_json=weak_areas,
        answer_review_json=answer_review,
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)

    return _serialize_domain_attempt(attempt)


def _serialize_domain_attempt(a: DomainTestAttempt) -> Dict[str, Any]:
    return {
        "id": a.id,
        "domainId": a.domain_id,
        "domainName": a.domain_name,
        "scope": a.scope,
        "feedbackMode": a.feedback_mode,
        "timed": bool(a.timed),
        "durationSeconds": a.duration_seconds,
        "totalQuestions": a.total_questions,
        "correctCount": a.correct_count,
        "incorrectCount": a.total_questions - a.correct_count,
        "scorePct": a.score_pct,
        "placedTier": a.placed_tier,
        "proficiencyEstimate": TIER_META.get(a.placed_tier, {}).get("label", a.placed_tier),
        "sfiaLevel": TIER_META.get(a.placed_tier, {}).get("sfia", "—"),
        "difficultyBreakdown": a.difficulty_breakdown_json or {},
        "skillBreakdown": a.skill_breakdown_json or [],
        "strengths": a.strengths_json or [],
        "weakAreas": a.weak_areas_json or [],
        "answerReview": a.answer_review_json or [],
        "createdAt": a.created_at.isoformat() if a.created_at else None,
    }


def _profile_context_summary(db: Session, student_id: int) -> str:
    profile = db.query(StudentProfile).filter(StudentProfile.student_id == student_id).first()
    if not profile:
        return "No approved Student Intelligence profile available."
    tech = profile.technical_skills if isinstance(profile.technical_skills, dict) else {}
    flat = [str(x) for vals in tech.values() if isinstance(vals, list) for x in vals]
    projs = [p.get("title", "") for p in (profile.projects or []) if isinstance(p, dict)]
    career = profile.career_preferences if isinstance(profile.career_preferences, dict) else {}
    return (
        f"Profile Context (claimed, NOT verified mastery): Skills={', '.join(flat[:15])}; "
        f"Projects={', '.join(projs[:5])}; Preferred Roles={', '.join(career.get('preferred_roles') or [])}"
    )


def _call_gemini_json(system_instruction: str, user_prompt: str) -> Dict[str, Any]:
    api_key = (settings.GEMINI_API_KEY or "").strip()
    if not api_key or api_key.startswith("your_") or api_key == "MY_GEMINI_API_KEY":
        raise RuntimeError(
            "GEMINI_API_KEY is not configured on the backend. Add a valid key in .env to run AI Assessment Agent."
        )
    genai.configure(api_key=api_key)
    model = genai.GenerativeModel("gemini-1.5-flash", system_instruction=system_instruction)
    resp = model.generate_content(
        user_prompt,
        generation_config={"response_mime_type": "application/json", "temperature": 0.3},
    )
    raw = (resp.text or "").strip()
    m = re.search(r"\{[\s\S]*\}", raw)
    if not m:
        raise ValueError("AI agent returned non-JSON output.")
    return json.loads(m.group(0))


def run_adaptive_interview_step(
    db: Session,
    student_id: int,
    *,
    skill_id: Optional[str] = None,
    domain_id: Optional[str] = None,
    role_focus: Optional[str] = None,
    experience_level: Optional[str] = None,
    history: List[Dict[str, Any]],
    force_finalize: bool = False,
) -> Dict[str, Any]:
    """Port of Caliber's /api/agent/interview with L1-L4 calibration and persistent final report."""
    user_turns = [t for t in history if t.get("role") == "user"]
    user_count = len(user_turns)
    must_finalize = (force_finalize and user_count >= 1) or user_count >= 5

    if skill_id and skill_id in SKILLS_BY_ID:
        sk = SKILLS_BY_ID[skill_id]
        dom = DOMAINS_BY_ID.get(sk["domainId"], {})
        scope_label = sk["name"]
        scope_type = "skill"
        scope_ctx = f"TARGET SKILL: {sk['name']} ({sk['id']}) | DOMAIN: {dom.get('name', '')} | STANDARDS: {sk.get('standardRef', '')}"
    elif domain_id and domain_id in DOMAINS_BY_ID:
        dom = DOMAINS_BY_ID[domain_id]
        sks = get_skills_for_domain(domain_id)
        scope_label = dom["name"]
        scope_type = "domain"
        scope_ctx = f"TARGET DOMAIN: {dom['name']} ({dom.get('standardFramework', '')}) | SKILLS: {', '.join(s['name'] for s in sks)}"
    else:
        scope_label = role_focus or "General Software Engineering"
        scope_type = "role"
        scope_ctx = f"TARGET ROLE: {scope_label}"

    profile_ctx = _profile_context_summary(db, student_id)
    system_inst = (
        "You are Caliber's technical bar-raiser and market-standards adaptive assessment agent.\n"
        "LEVELS: l1=Beginner (SFIA 1-2), l2=Intermediate (SFIA 3), l3=Advanced (SFIA 4-5), l4=Lead (SFIA 6).\n"
        "RULES:\n"
        "1. Ask ONE focused, realistic open-ended technical scenario or reasoning question per turn. Never reveal the answer before the student responds.\n"
        "2. Evaluate the last student answer honestly as responseQuality: 'weak' | 'partial' | 'strong' | 'exceptional'.\n"
        "3. Adjust nextDifficulty ('l1'|'l2'|'l3'|'l4') dynamically up on strong/exceptional answers and down on weak answers.\n"
        "4. Never repeat questions already in the transcript.\n"
        "5. Return valid JSON ONLY."
    )

    transcript = "\n".join(
        f"{'AGENT' if t.get('role') == 'agent' else 'STUDENT'} [{t.get('difficulty', 'l2')}]: {t.get('text', '')}"
        for t in history
    ) or "(No messages yet — ask Question 1.)"

    if must_finalize:
        directive = (
            "FINALIZE NOW. Return JSON with keys: "
            "{\"status\":\"final\",\"responseQuality\":\"strong\",\"estimatedTier\":\"l1|l2|l3|l4\","
            "\"turnFeedback\":\"...\",\"report\":{\"placedTier\":\"l1|l2|l3|l4\",\"industryLevel\":\"...\","
            "\"sfiaLevel\":\"SFIA ...\",\"readinessScore\":0-100,\"confidencePct\":0-100,"
            "\"targetRoleFit\":\"...\",\"executiveSummary\":\"...\",\"detectedSkills\":[{\"name\":\"...\",\"tier\":\"l1|l2|l3|l4\",\"evidence\":\"...\"}],"
            "\"strengths\":[\"...\"],\"priorityGaps\":[\"...\"],\"marketComparison\":\"...\",\"recommendedNextAction\":\"...\","
            "\"disclaimer\":\"AI assessment estimate based on interview answers; distinct from verified real-world work experience.\"}}"
        )
    else:
        directive = (
            f"Ask Question #{user_count + 1}. Return JSON with keys: "
            "{\"status\":\"question\",\"responseQuality\":\"weak|partial|strong|exceptional|initial\","
            "\"estimatedTier\":\"l1|l2|l3|l4\",\"turnFeedback\":\"1-2 crisp sentences evaluating the last answer (empty on Q1)\","
            "\"nextQuestion\":\"...\",\"nextDifficulty\":\"l1|l2|l3|l4\"}"
        )

    prompt = (
        f"{scope_ctx}\nEXPERIENCE LEVEL: {experience_level or 'Student / Entry-Level'}\n"
        f"{profile_ctx}\n\nTRANSCRIPT:\n{transcript}\n\n{directive}"
    )
    data = _call_gemini_json(system_inst, prompt)

    if data.get("status") == "final" and isinstance(data.get("report"), dict):
        rep = data["report"]
        tier = rep.get("placedTier") or data.get("estimatedTier") or "l2"
        saved = AiAssessmentReport(
            student_id=student_id,
            mode="interview",
            scope_type=scope_type,
            target_label=scope_label,
            domain_id=domain_id,
            skill_id=skill_id,
            target_role=role_focus,
            placed_tier=tier,
            industry_level=rep.get("industryLevel") or TIER_META.get(tier, {}).get("label", tier),
            sfia_level=rep.get("sfiaLevel") or TIER_META.get(tier, {}).get("sfia", "SFIA 3"),
            readiness_score=int(rep.get("readinessScore") or 60),
            confidence_pct=int(rep.get("confidencePct") or 75),
            report_json=rep,
            transcript_json=history,
        )
        db.add(saved)
        db.commit()
        db.refresh(saved)
        data["savedReportId"] = saved.id

    return data


def run_analyze_work(
    db: Session,
    student_id: int,
    *,
    mode: str,
    text: str,
    target_role: Optional[str] = None,
) -> Dict[str, Any]:
    """Port of Caliber's /api/agent/analyze to evaluate code, explanations, projects, or transcripts."""
    if len((text or "").strip()) < 20:
        raise ValueError("Please provide at least 20 characters of technical work, code, or explanation.")

    profile_ctx = _profile_context_summary(db, student_id)
    system_inst = (
        "You are Caliber's technical work evaluation and market-benchmarking agent.\n"
        "Evaluate the submitted code, technical explanation, project description, or transcript honestly.\n"
        "Distinguish keyword listing from actual verified understanding, implementation quality, and problem-solving.\n"
        "Return valid JSON ONLY."
    )
    prompt = (
        f"WORK MODE: {mode}\nTARGET ROLE: {target_role or 'Software / Technical Role'}\n{profile_ctx}\n\n"
        f"SUBMITTED MATERIAL:\n{text[:18000]}\n\n"
        "Return JSON: {\"placedTier\":\"l1|l2|l3|l4\",\"industryLevel\":\"...\",\"sfiaLevel\":\"SFIA ...\","
        "\"readinessScore\":0-100,\"confidencePct\":0-100,\"targetRoleFit\":\"...\",\"executiveSummary\":\"...\","
        "\"detectedSkills\":[{\"name\":\"...\",\"tier\":\"l1|l2|l3|l4\",\"evidence\":\"...\"}],"
        "\"strengths\":[\"...\"],\"priorityGaps\":[\"...\"],\"marketComparison\":\"...\",\"recommendedNextAction\":\"...\","
        "\"disclaimer\":\"AI evaluation of submitted work; distinct from verified production work experience.\"}"
    )
    rep = _call_gemini_json(system_inst, prompt)
    tier = rep.get("placedTier") or "l2"

    saved = AiAssessmentReport(
        student_id=student_id,
        mode=mode,
        scope_type="work",
        target_label=target_role or f"{mode.title()} Evaluation",
        target_role=target_role,
        placed_tier=tier,
        industry_level=rep.get("industryLevel") or TIER_META.get(tier, {}).get("label", tier),
        sfia_level=rep.get("sfiaLevel") or TIER_META.get(tier, {}).get("sfia", "SFIA 3"),
        readiness_score=int(rep.get("readinessScore") or 60),
        confidence_pct=int(rep.get("confidencePct") or 75),
        report_json=rep,
        submitted_text=text[:18000],
    )
    db.add(saved)
    db.commit()
    db.refresh(saved)
    return _serialize_ai_report(saved)


def _serialize_ai_report(r: AiAssessmentReport) -> Dict[str, Any]:
    return {
        "id": r.id,
        "mode": r.mode,
        "scopeType": r.scope_type,
        "targetLabel": r.target_label,
        "domainId": r.domain_id,
        "skillId": r.skill_id,
        "targetRole": r.target_role,
        "placedTier": r.placed_tier,
        "industryLevel": r.industry_level,
        "sfiaLevel": r.sfia_level,
        "readinessScore": r.readiness_score,
        "confidencePct": r.confidence_pct,
        "report": r.report_json or {},
        "transcript": r.transcript_json or [],
        "createdAt": r.created_at.isoformat() if r.created_at else None,
    }


def list_domain_history(db: Session, student_id: int) -> List[Dict[str, Any]]:
    rows = (
        db.query(DomainTestAttempt)
        .filter(DomainTestAttempt.student_id == student_id)
        .order_by(DomainTestAttempt.created_at.desc())
        .limit(30)
        .all()
    )
    return [_serialize_domain_attempt(r) for r in rows]


def list_ai_history(db: Session, student_id: int) -> List[Dict[str, Any]]:
    rows = (
        db.query(AiAssessmentReport)
        .filter(AiAssessmentReport.student_id == student_id)
        .order_by(AiAssessmentReport.created_at.desc())
        .limit(30)
        .all()
    )
    return [_serialize_ai_report(r) for r in rows]
