"""Profile schemas."""
from pydantic import BaseModel, Field, ConfigDict, HttpUrl
from typing import Optional, List, Dict, Any, Literal
from datetime import datetime
from enum import Enum


class SourceType(str, Enum):
    LINKEDIN = "linkedin"
    GITHUB = "github"
    RESUME = "resume"
    STUDENT = "student"


class VerificationStatus(str, Enum):
    PENDING = "pending"
    VERIFIED = "verified"
    CONFLICT = "conflict"
    REJECTED = "rejected"


class ConfidenceLevel(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class ProfileSection(str, Enum):
    PERSONAL = "personal"
    ACADEMIC = "academic"
    TECHNICAL_SKILLS = "technical_skills"
    PROJECTS = "projects"
    EXPERIENCE = "experience"
    CERTIFICATIONS = "certifications"
    ACHIEVEMENTS = "achievements"
    CAREER_PREFERENCES = "career_preferences"
    ADDITIONAL = "additional"


class ProfileSourceInput(BaseModel):
    """Input source for profile generation."""
    source_type: SourceType
    source_url: Optional[HttpUrl] = None
    source_file_name: Optional[str] = None
    source_file_base64: Optional[str] = None  # For PDF uploads


class ProfileGenerateRequest(BaseModel):
    """Request to generate a student profile."""
    linkedin_url: Optional[HttpUrl] = Field(None, description="LinkedIn profile URL")
    linkedin_data: Optional[str] = Field(None, description="LinkedIn export data (JSON or CSV)")
    linkedin_file_base64: Optional[str] = Field(None, description="LinkedIn export file (JSON, CSV, or ZIP) as base64")
    linkedin_file_name: Optional[str] = Field(None, description="LinkedIn export file name")
    linkedin_access_token: Optional[str] = Field(None, description="Authorized LinkedIn OAuth 2.0 access token")
    github_username: Optional[str] = Field(None, description="GitHub username")
    github_url: Optional[HttpUrl] = Field(None, description="GitHub profile URL")
    github_token: Optional[str] = Field(None, description="Optional GitHub Personal Access Token")
    resume_file_base64: Optional[str] = Field(None, description="Resume PDF as base64")
    resume_file_name: Optional[str] = Field(None, description="Resume file name")


class ProfileGenerateResponse(BaseModel):
    """Response after initiating profile generation."""
    task_id: str
    profile_id: int
    message: str
    status: str = "started"


class AgentTaskStatus(BaseModel):
    """Status of an individual agent task."""
    agent_name: str
    status: Literal["pending", "running", "completed", "failed", "skipped"]
    progress: int = 0  # 0-100
    message: Optional[str] = None
    error: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class ProcessingStatusResponse(BaseModel):
    """Overall processing status."""
    task_id: str
    profile_id: int
    overall_status: Literal[
        "pending", "processing", "waiting_for_input", "waiting_for_conversation", "completed", "failed"
    ]
    overall_progress: int = 0
    current_step: Optional[str] = None
    agents: List[AgentTaskStatus] = []
    missing_fields_count: int = 0
    conflicting_fields_count: int = 0
    estimated_completion: Optional[datetime] = None


class ProfileFieldResponse(BaseModel):
    """Individual profile field with metadata."""
    field_name: str
    field_path: str
    value: Optional[Any] = None
    source_type: SourceType
    confidence: ConfidenceLevel
    verification_status: VerificationStatus
    conflict_details: Optional[str] = None
    student_confirmed: bool = False
    student_modified: bool = False
    student_value: Optional[Any] = None


class ProfileSectionData(BaseModel):
    """Data for a profile section."""
    section: ProfileSection
    fields: List[ProfileFieldResponse]
    completion_percentage: int


class ProfileResponse(BaseModel):
    """Complete profile response."""
    id: int
    student_id: int
    is_complete: bool
    is_approved: bool
    completion_percentage: int
    personal_info: Dict[str, Any] = {}
    academic_info: Dict[str, Any] = {}
    technical_skills: Dict[str, Any] = {}
    projects: List[Dict[str, Any]] = []
    experience: List[Dict[str, Any]] = []
    certifications: List[Dict[str, Any]] = []
    achievements: List[Any] = []
    career_preferences: Dict[str, Any] = {}
    additional_info: Dict[str, Any] = {}
    sections: List[ProfileSectionData] = []
    sources: List[Dict[str, Any]] = []
    created_at: datetime
    updated_at: datetime
    approved_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class ProfileUpdateRequest(BaseModel):
    """Request to update profile fields."""
    section: ProfileSection
    field_updates: Dict[str, Any]  # field_path -> new_value
    source_type: SourceType = SourceType.STUDENT


class ProfileApprovalRequest(BaseModel):
    """Request to approve/reject profile."""
    approve: bool
    rejected_fields: Optional[List[str]] = None  # field_paths to reject