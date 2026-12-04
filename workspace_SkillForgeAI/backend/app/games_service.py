"""Nightgrid Skill Games Engine, 68-Skill Catalog, Progression, Badges, and SkillForge Bridge."""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from models.games import SkillGameProgress, StudentGameStats
from models.profile import StudentProfile
from app.profile_bridge import student_profile_to_skillforge_input
from app.engine import run_agent

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
BLUEPRINT_PATH = DATA_DIR / "skills-blueprint-68.json"
MISSIONS_PATH = DATA_DIR / "nightgrid_missions.json"

DIFFICULTY_ORDER = ["Beginner", "Intermediate", "Advanced"]
DEFAULT_DRILL_XP = {"Beginner": 100, "Intermediate": 150, "Advanced": 200}
DEFAULT_PASS_THRESHOLD = 70

SECTOR_TO_SKILL_ID = {
    "html-css": "frontend-html-css",
    "react": "frontend-react",
    "nextjs": "frontend-next-js",
    "state-management": "frontend-state-management",
    "frontend-testing": "frontend-frontend-testing",
    "web-accessibility": "frontend-web-accessibility",
    "web-performance": "frontend-web-performance",
}
SKILL_ID_TO_SECTOR = {v: k for k, v in SECTOR_TO_SKILL_ID.items()}

DOMAIN_CHALLENGE_TYPES = {
    "programming": "code-debug",
    "frontend": "coding-arena",
    "backend": "architecture-decision",
    "data-science": "data-query",
    "ai-ml": "ml-pipeline",
    "cloud-devops": "cli-command",
    "cybersecurity": "security-analysis",
    "product-management": "product-strategy",
    "ui-ux-design": "ux-audit",
    "professional-skills": "scenario-simulation",
}


def _load_blueprint() -> Dict[str, Any]:
    return json.loads(BLUEPRINT_PATH.read_text(encoding="utf-8"))


def _load_missions_bundle() -> Dict[str, Any]:
    return json.loads(MISSIONS_PATH.read_text(encoding="utf-8"))


BLUEPRINT = _load_blueprint()
MISSIONS_BUNDLE = _load_missions_bundle()
MISSIONS_BY_ID: Dict[str, Dict[str, Any]] = {
    m["id"]: m for m in MISSIONS_BUNDLE.get("missions", [])
}
MISSIONS_BY_SKILL: Dict[str, List[Dict[str, Any]]] = {}
for _m in MISSIONS_BUNDLE.get("missions", []):
    _sid = SECTOR_TO_SKILL_ID.get(_m["sectorId"])
    if _sid:
        MISSIONS_BY_SKILL.setdefault(_sid, []).append(_m)

SKILLS_BY_ID: Dict[str, Dict[str, Any]] = {}
for _dom in BLUEPRINT.get("domains", []):
    for _sk in _dom.get("skills", []):
        SKILLS_BY_ID[_sk["id"]] = _sk


