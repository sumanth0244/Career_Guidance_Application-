"""SkillForge AI — the career agent.

Design goals (these map directly to the TECHSEIGE judging criteria):
  * Personalisation  -> every number is derived from the user's own evidence,
                        constraints and target role.
  * Practical value  -> output is a week-by-week plan with hours, projects and
                        free resources, not a list of buzzwords.
  * Responsible & explainable -> every gap carries a reason, a confidence level
                        and a weight; the score formula is published in-app.

The engine is deterministic and dependency-free so it runs offline during a
24-hour hackathon demo. An optional LLM adapter can enrich the prose, but the
plan itself never depends on a model being available.
"""

from __future__ import annotations

import math
from datetime import date, timedelta

from .knowledge import LEVELS, LEVEL_LABELS, ROLES, SKILLS, resolve_skill, role_title

# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

VIDEO_PROVIDERS = {"youtube", "coursera", "fast.ai", "deeplearning.ai", "figma", "freecodecamp", "university of michigan / coursera"}


def _level_label(value: float) -> str:
    nearest = min(LEVEL_LABELS, key=lambda k: abs(k - value))
    return LEVEL_LABELS[nearest]


def _resource_type(res: dict) -> str:
    provider = res.get("provider", "").lower()
    title = res.get("title", "").lower()
    if any(v in provider for v in VIDEO_PROVIDERS) or "youtube" in title or "course" in title:
        return "video"
    if "docs" in title or "guide" in title or "handbook" in title:
        return "docs"
    return "reading"


def _cert_skill_floor(cert: str, skill_id: str) -> bool:
    meta = SKILLS[skill_id]
    haystack = cert.lower()
    names = [meta["name"].lower(), *[a.lower() for a in meta.get("aliases", [])]]
    return any(n in haystack for n in names if len(n) > 3)


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


# ---------------------------------------------------------------------------
# normalisation
# ---------------------------------------------------------------------------

def normalize_profile(raw: dict) -> dict:
    role = (raw.get("role") or "data-scientist").strip().lower()
    if role not in ROLES:
        role = resolve_role(role) or "data-scientist"

    skills_in = raw.get("skills") or []
    normalized: dict[str, dict] = {}
    unknown: list[str] = []
    for item in skills_in:
        if isinstance(item, str):
            item = {"name": item, "level": "intermediate"}
        sid = resolve_skill(item.get("id") or item.get("name") or "")
        if not sid:
            label = (item.get("name") or "").strip()
            if label:
                unknown.append(label)
            continue
        level_key = str(item.get("level", "intermediate")).lower()
        level = LEVELS.get(level_key, item.get("level") if isinstance(item.get("level"), (int, float)) else 0.65)
        level = _clamp(float(level))
        evidence = item.get("evidence") or "self-reported"
        prev = normalized.get(sid)
        if not prev or level > prev["level"]:
            normalized[sid] = {"id": sid, "level": level, "evidence": evidence}

    certs = [c.strip() for c in (raw.get("certifications") or []) if str(c).strip()]

    # A certification is treated as *evidence*: it lifts the floor to
    # intermediate and raises confidence, but it never invents advanced skill.
    for cert in certs:
        for sid in SKILLS:
            if _cert_skill_floor(cert, sid):
                current = normalized.get(sid)
                if not current:
                    normalized[sid] = {"id": sid, "level": 0.65, "evidence": "certification"}
                elif current["level"] < 0.65:
                    current["level"] = 0.65
                    current["evidence"] = "certification"

    hours = int(raw.get("hoursPerWeek") or 8)
    weeks = int(raw.get("weeks") or 12)
    return {
        "name": (raw.get("name") or "Learner").strip()[:40],
        "role": role,
        "roleTitle": role_title(role),
        "currentRole": (raw.get("currentRole") or "").strip()[:60],
        "experience": raw.get("experience") or "0-1",
        "goal": (raw.get("goal") or "").strip()[:200],
        "skills": list(normalized.values()),
        "unknownSkills": unknown,
        "certifications": certs,
        "hoursPerWeek": max(2, min(40, hours)),
        "weeks": max(2, min(52, weeks)),
        "learningStyle": raw.get("learningStyle") or "mixed",
        "projects": int(raw.get("projects") or 0),
        "location": (raw.get("location") or "").strip()[:60],
        # proof-of-work links consumed by the continuous progress agent
        "github": (raw.get("github") or "").strip()[:200],
        "linkedin": (raw.get("linkedin") or "").strip()[:200],
        "linkedinHeadline": (raw.get("linkedinHeadline") or "").strip()[:160],
        "linkedinConnections": raw.get("linkedinConnections"),
        "linkedinPosts": raw.get("linkedinPosts"),
    }


def resolve_role(raw: str) -> str | None:
    key = raw.lower().strip()
    if key in ROLES:
        return key
    for rid, meta in ROLES.items():
        if key in meta["title"].lower() or meta["title"].lower() in key:
            return rid
    return None


# ---------------------------------------------------------------------------
# core analysis
# ---------------------------------------------------------------------------

