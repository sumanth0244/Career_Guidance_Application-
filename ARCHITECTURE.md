# Architecture Documentation

## System Overview

The AI Student Intelligence Agent is a multi-agent system for automated student profile generation. It analyzes LinkedIn, GitHub, and resume data to create comprehensive, verified student profiles.

## Agent Architecture

### 1. Supervisor Agent (`supervisor_agent.py`)
- Central coordinator for all agents
- Manages workflow state and execution
- Handles task routing and error recovery
- Provides real-time status monitoring

### 2. Planner Agent (`planner_agent.py`)
- Breaks profile generation into discrete tasks
- Assigns tasks to specialist agents based on available sources
- Manages task dependencies and execution order
- Estimates workflow duration

### 3. LinkedIn Research Agent (`linkedin_agent.py`)
- Processes user-provided LinkedIn exports (JSON)
- Extracts: name, headline, about, education, experience, skills, certifications
- Returns structured data with confidence scores
- Does NOT scrape - only processes authorized data

### 4. GitHub Research Agent (`github_agent.py`)
- Uses GitHub REST API with optional PAT authentication
- Analyzes repositories for technologies, languages, commit patterns
- Extracts open-source contributions and project details
- Handles rate limiting and private repo access

### 5. Resume Analysis Agent (`resume_agent.py`)
- Uses PyMuPDF and pdfplumber for robust PDF text extraction
- Parses sections: personal info, education, skills, projects, experience
- Extracts CGPA, certifications, achievements, positions
- Handles various resume formats

### 6. Verification Agent (`verification_agent.py`)
- Merges data from all three sources
- Deduplicates information (same college, degree, etc.)
- Detects conflicts (different CGPA, graduation year, etc.)
- Identifies missing essential and optional fields
- Generates dynamic questions for conversational agent
- Maintains source attribution for every field

### 7. Conversational Agent (`conversation_agent.py`)
- Natural language interaction with students
- Asks one question at a time based on actual missing data
- Validates answers (email, phone, year, CGPA, lists)
- Updates profile in real-time with student-provided data
- Supports skipping optional questions
- Uses LLM (Gemini) for natural language understanding

## Data Flow

```
Student Input (LinkedIn URL, GitHub username, Resume PDF)
         ↓
    Supervisor Agent
         ↓
    Planner Agent → Creates execution plan
         ↓
    ┌─────────────────────────────────────┐
    ↓                ↓                    ↓
LinkedIn Agent   GitHub Agent        Resume Agent
    ↓                ↓                    ↓
    └────────────────┬────────────────────┘
                     ↓
            Verification Agent
            - Merge data
            - Detect conflicts
            - Identify gaps
            - Generate questions
                     ↓
            Conversational Agent
            - Ask questions
            - Validate answers
            - Update profile
                     ↓
            Student Review & Approve
                     ↓
            Save to Database
```

## Database Schema

### Core Tables
- `students` - User accounts with authentication
- `student_profiles` - Generated profile data (JSONB for flexibility)
- `profile_sources` - Source attribution (LinkedIn/GitHub/Resume/Student)
- `profile_fields` - Individual field metadata (source, confidence, verification)
- `conversation_sessions` - Chat session state
- `conversation_messages` - Chat message history

### Key Features
- Full source attribution for every field
- Confidence levels (high/medium/low)
- Verification status (pending/verified/conflict/rejected)
- Student confirmation tracking
- Conflict resolution support

## API Endpoints

### Authentication
- `POST /api/auth/register` - Register
- `POST /api/auth/login` - Login (OAuth2 compatible)
- `POST /api/auth/refresh` - Refresh token
- `GET /api/auth/me` - Current user

### Profile Generation
- `POST /api/profile/generate` - Start generation
- `GET /api/profile/status/{task_id}` - Real-time status
- `GET /api/profile/{profile_id}` - Get profile
- `PUT /api/profile/{profile_id}` - Update field
- `POST /api/profile/{profile_id}/approve` - Approve profile
- `POST /api/profile/upload-resume` - Upload PDF

### Conversation
- `POST /api/conversation/start` - Start session
- `POST /api/conversation/message` - Send message
- `GET /api/conversation/history/{session_id}` - Get history
- `POST /api/conversation/resume` - Resume session

### Agent Status
- `GET /api/agents/status/{task_id}` - Real-time agent status
- `GET /api/agents/tasks` - List tasks
- `GET /api/agents/health` - System health

## Frontend Architecture

### Pages
1. **LandingPage** - Product intro, features, how it works
2. **LoginPage/RegisterPage** - Authentication
3. **ProfileInputPage** - Source input (LinkedIn, GitHub, Resume)
4. **ProcessingPage** - Real-time agent status dashboard
5. **ConversationPage** - Chat interface for gap filling
6. **ProfileDashboardPage** - Editable profile review & approval

### State Management (Zustand)
- `authStore` - Authentication state
- `profileStore` - Profile generation & data
- `conversationStore` - Chat session state

### UI Components
- Button, Input, Textarea, Card, Badge, Progress, CircularProgress
- Avatar, FileUpload, Modal, ConfirmDialog, Tabs
- All built with Tailwind CSS, dark navy + cyan theme

## Security

- JWT authentication with access/refresh tokens
- bcrypt password hashing
- CORS configured for frontend origin
- No hardcoded API keys (environment variables)
- File upload validation (type, size)
- SQL injection prevention via SQLAlchemy ORM

## Deployment

### Docker Compose
- PostgreSQL 15
- Backend (FastAPI + Uvicorn)
- Frontend (Vite + React)

### Environment Variables
All secrets in `.env` file:
- Database URL
- API Keys (Gemini, OpenAI, GitHub)
- JWT Secret
- Frontend URL

## Future Integration Points

The profile structure is designed for downstream modules:
- **Career Recommendation Agent** - Uses `career_preferences`, `technical_skills`, `projects`
- **Skill Gap Analysis Agent** - Compares `technical_skills` with job requirements
- **Learning Roadmap Agent** - Uses `academic_info`, `certifications`, missing skills
- **Internship/Job Recommendation Agent** - Matches profile with opportunities
- **Resume Improvement Agent** - Enhances `projects`, `experience`, `achievements`
- **Mock Interview Agent** - Uses `career_preferences`, `technical_skills`, `projects`

## Testing

Unit tests for all agents in `backend/tests/test_agents.py`:
- LinkedIn parsing
- GitHub technology extraction
- Resume section identification
- Verification merging & conflict detection
- Conversation validation & profile updates
- Planner task resolution
- Supervisor phase tracking

Run with: `pytest backend/tests/ -v`