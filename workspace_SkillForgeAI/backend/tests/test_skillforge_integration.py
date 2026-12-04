"""End-to-end integration tests for SkillForge AI + Student Intelligence."""
import asyncio
import base64
import json
import sqlite3
import time
from pathlib import Path
import fitz
import httpx
import pytest

from app.main import app
from core.database import init_db


SAMPLE_RESUME = """Aarav Mehta
aarav.mehta@canara.edu | +91 9876543210 | Bengaluru, Karnataka
github.com/octocat

SUMMARY
Software Engineering student building full-stack web and data applications.

EDUCATION
Canara Engineering College
Bachelor of Engineering in Computer Science and Engineering
Expected Jul 2028
CGPA: 8.8/10

TECHNICAL SKILLS
Programming Languages: Python, JavaScript, SQL, HTML, CSS
Frameworks: React, FastAPI, Node.js, Express.js
Databases: PostgreSQL, MongoDB
Tools: Git, Docker

PROJECTS
1. Career Readiness Engine - Automated skill-gap analyzer
Technologies: Python, FastAPI, React, PostgreSQL
GitHub: https://github.com/octocat/Hello-World

CERTIFICATIONS
AWS Certified Cloud Practitioner - Amazon Web Services - 2026

ACHIEVEMENTS
Smart India Hackathon Finalist 2025
"""


def _make_pdf_b64(text: str) -> str:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 50), text, fontsize=10)
    b = doc.tobytes()
    doc.close()
    return base64.b64encode(b).decode("utf-8")


@pytest.mark.asyncio
async def test_integrated_skillforge_student_intelligence_flow():
    init_db()
    email = f"sf_int_{int(time.time() * 1000)}@university.edu"

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. SkillForge health & catalogue
        assert (await client.get("/api/health")).status_code == 200
        assert (await client.get("/api/roles")).status_code == 200
        assert (await client.get("/api/skills")).status_code == 200

        # 2. Register & login
        reg = await client.post("/api/auth/register", json={
            "email": email,
            "password": "securepassword123",
            "full_name": "Aarav Mehta",
        })
        assert reg.status_code == 201, reg.text
        student_id = reg.json()["id"]

        login = await client.post("/api/auth/login", data={"username": email, "password": "securepassword123"})
        assert login.status_code == 200, login.text
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        # 3. Run Multi-Agent Student Intelligence
        li_json = json.dumps({
            "firstName": "Aarav",
            "lastName": "Mehta",
            "headline": "CS Student",
            "interests": [{"name": "Backend Engineering"}],
        })
        gen = await client.post("/api/profile/generate", json={
            "linkedin_data": li_json,
            "github_username": "octocat",
            "resume_file_base64": _make_pdf_b64(SAMPLE_RESUME),
            "resume_file_name": "aarav.pdf",
        }, headers=headers)
        assert gen.status_code == 200, gen.text
        task_id = gen.json()["task_id"]
        profile_id = gen.json()["profile_id"]

        # 4. Poll real backend agent status
        status_data = None
        for _ in range(80):
            st = await client.get(f"/api/agents/status/{task_id}", headers=headers)
            assert st.status_code == 200
            status_data = st.json()
            if status_data["overall_status"] in ("waiting_for_conversation", "completed", "failed"):
                break
            await asyncio.sleep(0.3)
        assert status_data["overall_status"] in ("waiting_for_conversation", "completed")

        # 5. Conversational completion & profile review
        conv = await client.post("/api/conversation/start", json={"profile_id": profile_id}, headers=headers)
        assert conv.status_code == 200, conv.text
        session_id = conv.json()["session_id"]
        if conv.json()["missing_fields"]:
            first_field = conv.json()["missing_fields"][0]
            msg = await client.post("/api/conversation/message", json={
                "session_id": session_id,
                "content": "Backend Developer",
                "field_addressed": first_field,
                "is_skip": False,
            }, headers=headers)
            assert msg.status_code == 200

        # 6. Sync & Approve profile
        sync_resp = await client.post(f"/api/profile/{profile_id}/sync", json={}, headers=headers)
        assert sync_resp.status_code == 200, sync_resp.text
        assert sync_resp.json()["source_sync_status"]["github"]["status"] in ("synced", "failed")

        app_resp = await client.post(f"/api/profile/{profile_id}/approve", json={"approve": True}, headers=headers)
        assert app_resp.status_code == 200

        # 7. Map approved profile -> SkillForge Career Engine
        sf_in = await client.get(
            f"/api/profile/{profile_id}/skillforge-input",
            params={"role": "backend-developer"},
            headers=headers,
        )
        assert sf_in.status_code == 200, sf_in.text
        sf_payload = sf_in.json()
        assert sf_payload["name"] == "Aarav Mehta"
        assert sf_payload["role"] == "backend-developer"
        assert len(sf_payload["skills"]) > 0
        assert sf_payload["projects"] >= 1

        # 8. Run SkillForge analyze, chat, and replan with mapped profile
        analyze = await client.post("/api/analyze", json=sf_payload)
        assert analyze.status_code == 200, analyze.text
        an_data = analyze.json()
        assert "analysis" in an_data and "roadmap" in an_data and "video" in an_data and "explainability" in an_data

        chat = await client.post("/api/chat", json={"question": "What should I learn first?", "profile": sf_payload})
        assert chat.status_code == 200

        replan = await client.post("/api/replan", json={"profile": sf_payload, "hoursPerWeek": 15, "weeks": 10})
        assert replan.status_code == 200

    # Clean up test student from SQLite
    db_path = Path(__file__).resolve().parent.parent / "student_intelligence.db"
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("DELETE FROM students WHERE id = ?", (student_id,))
        conn.commit()
    finally:
        conn.close()
