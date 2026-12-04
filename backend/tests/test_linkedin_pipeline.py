"""Comprehensive tests for LinkedIn Research Agent and multi-agent profile pipeline."""
import base64
import io
import json
import zipfile
import pytest

from agents.linkedin_agent import LinkedInResearchAgent
from agents.verification_agent import VerificationAgent
from agents.conversation_agent import ConversationalAgent
from schemas.agent import LinkedInExtractionResult


def _build_sample_zip_base64() -> str:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            "Profile.csv",
            "First Name,Last Name,Headline,Summary,Geo Location,Address\n"
            "Jane,Smith,CS Grad Student,Building ML systems,Seattle WA,456 Pine St Seattle WA\n",
        )
        zf.writestr(
            "Email Addresses.csv",
            "Email Address,Primary\njane.smith@uni.edu,Yes\n",
        )
        zf.writestr(
            "PhoneNumbers.csv",
            "Number,Type\n+1-555-987-6543,Mobile\n",
        )
        zf.writestr(
            "Education.csv",
            "School Name,Degree Name,Field Of Study,Start Date,End Date,Grade,Activities\n"
            "University of Washington,MS,Computer Science,2023-09,2025-06,3.9/4.0,\"AI Club, Robotics\"\n",
        )
        zf.writestr(
            "Positions.csv",
            "Company Name,Title,Description,Started On,Finished On,Location\n"
            "CloudCo,Software Engineer Intern,Built FastAPI services,2024-06,2024-09,Seattle WA\n"
            "DataLabs,Data Engineer,Built ETL pipelines,2022-07,2023-08,Remote\n",
        )
        zf.writestr(
            "Skills.csv",
            "Name\nPython\nFastAPI\nLeadership\nCommunication\nSQL\n",
        )
        zf.writestr(
            "Certifications.csv",
            "Name,Authority,Started On,License Number\n"
            "AWS Solutions Architect,Amazon Web Services,2024-02,AWS-999\n",
        )
        zf.writestr(
            "Honors.csv",
            "Title\nBest Capstone Project 2024\n",
        )
        zf.writestr(
            "Volunteering.csv",
            "Organization,Role,Cause,Description,Started On,Finished On\n"
            "CodeForGood,Mentor,Education,Taught Python to high schoolers,2023-01,2024-01\n",
        )
        zf.writestr(
            "Projects.csv",
            "Title,Description,URL,Started On,Finished On\n"
            "ResumeParser,NLP resume extractor,https://github.com/jane/resumeparser,2024-01,2024-04\n",
        )
        zf.writestr(
            "Interests.csv",
            "Name\nMachine Learning\nDistributed Systems\n",
        )
    return base64.b64encode(buf.getvalue()).decode("utf-8")


@pytest.mark.asyncio
async def test_linkedin_json_full_extraction():
    payload = {
        "firstName": "Alex",
        "lastName": "Rivera",
        "emailAddress": "alex.rivera@edu.org",
        "phoneNumbers": [{"number": "+1-555-222-3333"}],
        "address": "123 College Ave, Austin, TX",
        "locationName": "Austin, TX",
        "headline": "Software Engineering Student",
        "about": "Full-stack developer",
        "education": [
            {
                "schoolName": "UT Austin",
                "degreeName": "B.S.",
                "fieldOfStudy": "Computer Science",
                "startDate": {"year": 2021, "month": 8},
                "endDate": {"year": 2025, "month": 5},
                "grade": "3.85",
            }
        ],
        "positions": [
            {
                "companyName": "Acme",
                "title": "Backend Developer",
                "startDate": {"year": 2024, "month": 1},
                "endDate": {"year": 2024, "month": 8},
            }
        ],
        "certifications": [{"name": "GCP Associate", "authority": "Google"}],
        "skills": [{"name": "Python"}, {"name": "Teamwork"}],
        "honors": [{"title": "Dean's List"}],
        "volunteering": [{"organization": "Girls Who Code", "role": "Tutor", "cause": "Education"}],
        "projects": [{"title": "CampusMap", "description": "Interactive map"}],
        "interests": [{"name": "Cloud Computing"}],
    }
    agent = LinkedInResearchAgent()
    res = LinkedInExtractionResult(**(await agent.execute({"linkedin_data": json.dumps(payload)})))

    assert res.full_name == "Alex Rivera"
    assert res.email == "alex.rivera@edu.org"
    assert res.phone == "+1-555-222-3333"
    assert res.address == "123 College Ave, Austin, TX"
    assert res.location == "Austin, TX"
    assert len(res.education) == 1
    assert len(res.work_experience) == 1
    assert len(res.certifications) == 1
    assert "Python" in res.technical_skills
    assert "Teamwork" in res.soft_skills
    assert "Dean's List" in res.achievements
    assert len(res.volunteer_experience) == 1
    assert len(res.projects) == 1
    assert "Cloud Computing" in res.professional_interests
    assert res.field_metadata["email"]["extraction_status"] == "extracted"
    assert res.field_metadata["email"]["source"] == "linkedin_export_json"


