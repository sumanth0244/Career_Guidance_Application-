"""SkillForge AI — FastAPI surface.

Core agent endpoints
  GET  /api/health              liveness + engine metadata
  GET  /api/roles               role catalogue for the intake form
  GET  /api/skills              skill catalogue for autocomplete
  GET  /api/demo-profile        a realistic sample profile
  POST /api/analyze             full agent run (sync)
  POST /api/agent/stream        same run, streamed as server-sent events
  POST /api/chat                grounded Q&A over the latest plan
  POST /api/replan              re-run with new hours / timeline

Continuous progress agent (LinkedIn + GitHub)
  POST /api/progress/register           start tracking a student
  GET  /api/progress                    list tracked students
  GET  /api/progress/monitor/status     background monitor health
  GET  /api/progress/{sid}              latest snapshot + history + events
  POST /api/progress/{sid}/refresh      force a re-check now
  POST /api/progress/{sid}/tracking     pause / resume tracking
  DELETE /api/progress/{sid}            stop tracking and delete
  GET  /api/progress/{sid}/stream       SSE stream of new snapshots

  GET  /                        built React app (if present)
"""

from __future__ import annotations

import asyncio
import json
import os
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from .engine import answer_question, run_agent
from .knowledge import ROLES, SKILLS
from .progress import MONITOR, STORE, parse_github, parse_linkedin
from .developer_agent import router as developer_router
from core.database import init_db
from api import auth_router, profile_router, conversation_router, agent_status_router, resume_router, games_router, assessment_router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    if not os.environ.get("VERCEL"):
        MONITOR.start()
    try:
        yield
    finally:
        if not os.environ.get("VERCEL"):
            MONITOR.stop()


app = FastAPI(
    title="SkillForge AI + Student Intelligence",
    version="2.0.0",
    description="Integrated AI career & skill-gap platform powered by Multi-Agent Student Intelligence and SkillForge Career Engine",
    lifespan=lifespan,
)
app.include_router(developer_router)
app.include_router(auth_router, prefix="/api")
app.include_router(profile_router, prefix="/api")
app.include_router(conversation_router, prefix="/api")
app.include_router(agent_status_router, prefix="/api")
app.include_router(resume_router, prefix="/api")
app.include_router(games_router, prefix="/api")
app.include_router(assessment_router, prefix="/api")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "frontend" / "dist"


class SkillIn(BaseModel):
    id: str | None = None
    name: str | None = None
    level: str | float = "intermediate"
    evidence: str | None = "self-reported"


class ProfileIn(BaseModel):
    name: str = "Learner"
    role: str = "data-scientist"
    currentRole: str = ""
    experience: str = "0-1"
    goal: str = ""
    skills: list[SkillIn] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    hoursPerWeek: int = 8
    weeks: int = 12
    learningStyle: str = "mixed"
    projects: int = 0
    location: str = ""
    # --- proof of work (continuous progress agent) ---
    github: str = ""
    linkedin: str = ""
    linkedinHeadline: str = ""
    linkedinConnections: int | None = None
    linkedinPosts: int | None = None

    @field_validator("linkedinConnections", "linkedinPosts", mode="before")
    @classmethod
    def _blank_to_none(cls, v):
        # The intake form keeps untouched numeric fields as "" — treat that as unset.
        if v is None or v == "":
            return None
        if isinstance(v, str):
            try:
                return int(float(v))
            except ValueError:
                return None
        return v


class ChatIn(BaseModel):
    question: str
    profile: ProfileIn


class ReplanIn(BaseModel):
    profile: ProfileIn
    hoursPerWeek: int | None = None
    weeks: int | None = None


class ProgressRegisterIn(BaseModel):
    name: str = "Student"
    role: str = "data-scientist"
    github: str = ""
    linkedin: str = ""
    linkedinHeadline: str = ""
    linkedinConnections: int | None = None
    linkedinPosts: int | None = None
    readiness: int | None = None
    profile: dict = Field(default_factory=dict)
    pollSeconds: int | None = None
    refresh: bool = True

    @field_validator("linkedinConnections", "linkedinPosts", mode="before")
    @classmethod
    def _blank_to_none(cls, v):
        if v is None or v == "":
            return None
        if isinstance(v, str):
            try:
                return int(float(v))
            except ValueError:
                return None
        return v


class RefreshIn(BaseModel):
    force: bool = True


class TrackingIn(BaseModel):
    tracking: bool = True