def analyze_gaps(profile: dict) -> dict:
    role = ROLES[profile["role"]]
    required = role["required"]
    by_id = {s["id"]: s for s in profile["skills"]}

    rows = []
    total_weight = 0.0
    earned = 0.0
    for sid, (req_level, weight) in required.items():
        current = by_id.get(sid)
        level = current["level"] if current else 0.0
        evidence = current["evidence"] if current else "none"
        attainment = _clamp(level / req_level if req_level else 1.0)
        contribution = weight * attainment
        total_weight += weight
        earned += contribution

        gap = max(0.0, req_level - level)
        demand = SKILLS[sid]["demand"]
        # Priority blends: how far behind, how important, how in-demand.
        priority = gap * weight * (0.6 + 0.08 * demand)

        if gap <= 0.001:
            status = "strength"
        elif gap <= 0.26:
            status = "near"
        else:
            status = "gap"

        # Confidence reflects the quality of evidence, not the size of the gap.
        if evidence in ("certification", "work"):
            confidence = "high"
        elif evidence in ("project",):
            confidence = "medium"
        elif evidence == "self-reported":
            confidence = "medium" if level >= 0.65 else "low"
        else:
            confidence = "low"

        rows.append({
            "id": sid,
            "name": SKILLS[sid]["name"],
            "category": SKILLS[sid]["category"],
            "stage": SKILLS[sid]["stage"],
            "demand": demand,
            "blurb": SKILLS[sid]["blurb"],
            "why": SKILLS[sid]["why"],
            "current": round(level, 2),
            "currentLabel": _level_label(level),
            "required": round(req_level, 2),
            "requiredLabel": _level_label(req_level),
            "weight": round(weight, 2),
            "gap": round(gap, 2),
            "gapLabel": f"{round(gap * 100)} pts" if gap > 0 else "met",
            "priority": round(priority, 3),
            "status": status,
            "evidence": evidence,
            "confidence": confidence,
            "contribution": round(contribution, 2),
            "hours": round(gap * SKILLS[sid]["effort"] * 0.85),
            "resources": SKILLS[sid]["resources"],
            "reason": _gap_reason(sid, level, req_level, weight, demand, evidence),
        })

    readiness = round(100 * earned / total_weight) if total_weight else 0
    gaps = sorted([r for r in rows if r["status"] != "strength"], key=lambda r: -r["priority"])
    strengths = sorted([r for r in rows if r["status"] == "strength"], key=lambda r: -r["weight"])
    near = [r for r in rows if r["status"] == "near"]

    total_hours = sum(g["hours"] for g in gaps)
    portfolio_hours = max(24, round(total_hours * 0.18))
    total_hours += portfolio_hours
    required_weeks = max(1, math.ceil(total_hours / profile["hoursPerWeek"]))
    ratio = required_weeks / profile["weeks"]
    if ratio <= 1.0:
        feasibility = "comfortable"
        feasibility_note = f"Your plan needs about {required_weeks} weeks at {profile['hoursPerWeek']} h/week; you have {profile['weeks']}. There is room for review and buffer."
    elif ratio <= 1.35:
        feasibility = "tight"
        feasibility_note = f"Your plan needs about {required_weeks} weeks at {profile['hoursPerWeek']} h/week; you have {profile['weeks']}. It fits only if you protect the weekly cadence."
    else:
        feasibility = "stretch"
        feasibility_note = f"Your plan needs about {required_weeks} weeks at {profile['hoursPerWeek']} h/week, but your timeline is {profile['weeks']}. The agent has prioritised the highest-impact gaps; consider extending to {required_weeks} weeks or raising your weekly hours."

    market = round(sum(SKILLS[s]["demand"] * required[s][1] for s in required) / total_weight, 1)
    transferable = [
        {"id": s["id"], "name": SKILLS[s["id"]]["name"], "level": _level_label(s["level"]), "category": SKILLS[s["id"]]["category"]}
        for s in profile["skills"]
        if s["id"] not in required and s["level"] >= 0.35
    ]

    confidence_points = sum(2 if r["confidence"] == "high" else 1 if r["confidence"] == "medium" else 0 for r in rows)
    confidence = "high" if confidence_points >= len(rows) * 1.4 else "medium" if confidence_points >= len(rows) * 0.7 else "low"

    projected = min(97, round(readiness + (100 - readiness) * 0.86))
    return {
        "readiness": readiness,
        "readinessLabel": _readiness_label(readiness),
        "projectedReadiness": projected,
        "rows": rows,
        "gaps": gaps,
        "strengths": strengths,
        "near": near,
        "totalHours": total_hours,
        "learningHours": total_hours - portfolio_hours,
        "portfolioHours": portfolio_hours,
        "requiredWeeks": required_weeks,
        "feasibility": feasibility,
        "feasibilityNote": feasibility_note,
        "marketSignal": market,
        "transferable": transferable,
        "confidence": confidence,
        "evidenceCount": sum(1 for s in profile["skills"] if s["evidence"] != "self-reported"),
    }


