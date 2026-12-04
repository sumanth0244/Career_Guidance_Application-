"""Supervisor Agent - central controller for the multi-agent system."""
import structlog
import asyncio
from typing import Dict, Any, List, Optional
from datetime import datetime
from uuid import uuid4

from agents.base import BaseAgent
from schemas.agent import AgentType, AgentTaskStatus
from agents.planner_agent import PlannerAgent
from agents.linkedin_agent import LinkedInResearchAgent
from agents.github_agent import GitHubResearchAgent
from agents.resume_agent import ResumeAnalysisAgent
from agents.verification_agent import VerificationAgent
from agents.conversation_agent import ConversationalAgent

logger = structlog.get_logger(__name__)


class SupervisorAgent(BaseAgent):
    """Central coordinator for all agents in the profile generation pipeline."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(AgentType.SUPERVISOR, config)

        # Initialize all specialist agents
        agent_config = config or {}
        self.planner = PlannerAgent(agent_config.get("planner"))
        self.linkedin_agent = LinkedInResearchAgent(agent_config.get("linkedin"))
        self.github_agent = GitHubResearchAgent(agent_config.get("github"))
        self.resume_agent = ResumeAnalysisAgent(agent_config.get("resume"))
        self.verification_agent = VerificationAgent(agent_config.get("verification"))
        self.conversation_agent = ConversationalAgent(agent_config.get("conversation"))

        # Agent registry for easy access
        self.agents = {
            AgentType.PLANNER: self.planner,
            AgentType.LINKEDIN_RESEARCH: self.linkedin_agent,
            AgentType.GITHUB_RESEARCH: self.github_agent,
            AgentType.RESUME_ANALYSIS: self.resume_agent,
            AgentType.VERIFICATION: self.verification_agent,
            AgentType.CONVERSATIONAL: self.conversation_agent,
        }

        # Workflow state
        self.current_task_id: Optional[str] = None
        self.profile_id: Optional[int] = None
        self.student_id: Optional[int] = None
        self.execution_plan: List[Dict] = []
        self.task_results: Dict[str, Any] = {}
        self.conversation_session_id: Optional[int] = None

    async def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the complete profile generation workflow."""
        self.current_task_id = input_data.get("task_id", str(uuid4()))
        self.profile_id = input_data.get("profile_id")
        self.student_id = input_data.get("student_id")
        sources = input_data.get("sources", {})

        self.update_progress(5, f"Starting profile generation for profile {self.profile_id}")

        try:
            # Step 1: Planning
            self.update_progress(10, "Planning workflow")
            plan_result = await self.planner.run({
                "profile_id": self.profile_id,
                "student_id": self.student_id,
                "sources": sources
            })
            self.execution_plan = plan_result.get("execution_plan", [])
            self.task_results["planner"] = plan_result

            # Step 2: Run extraction tasks in parallel
            self.update_progress(20, "Running extraction agents")
            extraction_results = await self._run_extraction_tasks()
            self.task_results.update(extraction_results)

            # Step 3: Verification
            self.update_progress(60, "Running verification agent")
            verification_input = {
                "linkedin_result": next(
                    (v for k, v in extraction_results.items() if k.startswith("linkedin")), {}
                ),
                "github_result": next(
                    (v for k, v in extraction_results.items() if k.startswith("github")), {}
                ),
                "resume_result": next(
                    (v for k, v in extraction_results.items() if k.startswith("resume")), {}
                ),
            }
            verification_result = await self.verification_agent.run(verification_input)
            self.task_results["verification"] = verification_result

            # Step 4: Initialize conversation
            self.update_progress(80, "Initializing conversation")
            conversation_init = await self._initialize_conversation(verification_result)
            self.task_results["conversation_init"] = conversation_init

            self.update_progress(100, "Profile generation initiated")

            return {
                "task_id": self.current_task_id,
                "profile_id": self.profile_id,
                "status": "waiting_for_conversation",
                "extraction_results": extraction_results,
                "verification_result": verification_result,
                "conversation_session_id": self.conversation_session_id,
                "next_step": "conversation",
                "message": "Profile data extracted. Conversation started to fill missing information."
            }

        except Exception as e:
            logger.error("Supervisor workflow failed", error=str(e), task_id=self.current_task_id)
            self.status = AgentTaskStatus.FAILED
            self.error = str(e)
            raise

    async def _run_extraction_tasks(self) -> Dict[str, Any]:
        """Run all extraction tasks in parallel."""
        extraction_tasks = [
            t for t in self.execution_plan
            if t["type"] in ["linkedin_extraction", "github_extraction", "resume_extraction"]
        ]

        if not extraction_tasks:
            return {}

        # Create tasks for parallel execution
        tasks = []
        for task in extraction_tasks:
            agent_type = task["agent"]
            agent = self.agents.get(agent_type)
            if agent:
                tasks.append(self._run_agent_with_error_handling(agent, task["input"], task["task_id"]))

        # Run in parallel
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Process results
        extraction_results = {}
        for i, result in enumerate(results):
            task = extraction_tasks[i]
            task_id = task["task_id"]
            if isinstance(result, Exception):
                logger.error(f"Extraction task failed: {task_id}", error=str(result))
                extraction_results[task_id] = {"error": str(result), "status": "failed"}
            else:
                extraction_results[task_id] = result

        return extraction_results

    async def _run_agent_with_error_handling(self, agent: BaseAgent, input_data: Dict, task_id: str) -> Dict:
        """Run an agent with error handling."""
        try:
            return await agent.run(input_data)
        except Exception as e:
            logger.error(f"Agent {agent.agent_type.value} failed", task_id=task_id, error=str(e))
            return {"error": str(e), "status": "failed", "task_id": task_id}

    async def _initialize_conversation(self, verification_result: Dict) -> Dict[str, Any]:
        """Initialize the conversation with the student."""
        # This will be called by the API to create a conversation session
        # The actual conversation runs turn by turn via the conversational agent
        questions = verification_result.get("questions_for_student", [])
        missing_count = len(questions)

        return {
            "status": "initialized",
            "total_questions": missing_count,
            "questions": questions,
            "message": f"Ready to start conversation. {missing_count} questions to ask."
        }

    async def process_conversation_turn(
        self,
        session_data: Dict,
        student_message: str,
        profile_data: Dict,
        pending_questions: List[Dict],
        current_question: Optional[Dict],
        turn_count: int
    ) -> Dict[str, Any]:
        """Process a single conversation turn."""
        self.update_progress(10, "Processing conversation turn")

        result = await self.conversation_agent.run({
            "session_data": session_data,
            "student_message": student_message,
            "profile_data": profile_data,
            "pending_questions": pending_questions,
            "current_question": current_question,
            "turn_count": turn_count
        })

        self.update_progress(100, "Conversation turn complete")
        return result

    async def finalize_profile(self, profile_data: Dict, approved: bool) -> Dict[str, Any]:
        """Finalize the profile after student approval."""
        self.update_progress(50, "Finalizing profile")

        if approved:
            # Mark profile as approved
            result = {
                "profile_id": self.profile_id,
                "status": "approved",
                "profile_data": profile_data,
                "approved_at": datetime.utcnow().isoformat(),
                "message": "Profile approved and saved successfully."
            }
        else:
            result = {
                "profile_id": self.profile_id,
                "status": "rejected",
                "profile_data": profile_data,
                "message": "Profile rejected. Student can continue editing."
            }

        self.update_progress(100, "Finalization complete")
        return result

    def get_agent_statuses(self) -> List[Dict[str, Any]]:
        """Get status of all agents."""
        statuses = []
        for agent_type, agent in self.agents.items():
            statuses.append(agent.get_status())
        return statuses

    def get_workflow_status(self) -> Dict[str, Any]:
        """Get overall workflow status."""
        completed_tasks = sum(1 for r in self.task_results.values() if isinstance(r, dict) and r.get("status") != "failed")
        total_tasks = len(self.execution_plan)

        return {
            "task_id": self.current_task_id,
            "profile_id": self.profile_id,
            "student_id": self.student_id,
            "total_tasks": total_tasks,
            "completed_tasks": completed_tasks,
            "progress": int((completed_tasks / max(total_tasks, 1)) * 100),
            "current_phase": self._get_current_phase(),
            "agent_statuses": self.get_agent_statuses(),
            "task_results": {k: v for k, v in self.task_results.items() if not isinstance(v, Exception)}
        }

    def _get_current_phase(self) -> str:
        """Determine current workflow phase."""
        if not self.task_results:
            return "planning"
        if "planner" not in self.task_results:
            return "planning"
        if not any(k.startswith("linkedin") or k.startswith("github") or k.startswith("resume")
                   for k in self.task_results.keys()):
            return "extraction"
        if "verification" not in self.task_results:
            return "verification"
        if "conversation_init" not in self.task_results:
            return "conversation_init"
        return "conversation"