def _payload(profile: ProfileIn) -> dict:
    data = profile.model_dump()
    data["skills"] = [s for s in data["skills"] if s.get("id") or s.get("name")]
    return data


def _linkedin_meta(profile: dict) -> dict:
    return {
        "headline": profile.get("linkedinHeadline") or "",
        "connections": profile.get("linkedinConnections"),
        "posts": profile.get("linkedinPosts"),
    }


def _register_from_profile(profile: dict, result: dict | None = None) -> str | None:
    """Register a student for continuous tracking if they supplied a link."""
    if not (profile.get("github") or profile.get("linkedin")):
        return None
    record = STORE.register(
        {
            "name": profile.get("name") or "Student",
            "role": profile.get("role"),
            "github": profile.get("github"),
            "linkedin": profile.get("linkedin"),
            "linkedinMeta": _linkedin_meta(profile),
            "readiness": (result or {}).get("analysis", {}).get("readiness"),
            "profile": profile,
            "pollSeconds": None,
            "tracking": True,
        }
    )
    # Kick off the first collection in the background so the request stays fast.
    threading.Thread(target=STORE.refresh, args=(record["id"],), kwargs={"force": True, "source": "registration"}, daemon=True).start()
    return record["id"]


@app.get("/api/health")
def health():
    return {
        "ok": True,
        "engine": "deterministic-v1",
        "roles": len(ROLES),
        "skills": len(SKILLS),
        "llm": bool(os.getenv("OPENAI_API_KEY")),
        "githubTokenConfigured": bool(os.getenv("GITHUB_TOKEN", "").strip()),
        "progressAgent": MONITOR.status,
    }


@app.get("/api/roles")
def roles():
    return [
        {
            "id": rid,
            "title": meta["title"],
            "summary": meta["summary"],
            "outlook": meta["outlook"],
            "icon": meta["icon"],
            "skills": [{"id": sid, "name": SKILLS[sid]["name"], "required": req, "weight": w} for sid, (req, w) in meta["required"].items()],
            "certifications": meta["certifications"],
        }
        for rid, meta in ROLES.items()
    ]


@app.get("/api/skills")
def skills():
    return [
        {
            "id": sid,
            "name": meta["name"],
            "category": meta["category"],
            "demand": meta["demand"],
            "blurb": meta["blurb"],
            "aliases": meta.get("aliases", []),
        }
        for sid, meta in SKILLS.items()
    ]


@app.get("/api/demo-profile")
def demo_profile():
    return {
        "name": "Aarav Mehta",
        "role": "data-scientist",
        "currentRole": "Analytics intern",
        "experience": "0-1",
        "goal": "Land a data scientist role in 3 months without a master's degree",
        "skills": [
            {"id": "python", "level": "intermediate", "evidence": "project"},
            {"id": "sql", "level": "beginner", "evidence": "self-reported"},
            {"id": "pandas", "level": "intermediate", "evidence": "project"},
            {"id": "statistics", "level": "beginner", "evidence": "self-reported"},
            {"id": "data-viz", "level": "intermediate", "evidence": "work"},
            {"id": "communication", "level": "intermediate", "evidence": "work"},
        ],
        "certifications": ["Google Data Analytics"],
        "hoursPerWeek": 10,
        "weeks": 12,
        "learningStyle": "video",
        "projects": 2,
        "location": "Bengaluru",
        "github": "https://github.com/octocat",
        "linkedin": "https://www.linkedin.com/in/aarav-mehta-demo",
        "linkedinHeadline": "Analytics intern → Data Scientist",
        "linkedinConnections": 240,
        "linkedinPosts": 4,
    }


@app.post("/api/analyze")
def analyze(profile: ProfileIn):
    try:
        result = run_agent(_payload(profile))
        result["progressId"] = _register_from_profile(_payload(profile), result)
        return result
    except Exception as exc:  # pragma: no cover - defensive for demo
        raise HTTPException(status_code=400, detail=f"Could not analyse profile: {exc}") from exc


@app.post("/api/agent/stream")
async def stream(profile: ProfileIn):
    payload = _payload(profile)
    try:
        result = run_agent(payload)
    except Exception as exc:  # pragma: no cover
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    result["progressId"] = _register_from_profile(payload, result)

    async def event_stream():
        for i, step in enumerate(result["trace"]):
            event = {"event": "step", "index": i, "total": len(result["trace"]), **step}
            yield f"data: {json.dumps(event)}\n\n"
            await asyncio.sleep(0.42 if i < 4 else 0.34)
        yield f"data: {json.dumps({'event': 'result', 'result': result})}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"},
    )