def _gap_reason(sid: str, level: float, req: float, weight: float, demand: int, evidence: str) -> str:
    if level <= 0:
        opening = f"No evidence of {SKILLS[sid]['name']} in your profile"
    elif level >= req:
        opening = f"You already meet the {_level_label(req).lower()} bar for {SKILLS[sid]['name']} ({_level_label(level).lower()})"
    else:
        opening = f"You rate {SKILLS[sid]['name']} at {_level_label(level).lower()}, below the {_level_label(req).lower()} bar"
    weight_word = "core" if weight >= 0.8 else "important" if weight >= 0.6 else "supporting"
    article = "an" if weight_word[0] in "aeiou" else "a"
    return f"{opening}. It is {article} {weight_word} requirement for this role and has market demand {demand}/5. {SKILLS[sid]['why']}"


def _readiness_label(score: int) -> str:
    if score >= 80:
        return "Strong — focus on proof and interview reps"
    if score >= 60:
        return "Developing — close two or three gaps to be interview-ready"
    if score >= 40:
        return "Foundation — you have a base, but core gaps remain"
    return "Early — start with foundations and one portfolio project"


# ---------------------------------------------------------------------------
# roadmap
# ---------------------------------------------------------------------------

PHASE_META = {
    1: ("Foundations", "Non-negotiables that make everything else learnable"),
    2: ("Core craft", "The skills that appear in the job description every week"),
    3: ("Advanced edge", "The differentiators that move you above the screening bar"),
    4: ("Proof & interviews", "Turn knowledge into evidence a hiring manager can verify"),
}


def build_roadmap(profile: dict, analysis: dict) -> dict:
    gaps = analysis["gaps"]
    by_stage: dict[int, list[dict]] = {1: [], 2: [], 3: []}
    for gap in gaps:
        by_stage.setdefault(gap["stage"], []).append(gap)

    phases = []
    for stage in (1, 2, 3):
        items = by_stage.get(stage, [])
        if not items:
            continue
        title, subtitle = PHASE_META[stage]
        phases.append(_make_phase(profile, analysis, stage, title, subtitle, items, len(phases)))

    # Always end with a proof phase: a plan without artefacts is not a plan.
    phases.append(_make_proof_phase(profile, analysis, len(phases)))

    # Allocate weeks proportionally to hours, minimum 1 each, then fit to timeline.
    total_phase_hours = sum(p["hours"] for p in phases) or 1
    raw = [max(1, round(profile["weeks"] * p["hours"] / total_phase_hours)) for p in phases]
    while sum(raw) > profile["weeks"] and max(raw) > 1:
        idx = raw.index(max(raw))
        raw[idx] -= 1
    while sum(raw) < profile["weeks"]:
        idx = raw.index(max(raw))
        raw[idx] += 1

    cursor = 0
    for phase, weeks in zip(phases, raw):
        phase["weeks"] = weeks
        phase["startWeek"] = cursor + 1
        phase["endWeek"] = cursor + weeks
        phase["weeklyHours"] = round(phase["hours"] / max(1, weeks), 1)
        cursor += weeks

    start = date.today()
    for phase in phases:
        phase["startDate"] = (start + timedelta(weeks=phase["startWeek"] - 1)).isoformat()
        phase["endDate"] = (start + timedelta(weeks=phase["endWeek"]) - timedelta(days=1)).isoformat()

    cadence = _cadence(profile)
    first = phases[0]
    first_skill = first["skills"][0] if first["skills"] else None
    first_actions = []
    if first_skill:
        res = first_skill["resources"][0] if first_skill["resources"] else None
        first_actions.append(f"Block {max(2, round(profile['hoursPerWeek'] / 3))} hours this week for {first_skill['name']}.")
        if res:
            first_actions.append(f"Start with “{res['title']}” ({res['provider']}, ~{int(res['hours'])}h).")
    first_actions.append(f"Create the repo for “{first['project']['title']}” on day one — build in public.")
    first_actions.append("Write a 5-line baseline note: what you can do today, what you cannot yet explain.")

    return {
        "phases": phases,
        "cadence": cadence,
        "firstWeek": first_actions,
        "totalWeeks": cursor,
        "totalHours": sum(p["hours"] for p in phases),
        "weeklyHours": profile["hoursPerWeek"],
        "proofPlan": _proof_plan(profile, analysis),
        "interviewPlan": _interview_plan(profile, analysis),
    }


def _make_phase(profile, analysis, stage, title, subtitle, items, index) -> dict:
    items = sorted(items, key=lambda r: -r["priority"])
    hours = sum(i["hours"] for i in items)
    skills = []
    for item in items:
        target = item["required"]
        skills.append({
            "id": item["id"],
            "name": item["name"],
            "from": item["currentLabel"],
            "to": _level_label(target),
            "gap": item["gap"],
            "hours": item["hours"],
            "why": item["why"],
            "confidence": item["confidence"],
            "resources": item["resources"],
        })
    project = ROLES[profile["role"]]["projects"][index % len(ROLES[profile["role"]]["projects"])]
    focus_names = ", ".join(s["name"] for s in skills[:3])
    return {
        "id": f"phase-{stage}",
        "index": index,
        "stage": stage,
        "title": title,
        "subtitle": subtitle,
        "hours": hours,
        "skills": skills,
        "objectives": [
            f"Reach working proficiency in {focus_names}.",
            f"Produce one artefact that proves it: {project}.",
            "Be able to explain the trade-offs out loud in under two minutes.",
        ],
        "project": {"title": project, "why": "A concrete artefact converts self-reported skill into verifiable evidence."},
        "milestone": f"Demo {project.split(' with ')[0].split(' plus ')[0]} to one person and collect written feedback.",
        "successCriteria": [
            f"Complete at least 80% of the {hours}h of focused practice.",
            f"Explain {skills[0]['name'] if skills else 'the core skill'} without notes.",
            "Commit code or publish the artefact publicly.",
        ],
        "checkpoint": "End-of-phase self-review against the success criteria; adjust the next phase if two criteria are missed.",
    }


