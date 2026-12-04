"""Tests for the multi-agent system."""
import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
import json

from agents.linkedin_agent import LinkedInResearchAgent
from agents.github_agent import GitHubResearchAgent
from agents.resume_agent import ResumeAnalysisAgent
from agents.verification_agent import VerificationAgent
from agents.conversation_agent import ConversationalAgent
from agents.planner_agent import PlannerAgent
from agents.supervisor_agent import SupervisorAgent
from schemas.agent import LinkedInExtractionResult, GitHubExtractionResult, ResumeExtractionResult


@pytest.fixture
def sample_linkedin_data():
    return {
        "firstName": "John",
        "lastName": "Doe",
        "headline": "Computer Science Student",
        "about": "Passionate about AI and web development",
        "locationName": "San Francisco, CA",
        "education": [{
            "schoolName": "Stanford University",
            "degreeName": "Bachelor of Science",
            "fieldOfStudy": "Computer Science",
            "startDate": {"year": 2021, "month": 9},
            "endDate": {"year": 2025, "month": 6},
            "grade": "3.8/4.0",
            "activities": ["AI Club", "Hackathon Team"]
        }],
        "positions": [{
            "companyName": "Tech Corp",
            "title": "Software Engineering Intern",
            "description": "Built APIs with Python",
            "startDate": {"year": 2024, "month": 1},
            "endDate": {"year": 2024, "month": 6},
            "locationName": "Remote"
        }],
        "certifications": [{
            "name": "AWS Cloud Practitioner",
            "authority": "Amazon Web Services",
            "startDate": {"year": 2024, "month": 3},
            "licenseNumber": "AWS123"
        }],
        "skills": [{"name": "Python"}, {"name": "React"}, {"name": "FastAPI"}],
        "honors": [{"title": "Dean's List"}],
        "interests": [{"name": "Artificial Intelligence"}]
    }


@pytest.fixture
def sample_resume_text():
    return """
    JOHN DOE
    john.doe@email.com | (555) 123-4567 | San Francisco, CA
    linkedin.com/in/johndoe | github.com/johndoe

    EDUCATION
    Stanford University
    Bachelor of Science in Computer Science
    September 2021 - June 2025
    CGPA: 3.8/4.0

    TECHNICAL SKILLS
    Programming Languages: Python, JavaScript, TypeScript, Java
    Frameworks: React, FastAPI, Django, Spring Boot
    Tools: Git, Docker, Kubernetes, VS Code
    Databases: PostgreSQL, MongoDB, Redis
    Cloud: AWS, GCP

    PROJECTS
    AI Chatbot - Built a conversational AI using Python and OpenAI API
    Technologies: Python, FastAPI, React, PostgreSQL
    GitHub: github.com/johndoe/ai-chatbot

    E-commerce Platform - Full-stack e-commerce site
    Technologies: React, Node.js, MongoDB
    GitHub: github.com/johndoe/ecommerce

    EXPERIENCE
    Software Engineering Intern at Tech Corp
    January 2024 - June 2024
    - Built REST APIs using Python and FastAPI
    - Implemented authentication and authorization
    - Wrote unit tests with pytest

    CERTIFICATIONS
    AWS Cloud Practitioner - Amazon Web Services - March 2024

    ACHIEVEMENTS
    Dean's List 2023
    Hackathon Winner 2024

    POSITIONS OF RESPONSIBILITY
    President, AI Club
    Team Lead, Hackathon Team

    EXTRACURRICULAR ACTIVITIES
    Volunteer Coding Instructor
    Member, ACM Student Chapter
    """


class TestLinkedInResearchAgent:
    @pytest.mark.asyncio
    async def test_parse_linkedin_export(self, sample_linkedin_data):
        agent = LinkedInResearchAgent(config={"use_mock": True})
        result = await agent._parse_linkedin_export(json.dumps(sample_linkedin_data))

        assert isinstance(result, LinkedInExtractionResult)
        assert result.full_name == "John Doe"
        assert result.headline == "Computer Science Student"
        assert result.about == "Passionate about AI and web development"
        assert len(result.education) == 1
        assert result.education[0]["institution"] == "Stanford University"
        assert len(result.work_experience) == 1
        assert len(result.certifications) == 1
        assert "Python" in result.skills
        assert "Dean's List" in result.achievements
        assert "Artificial Intelligence" in result.professional_interests


class TestGitHubResearchAgent:
    @pytest.mark.asyncio
    async def test_extract_technologies(self):
        agent = GitHubResearchAgent()

        repo = {
            "name": "test-repo",
            "description": "A React and FastAPI project with PostgreSQL",
            "topics": ["react", "fastapi", "postgresql", "docker"],
            "language": "Python"
        }

        techs = agent._extract_technologies(repo)
        assert "react" in techs
        assert "fastapi" in techs
        assert "postgresql" in techs
        assert "docker" in techs
        assert "python" in techs


