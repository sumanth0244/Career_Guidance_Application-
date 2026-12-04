# AI Student Intelligence Agent - Multi-Agent Student Profile Generation System

A comprehensive AI-powered system that automatically generates student profiles by analyzing LinkedIn, GitHub, and resume data using a multi-agent architecture.

## Architecture Overview

### Agents
1. **Supervisor Agent** - Central controller coordinating all specialist agents
2. **Planner Agent** - Breaks profile creation into tasks and assigns to specialists
3. **LinkedIn Research Agent** - Extracts profile data from LinkedIn
4. **GitHub Research Agent** - Analyzes GitHub repositories and activity
5. **Resume Analysis Agent** - Extracts structured data from PDF resumes
6. **Verification & Gap Analysis Agent** - Merges data, identifies gaps/conflicts
7. **Conversational Student Interaction Agent** - Interactively collects missing information

## Quick Start

### Prerequisites
- Python 3.10+
- Node.js 18+
- PostgreSQL 14+
- GitHub API token (for GitHub agent)
- Google Gemini API key or OpenAI API key

### Backend Setup

```bash
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your configuration
alembic upgrade head  # Run migrations
uvicorn main:app --reload
```

### Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

### Environment Variables

Copy `.env.example` to `.env` and configure:

```env
# Database
DATABASE_URL=postgresql://user:password@localhost/student_intelligence

# API Keys
GEMINI_API_KEY=your_gemini_key
OPENAI_API_KEY=your_openai_key
GITHUB_TOKEN=your_github_pat

# Security
SECRET_KEY=your_secret_key
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

# Frontend URL (for CORS)
FRONTEND_URL=http://localhost:5173
```

## Project Structure

```
student-intelligence-agent/
├── backend/
│   ├── api/           # FastAPI routes
│   ├── agents/        # Multi-agent implementations
│   ├── models/        # SQLAlchemy models
│   ├── schemas/       # Pydantic schemas
│   ├── core/          # Configuration, security
│   ├── services/      # Business logic
│   └── main.py        # Application entry point
├── frontend/
│   ├── src/
│   │   ├── pages/     # React pages
│   │   ├── components/# Reusable components
│   │   ├── hooks/     # Custom hooks
│   │   ├── services/  # API services
│   │   ├── store/     # State management
│   │   └── utils/     # Utilities
│   └── public/
└── README.md
```

## API Endpoints

### Authentication
- `POST /api/auth/register` - Register new student
- `POST /api/auth/login` - Login
- `GET /api/auth/me` - Get current user

### Profile Generation
- `POST /api/profile/generate` - Start profile generation
- `GET /api/profile/status/{task_id}` - Check generation status
- `GET /api/profile/{profile_id}` - Get generated profile
- `PUT /api/profile/{profile_id}` - Update profile
- `POST /api/profile/{profile_id}/approve` - Approve final profile

### Conversational Agent
- `POST /api/conversation/start` - Start conversation
- `POST /api/conversation/message` - Send message
- `GET /api/conversation/history/{session_id}` - Get history

## Database Schema

Key tables:
- `students` - User accounts
- `student_profiles` - Generated profiles
- `profile_sources` - Source attribution (LinkedIn/GitHub/Resume/Student)
- `conversation_sessions` - Chat sessions
- `conversation_messages` - Chat messages

## Agent Workflow

1. Student provides LinkedIn URL, GitHub username, and resume PDF
2. Supervisor receives request and delegates to Planner
3. Planner assigns tasks to LinkedIn, GitHub, and Resume agents
4. Specialist agents extract data in parallel
5. Verification agent merges data, detects conflicts/gaps
6. Conversational agent asks for missing information
7. Student reviews and approves final profile
8. Profile saved to database

## Tech Stack

- **Frontend**: React 18, TypeScript, Tailwind CSS, Vite
- **Backend**: FastAPI, Python 3.10+, SQLAlchemy 2.0, Alembic
- **Agents**: LangGraph for orchestration
- **AI**: Google Gemini API
- **Database**: PostgreSQL
- **Auth**: JWT with bcrypt password hashing

## License

MIT