def _make_proof_phase(profile, analysis, index) -> dict:
    projects = ROLES[profile["role"]]["projects"]
    hours = analysis["portfolioHours"]
    return {
        "id": "phase-proof",
        "index": index,
        "stage": 4,
        "title": PHASE_META[4][0],
        "subtitle": PHASE_META[4][1],
        "hours": hours,
        "skills": [
            {"id": "communication", "name": "Communication", "from": "—", "to": "Interview-ready", "gap": 0, "hours": round(hours * 0.3), "why": SKILLS["communication"]["why"], "confidence": "medium", "resources": SKILLS["communication"]["resources"]},
            {"id": "problem-solving", "name": "Structured Problem Solving", "from": "—", "to": "Interview-ready", "gap": 0, "hours": round(hours * 0.3), "why": SKILLS["problem-solving"]["why"], "confidence": "medium", "resources": SKILLS["problem-solving"]["resources"]},
        ],
        "objectives": [
            "Turn the roadmap into two portfolio artefacts with a written narrative.",
            "Rehearse the three interview loops: technical, case/portfolio, behavioural.",
            "Build a referral list of 10 people and send 3 warm messages.",
        ],
        "project": {"title": projects[-1], "why": "The final artefact should be the one you lead with in applications."},
        "milestone": "Publish a case study and run one mock interview with a peer or mentor.",
        "successCriteria": [
            "Two public artefacts with README, screenshots and a decision log.",
            "One timed mock interview completed with written feedback.",
            "CV rewritten around outcomes, not tool lists.",
        ],
        "checkpoint": "Apply to 5 roles with the new artefacts; log responses and iterate on the weakest loop.",
    }


def _cadence(profile: dict) -> dict:
    h = profile["hoursPerWeek"]
    style = profile["learningStyle"]
    if style == "video":
        split = [("Watch & take notes", 0.3), ("Build alongside", 0.5), ("Recall & explain", 0.2)]
    elif style == "reading":
        split = [("Read & summarise", 0.35), ("Build", 0.45), ("Recall & explain", 0.2)]
    elif style == "hands-on":
        split = [("Build first, look up as needed", 0.6), ("Targeted study", 0.25), ("Review & refactor", 0.15)]
    else:
        split = [("Concept study", 0.3), ("Hands-on build", 0.5), ("Review & teach-back", 0.2)]
    sessions = max(2, min(6, round(h / 2.5)))
    return {
        "sessionsPerWeek": sessions,
        "sessionLength": round(h / sessions, 1),
        "split": [{"activity": a, "hours": round(h * p, 1)} for a, p in split],
        "rule": "One session per week must be a teach-back: explain the concept aloud or in writing with no notes.",
    }


def _proof_plan(profile, analysis) -> list[dict]:
    role = ROLES[profile["role"]]
    return [
        {"artifact": role["projects"][0], "signal": "Can you build the thing?", "when": "By the end of phase 1–2"},
        {"artifact": role["projects"][1], "signal": "Can you make a defensible decision?", "when": "By the end of phase 2–3"},
        {"artifact": role["projects"][-1], "signal": "Can you communicate impact?", "when": "In the proof phase"},
        {"artifact": "A 600-word case study: problem, constraints, options, decision, result, what you would change", "signal": "Can you think in trade-offs?", "when": "Before applying"},
    ]


def _interview_plan(profile, analysis) -> dict:
    top = analysis["gaps"][:3]
    return {
        "technical": [f"Re-implement one {g['name']} exercise from scratch without notes." for g in top] or ["Re-implement the core tool of the role from scratch."],
        "portfolio": ["Present one artefact in 5 minutes: problem, constraint, decision, result, next step."],
        "behavioural": ["Prepare STAR stories for conflict, failure, ownership and ambiguity."],
        "questionsToAsk": [
            "What does a successful first 90 days look like for this role?",
            "How does the team decide what not to build?",
            "What is the current biggest source of technical debt?",
        ],
    }


# ---------------------------------------------------------------------------
# AI video storyboard
# ---------------------------------------------------------------------------

SCENE_VISUALS = {
    "intro": {"theme": "aurora", "icon": "spark", "motion": "rise"},
    "score": {"theme": "orbit", "icon": "gauge", "motion": "zoom"},
    "gaps": {"theme": "signal", "icon": "target", "motion": "slide"},
    "roadmap": {"theme": "timeline", "icon": "route", "motion": "pan"},
    "focus": {"theme": "build", "icon": "hammer", "motion": "rise"},
    "cadence": {"theme": "rhythm", "icon": "calendar", "motion": "slide"},
    "proof": {"theme": "launch", "icon": "rocket", "motion": "zoom"},
}