class TestResumeAnalysisAgent:
    @pytest.mark.asyncio
    async def test_extract_personal_info(self, sample_resume_text):
        agent = ResumeAnalysisAgent()
        sections = agent._identify_sections(sample_resume_text)
        info = agent._extract_personal_info(sample_resume_text, sections)

        assert info.get("email") == "john.doe@email.com"
        assert "555" in info.get("phone", "")
        assert info.get("location") == "San Francisco, CA"
        assert info.get("name") == "JOHN DOE"

    @pytest.mark.asyncio
    async def test_extract_cgpa(self, sample_resume_text):
        agent = ResumeAnalysisAgent()
        sections = agent._identify_sections(sample_resume_text)
        cgpa = agent._extract_cgpa(sample_resume_text, sections)

        # Should find 3.8 from the text
        assert cgpa is not None
        assert cgpa == 9.5  # 3.8 * 2.5 (converted from 4.0 scale)

    @pytest.mark.asyncio
    async def test_extract_skills(self, sample_resume_text):
        agent = ResumeAnalysisAgent()
        sections = agent._identify_sections(sample_resume_text)
        skills = agent._extract_technical_skills(sample_resume_text, sections)

        assert "Python" in skills.get("programming_languages", [])
        assert "JavaScript" in skills.get("programming_languages", [])
        assert "React" in skills.get("frameworks", [])
        assert "FastAPI" in skills.get("frameworks", [])
        assert "Docker" in skills.get("tools", [])
        assert "PostgreSQL" in skills.get("databases", [])
        assert "AWS" in skills.get("cloud", [])


class TestVerificationAgent:
    @pytest.mark.asyncio
    async def test_merge_profiles(self):
        agent = VerificationAgent()

        linkedin = LinkedInExtractionResult(
            full_name="John Doe",
            headline="Student",
            education=[{"institution": "Stanford", "degree": "BS CS", "field_of_study": "Computer Science"}],
            skills=["Python", "React"]
        )

        github = GitHubExtractionResult(
            username="johndoe",
            repositories=[{"name": "project1", "description": "A project", "technologies": ["Python", "Docker"]}],
            technologies=["Python", "Docker", "Kubernetes"]
        )

        resume = ResumeExtractionResult(
            personal_info={"email": "john@email.com", "phone": "555-1234"},
            education=[{"institution": "Stanford University", "degree": "Bachelor of Science", "field_of_study": "Computer Science"}],
            cgpa=3.8,
            technical_skills={"programming_languages": ["Python", "JavaScript"]},
            programming_languages=["Python", "JavaScript"],
            projects=[{"title": "Project 1", "description": "Desc", "technologies": ["Python", "React"]}]
        )

        merged = agent._merge_profiles(linkedin, github, resume)

        assert merged["personal_info"]["name"] == "John Doe"
        assert merged["personal_info"]["email"] == "john@email.com"
        assert len(merged["academic_info"]["education"]) == 1  # Should deduplicate
        assert "Python" in merged["technical_skills"].get("programming_languages", [])
        assert len(merged["projects"]) >= 1


class TestConversationalAgent:
    @pytest.mark.asyncio
    async def test_validate_answer(self):
        agent = ConversationalAgent()

        # Test email validation
        value, error = agent._validate_answer("test@email.com", {"type": "email"}, "missing_essential")
        assert value == "test@email.com"
        assert error is None

        value, error = agent._validate_answer("invalid-email", {"type": "email"}, "missing_essential")
        assert value is None
        assert "valid email" in error

        # Test year validation
        value, error = agent._validate_answer("2025", {"type": "year", "min": 2020, "max": 2030}, "missing_essential")
        assert value == 2025
        assert error is None

        value, error = agent._validate_answer("2010", {"type": "year", "min": 2020, "max": 2030}, "missing_essential")
        assert value is None
        assert "between 2020 and 2030" in error

        # Test list validation
        value, error = agent._validate_answer("Python, JavaScript, Java", {"type": "list", "min_items": 1}, "missing_essential")
        assert value == ["Python", "JavaScript", "Java"]
        assert error is None

    @pytest.mark.asyncio
    async def test_update_profile(self):
        agent = ConversationalAgent()

        profile = {
            "personal_info": {},
            "academic_info": {}
        }

        updated = agent._update_profile(profile, "personal_info.name", "John Doe", "student")

        assert updated["personal_info"]["name"] == "John Doe"
        assert updated["personal_info"]["_meta_name"]["source"] == "student"
        assert updated["personal_info"]["_meta_name"]["verification_status"] == "verified"


class TestPlannerAgent:
    @pytest.mark.asyncio
    async def test_plan_extraction_tasks(self):
        agent = PlannerAgent()

        sources = {
            "linkedin_url": "https://linkedin.com/in/johndoe",
            "github_username": "johndoe",
            "resume_file_base64": "base64data"
        }

        tasks = agent._plan_extraction_tasks(sources)

        assert len(tasks) == 3
        task_types = [t["type"] for t in tasks]
        assert "linkedin_extraction" in task_types
        assert "github_extraction" in task_types
        assert "resume_extraction" in task_types

    @pytest.mark.asyncio
    async def test_resolve_dependencies(self):
        agent = PlannerAgent()

        tasks = [
            {"task_id": "a", "depends_on": [], "priority": 1},
            {"task_id": "b", "depends_on": ["a"], "priority": 2},
            {"task_id": "c", "depends_on": ["b"], "priority": 3},
        ]

        order = agent._resolve_dependencies(tasks)
        assert [t["task_id"] for t in order] == ["a", "b", "c"]


class TestSupervisorAgent:
    @pytest.mark.asyncio
    async def test_get_current_phase(self):
        agent = SupervisorAgent()

        # No results yet
        assert agent._get_current_phase() == "planning"

        agent.task_results["planner"] = {}
        assert agent._get_current_phase() == "planning"

        agent.task_results["linkedin_1"] = {}
        assert agent._get_current_phase() == "extraction"

        agent.task_results["verification"] = {}
        assert agent._get_current_phase() == "verification"

        agent.task_results["conversation_init"] = {}
        assert agent._get_current_phase() == "conversation_init"

        agent.task_results["conversation"] = {}
        assert agent._get_current_phase() == "conversation"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])