"""Agent schemas for inter-agent communication."""
from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, List, Dict, Any, Literal
from datetime import datetime
from enum import Enum


class AgentType(str, Enum):
    SUPERVISOR = "supervisor"
    PLANNER = "planner"
    LINKEDIN_RESEARCH = "linkedin_research"
    GITHUB_RESEARCH = "github_research"
    RESUME_ANALYSIS = "resume_analysis"
    VERIFICATION = "verification"
    CONVERSATIONAL = "conversational"


class AgentTaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class AgentMessage(BaseModel):
    """Message between agents."""
    from_agent: AgentType
    to_agent: AgentType
    task_id: str
    action: str
    payload: Dict[str, Any] = {}
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class LinkedInExtractionResult(BaseModel):
    """Result from LinkedIn research agent."""
    full_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    headline: Optional[str] = None
    about: Optional[str] = None
    education: List[Dict[str, Any]] = []
    work_experience: List[Dict[str, Any]] = []
    internships: List[Dict[str, Any]] = []
    certifications: List[Dict[str, Any]] = []
    skills: List[str] = []
    technical_skills: List[str] = []
    soft_skills: List[str] = []
    achievements: List[str] = []
    volunteer_experience: List[Dict[str, Any]] = []
    projects: List[Dict[str, Any]] = []
    professional_interests: List[str] = []
    location: Optional[str] = None
    extraction_source: Optional[str] = None
    extraction_status: str = "completed"
    status_message: Optional[str] = None
    extraction_confidence: Dict[str, float] = {}
    field_metadata: Dict[str, Dict[str, Any]] = {}


class GitHubExtractionResult(BaseModel):
    """Result from GitHub research agent."""
    username: Optional[str] = None
    public_repos: int = 0
    repositories: List[Dict[str, Any]] = []
    languages: Dict[str, int] = {}
    technologies: List[str] = []
    commit_activity: Dict[str, Any] = {}
    open_source_contributions: List[Dict[str, Any]] = []
    extraction_confidence: Dict[str, float] = {}


class ResumeExtractionResult(BaseModel):
    """Result from Resume analysis agent."""
    personal_info: Dict[str, Any] = {}
    education: List[Dict[str, Any]] = []
    cgpa: Optional[float] = None
    technical_skills: Dict[str, List[str]] = {}
    soft_skills: List[str] = []
    programming_languages: List[str] = []
    projects: List[Dict[str, Any]] = []
    internships: List[Dict[str, Any]] = []
    work_experience: List[Dict[str, Any]] = []
    certifications: List[Dict[str, Any]] = []
    achievements: List[str] = []
    positions_of_responsibility: List[str] = []
    volunteer_experience: List[Dict[str, Any]] = []
    extracurricular_activities: List[str] = []
    career_preferences: Dict[str, Any] = {}
    extraction_confidence: Dict[str, float] = {}


class VerificationResult(BaseModel):
    """Result from Verification agent."""
    merged_profile: Dict[str, Any] = {}
    missing_fields: List[Dict[str, Any]] = []
    conflicting_fields: List[Dict[str, Any]] = []
    unverified_fields: List[Dict[str, Any]] = []
    field_sources: Dict[str, List[str]] = {}
    field_confidence: Dict[str, str] = {}
    field_metadata: Dict[str, Dict[str, Any]] = {}
    questions_for_student: List[Dict[str, Any]] = []


class ConversationTurn(BaseModel):
    """Single turn in conversation."""
    question: str
    field_addressed: str
    expected_type: str
    validation_rules: Optional[Dict[str, Any]] = None
    is_essential: bool = True
    context: Optional[str] = None


class ConversationResult(BaseModel):
    """Result from Conversational agent."""
    next_question: Optional[ConversationTurn] = None
    is_complete: bool = False
    updated_profile: Dict[str, Any] = {}
    progress_percentage: int = 0
    missing_remaining: int = 0