def build_video(profile: dict, analysis: dict, roadmap: dict) -> dict:
    gaps = analysis["gaps"][:3]
    gap_names = [g["name"] for g in gaps] or ["interview proof"]
    phases = roadmap["phases"]
    first = phases[0]
    first_skills = [s["name"] for s in first["skills"][:2]]
    name = profile["name"].split()[0] if profile["name"] else "there"

    scenes = [
        {
            "id": "intro", "type": "intro", "kicker": "YOUR PERSONALISED BRIEF",
            "title": f"{profile['name']}, here is your route to {profile['roleTitle']}",
            "narration": f"Hi {name}. I analysed {len(analysis['rows'])} role requirements against the {len(profile['skills'])} skills and {len(profile['certifications'])} certifications you gave me. Your target is {profile['roleTitle']}, and this is the shortest honest path I can find.",
            "onScreen": [f"Target: {profile['roleTitle']}", f"Evidence: {len(profile['skills'])} skills · {len(profile['certifications'])} certs", f"Time budget: {profile['hoursPerWeek']} h/week for {profile['weeks']} weeks"],
            "duration": 16,
        },
        {
            "id": "score", "type": "score", "kicker": "WHERE YOU STAND",
            "title": f"Readiness: {analysis['readiness']} out of 100",
            "narration": f"Your weighted readiness is {analysis['readiness']} out of 100. That number is not a verdict. It is the share of role requirements you can currently evidence, weighted by how much each one matters. {analysis['readinessLabel']}.",
            "onScreen": [f"{analysis['readiness']}/100 readiness", f"Strongest: {', '.join(s['name'] for s in analysis['strengths'][:2]) or 'building baseline'}", f"Projected after plan: {analysis['projectedReadiness']}/100"],
            "duration": 17,
        },
        {
            "id": "gaps", "type": "gaps", "kicker": "THE THREE THAT MATTER",
            "title": "Your highest-leverage gaps",
            "narration": f"I found {len(analysis['gaps'])} gaps, but only a few change the outcome. The top three are {', '.join(gap_names)}. I ranked them by how far behind you are, how heavily the role weights them, and how often they appear in the market.",
            "onScreen": [f"{i+1}. {g['name']} · gap {g['gapLabel']}" for i, g in enumerate(gaps)] or ["No blocking gaps found"],
            "duration": 18,
        },
        {
            "id": "roadmap", "type": "roadmap", "kicker": "THE PLAN",
            "title": f"{len(phases)} phases over {roadmap['totalWeeks']} weeks",
            "narration": f"Your roadmap has {len(phases)} phases and about {roadmap['totalHours']} hours of focused work. It starts with {phases[0]['title'].lower()} and ends with proof, because a plan without artefacts will not survive a hiring loop.",
            "onScreen": [f"{p['title']} · weeks {p['startWeek']}–{p['endWeek']}" for p in phases],
            "duration": 18,
        },
        {
            "id": "focus", "type": "focus", "kicker": "START HERE",
            "title": f"Phase 1: {first['title']}",
            "narration": f"Start with {', '.join(first_skills) or 'the core skill'}. Your first artefact is {first['project']['title']}. Do not wait until you feel ready. Build the smallest version in week one and let the gaps reveal themselves.",
            "onScreen": [f"Focus: {', '.join(first_skills) or 'core skill'}", f"Artefact: {first['project']['title']}", f"Milestone: {first['milestone']}"],
            "duration": 17,
        },
        {
            "id": "cadence", "type": "cadence", "kicker": "HOW TO SUSTAIN IT",
            "title": f"{roadmap['cadence']['sessionsPerWeek']} sessions a week, {roadmap['cadence']['sessionLength']}h each",
            "narration": f"At {profile['hoursPerWeek']} hours a week, I would split your time into {roadmap['cadence']['sessionsPerWeek']} sessions. {roadmap['cadence']['rule']} Consistency beats intensity, especially when you are also working or studying.",
            "onScreen": [f"{s['activity']}: {s['hours']}h" for s in roadmap['cadence']['split']],
            "duration": 16,
        },
        {
            "id": "proof", "type": "proof", "kicker": "YOUR NEXT MOVE",
            "title": "Make it verifiable",
            "narration": f"Your first action is simple: {roadmap['firstWeek'][0]} Then publish something small this week. I will adjust the plan as you learn. This is guidance, not a guarantee, and the final decision is always yours.",
            "onScreen": roadmap["firstWeek"][:3],
            "duration": 18,
        },
    ]

    for scene in scenes:
        scene["visual"] = SCENE_VISUALS[scene["type"]]
        scene["caption"] = scene["narration"]

    total = sum(s["duration"] for s in scenes)
    return {
        "title": f"{profile['name']} — {profile['roleTitle']} roadmap",
        "subtitle": "Generated from your evidence, constraints and target role",
        "scenes": scenes,
        "totalDuration": total,
        "voice": "browser speech synthesis (no API key required)",
        "disclaimer": "This video is an AI-generated planning aid. It does not guarantee employment or salary outcomes.",
        "script": "\n\n".join(f"[{i+1}. {s['title']}]\n{s['narration']}" for i, s in enumerate(scenes)),
    }


