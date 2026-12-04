"""Base agent class for all agents."""
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
from datetime import datetime
import structlog

from schemas.agent import AgentType, AgentTaskStatus

logger = structlog.get_logger(__name__)


class BaseAgent(ABC):
    """Base class for all agents in the system."""

    def __init__(self, agent_type: AgentType, config: Optional[Dict[str, Any]] = None):
        self.agent_type = agent_type
        self.config = config or {}
        self.status = AgentTaskStatus.PENDING
        self.progress = 0
        self.message = ""
        self.error: Optional[str] = None
        self.started_at: Optional[datetime] = None
        self.completed_at: Optional[datetime] = None

    @abstractmethod
    async def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the agent's main task."""
        pass

    async def run(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Run the agent with status tracking."""
        self.started_at = datetime.utcnow()
        self.status = AgentTaskStatus.RUNNING
        self.progress = 0
        self.message = f"{self.agent_type.value} started"
        logger.info(f"Agent {self.agent_type.value} started")

        try:
            result = await self.execute(input_data)
            self.status = AgentTaskStatus.COMPLETED
            self.progress = 100
            self.message = f"{self.agent_type.value} completed successfully"
            self.completed_at = datetime.utcnow()
            logger.info(f"Agent {self.agent_type.value} completed")
            return result
        except Exception as e:
            self.status = AgentTaskStatus.FAILED
            self.error = str(e)
            self.message = f"{self.agent_type.value} failed: {str(e)}"
            self.completed_at = datetime.utcnow()
            logger.error(f"Agent {self.agent_type.value} failed", error=str(e))
            raise

    def update_progress(self, progress: int, message: str = "") -> None:
        """Update agent progress."""
        self.progress = min(max(progress, 0), 100)
        if message:
            self.message = message

    def get_status(self) -> Dict[str, Any]:
        """Get current agent status."""
        return {
            "agent_name": self.agent_type.value,
            "status": self.status.value,
            "progress": self.progress,
            "message": self.message,
            "error": self.error,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }