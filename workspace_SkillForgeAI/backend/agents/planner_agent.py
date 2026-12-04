"""Planner Agent - breaks profile creation into tasks and assigns to specialists."""
import structlog
from typing import Dict, Any, List, Optional
from datetime import datetime
from enum import Enum

from agents.base import BaseAgent
from schemas.agent import AgentType, AgentTaskStatus

logger = structlog.get_logger(__name__)


class TaskType(str, Enum):
    LINKEDIN_EXTRACTION = "linkedin_extraction"
    GITHUB_EXTRACTION = "github_extraction"
    RESUME_EXTRACTION = "resume_extraction"
    VERIFICATION = "verification"
    CONVERSATION = "conversation"


class PlannerAgent(BaseAgent):
    """Agent for planning and coordinating profile generation tasks."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(AgentType.PLANNER, config)
        self.task_queue: List[Dict] = []
        self.completed_tasks: Dict[str, Any] = {}
        self.failed_tasks: Dict[str, str] = {}

    async def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Plan the profile generation workflow."""
        self.update_progress(10, "Analyzing input sources")

        profile_id = input_data.get("profile_id")
        student_id = input_data.get("student_id")
        sources = input_data.get("sources", {})

        # Determine which extraction tasks are needed
        tasks = self._plan_extraction_tasks(sources)

        self.update_progress(30, f"Planned {len(tasks)} extraction tasks")

        # Add verification task (always needed)
        tasks.append({
            "task_id": f"verification_{profile_id}",
            "type": TaskType.VERIFICATION,
            "agent": AgentType.VERIFICATION,
            "depends_on": [t["task_id"] for t in tasks if t["type"] != TaskType.VERIFICATION],
            "priority": 10,
            "input": {"profile_id": profile_id}
        })

        # Add conversation task (always needed)
        tasks.append({
            "task_id": f"conversation_{profile_id}",
            "type": TaskType.CONVERSATION,
            "agent": AgentType.CONVERSATIONAL,
            "depends_on": [f"verification_{profile_id}"],
            "priority": 11,
            "input": {"profile_id": profile_id}
        })

        self.update_progress(50, "Creating execution plan")

        # Sort by priority and dependencies
        execution_plan = self._resolve_dependencies(tasks)

        self.update_progress(80, "Plan finalized")

        return {
            "profile_id": profile_id,
            "student_id": student_id,
            "execution_plan": execution_plan,
            "total_tasks": len(execution_plan),
            "extraction_tasks": [t for t in execution_plan if t["type"] in [
                TaskType.LINKEDIN_EXTRACTION, TaskType.GITHUB_EXTRACTION, TaskType.RESUME_EXTRACTION
            ]],
            "estimated_duration_seconds": self._estimate_duration(execution_plan)
        }

    def _plan_extraction_tasks(self, sources: Dict) -> List[Dict]:
        """Plan extraction tasks based on available sources."""
        tasks = []
        task_counter = 0

        # LinkedIn task
        if (
            sources.get("linkedin_url")
            or sources.get("linkedin_data")
            or sources.get("linkedin_file_base64")
            or sources.get("linkedin_access_token")
        ):
            task_counter += 1
            tasks.append({
                "task_id": f"linkedin_{task_counter}",
                "type": TaskType.LINKEDIN_EXTRACTION,
                "agent": AgentType.LINKEDIN_RESEARCH,
                "depends_on": [],
                "priority": 1,
                "input": {
                    "linkedin_url": sources.get("linkedin_url"),
                    "linkedin_data": sources.get("linkedin_data"),
                    "linkedin_file_base64": sources.get("linkedin_file_base64"),
                    "linkedin_file_name": sources.get("linkedin_file_name"),
                    "linkedin_access_token": sources.get("linkedin_access_token"),
                }
            })

        # GitHub task
        if sources.get("github_username") or sources.get("github_url"):
            task_counter += 1
            tasks.append({
                "task_id": f"github_{task_counter}",
                "type": TaskType.GITHUB_EXTRACTION,
                "agent": AgentType.GITHUB_RESEARCH,
                "depends_on": [],
                "priority": 2,
                "input": {
                    "github_username": sources.get("github_username"),
                    "github_url": sources.get("github_url"),
                    "github_token": sources.get("github_token"),
                }
            })

        # Resume task
        if sources.get("resume_file_base64"):
            task_counter += 1
            tasks.append({
                "task_id": f"resume_{task_counter}",
                "type": TaskType.RESUME_EXTRACTION,
                "agent": AgentType.RESUME_ANALYSIS,
                "depends_on": [],
                "priority": 3,
                "input": {
                    "resume_file_base64": sources.get("resume_file_base64"),
                    "resume_file_name": sources.get("resume_file_name", "resume.pdf")
                }
            })

        return tasks

    def _resolve_dependencies(self, tasks: List[Dict]) -> List[Dict]:
        """Resolve task dependencies and return execution order."""
        # Topological sort
        task_map = {t["task_id"]: t for t in tasks}
        visited = set()
        temp = set()
        order = []

        def visit(task_id: str):
            if task_id in temp:
                raise ValueError(f"Circular dependency detected: {task_id}")
            if task_id in visited:
                return
            temp.add(task_id)
            task = task_map.get(task_id)
            if task:
                for dep in task.get("depends_on", []):
                    visit(dep)
            temp.remove(task_id)
            visited.add(task_id)
            order.append(task_id)

        for task in tasks:
            visit(task["task_id"])

        # Return tasks in execution order
        return [task_map[tid] for tid in order]

    def _estimate_duration(self, tasks: List[Dict]) -> int:
        """Estimate total execution time in seconds."""
        # Base estimates per task type (seconds)
        estimates = {
            TaskType.LINKEDIN_EXTRACTION: 10,
            TaskType.GITHUB_EXTRACTION: 30,
            TaskType.RESUME_EXTRACTION: 15,
            TaskType.VERIFICATION: 10,
            TaskType.CONVERSATION: 5,  # Initial setup only
        }

        # Sequential tasks: extraction can run in parallel, verification and conversation are sequential
        extraction_tasks = [t for t in tasks if t["type"] in [
            TaskType.LINKEDIN_EXTRACTION, TaskType.GITHUB_EXTRACTION, TaskType.RESUME_EXTRACTION
        ]]
        parallel_time = max([estimates.get(t["type"], 10) for t in extraction_tasks], default=0)
        sequential_time = sum(estimates.get(t["type"], 10) for t in tasks
                              if t["type"] in [TaskType.VERIFICATION, TaskType.CONVERSATION])

        return parallel_time + sequential_time + 10  # Buffer

    def get_next_task(self, completed: List[str]) -> Optional[Dict]:
        """Get the next task that can be executed."""
        for task in self.task_queue:
            if task["task_id"] in completed:
                continue
            deps = task.get("depends_on", [])
            if all(dep in completed for dep in deps):
                return task
        return None

    def mark_completed(self, task_id: str, result: Any):
        """Mark a task as completed."""
        self.completed_tasks[task_id] = result
        logger.info(f"Task completed: {task_id}")

    def mark_failed(self, task_id: str, error: str):
        """Mark a task as failed."""
        self.failed_tasks[task_id] = error
        logger.error(f"Task failed: {task_id}", error=error)

    def get_planner_details(self) -> Dict[str, Any]:
        """Get detailed planner task queue status."""
        return {
            "total_tasks": len(self.task_queue),
            "completed": len(self.completed_tasks),
            "failed": len(self.failed_tasks),
            "pending": len(self.task_queue) - len(self.completed_tasks) - len(self.failed_tasks),
            "completed_tasks": list(self.completed_tasks.keys()),
            "failed_tasks": list(self.failed_tasks.keys()),
        }