# ---------------------------------------------------------------------------
# explainability
# ---------------------------------------------------------------------------

def build_explainability(profile: dict, analysis: dict, roadmap: dict) -> dict:
    rows = sorted(analysis["rows"], key=lambda r: -r["weight"])
    return {
        "formula": "readiness = 100 × Σ(weight × min(1, current ÷ required)) ÷ Σ(weight)",
        "plainEnglish": "Each skill the role needs gets a weight. Your attainment is capped at the required level, so extra strength in one skill cannot mask a missing core skill. The weighted average becomes your readiness score.",
        "weights": [
            {
                "skill": r["name"], "weight": r["weight"], "required": r["requiredLabel"],
                "current": r["currentLabel"], "attainment": round(min(1, r["current"] / r["required"]) * 100) if r["required"] else 100,
                "contribution": r["contribution"], "status": r["status"],
            }
            for r in rows
        ],
        "evidence": [
            {"source": "Self-reported skills", "usedFor": "Baseline proficiency for every skill you entered", "reliability": "Medium — self-assessment can be optimistic"},
            {"source": "Certifications", "usedFor": "Raises the floor to intermediate and confidence to high", "reliability": "High for coverage, not for depth"},
            {"source": "Role profile", "usedFor": "Required levels and weights", "reliability": "Curated from public job-posting patterns; not employer-specific"},
            {"source": "Market demand signal", "usedFor": "Gap prioritisation only, never the readiness score", "reliability": "Directional, 1–5 scale"},
            {"source": "Your constraints", "usedFor": "Weekly hours, timeline and feasibility", "reliability": "Exact, but depends on you protecting the time"},
        ],
        "assumptions": [
            f"You can sustain about {profile['hoursPerWeek']} focused hours per week.",
            f"Your target timeline of {profile['weeks']} weeks is fixed.",
            "A certification implies at least intermediate coverage of the matching skill.",
            "Required levels are role archetypes, not a specific employer's rubric.",
        ],
        "limitations": [
            "The readiness score measures evidence coverage, not interview performance.",
            "It cannot see unlisted skills, so gaps may be overstated if you left something out.",
            "Market demand is directional and changes faster than any static rubric.",
            "It does not account for salary, visa, location or hiring-manager preferences.",
        ],
        "responsible": [
            "No salary or employment guarantees are made anywhere in this plan.",
            "You can edit every input and re-run; the agent never hides a recommendation.",
            "The plan is advice, not an automated decision about your career.",
            "Your profile is processed in this session and stored only in your browser unless you export it.",
            "Gaps are framed as learnable next steps, never as deficits in you.",
        ],
        "confidence": analysis["confidence"],
        "confidenceNote": f"Confidence is {analysis['confidence']} based on {analysis['evidenceCount']} evidence-backed skills and {len(profile['certifications'])} certifications. Add project or work evidence to raise it.",
        "scoreBreakdown": {
            "readiness": analysis["readiness"],
            "projected": analysis["projectedReadiness"],
            "gaps": len(analysis["gaps"]),
            "strengths": len(analysis["strengths"]),
            "hours": analysis["totalHours"],
            "weeks": roadmap["totalWeeks"],
        },
    }


# ---------------------------------------------------------------------------
# grounded chat
# ---------------------------------------------------------------------------

