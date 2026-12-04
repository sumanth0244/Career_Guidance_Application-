"""Tests for improved Resume PDF parsing, GitHub README enrichment, merging, and completion."""
import base64
import fitz
import pytest

from agents.resume_agent import ResumeAnalysisAgent
from agents.github_agent import GitHubResearchAgent
from agents.verification_agent import VerificationAgent
from api.profile import calculate_section_completions, calculate_completion
from models.profile import StudentProfile


SAMPLE_RESUME = """Aarav Sharma
aarav.sharma@canara.edu | +91 9876543210 | Mangalore, Karnataka
linkedin.com/in/aarav-sharma | github.com/octocat

SUMMARY
Aspiring Software Engineer and Full-Stack Developer passionate about scalable web apps.

EDUCATION
Canara Engineering College
Bachelor of Engineering in Computer Science and Engineering
Expected Jul 2028
CGPA: 8.9/10

TECHNICAL SKILLS
Programming Languages: JavaScript, Python, HTML, CSS, SQL
Frameworks: Node.js, Express.js, React, FastAPI
Databases: MongoDB, PostgreSQL
Tools: Git, Docker, Postman
Soft Skills: Leadership, Communication, Teamwork

PROJECTS
1. Smart Campus Portal - Centralized student portal for attendance and notes
Technologies: Node.js, Express.js, MongoDB, React
GitHub: https://github.com/octocat/Hello-World
Role: Backend Lead

2. AI Study Planner - Automated study scheduler using Python and FastAPI
Technologies: Python, FastAPI, PostgreSQL
GitHub: https://github.com/aarav/study-planner

EXPERIENCE
Software Engineering Intern at TechSpark
May 2026 - Jul 2026
- Built REST APIs with Node.js and Express.js

CERTIFICATIONS
AWS Cloud Practitioner - Amazon Web Services - 2026
Smart India Hackathon 2025 Participation

ACHIEVEMENTS
Winner, Regional Coding Challenge 2025

POSITIONS OF RESPONSIBILITY
Technical Coordinator, Coding Club

VOLUNTEER EXPERIENCE
Code Mentor at Rural Tech Initiative

EXTRACURRICULAR ACTIVITIES
Member, Open Source Community
"""


def _make_pdf_base64(text: str) -> str:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 50), text, fontsize=10)
    pdf_bytes = doc.tobytes()
    doc.close()
    return base64.b64encode(pdf_bytes).decode("utf-8")


@pytest.mark.asyncio
async def test_resume_pdf_extraction_and_field_mapping():
    agent = ResumeAnalysisAgent()
    pdf_b64 = _make_pdf_base64(SAMPLE_RESUME)
    res = await agent.execute({"resume_file_base64": pdf_b64, "resume_file_name": "aarav_resume.pdf"})

    assert res["personal_info"]["name"] == "Aarav Sharma"
    assert res["personal_info"]["email"] == "aarav.sharma@canara.edu"
    assert "9876543210" in res["personal_info"]["phone"]
    assert res["personal_info"]["location"] == "Mangalore, Karnataka"
    assert res["personal_info"]["about"]

    assert len(res["education"]) == 1
    edu = res["education"][0]
    assert edu["institution"] == "Canara Engineering College"
    assert edu["degree"] == "Bachelor of Engineering"
    assert edu["field_of_study"] == "Computer Science and Engineering"
    assert "2028" in edu["end_date"]
    assert res["cgpa"] == 8.9

    tech = res["technical_skills"]
    assert "JavaScript" in tech["programming_languages"]
    assert "HTML" in tech["programming_languages"]
    assert "CSS" in tech["programming_languages"]
    assert "Node.js" in tech["frameworks"]
    assert "Express.js" in tech["frameworks"]
    assert "MongoDB" in tech["databases"]
    assert "Leadership" in res["soft_skills"]

    assert len(res["projects"]) == 2
    assert res["projects"][0]["title"] == "Smart Campus Portal"
    assert res["projects"][1]["title"] == "AI Study Planner"

    # Hackathon participation without certificate must be in achievements, not certifications
    assert any("Smart India Hackathon" in a for a in res["achievements"])
    assert all("Hackathon" not in c["name"] for c in res["certifications"])
    assert len(res["certifications"]) == 1
    assert len(res["internships"]) == 1
    assert len(res["positions_of_responsibility"]) == 1
    assert len(res["volunteer_experience"]) == 1
    assert len(res["extracurricular_activities"]) == 1


@pytest.mark.asyncio
async def test_real_github_and_verification_merge_without_duplicates():
    resume_agent = ResumeAnalysisAgent()
    pdf_b64 = _make_pdf_base64(SAMPLE_RESUME)
    resume_res = await resume_agent.execute({"resume_file_base64": pdf_b64, "resume_file_name": "aarav_resume.pdf"})

    gh_agent = GitHubResearchAgent()
    try:
        gh_res = await gh_agent.execute({"github_username": "octocat"})
    finally:
        await gh_agent.close()

    assert gh_res["username"].lower() == "octocat"
    assert gh_res["public_repos"] > 0

    ver_agent = VerificationAgent()
    ver_res = await ver_agent.execute({
        "resume_result": resume_res,
        "github_result": gh_res,
        "existing_confirmed": {"personal_info.phone": "+91 9999999999"},
    })
    merged = ver_res["merged_profile"]

    # Student-confirmed phone must not be overwritten
    assert merged["personal_info"]["phone"] == "+91 9999999999"
    assert merged["academic_info"]["college"] == "Canara Engineering College"
    assert merged["academic_info"]["degree"] == "Bachelor of Engineering"
    assert merged["academic_info"]["branch"] == "Computer Science and Engineering"
    assert merged["academic_info"]["graduation_year"] == "2028"

    # Hello-World URL from resume + GitHub must not create duplicate URLs
    urls = [p.get("github_url", "").lower().rstrip("/") for p in merged["projects"] if p.get("github_url")]
    assert len(urls) == len(set(urls))


def test_meaningful_completion_calculation():
    # Profile with only 1 incomplete project must NOT be 100% in projects
    p = StudentProfile(
        student_id=1,
        personal_info={"name": "Aarav"},
        academic_info={},
        technical_skills={},
        projects=[{"title": "Only Title"}],
        experience=[],
        certifications=[],
        achievements=[],
        career_preferences={},
        additional_info={},
    )
    secs = calculate_section_completions(p)
    assert secs["personal"] == 20
    assert secs["projects"] == 35
    assert secs["academic"] == 0
    assert calculate_completion(p) < 20