@pytest.mark.asyncio
async def test_linkedin_csv_extraction():
    csv_text = (
        "First Name,Last Name,Email,Phone,Location,Headline,Summary,Skills\n"
        "Sam,Patel,sam@uni.edu,+1-555-000-1111,Boston MA,CS Junior,AI enthusiast,\"Python, Leadership\"\n"
    )
    b64 = base64.b64encode(csv_text.encode("utf-8")).decode("utf-8")
    agent = LinkedInResearchAgent()
    res = LinkedInExtractionResult(**(await agent.execute({
        "linkedin_file_base64": b64,
        "linkedin_file_name": "Profile.csv",
    })))

    assert res.full_name == "Sam Patel"
    assert res.email == "sam@uni.edu"
    assert res.phone == "+1-555-000-1111"
    assert res.location == "Boston MA"
    assert "Python" in res.technical_skills
    assert "Leadership" in res.soft_skills
    assert res.extraction_source == "linkedin_export_csv:Profile.csv"


@pytest.mark.asyncio
async def test_linkedin_zip_extraction():
    agent = LinkedInResearchAgent()
    res = LinkedInExtractionResult(**(await agent.execute({
        "linkedin_file_base64": _build_sample_zip_base64(),
        "linkedin_file_name": "Basic_LinkedInDataExport.zip",
    })))

    assert res.full_name == "Jane Smith"
    assert res.email == "jane.smith@uni.edu"
    assert res.phone == "+1-555-987-6543"
    assert res.address == "456 Pine St Seattle WA"
    assert res.location == "Seattle WA"
    assert len(res.education) == 1
    assert len(res.internships) == 1
    assert len(res.work_experience) == 1
    assert len(res.certifications) == 1
    assert "Best Capstone Project 2024" in res.achievements
    assert len(res.volunteer_experience) == 1
    assert len(res.projects) == 1
    assert "Machine Learning" in res.professional_interests
    assert "Python" in res.technical_skills
    assert "Leadership" in res.soft_skills


@pytest.mark.asyncio
async def test_linkedin_url_only_does_not_fabricate_data():
    agent = LinkedInResearchAgent()
    res = LinkedInExtractionResult(**(await agent.execute({
        "linkedin_url": "https://www.linkedin.com/in/real-student"
    })))

    assert res.extraction_status == "requires_authorization_or_export"
    assert res.extraction_source == "linkedin_url_only"
    assert res.status_message and "OAuth" in res.status_message
    assert res.full_name is None
    assert res.email is None
    assert res.phone is None
    assert res.education == []
    assert res.work_experience == []
    assert res.achievements == []


@pytest.mark.asyncio
async def test_missing_fields_and_end_to_end_pipeline():
    # JSON export missing phone, email, achievements, and incomplete education (no end_date)
    incomplete_json = {
        "firstName": "Priya",
        "lastName": "Nair",
        "headline": "Undergraduate Researcher",
        "education": [{"schoolName": "IIT Madras", "degreeName": "B.Tech"}],
        "skills": [{"name": "Python"}],
    }

    li_agent = LinkedInResearchAgent()
    li_result = await li_agent.execute({"linkedin_data": json.dumps(incomplete_json)})

    ver_agent = VerificationAgent()
    ver_result = await ver_agent.execute({"linkedin_result": li_result})

    merged = ver_result["merged_profile"]
    assert merged["personal_info"]["name"] == "Priya Nair"
    assert "phone" not in merged["personal_info"]
    assert "email" not in merged["personal_info"]
    assert merged["achievements"] == []

    question_fields = {q["field"]: q for q in ver_result["questions_for_student"]}
    # Already-extracted name must NOT be asked
    assert "personal_info.name" not in question_fields
    # Missing phone and email MUST be asked with source-aware prompt
    assert "personal_info.phone" in question_fields
    assert "could not find your phone number" in question_fields["personal_info.phone"]["question"].lower()
    assert "personal_info.email" in question_fields

    # ConversationalAgent processes student's answer for missing phone number
    conv_agent = ConversationalAgent()
    phone_q = question_fields["personal_info.phone"]
    pending = [q for q in ver_result["questions_for_student"] if q["field"] != "personal_info.phone"]
    conv_res = await conv_agent.execute({
        "student_message": "+91-9876543210",
        "profile_data": merged,
        "pending_questions": pending,
        "current_question": phone_q,
        "turn_count": 1,
    })

    final_profile = conv_res["updated_profile"]
    assert final_profile["personal_info"]["phone"] == "+91-9876543210"
    assert final_profile["personal_info"]["_meta_phone"]["source"] == "student"