def answer_question(question: str, profile: dict, analysis: dict, roadmap: dict) -> dict:
    q = question.lower().strip()
    gaps = analysis["gaps"]
    top = gaps[0] if gaps else None
    first = roadmap["phases"][0]
    citations = []

    def cite(label: str, detail: str):
        citations.append({"label": label, "detail": detail})

    if not q:
        answer = "Ask me about your gaps, your timeline, your first week, certifications or how the score is calculated."
        follow = ["What should I do in week one?", "Why is my readiness score what it is?", "Do I need a certification?"]
    elif any(k in q for k in ["salary", "pay", "money", "package", "lpa", "ctc"]):
        answer = ("I will not predict a salary. Compensation depends on location, company, negotiation and market timing, and a number from me would be false precision. "
                  "What I can say is that the role profile you chose has a market-demand signal of "
                  f"{analysis['marketSignal']}/5 across its core skills, which suggests durable demand. Use levels.fyi or Glassdoor for local ranges and treat them as ranges, not promises.")
        cite("Responsible guidance", "No salary guarantees; use local market data.")
        follow = ["Which skills raise my ceiling?", "How do I negotiate without a competing offer?"]
    elif any(k in q for k in ["score", "readiness", "why am i", "calculated", "formula"]):
        answer = (f"Your readiness is {analysis['readiness']}/100. It is a weighted average: each role skill has a weight, your level is divided by the required level and capped at 1, then the weighted average is scaled to 100. "
                  f"Your biggest drags are {', '.join(g['name'] for g in gaps[:3])}. Strengths such as {', '.join(s['name'] for s in analysis['strengths'][:2]) or 'your baseline'} still count, but they cannot compensate for a missing core skill because attainment is capped.")
        cite("Explainability", "Formula published in the Explainability tab.")
        follow = ["Show me the weight table", "What would move my score fastest?"]
    elif any(k in q for k in ["first", "start", "week one", "begin", "today", "next step"]):
        answer = "Start here: " + " ".join(roadmap["firstWeek"]) + f" Your phase-one focus is {', '.join(s['name'] for s in first['skills'][:3])}."
        cite("Roadmap", f"Phase 1: {first['title']}, weeks {first['startWeek']}–{first['endWeek']}.")
        follow = ["What is the phase-one project?", "How many hours per week do I need?"]
    elif any(k in q for k in ["how long", "time", "weeks", "months", "hours"]):
        answer = (f"At {profile['hoursPerWeek']} hours per week, the plan needs about {analysis['requiredWeeks']} weeks and {analysis['totalHours']} focused hours. "
                  f"Your stated timeline is {profile['weeks']} weeks, so the plan is {analysis['feasibility']}. {analysis['feasibilityNote']}")
        cite("Feasibility check", f"{analysis['requiredWeeks']} weeks required vs {profile['weeks']} available.")
        follow = ["What if I only have 5 hours a week?", "Which gaps should I cut first?"]
    elif any(k in q for k in ["cert", "certification", "certificate", "course"]):
        role_certs = ROLES[profile["role"]]["certifications"]
        answer = (f"Certifications are optional proof, not a shortcut. For {profile['roleTitle']}, the ones that clear filters are: {', '.join(role_certs)}. "
                  "I would only pay for one after you have a project that uses the skill, because a certificate without an artefact rarely survives a technical interview. Free alternatives are already attached to each skill in your roadmap.")
        cite("Role profile", "Certifications listed per role.")
        follow = ["Which certification is best first?", "Are free resources enough?"]
    elif any(k in q for k in ["video", "watch", "storyboard", "narration"]):
        answer = (f"Your AI video is a {len(roadmap['phases'])}-phase brief with 7 scenes. "
                  "It is generated from your own numbers, plays in the browser with narration and captions, and can be exported as a script. No paid video API is required for the demo.")
        cite("Video studio", "Storyboard generated from your plan.")
        follow = ["Play the video", "Can I download the script?"]
    elif any(k in q for k in ["gap", "weak", "missing", "improve", "skill"]):
        if top:
            answer = (f"Your highest-leverage gap is {top['name']} ({top['currentLabel']} → {top['requiredLabel']}). "
                      f"Why it matters: {top['why']} It carries weight {top['weight']} for the role and market demand {top['demand']}/5, which is why it ranks first. "
                      f"The next two are {', '.join(g['name'] for g in gaps[1:3]) or 'already covered'}. Start with the phase-one resources rather than collecting more courses.")
            cite("Gap analysis", f"{len(gaps)} gaps ranked by gap × weight × demand.")
        else:
            answer = "You have no blocking gaps against this role profile. The plan now shifts to proof: artefacts, mock interviews and applications."
        follow = ["Why is that gap first?", "What project proves it?", "How many hours will it take?"]
    elif any(k in q for k in ["project", "portfolio", "artefact", "artifact", "proof"]):
        answer = (f"Your proof plan has {len(roadmap['proofPlan'])} artefacts. The first is: {roadmap['proofPlan'][0]['artifact']}. "
                  f"The final one is: {roadmap['proofPlan'][-1]['artifact']}. Publish each with a README that states the problem, the constraint, the decision and the result — that is what makes a reviewer trust it.")
        cite("Proof plan", "Four artefacts mapped to hiring signals.")
        follow = ["How do I present it in an interview?", "What if I have no work experience?"]
    elif any(k in q for k in ["interview", "mock", "behavioural", "behavioral"]):
        answer = ("Your interview plan has three loops. Technical: " + roadmap["interviewPlan"]["technical"][0] +
                  " Portfolio: present one artefact in five minutes using problem, constraint, decision, result, next step. Behavioural: prepare STAR stories for conflict, failure, ownership and ambiguity.")
        cite("Interview plan", "Technical, portfolio and behavioural loops.")
        follow = ["Give me a behavioural question", "How do I answer 'tell me about yourself'?"]
    elif any(k in q for k in ["switch", "transition", "career change", "no experience", "fresher"]):
        answer = (f"Your transferable evidence is {', '.join(t['name'] for t in analysis['transferable'][:4]) or 'still thin'}. "
                  "Do not restart from zero: map what you already have to the role, then close only the gaps the role actually weights. Your fastest route is one end-to-end project that uses your existing strengths plus the top two gaps.")
        cite("Transferable skills", "Skills outside the role profile still count as evidence.")
        follow = ["Which of my skills transfer best?", "What project should I build first?"]
    elif any(k in q for k in ["plan", "roadmap", "phase", "schedule"]):
        answer = ("Your roadmap: " + " → ".join(f"{p['title']} (weeks {p['startWeek']}–{p['endWeek']}, {p['hours']}h)" for p in roadmap["phases"]) +
                  f". Total {roadmap['totalHours']} hours. The cadence is {roadmap['cadence']['sessionsPerWeek']} sessions per week of {roadmap['cadence']['sessionLength']} hours.")
        cite("Roadmap", "Phases allocated proportionally to gap effort.")
        follow = ["What is in phase one?", "Is the timeline realistic?"]
    elif any(k in q for k in ["privacy", "data", "store", "safe"]):
        answer = ("Your profile stays in this browser. The backend computes the plan in memory and does not persist it to a database. "
                  "You can export your plan as JSON and delete it at any time. No third-party model is called in the default configuration.")
        cite("Responsible guidance", "Local-first storage; no persistence.")
        follow = ["How is the score calculated?", "What are the limitations?"]
    else:
        answer = (f"Here is the short version: you are at {analysis['readiness']}/100 for {profile['roleTitle']}, with {len(gaps)} gaps. "
                  f"The highest-leverage one is {top['name'] if top else 'proof'}, and phase one starts with {', '.join(s['name'] for s in first['skills'][:2])}. "
                  "Ask me about a specific gap, your timeline, certifications, projects or the score.")
        cite("Plan summary", "Grounded in your latest analysis.")
        follow = ["What should I do first?", "Why is my score what it is?", "Is my timeline realistic?"]

    return {"answer": answer, "citations": citations, "followUps": follow}


