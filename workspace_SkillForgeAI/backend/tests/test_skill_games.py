"""End-to-end tests for Nightgrid Skill Games integration, progression, XP/badges, persistence, and SkillForge readiness."""
import uuid
import httpx


def test_skill_games_progression_persistence_and_recommendations():
    email = f"games_e2e_{uuid.uuid4().hex[:8]}@example.edu"
    password = "StrongPassword123!"

    with httpx.Client(base_url="http://127.0.0.1:8002", timeout=60.0) as client:
        # 1. Register & login student
        reg = client.post(
            "/api/auth/register",
            json={"email": email, "password": password, "full_name": "Kavya Nair"},
        )
        assert reg.status_code in (200, 201), reg.text
        login = client.post("/api/auth/login", data={"username": email, "password": password})
        assert login.status_code == 200, login.text
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        # 2. Verify all 10 domains, 68 skills, and 21 coding missions
        cat = client.get("/api/games/catalog", headers=headers)
        assert cat.status_code == 200, cat.text
        cat_data = cat.json()
        assert len(cat_data["domains"]) == 10
        all_skills = [s for d in cat_data["domains"] for s in d["skills"]]
        assert len(all_skills) == 68
        coding_missions = [m for s in all_skills for m in s.get("codingMissions", [])]
        assert len(coding_missions) == 21

        html_skill = next(s for s in all_skills if s["id"] == "frontend-html-css")
        m1, m2, m3 = html_skill["codingMissions"]

        # 3. Intermediate must be locked before Beginner
        locked_res = client.post(
            f"/api/games/missions/{m2['id']}/submit",
            headers=headers,
            json={"code": m2["solutionCode"]},
        )
        assert locked_res.status_code == 403

        # 4. Starter code fails verification
        fail_res = client.post(
            f"/api/games/missions/{m1['id']}/submit",
            headers=headers,
            json={"code": m1["starterCode"]},
        )
        assert fail_res.status_code == 200
        assert fail_res.json()["passed"] is False
        assert fail_res.json()["xp_awarded_now"] == 0

        # 5. Complete Beginner -> awards XP, First Mission badge, unlocks Intermediate
        pass_m1 = client.post(
            f"/api/games/missions/{m1['id']}/submit",
            headers=headers,
            json={"code": m1["solutionCode"]},
        )
        assert pass_m1.status_code == 200, pass_m1.text
        d1 = pass_m1.json()
        assert d1["passed"] is True
        assert d1["xp_awarded_now"] == m1["xpReward"]
        assert any(b["id"] == "first-mission" for b in d1["badges"])

        # 6. Replay Beginner -> zero duplicate XP
        replay_m1 = client.post(
            f"/api/games/missions/{m1['id']}/submit",
            headers=headers,
            json={"code": m1["solutionCode"]},
        )
        assert replay_m1.status_code == 200
        assert replay_m1.json()["xp_awarded_now"] == 0
        assert replay_m1.json()["already_completed"] is True

        # 7. Complete Intermediate -> unlocks Advanced
        pass_m2 = client.post(
            f"/api/games/missions/{m2['id']}/submit",
            headers=headers,
            json={"code": m2["solutionCode"]},
        )
        assert pass_m2.status_code == 200
        assert pass_m2.json()["passed"] is True

        # 8. Complete Advanced -> Advanced Engineer badge
        pass_m3 = client.post(
            f"/api/games/missions/{m3['id']}/submit",
            headers=headers,
            json={"code": m3["solutionCode"]},
        )
        assert pass_m3.status_code == 200
        d3 = pass_m3.json()
        assert d3["passed"] is True
        assert any(b["id"] == "advanced-engineer" for b in d3["badges"])

        # 9. Blueprint Drill (Python): locked Intermediate before Beginner, then unlock
        py_locked = client.post(
            "/api/games/drills/programming-python/Intermediate/submit",
            headers=headers,
            json={"selected_index": 1},
        )
        assert py_locked.status_code == 403

        py_beg = client.post(
            "/api/games/drills/programming-python/Beginner/submit",
            headers=headers,
            json={"selected_index": 1},
        )
        assert py_beg.status_code == 200
        assert py_beg.json()["passed"] is True

        py_int = client.post(
            "/api/games/drills/programming-python/Intermediate/submit",
            headers=headers,
            json={"selected_index": 1},
        )
        assert py_int.status_code == 200
        assert py_int.json()["passed"] is True

        # 10. Recommendations & Mastery Summary
        recs = client.get("/api/games/recommendations", headers=headers)
        assert recs.status_code == 200
        assert len(recs.json()["recommendations"]) >= 1

        mastery = client.get("/api/games/mastery-summary", headers=headers)
        assert mastery.status_code == 200
        mdata = mastery.json()
        assert len(mdata["game_learning_beginner"]) >= 2
        assert len(mdata["demonstrated_mastery_verified"]) >= 3

    # 11. Re-login in a fresh client session -> progress persists
    with httpx.Client(base_url="http://127.0.0.1:8002", timeout=60.0) as client2:
        login2 = client2.post("/api/auth/login", data={"username": email, "password": password})
        assert login2.status_code == 200
        headers2 = {"Authorization": f"Bearer {login2.json()['access_token']}"}
        cat2 = client2.get("/api/games/catalog", headers=headers2).json()
        assert cat2["stats"]["completed_games"] == 1
        assert cat2["stats"]["total_xp"] == d3["total_xp"] + 100 + 150
        assert cat2["stats"]["streak_days"] >= 1
