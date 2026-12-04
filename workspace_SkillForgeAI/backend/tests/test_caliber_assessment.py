"""E2E tests for Caliber Domain Assessment, scoring, persistence, and AI Assessment Agent endpoints."""
import uuid
import httpx


def test_caliber_domain_tests_and_persistence():
    email = f"assess_e2e_{uuid.uuid4().hex[:8]}@example.edu"
    password = "StrongPassword123!"

    with httpx.Client(base_url="http://127.0.0.1:8002", timeout=60.0) as client:
        reg = client.post(
            "/api/auth/register",
            json={"email": email, "password": password, "full_name": "Meera Iyer"},
        )
        assert reg.status_code in (200, 201), reg.text
        login = client.post("/api/auth/login", data={"username": email, "password": password})
        assert login.status_code == 200
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        # 1. All 10 domains present
        dom_res = client.get("/api/assessment/domains", headers=headers)
        assert dom_res.status_code == 200
        domains = dom_res.json()["domains"]
        assert len(domains) == 10

        # 2. Start balanced domain test for 'frontend' (no roadmaps)
        start_res = client.post(
            "/api/assessment/domains/frontend/start",
            headers=headers,
            json={"scope": "balanced", "feedback_mode": "exam", "timed": True},
        )
        assert start_res.status_code == 200
        test_data = start_res.json()
        assert test_data["domainId"] == "frontend"
        assert test_data["totalQuestions"] > 0
        # Exam mode must not expose correctIndex before submission
        assert "correctIndex" not in test_data["questions"][0]

        # 3. Submit answers
        q_ids = [q["id"] for q in test_data["questions"]]
        answers = {qid: 0 for qid in q_ids}
        sub_res = client.post(
            "/api/assessment/domains/frontend/submit",
            headers=headers,
            json={
                "scope": "balanced",
                "feedback_mode": "exam",
                "timed": True,
                "duration_seconds": 95,
                "question_ids": q_ids,
                "answers": answers,
            },
        )
        assert sub_res.status_code == 200, sub_res.text
        result = sub_res.json()
        assert result["totalQuestions"] == len(q_ids)
        assert "scorePct" in result
        assert "difficultyBreakdown" in result
        assert len(result["skillBreakdown"]) > 0
        assert len(result["answerReview"]) == len(q_ids)

        # 4. Persistence across fresh login
        login2 = client.post("/api/auth/login", data={"username": email, "password": password})
        headers2 = {"Authorization": f"Bearer {login2.json()['access_token']}"}
        hist_res = client.get("/api/assessment/domains/history", headers=headers2)
        assert hist_res.status_code == 200
        attempts = hist_res.json()["attempts"]
        assert len(attempts) == 1
        assert attempts[0]["domainId"] == "frontend"
        assert attempts[0]["scorePct"] == result["scorePct"]

        # 5. AI Assessment history endpoint accessible
        ai_hist = client.get("/api/assessment/agent/history", headers=headers2)
        assert ai_hist.status_code == 200
        assert "reports" in ai_hist.json()