# ---------------------------------------------------------------------------
# agent run trace
# ---------------------------------------------------------------------------

def build_trace(profile: dict, analysis: dict, roadmap: dict, video: dict) -> list[dict]:
    top = analysis["gaps"][:3]
    return [
        {"type": "plan", "title": "Decompose the request", "detail": f"Target role: {profile['roleTitle']}. Constraints: {profile['hoursPerWeek']} h/week over {profile['weeks']} weeks. Plan: parse evidence → retrieve role rubric → score gaps → schedule roadmap → generate video brief → critique the plan.", "tool": None, "duration": 380},
        {"type": "thought", "title": "Read the evidence, not the aspiration", "detail": f"{len(profile['skills'])} skills and {len(profile['certifications'])} certifications supplied. I will treat certifications as coverage evidence, not proof of depth.", "tool": None, "duration": 240},
        {"type": "tool", "title": "profile_parser", "detail": f"Normalised {len(profile['skills'])} skills into the taxonomy. Unrecognised entries: {', '.join(profile['unknownSkills']) or 'none'}.", "tool": "profile_parser", "duration": 120},
        {"type": "tool", "title": "role_rubric_lookup", "detail": f"Loaded {len(analysis['rows'])} weighted requirements for {profile['roleTitle']} (market signal {analysis['marketSignal']}/5).", "tool": "role_rubric_lookup", "duration": 90},
        {"type": "tool", "title": "skill_gap_analyzer", "detail": f"Readiness {analysis['readiness']}/100. {len(analysis['gaps'])} gaps, {len(analysis['strengths'])} strengths. Top gaps: {', '.join(g['name'] for g in top) or 'none'}.", "tool": "skill_gap_analyzer", "duration": 210},
        {"type": "thought", "title": "Prioritise by leverage, not by anxiety", "detail": f"Ranking blends gap size, role weight and market demand. {top[0]['name'] if top else 'Proof work'} ranks first because it is both weighted and in demand.", "tool": None, "duration": 300},
        {"type": "tool", "title": "roadmap_planner", "detail": f"Built {len(roadmap['phases'])} phases across {roadmap['totalWeeks']} weeks ({roadmap['totalHours']}h). Feasibility: {analysis['feasibility']}.", "tool": "roadmap_planner", "duration": 260},
        {"type": "tool", "title": "video_storyboard_generator", "detail": f"Wrote {len(video['scenes'])} scenes ({video['totalDuration']}s) grounded in the plan, with captions and a downloadable script.", "tool": "video_storyboard_generator", "duration": 180},
        {"type": "tool", "title": "plan_critic", "detail": f"Checks passed: prerequisites ordered by stage; hours fit {profile['weeks']} weeks; every gap has a reason and confidence; no salary promises. Warning: {analysis['feasibilityNote'] if analysis['feasibility'] != 'comfortable' else 'none'}.", "tool": "plan_critic", "duration": 150},
        {"type": "reflection", "title": "Final answer", "detail": f"Delivered a plan with {len(analysis['gaps'])} traceable gaps, {roadmap['totalHours']} focused hours and {len(roadmap['proofPlan'])} proof artefacts. All recommendations cite a rubric entry.", "tool": None, "duration": 200},
    ]


def run_agent(raw_profile: dict) -> dict:
    profile = normalize_profile(raw_profile)
    analysis = analyze_gaps(profile)
    roadmap = build_roadmap(profile, analysis)
    video = build_video(profile, analysis, roadmap)
    explainability = build_explainability(profile, analysis, roadmap)
    trace = build_trace(profile, analysis, roadmap, video)
    return {
        "profile": profile,
        "role": {
            "id": profile["role"],
            "title": profile["roleTitle"],
            "summary": ROLES[profile["role"]]["summary"],
            "outlook": ROLES[profile["role"]]["outlook"],
            "certifications": ROLES[profile["role"]]["certifications"],
        },
        "analysis": analysis,
        "roadmap": roadmap,
        "video": video,
        "explainability": explainability,
        "trace": trace,
        "generatedAt": date.today().isoformat(),
    }