@app.post("/api/chat")
def chat(body: ChatIn):
    result = run_agent(_payload(body.profile))
    answer = answer_question(body.question, result["profile"], result["analysis"], result["roadmap"])
    return {**answer, "groundedIn": {"readiness": result["analysis"]["readiness"], "gaps": len(result["analysis"]["gaps"])}}


@app.post("/api/replan")
def replan(body: ReplanIn):
    data = _payload(body.profile)
    if body.hoursPerWeek is not None:
        data["hoursPerWeek"] = body.hoursPerWeek
    if body.weeks is not None:
        data["weeks"] = body.weeks
    result = run_agent(data)
    return {
        "profile": result["profile"],
        "analysis": result["analysis"],
        "roadmap": result["roadmap"],
        "video": result["video"],
        "explainability": result["explainability"],
    }


# ---------------------------------------------------------------------------
# Continuous progress agent
# ---------------------------------------------------------------------------


@app.get("/api/progress")
def progress_list():
    return {"monitor": MONITOR.status, "students": STORE.view_all()}


@app.get("/api/progress/monitor/status")
def progress_monitor_status():
    return MONITOR.status


@app.post("/api/progress/register")
def progress_register(body: ProgressRegisterIn):
    gh = parse_github(body.github)
    li = parse_linkedin(body.linkedin)
    if body.github and not gh:
        raise HTTPException(status_code=400, detail="That GitHub URL does not contain a valid username.")
    if body.linkedin and not li:
        raise HTTPException(status_code=400, detail="Use a LinkedIn profile URL like https://www.linkedin.com/in/your-name.")
    if not (gh or li):
        raise HTTPException(status_code=400, detail="Add a GitHub or LinkedIn URL so the agent has something to track.")

    record = STORE.register(
        {
            "name": body.name,
            "role": body.role,
            "github": body.github,
            "linkedin": body.linkedin,
            "linkedinMeta": {"headline": body.linkedinHeadline, "connections": body.linkedinConnections, "posts": body.linkedinPosts},
            "readiness": body.readiness,
            "profile": body.profile,
            "pollSeconds": body.pollSeconds,
            "tracking": True,
        }
    )
    if body.refresh:
        STORE.refresh(record["id"], force=True, source="registration")
    return STORE.view(record["id"])


@app.get("/api/progress/{sid}")
def progress_get(sid: str):
    view = STORE.view(sid)
    if not view:
        raise HTTPException(status_code=404, detail="No tracked student with that id.")
    return view


@app.post("/api/progress/{sid}/refresh")
def progress_refresh(sid: str, body: RefreshIn | None = None):
    if not STORE.get(sid):
        raise HTTPException(status_code=404, detail="No tracked student with that id.")
    record = STORE.refresh(sid, force=(body.force if body else True), source="manual")
    return STORE.view(record["id"])


@app.post("/api/progress/{sid}/tracking")
def progress_tracking(sid: str, body: TrackingIn):
    record = STORE.get(sid)
    if not record:
        raise HTTPException(status_code=404, detail="No tracked student with that id.")
    record["tracking"] = body.tracking
    STORE._save()
    return STORE.view(sid)


@app.delete("/api/progress/{sid}")
def progress_delete(sid: str):
    if not STORE.delete(sid):
        raise HTTPException(status_code=404, detail="No tracked student with that id.")
    return {"ok": True, "id": sid}


@app.get("/api/progress/{sid}/stream")
async def progress_stream(sid: str):
    if not STORE.get(sid):
        raise HTTPException(status_code=404, detail="No tracked student with that id.")

    async def event_stream():
        last_version = -1
        ticks = 0
        while ticks < 30:  # ~60s of live tail per connection
            view = STORE.view(sid)
            if view and view["version"] != last_version:
                last_version = view["version"]
                yield f"data: {json.dumps({'event': 'snapshot', 'student': view})}\n\n"
            ticks += 1
            await asyncio.sleep(2)
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"},
    )


# ---- static frontend (built by Vite) -------------------------------------
if DIST.exists():
    assets = DIST / "assets"
    if assets.exists():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")

    @app.get("/")
    def index():
        return FileResponse(DIST / "index.html")

    @app.get("/{path:path}")
    def spa(path: str):
        candidate = DIST / path
        if candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(DIST / "index.html")
