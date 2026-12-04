"""End-to-end tests for AI Profile Refresh, AI Resume Builder, and Targeted Resume Updater (Tests A-D)."""
import base64
import io
import os
import sys
import uuid
import fitz
from docx import Document
import httpx


def _make_pdf_bytes(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    y = 50
    for line in text.splitlines():
        page.insert_text((50, y), line, fontsize=11)
        y += 16
    buf = doc.tobytes()
    doc.close()
    return buf


def _make_docx_bytes(lines: list[str]) -> bytes:
    doc = Document()
    for line in lines:
        doc.add_paragraph(line)
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


def test_profile_refresh_resume_builder_and_targeted_updates():
    sample_resume_text = (
        "Aarav Sharma\n"
        "aarav.sharma@example.edu | +91-9876543210 | Bengaluru, India\n"
        "Summary: Computer Science undergraduate building web applications.\n"
        "Education: B.E. in Computer Science and Engineering, Canara Engineering College, 2027, CGPA 8.7\n"
        "Skills: Python, JavaScript, React, Node.js, FastAPI, PostgreSQL, Git\n"
        "Projects:\n"
        "Campus Connect - Built a student portal using React, Node.js, and PostgreSQL.\n"
        "Certifications: AWS Cloud Practitioner - Amazon Web Services\n"
        "Achievements: Smart India Hackathon Finalist 2025\n"
    )
    pdf_b64 = base64.b64encode(_make_pdf_bytes(sample_resume_text)).decode("utf-8")
    docx_b64 = base64.b64encode(
        _make_docx_bytes([
            "Aarav Sharma",
            "aarav.sharma@example.edu | Bengaluru",
            "Summary: Final year engineering student seeking software roles.",
            "Skills: Python, JavaScript, React, Git",
            "Projects: Campus Connect - Student portal with React and Node.js",
        ])
    ).decode("utf-8")

    email = f"resume_e2e_{uuid.uuid4().hex[:8]}@example.edu"

    with httpx.Client(base_url="http://127.0.0.1:8002", timeout=60.0) as client:
        # 1. Register & login student
        reg = client.post(
            "/api/auth/register",
            json={
                "email": email,
                "password": "StrongPassword123!",
                "full_name": "Aarav Sharma",
            },
        )
        assert reg.status_code in (200, 201), reg.text
        login = client.post(
            "/api/auth/login",
            data={"username": email, "password": "StrongPassword123!"},
        )
        assert login.status_code == 200, login.text
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # 2. Generate initial profile with stored resume PDF + GitHub + LinkedIn URL
        gen = client.post(
            "/api/profile/generate",
            headers=headers,
            json={
                "github_url": "https://github.com/octocat",
                "linkedin_url": "https://www.linkedin.com/in/aarav-sharma-test",
                "resume_file_base64": pdf_b64,
                "resume_file_name": "aarav_resume.pdf",
            },
        )
        assert gen.status_code == 200, gen.text
        profile_id = gen.json()["profile_id"]

        # Wait for extraction task to finish by polling profile endpoint
        import time

        for _ in range(30):
            prof = client.get(f"/api/profile/{profile_id}", headers=headers)
            if prof.status_code == 200 and prof.json().get("personal_info", {}).get("name"):
                break
            time.sleep(0.5)

        # Confirm a student-edited headline so Refresh must preserve it
        upd_prof = client.put(
            f"/api/profile/{profile_id}",
            headers=headers,
            json={
                "section": "personal",
                "field_updates": {"headline": "Student-Confirmed Backend & AI Builder"},
            },
        )
        assert upd_prof.status_code == 200, upd_prof.text

        upd_acad = client.put(
            f"/api/profile/{profile_id}",
            headers=headers,
            json={
                "section": "academic",
                "field_updates": {
                    "college": "Canara Engineering College",
                    "degree": "Bachelor of Engineering",
                    "branch": "Computer Science and Engineering",
                    "graduation_year": "2027",
                    "cgpa": "8.7",
                },
            },
        )
        assert upd_acad.status_code == 200, upd_acad.text

        # Approve profile
        appr = client.post(
            f"/api/profile/{profile_id}/approve",
            headers=headers,
            json={"approve": True},
        )
        assert appr.status_code == 200, appr.text

        # ------------------------------------------------------------------
        # TEST A: AI Student Profile Refresh (reuses stored resume, preserves confirmed fields)
        # ------------------------------------------------------------------
        sync_res = client.post(f"/api/profile/{profile_id}/sync", headers=headers, json={})
        assert sync_res.status_code == 200, sync_res.text
        sync_data = sync_res.json()
        assert sync_data.get("last_synced_at"), sync_data
        assert sync_data["source_sync_status"]["resume"]["reused_stored"] is True
        assert sync_data["source_sync_status"]["linkedin"]["status"] == "reconnect_required"

        prof_after_sync = client.get(f"/api/profile/{profile_id}", headers=headers).json()
        assert (
            prof_after_sync["personal_info"]["headline"]
            == "Student-Confirmed Backend & AI Builder"
        )

        # ------------------------------------------------------------------
        # TEST B: 1) General Fresher Resume + 2) Software Developer Resume + Edit + Enhance + Analyze + PDF/DOCX
        # ------------------------------------------------------------------
        tpl_res = client.get("/api/resumes/templates", headers=headers)
        assert tpl_res.status_code == 200
        assert len(tpl_res.json()["templates"]) == 5

        fresher_res = client.post(
            "/api/resumes/generate",
            headers=headers,
            json={
                "template_id": "fresher",
                "resume_type": "General Profile Resume",
                "title": "Aarav General Fresher",
            },
        )
        assert fresher_res.status_code == 200, fresher_res.text
        v_fresher = fresher_res.json()
        assert v_fresher["content_json"]["section_order"][:4] == ["summary", "education", "skills", "projects"]

        gen_res = client.post(
            "/api/resumes/generate",
            headers=headers,
            json={
                "template_id": "technical_swe",
                "resume_type": "Software Engineering",
                "career_goal": "Software Developer",
                "title": "Aarav SWE v1",
            },
        )
        assert gen_res.status_code == 200, gen_res.text
        v1 = gen_res.json()
        assert v1["version_number"] == 2
        assert v1["version_type"] == "generated"
        assert "Student-Confirmed Backend & AI Builder" in v1["content_json"]["header"]["headline"]

        # Enhance project descriptions
        enh_res = client.post(f"/api/resumes/versions/{v1['id']}/enhance-projects", headers=headers)
        assert enh_res.status_code == 200, enh_res.text
        if enh_res.json()["content_json"].get("projects"):
            assert enh_res.json()["content_json"]["projects"][0].get("bullets")

        # 12-point ATS Readiness Checklist + JD Match Analyzer
        an_res = client.post(f"/api/resumes/versions/{v1['id']}/analyze", headers=headers)
        assert an_res.status_code == 200, an_res.text
        an_data = an_res.json()
        assert len(an_data["readiness_checklist"]["criteria"]) == 12
        assert an_data["readiness_checklist"]["pdf_verification"]["pdf_valid"] is True
        assert an_data["readiness_checklist"]["pdf_verification"]["text_extractable"] is True
        assert "estimated_match_indicator" in an_data["jd_match"]
        assert "not a real employer ats score" in an_data["jd_match"]["disclaimer"].lower()

        # Edit v1 summary
        edit_content = dict(v1["content_json"])
        edit_content["summary"] = "Verified CS student skilled in Python, React, and FastAPI."
        edit_res = client.put(
            f"/api/resumes/versions/{v1['id']}",
            headers=headers,
            json={"title": "Aarav SWE v1 Edited", "content_json": edit_content},
        )
        assert edit_res.status_code == 200, edit_res.text
        assert edit_res.json()["title"] == "Aarav SWE v1 Edited"

        # Regenerate skills section
        regen_res = client.post(
            f"/api/resumes/versions/{v1['id']}/regenerate-section",
            headers=headers,
            json={"section": "skills"},
        )
        assert regen_res.status_code == 200, regen_res.text

        # Compare with SkillForge role
        cmp_res = client.post(
            f"/api/resumes/versions/{v1['id']}/compare-role",
            headers=headers,
            json={},
        )
        assert cmp_res.status_code == 200, cmp_res.text
        assert "readiness" in cmp_res.json()

        # Download PDF and verify ATS text extraction order, omitted empty Experience, and clickable links
        pdf_dl = client.get(f"/api/resumes/versions/{v1['id']}/download/pdf", headers=headers)
        assert pdf_dl.status_code == 200
        assert pdf_dl.content[:4] == b"%PDF"
        pdf_doc = fitz.open(stream=pdf_dl.content, filetype="pdf")
        extracted_pdf_text = "\n".join(p.get_text("text") for p in pdf_doc)
        pdf_links = [lnk for p in pdf_doc for lnk in p.get_links() if lnk.get("uri")]
        pdf_doc.close()
        assert "01. PROFESSIONAL SUMMARY" in extracted_pdf_text
        assert "02. EDUCATION" in extracted_pdf_text
        assert "03. TECHNICAL SKILLS" in extracted_pdf_text
        assert "05. INTERNSHIP / WORK EXPERIENCE" not in extracted_pdf_text  # empty section omitted
        assert "Not provided" not in extracted_pdf_text
        assert len(pdf_links) >= 1  # clickable GitHub/LinkedIn link present

        docx_dl = client.get(f"/api/resumes/versions/{v1['id']}/download/docx", headers=headers)
        assert docx_dl.status_code == 200
        assert docx_dl.content[:2] == b"PK"
        parsed_doc = Document(io.BytesIO(docx_dl.content))
        assert any("AARAV SHARMA" in p.text for p in parsed_doc.paragraphs)

        # ------------------------------------------------------------------
        # TEST C: Update Existing DOCX Resume for Full Stack Career Goal
        # ------------------------------------------------------------------
        upd_res = client.post(
            "/api/resumes/update-existing",
            headers=headers,
            json={
                "file_name": "old_resume.docx",
                "file_base64": docx_b64,
                "career_goal": "Full Stack Developer",
                "target_job_title": "Full Stack Engineer",
                "target_company": "Atlassian",
                "job_description": "Looking for React, Node.js, PostgreSQL, Docker, Kubernetes experience.",
                "preferred_industry": "SaaS",
                "template_id": "modern_professional",
            },
        )
        assert upd_res.status_code == 200, upd_res.text
        v2 = upd_res.json()["updated_version"]
        assert v2["version_number"] == 4  # v1=fresher, v2=SWE, v3=original_upload, v4=targeted_update
        assert v2["version_type"] == "targeted_update"
        cmp_json = v2["comparison_json"]
        assert "01. Professional Summary" in cmp_json["sections_changed"]
        # Kubernetes was in JD, not in student's profile -> must be flagged as missing, NOT fabricated
        assert any("kubernetes" in s.lower() for s in cmp_json["missing_skills"])

        # ------------------------------------------------------------------
        # TEST D: Multiple Career Goals & Preserved Version History
        # ------------------------------------------------------------------
        upd_res_2 = client.post(
            "/api/resumes/update-existing",
            headers=headers,
            json={
                "source_resume_version_id": v1["id"],
                "career_goal": "AI / Machine Learning Engineer",
                "target_job_title": "ML Intern",
                "job_description": "Python, FastAPI, PyTorch, Machine Learning",
                "template_id": "ats_minimal",
            },
        )
        assert upd_res_2.status_code == 200, upd_res_2.text
        v3 = upd_res_2.json()["updated_version"]
        assert v3["version_number"] == 5

        list_res = client.get("/api/resumes/versions", headers=headers)
        assert list_res.status_code == 200
        versions = list_res.json()["versions"]
        assert len(versions) == 5
        assert any(v["version_type"] == "original_upload" for v in versions)
        goals = {v["career_goal"] for v in versions}
        assert "Full Stack Developer" in goals
        assert "AI / Machine Learning Engineer" in goals
