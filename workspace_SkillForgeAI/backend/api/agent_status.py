"""Agent status API routes."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import Dict, Any, List

from core.database import get_db
from api.auth import get_current_student
from models.student import Student
from schemas.profile import ProcessingStatusResponse, AgentTaskStatus

router = APIRouter(prefix="/agents", tags=["Agent Status"])

# In-memory storage (in production, use Redis/database)
task_store = {}
supervisor_instances = {}


@router.get("/status/{task_id}", response_model=ProcessingStatusResponse)
async def get_agent_status(
    task_id: str,
    current_student: Student = Depends(get_current_student)
):
    """Get real-time status of all agents for a profile generation task."""
    if task_id not in task_store and task_id not in supervisor_instances:
        raise HTTPException(status_code=404, detail="Task not found")

    # Get supervisor instance
    supervisor = supervisor_instances.get(task_id)
    task_data = task_store.get(task_id, {})
    if task_data and task_data.get("student_id") not in (None, current_student.id):
        raise HTTPException(status_code=403, detail="Not authorized to view this task")
    if supervisor and supervisor.student_id not in (None, current_student.id):
        raise HTTPException(status_code=403, detail="Not authorized to view this task")

    if task_data:
        verification = task_data.get("result", {}).get("verification_result", {})
        agents = supervisor.get_agent_statuses() if supervisor else []
        return ProcessingStatusResponse(
            task_id=task_id,
            profile_id=task_data.get("profile_id", 0),
            overall_status=task_data.get("status", "processing"),
            overall_progress=100 if task_data.get("status") in ["completed", "waiting_for_conversation"] else 0,
            current_step=task_data.get("status"),
            agents=agents,
            missing_fields_count=len(verification.get("missing_fields", [])),
            conflicting_fields_count=len(verification.get("conflicting_fields", []))
        )

    # Get real-time status from supervisor
    workflow_status = supervisor.get_workflow_status()

    return ProcessingStatusResponse(
        task_id=task_id,
        profile_id=workflow_status.get("profile_id", 0),
        overall_status="processing",
        overall_progress=workflow_status.get("progress", 0),
        current_step=workflow_status.get("current_phase"),
        agents=workflow_status.get("agent_statuses", []),
        missing_fields_count=0,
        conflicting_fields_count=0
    )


@router.get("/tasks")
async def list_tasks(
    current_student: Student = Depends(get_current_student)
):
    """List all tasks for the current student."""
    # In production, query from database
    student_tasks = {
        task_id: data for task_id, data in task_store.items()
        if data.get("student_id") == current_student.id
    }

    return {
        "tasks": [
            {
                "task_id": task_id,
                "profile_id": data.get("profile_id"),
                "status": data.get("status"),
                "created_at": data.get("created_at")
            }
            for task_id, data in student_tasks.items()
        ]
    }


@router.get("/health")
async def agents_health():
    """Health check for agent system."""
    return {
        "status": "healthy",
        "agents": {
            "supervisor": "available",
            "planner": "available",
            "linkedin_research": "available",
            "github_research": "available",
            "resume_analysis": "available",
            "verification": "available",
            "conversational": "available"
        },
        "active_tasks": len(supervisor_instances),
        "completed_tasks": len(task_store)
    }