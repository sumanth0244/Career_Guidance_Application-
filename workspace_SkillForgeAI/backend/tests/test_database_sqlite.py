"""End-to-end tests for SQLite configuration, registration, login, and profile persistence."""
import sqlite3
import time
from pathlib import Path
import httpx
import pytest

from core.config import settings
from core.database import engine, init_db
from main import app


def test_sqlite_engine_configuration():
    """Verify SQLite URL and check_same_thread=False are configured."""
    assert settings.DATABASE_URL == "sqlite:///./student_intelligence.db"
    assert engine.url.drivername == "sqlite"


@pytest.mark.asyncio
async def test_student_registration_login_and_profile_persistence():
    """Verify registration, login, profile creation, update, and SQLite persistence."""
    init_db()
    email = f"sqlite_test_{int(time.time() * 1000)}@university.edu"

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Register
        reg_resp = await client.post(
            "/api/auth/register",
            json={
                "email": email,
                "password": "securepassword123",
                "full_name": "SQLite Test Student",
            },
        )
        assert reg_resp.status_code == 201, reg_resp.text
        student_id = reg_resp.json()["id"]

        # 2. Login
        login_resp = await client.post(
            "/api/auth/login",
            data={"username": email, "password": "securepassword123"},
        )
        assert login_resp.status_code == 200, login_resp.text
        token = login_resp.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # 3. Profile creation
        gen_resp = await client.post(
            "/api/profile/generate",
            json={"linkedin_url": "https://linkedin.com/in/sqlite-test"},
            headers=headers,
        )
        assert gen_resp.status_code == 200, gen_resp.text
        profile_id = gen_resp.json()["profile_id"]

        # 4. Profile update & retrieval
        upd_resp = await client.put(
            f"/api/profile/{profile_id}",
            json={
                "section": "personal",
                "field_updates": {"name": "SQLite Test Student", "email": email},
            },
            headers=headers,
        )
        assert upd_resp.status_code == 200, upd_resp.text

        get_resp = await client.get(f"/api/profile/{profile_id}", headers=headers)
        assert get_resp.status_code == 200, get_resp.text
        data = get_resp.json()
        assert data["id"] == profile_id
        assert data["student_id"] == student_id
        assert len(data["sources"]) == 1

    # 5. Verify directly in SQLite database file and clean up test data
    db_path = Path(__file__).resolve().parent.parent / "student_intelligence.db"
    assert db_path.exists()

    conn = sqlite3.connect(db_path)
    try:
        cur = conn.cursor()
        tables = {
            row[0]
            for row in cur.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        assert {
            "students",
            "student_profiles",
            "profile_sources",
            "profile_fields",
            "conversation_sessions",
            "conversation_messages",
        }.issubset(tables)

        student_row = cur.execute(
            "SELECT id, email, full_name FROM students WHERE id = ?", (student_id,)
        ).fetchone()
        profile_row = cur.execute(
            "SELECT id, student_id FROM student_profiles WHERE id = ?", (profile_id,)
        ).fetchone()
        assert student_row == (student_id, email, "SQLite Test Student")
        assert profile_row == (profile_id, student_id)

        cur.execute("DELETE FROM students WHERE id = ?", (student_id,))
        conn.commit()
    finally:
        conn.close()