def eval_mission_checks(code: str, checks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Exact Python port of Nightgrid's evalChecks(code, checks) regex verifier."""
    results = []
    text = code or ""
    for c in checks:
        flags_str = (c.get("flags") or "i").lower()
        re_flags = 0
        if "i" in flags_str:
            re_flags |= re.IGNORECASE
        if "m" in flags_str:
            re_flags |= re.MULTILINE
        if "s" in flags_str:
            re_flags |= re.DOTALL

        matched = bool(re.search(c["pattern"], text, flags=re_flags))
        if not matched and c.get("altPattern"):
            matched = bool(re.search(c["altPattern"], text, flags=re_flags))
        passed = (not matched) if c.get("mustNotMatch") else matched
        results.append({"id": c["id"], "label": c["label"], "passed": passed})
    return results


def _get_or_create_stats(db: Session, student_id: int) -> StudentGameStats:
    stats = db.query(StudentGameStats).filter(StudentGameStats.student_id == student_id).first()
    if not stats:
        stats = StudentGameStats(
            student_id=student_id,
            total_xp=0,
            level=1,
            streak_days=0,
            last_activity_date=None,
            badges_json=[],
        )
        db.add(stats)
        db.commit()
        db.refresh(stats)
    return stats


def _update_streak(stats: StudentGameStats) -> None:
    today = date.today().isoformat()
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    if stats.last_activity_date == today:
        return
    if stats.last_activity_date == yesterday:
        stats.streak_days = (stats.streak_days or 0) + 1
    else:
        stats.streak_days = 1
    stats.last_activity_date = today


def _evaluate_badges(db: Session, student_id: int, stats: StudentGameStats) -> List[Dict[str, Any]]:
    rows = db.query(SkillGameProgress).filter(
        SkillGameProgress.student_id == student_id,
        SkillGameProgress.completed.is_(True),
    ).all()
    completed_count = len(rows)
    beg_count = sum(1 for r in rows if r.difficulty == "Beginner")
    int_count = sum(1 for r in rows if r.difficulty == "Intermediate")
    adv_count = sum(1 for r in rows if r.difficulty == "Advanced")

    by_domain: Dict[str, int] = {}
    skill_diffs: Dict[str, set] = {}
    mission_ids_done = set()
    for r in rows:
        by_domain[r.domain_id] = by_domain.get(r.domain_id, 0) + 1
        skill_diffs.setdefault(r.skill_id, set()).add(r.difficulty)
        if r.mission_id in MISSIONS_BY_ID:
            mission_ids_done.add(r.mission_id)

    fe_mastered = sum(1 for sid in SKILL_ID_TO_SECTOR if len(skill_diffs.get(sid, set())) >= 3)

    badge_rules = [
        ("first-mission", "First Mission", "Completed your first Nightgrid challenge or coding mission.", completed_count >= 1),
        ("beginner-explorer", "Beginner Explorer", "Completed 5 Beginner stages across Skill Games.", beg_count >= 5),
        ("intermediate-challenger", "Intermediate Challenger", "Completed 3 Intermediate stages.", int_count >= 3),
        ("advanced-engineer", "Advanced Engineer", "Completed an Advanced production-level challenge.", adv_count >= 1),
        ("frontend-specialist", "Frontend Specialist", "Mastered all 3 stages in 3 Frontend Development skills.", fe_mastered >= 3),
        ("backend-builder", "Backend Builder", "Completed 3 Backend Development challenges.", by_domain.get("backend", 0) >= 3),
        ("ai-explorer", "AI Explorer", "Completed 3 AI & ML or Data Science challenges.", (by_domain.get("ai-ml", 0) + by_domain.get("data-science", 0)) >= 3),
        ("cloud-engineer", "Cloud Engineer", "Completed 3 Cloud & DevOps challenges.", by_domain.get("cloud-devops", 0) >= 3),
        ("security-analyst", "Security Analyst", "Completed 3 Cybersecurity challenges.", by_domain.get("cybersecurity", 0) >= 3),
        ("master-of-nightgrid", "Master of Nightgrid", "Completed all 21 Nightgrid frontend coding missions.", len(mission_ids_done) >= 21),
    ]

    existing = {b["id"]: b for b in (stats.badges_json or []) if isinstance(b, dict) and b.get("id")}
    now_iso = datetime.utcnow().isoformat()
    for bid, name, desc, unlocked in badge_rules:
        if unlocked and bid not in existing:
            existing[bid] = {"id": bid, "name": name, "description": desc, "earned_at": now_iso}

    stats.badges_json = list(existing.values())
    flag_modified(stats, "badges_json")
    return stats.badges_json


def _skill_unlock_state(skill_rows: List[SkillGameProgress]) -> Dict[str, Any]:
    completed_diffs = {r.difficulty for r in skill_rows if r.completed}
    unlocked = ["Beginner"]
    if "Beginner" in completed_diffs:
        unlocked.append("Intermediate")
    if "Intermediate" in completed_diffs:
        unlocked.append("Advanced")
    highest = unlocked[-1]
    return {
        "completed_difficulties": sorted(completed_diffs, key=lambda d: DIFFICULTY_ORDER.index(d) if d in DIFFICULTY_ORDER else 9),
        "unlocked_difficulties": unlocked,
        "current_unlocked_level": highest,
        "fully_completed": len(completed_diffs) >= 3,
    }


def _is_stage_unlocked(db: Session, student_id: int, skill_id: str, difficulty: str) -> Tuple[bool, str]:
    if difficulty == "Beginner":
        return True, ""
    rows = db.query(SkillGameProgress).filter(
        SkillGameProgress.student_id == student_id,
        SkillGameProgress.skill_id == skill_id,
        SkillGameProgress.completed.is_(True),
    ).all()
    completed_diffs = {r.difficulty for r in rows}
    if difficulty == "Intermediate" and "Beginner" not in completed_diffs:
        return False, "Complete the Beginner stage first to unlock Intermediate."
    if difficulty == "Advanced" and "Intermediate" not in completed_diffs:
        return False, "Complete the Intermediate stage first to unlock Advanced."
    return True, ""


def get_student_games_dashboard(db: Session, student_id: int) -> Dict[str, Any]:
    """Return full 10-domain, 68-skill catalog merged with student's persistent progress, XP, streak, and badges."""
    stats = _get_or_create_stats(db, student_id)
    rows = db.query(SkillGameProgress).filter(SkillGameProgress.student_id == student_id).all()

    rows_by_skill: Dict[str, List[SkillGameProgress]] = {}
    rows_by_mission: Dict[str, SkillGameProgress] = {}
    for r in rows:
        rows_by_skill.setdefault(r.skill_id, []).append(r)
        rows_by_mission[r.mission_id] = r

    domains_out = []
    total_skills = 0
    completed_games = 0
    beg_done = 0
    int_done = 0
    adv_done = 0

    for dom in BLUEPRINT.get("domains", []):
        skills_out = []
        dom_completed = 0
        for sk in dom.get("skills", []):
            total_skills += 1
            sid = sk["id"]
            sk_rows = rows_by_skill.get(sid, [])
            unlock_info = _skill_unlock_state(sk_rows)
            if "Beginner" in unlock_info["completed_difficulties"]:
                beg_done += 1
            if "Intermediate" in unlock_info["completed_difficulties"]:
                int_done += 1
            if "Advanced" in unlock_info["completed_difficulties"]:
                adv_done += 1
            if unlock_info["fully_completed"]:
                completed_games += 1
                dom_completed += 1

            coding_missions = []
            for m in MISSIONS_BY_SKILL.get(sid, []):
                mr = rows_by_mission.get(m["id"])
                coding_missions.append({
                    **m,
                    "completed": bool(mr and mr.completed),
                    "unlocked": m["difficulty"] in unlock_info["unlocked_difficulties"],
                    "saved_code": mr.saved_code if mr and mr.saved_code is not None else m["starterCode"],
                    "attempts": mr.attempts if mr else 0,
                    "hints_used": mr.hints_used if mr else 0,
                    "best_score": mr.best_score if mr else 0,
                })

            drills_out = []
            for dr in sk.get("drills", []):
                diff = dr["difficulty"]
                drill_mid = f"{sid}::{diff.lower()}"
                dr_row = rows_by_mission.get(drill_mid)
                drills_out.append({
                    **dr,
                    "mission_id": drill_mid,
                    "xpReward": DEFAULT_DRILL_XP.get(diff, 100),
                    "completed": bool(dr_row and dr_row.completed),
                    "unlocked": diff in unlock_info["unlocked_difficulties"],
                    "attempts": dr_row.attempts if dr_row else 0,
                    "hints_used": dr_row.hints_used if dr_row else 0,
                    "best_score": dr_row.best_score if dr_row else 0,
                })

            skills_out.append({
                "id": sid,
                "domainId": dom["id"],
                "domainName": dom["name"],
                "skillName": sk["skillName"],
                "gameTitle": sk["gameTitle"],
                "mechanic": sk["mechanic"],
                "challengeType": DOMAIN_CHALLENGE_TYPES.get(dom["id"], "scenario-simulation"),
                "hasCodingCampaign": sid in MISSIONS_BY_SKILL,
                "beginnerGoal": sk["beginnerGoal"],
                "intermediateGoal": sk["intermediateGoal"],
                "advancedGoal": sk["advancedGoal"],
                "industryStandards": sk["industryStandards"],
                "codingMissions": coding_missions,
                "drills": drills_out,
                "progress": unlock_info,
            })

        domains_out.append({
            "id": dom["id"],
            "name": dom["name"],
            "skillCount": len(skills_out),
            "completedSkills": dom_completed,
            "skills": skills_out,
        })

    total_stages = total_skills * 3
    stages_done = beg_done + int_done + adv_done
    mastery_pct = round((stages_done / total_stages) * 100) if total_stages else 0

    return {
        "stats": {
            "total_skills": total_skills,
            "available_games": total_skills,
            "completed_games": completed_games,
            "total_xp": stats.total_xp,
            "level": stats.level,
            "streak_days": stats.streak_days,
            "overall_mastery_pct": mastery_pct,
            "beginner_progress": {"completed": beg_done, "total": total_skills},
            "intermediate_progress": {"completed": int_done, "total": total_skills},
            "advanced_progress": {"completed": adv_done, "total": total_skills},
            "badges": stats.badges_json or [],
        },
        "domains": domains_out,
    }


def save_mission_code(
    db: Session,
    student_id: int,
    mission_id: str,
    code: str,
    hint_used: bool = False,
) -> Dict[str, Any]:
    m = MISSIONS_BY_ID.get(mission_id)
    if not m:
        raise ValueError(f"Unknown mission: {mission_id}")
    sid = SECTOR_TO_SKILL_ID[m["sectorId"]]
    sk = SKILLS_BY_ID[sid]

    row = db.query(SkillGameProgress).filter(
        SkillGameProgress.student_id == student_id,
        SkillGameProgress.skill_id == sid,
        SkillGameProgress.difficulty == m["difficulty"],
        SkillGameProgress.mission_id == mission_id,
    ).first()
    if not row:
        row = SkillGameProgress(
            student_id=student_id,
            domain_id=sk["domainId"],
            skill_id=sid,
            game_id=m["gameTitle"],
            difficulty=m["difficulty"],
            mission_id=mission_id,
            completed=False,
            xp_awarded=0,
            unlocked_level=m["difficulty"],
        )
        db.add(row)
    row.saved_code = code
    if hint_used:
        row.hints_used = (row.hints_used or 0) + 1
    row.last_played_at = datetime.utcnow()
    db.commit()
    return {"saved": True, "mission_id": mission_id, "hints_used": row.hints_used}


def verify_and_submit_mission(
    db: Session,
    student_id: int,
    mission_id: str,
    code: str,
    used_hint: bool = False,
) -> Dict[str, Any]:
    m = MISSIONS_BY_ID.get(mission_id)
    if not m:
        raise ValueError(f"Unknown mission: {mission_id}")
    sid = SECTOR_TO_SKILL_ID[m["sectorId"]]
    sk = SKILLS_BY_ID[sid]

    unlocked, reason = _is_stage_unlocked(db, student_id, sid, m["difficulty"])
    if not unlocked:
        raise PermissionError(reason)

    checks_res = eval_mission_checks(code, m.get("checks", []))
    passed_count = sum(1 for c in checks_res if c["passed"])
    total_checks = len(checks_res)
    all_passed = total_checks > 0 and passed_count == total_checks
    score = round((passed_count / total_checks) * 100) if total_checks else 0

    row = db.query(SkillGameProgress).filter(
        SkillGameProgress.student_id == student_id,
        SkillGameProgress.skill_id == sid,
        SkillGameProgress.difficulty == m["difficulty"],
        SkillGameProgress.mission_id == mission_id,
    ).first()
    if not row:
        row = SkillGameProgress(
            student_id=student_id,
            domain_id=sk["domainId"],
            skill_id=sid,
            game_id=m["gameTitle"],
            difficulty=m["difficulty"],
            mission_id=mission_id,
            completed=False,
            xp_awarded=0,
            unlocked_level=m["difficulty"],
        )
        db.add(row)

    row.attempts = (row.attempts or 0) + 1
    if used_hint:
        row.hints_used = (row.hints_used or 0) + 1
    row.saved_code = code
    row.best_score = max(row.best_score or 0, score)
    row.assessment_result = {"checks": checks_res, "score": score, "passed": all_passed}
    row.last_played_at = datetime.utcnow()

    xp_earned_now = 0
    stats = _get_or_create_stats(db, student_id)
    if all_passed:
        if not row.completed:
            row.completed = True
            row.completed_at = datetime.utcnow()
            xp_earned_now = int(m.get("xpReward", 100))
            row.xp_awarded = xp_earned_now
            stats.total_xp = (stats.total_xp or 0) + xp_earned_now
            stats.level = 1 + (stats.total_xp // 300)
        _update_streak(stats)
        next_idx = min(2, DIFFICULTY_ORDER.index(m["difficulty"]) + 1)
        row.unlocked_level = DIFFICULTY_ORDER[next_idx]

    db.commit()
    badges = _evaluate_badges(db, student_id, stats)
    db.commit()

    return {
        "mission_id": mission_id,
        "skill_id": sid,
        "difficulty": m["difficulty"],
        "passed": all_passed,
        "score": score,
        "checks": checks_res,
        "xp_awarded_now": xp_earned_now,
        "already_completed": row.completed and xp_earned_now == 0,
        "total_xp": stats.total_xp,
        "level": stats.level,
        "streak_days": stats.streak_days,
        "badges": badges,
    }


def verify_and_submit_drill(
    db: Session,
    student_id: int,
    skill_id: str,
    difficulty: str,
    selected_index: int,
    pass_threshold: int = DEFAULT_PASS_THRESHOLD,
    used_hint: bool = False,
) -> Dict[str, Any]:
    sk = SKILLS_BY_ID.get(skill_id)
    if not sk:
        raise ValueError(f"Unknown skill: {skill_id}")
    if difficulty not in DIFFICULTY_ORDER:
        raise ValueError(f"Invalid difficulty: {difficulty}")

    unlocked, reason = _is_stage_unlocked(db, student_id, skill_id, difficulty)
    if not unlocked:
        raise PermissionError(reason)

    drill = next((d for d in sk.get("drills", []) if d["difficulty"] == difficulty), None)
    if not drill:
        raise ValueError(f"No {difficulty} drill found for {skill_id}")

    is_correct = int(selected_index) == int(drill["correctIndex"])
    score = 100 if is_correct else 0
    passed = score >= pass_threshold

    mission_id = f"{skill_id}::{difficulty.lower()}"
    row = db.query(SkillGameProgress).filter(
        SkillGameProgress.student_id == student_id,
        SkillGameProgress.skill_id == skill_id,
        SkillGameProgress.difficulty == difficulty,
        SkillGameProgress.mission_id == mission_id,
    ).first()
    if not row:
        row = SkillGameProgress(
            student_id=student_id,
            domain_id=sk["domainId"],
            skill_id=skill_id,
            game_id=sk["gameTitle"],
            difficulty=difficulty,
            mission_id=mission_id,
            completed=False,
            xp_awarded=0,
            unlocked_level=difficulty,
        )
        db.add(row)

    row.attempts = (row.attempts or 0) + 1
    if used_hint:
        row.hints_used = (row.hints_used or 0) + 1
    row.best_score = max(row.best_score or 0, score)
    row.assessment_result = {"selected_index": selected_index, "correct": is_correct, "score": score}
    row.last_played_at = datetime.utcnow()

    xp_earned_now = 0
    stats = _get_or_create_stats(db, student_id)
    if passed:
        if not row.completed:
            row.completed = True
            row.completed_at = datetime.utcnow()
            xp_earned_now = DEFAULT_DRILL_XP.get(difficulty, 100)
            row.xp_awarded = xp_earned_now
            stats.total_xp = (stats.total_xp or 0) + xp_earned_now
            stats.level = 1 + (stats.total_xp // 300)
        _update_streak(stats)
        next_idx = min(2, DIFFICULTY_ORDER.index(difficulty) + 1)
        row.unlocked_level = DIFFICULTY_ORDER[next_idx]

    db.commit()
    badges = _evaluate_badges(db, student_id, stats)
    db.commit()

    return {
        "mission_id": mission_id,
        "skill_id": skill_id,
        "difficulty": difficulty,
        "passed": passed,
        "score": score,
        "correct_index": drill["correctIndex"],
        "explanation": drill["explanation"],
        "standard": drill.get("standard", sk.get("industryStandards")),
        "xp_awarded_now": xp_earned_now,
        "already_completed": row.completed and xp_earned_now == 0,
        "total_xp": stats.total_xp,
        "level": stats.level,
        "streak_days": stats.streak_days,
        "badges": badges,
    }


def migrate_local_progress(
    db: Session,
    student_id: int,
    completed_mission_ids: List[str],
    saved_code: Dict[str, str],
) -> Dict[str, Any]:
    """Migrate Nightgrid localStorage progress into authenticated DB without duplicating XP."""
    migrated = 0
    for mid in completed_mission_ids or []:
        m = MISSIONS_BY_ID.get(mid)
        if not m:
            continue
        code = (saved_code or {}).get(mid) or m["solutionCode"]
        sid = SECTOR_TO_SKILL_ID[m["sectorId"]]
        sk = SKILLS_BY_ID[sid]
        existing = db.query(SkillGameProgress).filter(
            SkillGameProgress.student_id == student_id,
            SkillGameProgress.skill_id == sid,
            SkillGameProgress.difficulty == m["difficulty"],
            SkillGameProgress.mission_id == mid,
        ).first()
        if existing and existing.completed:
            continue
        checks_res = eval_mission_checks(code, m.get("checks", []))
        if all(c["passed"] for c in checks_res):
            if not existing:
                existing = SkillGameProgress(
                    student_id=student_id,
                    domain_id=sk["domainId"],
                    skill_id=sid,
                    game_id=m["gameTitle"],
                    difficulty=m["difficulty"],
                    mission_id=mid,
                )
                db.add(existing)
            existing.completed = True
            existing.completed_at = datetime.utcnow()
            existing.saved_code = code
            existing.best_score = 100
            xp = int(m.get("xpReward", 100))
            existing.xp_awarded = xp
            stats = _get_or_create_stats(db, student_id)
            stats.total_xp = (stats.total_xp or 0) + xp
            stats.level = 1 + (stats.total_xp // 300)
            migrated += 1

    if migrated > 0:
        db.commit()
        stats = _get_or_create_stats(db, student_id)
        _evaluate_badges(db, student_id, stats)
        db.commit()
    return {"migrated_missions": migrated}


def _extract_profile_skills_lower(profile: Optional[StudentProfile]) -> set:
    if not profile:
        return set()
    out = set()
    tech = profile.technical_skills if isinstance(profile.technical_skills, dict) else {}
    for vals in tech.values():
        if isinstance(vals, list):
            for v in vals:
                s = str(v).strip().lower()
                if s:
                    out.add(s)
    for p in (profile.projects or []):
        if isinstance(p, dict):
            for t in (p.get("technologies") or []):
                s = str(t).strip().lower()
                if s:
                    out.add(s)
    return out


def get_recommended_games_for_student(db: Session, student_id: int) -> Dict[str, Any]:
    """Recommend Nightgrid Skill Games prioritized by Student Intelligence profile & SkillForge Skill Gap Analysis."""
    profile = db.query(StudentProfile).filter(StudentProfile.student_id == student_id).first()
    profile_skills = _extract_profile_skills_lower(profile)

    rows = db.query(SkillGameProgress).filter(SkillGameProgress.student_id == student_id).all()
    rows_by_skill: Dict[str, List[SkillGameProgress]] = {}
    for r in rows:
        rows_by_skill.setdefault(r.skill_id, []).append(r)

    role_title = "Software / Full Stack Developer"
    gap_skill_names: List[str] = []
    if profile:
        sf_input = student_profile_to_skillforge_input(profile, db)
        sf_result = run_agent(sf_input)
        role_title = sf_result["role"]["title"]
        for g in sf_result["analysis"].get("gaps", []):
            if (g.get("contribution") or 0) == 0:
                gap_skill_names.append(g.get("name") or g.get("skill") or "")
    else:
        gap_skill_names = ["Python", "React", "Node.js", "SQL", "System Design", "Git & GitHub"]

    recs: List[Dict[str, Any]] = []
    seen_ids = set()

    def _add_rec(sk: Dict[str, Any], why: str, status: str):
        sid = sk["id"]
        if sid in seen_ids:
            return
        seen_ids.add(sid)
        unlock_info = _skill_unlock_state(rows_by_skill.get(sid, []))
        if unlock_info["fully_completed"]:
            return
        # Never auto-complete; suggest Beginner if not started, or next unlocked stage
        suggested = unlock_info["current_unlocked_level"]
        recs.append({
            "skill_id": sid,
            "skill_name": sk["skillName"],
            "game_title": sk["gameTitle"],
            "domain_id": sk["domainId"],
            "domain_name": sk["domainName"],
            "why_recommended": why,
            "current_skill_status": status,
            "suggested_difficulty": suggested,
            "estimated_effort": "~15 min per stage (3 stages)",
            "has_coding_campaign": sid in MISSIONS_BY_SKILL,
        })

    # 1. Match SkillForge gaps directly against 68 Nightgrid skills
    for gap_name in gap_skill_names:
        gl = gap_name.lower()
        for sk in SKILLS_BY_ID.values():
            sn = sk["skillName"].lower()
            if gl in sn or sn in gl or (gl == "sql" and "database" in sn):
                _add_rec(
                    sk,
                    f"Closes an active Skill Gap for {role_title} ({gap_name}).",
                    "Skill Gap in target role",
                )

    # 2. Match career goal / AI-ML or Full Stack tracks
    goal_blob = f"{role_title} {' '.join((profile.career_preferences or {}).get('preferred_roles', []) if profile and isinstance(profile.career_preferences, dict) else [])}".lower()
    if any(k in goal_blob for k in ("ai", "ml", "data", "machine learning")):
        priority_ids = [
            "programming-python", "data-science-statistics", "ai-ml-classical-ml",
            "ai-ml-deep-learning", "ai-ml-pytorch", "ai-ml-model-evaluation",
        ]
    else:
        priority_ids = [
            "frontend-react", "backend-node-js", "backend-database-design",
            "programming-javascript", "programming-git-github", "cloud-devops-docker",
        ]
    for pid in priority_ids:
        if pid in SKILLS_BY_ID:
            sk = SKILLS_BY_ID[pid]
            claimed = sk["skillName"].lower() in profile_skills
            _add_rec(
                sk,
                f"Core competency for {role_title}."
                + (" Claimed on profile — take diagnostic challenge to verify mastery." if claimed else ""),
                "Profile claimed — diagnostic available" if claimed else "Recommended for career goal",
            )

    return {
        "career_goal": role_title,
        "recommendations": recs[:8],
    }


def get_game_mastery_summary(db: Session, student_id: int) -> Dict[str, Any]:
    """Distinguish Profile Evidence, Game Learning (Beginner), and Demonstrated Mastery (Intermediate/Advanced)."""
    rows = db.query(SkillGameProgress).filter(
        SkillGameProgress.student_id == student_id,
        SkillGameProgress.completed.is_(True),
    ).all()
    stats = _get_or_create_stats(db, student_id)

    game_learning = []
    demonstrated_mastery = []
    for r in rows:
        sk = SKILLS_BY_ID.get(r.skill_id, {})
        entry = {
            "skill_id": r.skill_id,
            "skill_name": sk.get("skillName", r.skill_id),
            "game_title": r.game_id,
            "difficulty": r.difficulty,
            "score": r.best_score,
            "completed_at": r.completed_at.isoformat() if r.completed_at else None,
        }
        if r.difficulty == "Beginner":
            game_learning.append(entry)
        else:
            demonstrated_mastery.append(entry)

    return {
        "total_xp": stats.total_xp,
        "level": stats.level,
        "streak_days": stats.streak_days,
        "badges": stats.badges_json or [],
        "game_learning_beginner": game_learning,
        "demonstrated_mastery_verified": demonstrated_mastery,
    }
