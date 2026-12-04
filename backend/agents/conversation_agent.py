"""Conversational Student Interaction Agent - interacts with student to fill gaps."""
import structlog
import google.generativeai as genai
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime
import json
import re

from agents.base import BaseAgent
from schemas.agent import AgentType, ConversationResult, ConversationTurn
from schemas.profile import SourceType, VerificationStatus
from core.config import settings

logger = structlog.get_logger(__name__)


class ConversationalAgent(BaseAgent):
    """Agent for conversational interaction with students to complete their profile."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(AgentType.CONVERSATIONAL, config)
        self.model = None
        self._init_llm()
        self.max_turns = config.get("max_turns", 20) if config else 20

    def _init_llm(self):
        """Initialize the LLM client."""
        if settings.GEMINI_API_KEY:
            genai.configure(api_key=settings.GEMINI_API_KEY)
            self.model = genai.GenerativeModel('gemini-1.5-flash')
        # Could add OpenAI fallback here

    async def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process a conversation turn."""
        self.update_progress(10, "Processing conversation turn")

        session_data = input_data.get("session_data", {})
        student_message = input_data.get("student_message", "")
        profile_data = input_data.get("profile_data", {})
        pending_questions = input_data.get("pending_questions", [])
        current_question = input_data.get("current_question")
        turn_count = input_data.get("turn_count", 0)

        if not current_question and not pending_questions:
            # First turn - generate initial question
            return await self._generate_first_question(profile_data, pending_questions)

        self.update_progress(40, "Analyzing student response")

        # Process student's answer
        updated_profile, answered_field = await self._process_answer(
            student_message, current_question, profile_data
        )

        self.update_progress(60, "Determining next question")

        # Get next question
        next_question = await self._get_next_question(
            pending_questions, answered_field, updated_profile
        )

        self.update_progress(80, "Calculating progress")

        # Calculate progress
        total_questions = len(pending_questions) + (1 if current_question else 0)
        answered_count = total_questions - len(pending_questions) - (1 if next_question else 0)
        progress = int((answered_count / max(total_questions, 1)) * 100) if total_questions > 0 else 100

        result = ConversationResult(
            next_question=next_question,
            is_complete=next_question is None,
            updated_profile=updated_profile,
            progress_percentage=progress,
            missing_remaining=len(pending_questions) + (1 if next_question else 0)
        )

        self.update_progress(100, "Turn complete")
        return result.model_dump()

    async def _generate_first_question(
        self,
        profile_data: Dict,
        pending_questions: List[Dict]
    ) -> Dict[str, Any]:
        """Generate the first question for the conversation."""
        if not pending_questions:
            return ConversationResult(
                next_question=None,
                is_complete=True,
                updated_profile=profile_data,
                progress_percentage=100,
                missing_remaining=0
            ).model_dump()

        first_q = pending_questions[0]
        turn = self._question_to_turn(first_q)

        return ConversationResult(
            next_question=turn,
            is_complete=False,
            updated_profile=profile_data,
            progress_percentage=0,
            missing_remaining=len(pending_questions)
        ).model_dump()

    async def _process_answer(
        self,
        student_message: str,
        current_question: Optional[Dict],
        profile_data: Dict
    ) -> Tuple[Dict, Optional[str]]:
        """Process student's answer and update profile."""
        if not current_question:
            return profile_data, None

        field_path = current_question.get("field", "")
        question_type = current_question.get("type", "missing_essential")
        validation = current_question.get("validation", {})

        # Validate answer
        validated_value, error = self._validate_answer(student_message, validation, question_type)

        if error:
            # Return error to be shown to student
            raise ValueError(error)

        # Update profile with student's answer
        updated_profile = self._update_profile(profile_data, field_path, validated_value, SourceType.STUDENT)

        return updated_profile, field_path

    def _validate_answer(
        self,
        answer: str,
        validation: Dict,
        question_type: str
    ) -> Tuple[Any, Optional[str]]:
        """Validate student's answer based on rules."""
        vtype = validation.get("type", "text")

        # Handle skip for optional questions
        if question_type == "missing_optional" and answer.lower().strip() in ["skip", "pass", "next", "no"]:
            return None, "skipped"

        if vtype == "email":
            if not re.match(validation.get("pattern", r"^[^@]+@[^@]+\.[^@]+$"), answer):
                return None, "Please provide a valid email address."
            return answer.strip(), None

        elif vtype == "phone":
            if not re.match(validation.get("pattern", r"^[\+]?[\d\s\-\(\)]{10,}$"), answer):
                return None, "Please provide a valid phone number."
            return answer.strip(), None

        elif vtype == "year":
            try:
                year = int(answer.strip())
                min_year = validation.get("min", 2020)
                max_year = validation.get("max", 2030)
                if year < min_year or year > max_year:
                    return None, f"Please enter a year between {min_year} and {max_year}."
                return year, None
            except ValueError:
                return None, "Please enter a valid year (e.g., 2025)."

        elif vtype == "float":
            try:
                value = float(answer.strip())
                min_val = validation.get("min", 0)
                max_val = validation.get("max", 10)
                if value < min_val or value > max_val:
                    return None, f"Please enter a value between {min_val} and {max_val}."
                return value, None
            except ValueError:
                return None, "Please enter a valid number."

        elif vtype == "list":
            # Parse comma-separated values
            items = [item.strip() for item in answer.split(",") if item.strip()]
            min_items = validation.get("min_items", 1)
            if len(items) < min_items:
                return None, f"Please provide at least {min_items} item(s), separated by commas."
            return items, None

        else:  # text
            if not answer.strip():
                return None, "Please provide an answer."
            return answer.strip(), None

    def _update_profile(
        self,
        profile: Dict,
        field_path: str,
        value: Any,
        source: SourceType
    ) -> Dict:
        """Update profile at field_path with value."""
        import copy
        updated = copy.deepcopy(profile)

        # Navigate to the field
        parts = field_path.split(".")
        current = updated

        for i, part in enumerate(parts[:-1]):
            if part not in current:
                current[part] = {}
            current = current[part]

        # Set the value
        final_key = parts[-1]
        current[final_key] = value

        # Add metadata
        meta_key = f"_meta_{final_key}"
        source_val = source.value if hasattr(source, "value") else str(source)
        current[meta_key] = {
            "source": source_val,
            "verified_at": datetime.utcnow().isoformat(),
            "verification_status": VerificationStatus.VERIFIED.value,
            "confidence": "high"
        }

        return updated

    async def _get_next_question(
        self,
        pending_questions: List[Dict],
        answered_field: Optional[str],
        updated_profile: Dict
    ) -> Optional[ConversationTurn]:
        """Get the next question to ask."""
        # Remove answered question from pending
        if answered_field:
            pending_questions = [
                q for q in pending_questions
                if q.get("field") != answered_field
            ]

        if not pending_questions:
            return None

        # Get next question (priority order: conflicts > essential > optional)
        # Already sorted by priority in verification agent
        next_q = pending_questions[0]
        return self._question_to_turn(next_q)

    def _question_to_turn(self, question: Dict) -> ConversationTurn:
        """Convert question dict to ConversationTurn."""
        return ConversationTurn(
            question=question.get("question", ""),
            field_addressed=question.get("field", ""),
            expected_type=question.get("validation", {}).get("type", "text"),
            validation_rules=question.get("validation"),
            is_essential=question.get("is_essential", True),
            context=question.get("context")
        )

    # Advanced: Use LLM for natural language understanding
    async def _parse_natural_language_answer(
        self,
        answer: str,
        question: Dict,
        profile_context: Dict
    ) -> Tuple[Any, Optional[str]]:
        """Use LLM to parse natural language answers."""
        if not self.model:
            return self._validate_answer(answer, question.get("validation", {}), question.get("type", ""))

        try:
            prompt = f"""
You are helping a student complete their profile. Parse their natural language answer.

Question: {question.get('question')}
Field: {question.get('field')}
Expected type: {question.get('validation', {}).get('type', 'text')}
Context: {question.get('context', '')}

Student's answer: "{answer}"

Extract the relevant information and return ONLY a JSON object:
{{
    "value": <extracted value in appropriate format>,
    "confidence": <0.0-1.0>,
    "needs_clarification": <true/false>,
    "clarification_question": "<question if needed>"
}}

For lists, return array. For numbers, return number. For text, return string.
"""

            response = self.model.generate_content(prompt)
            result = json.loads(response.text.strip().replace("```json", "").replace("```", ""))

            if result.get("needs_clarification"):
                return None, result.get("clarification_question", "Could you clarify?")

            # Validate the extracted value
            validated, error = self._validate_answer(
                json.dumps(result["value"]) if not isinstance(result["value"], str) else result["value"],
                question.get("validation", {}),
                question.get("type", "")
            )

            if error:
                return None, error

            return validated, None

        except Exception as e:
            logger.warning("LLM parsing failed, using basic validation", error=str(e))
            return self._validate_answer(answer, question.get("validation", {}), question.get("type", ""))

    def generate_clarification_prompt(self, field: str, context: str) -> str:
        """Generate a clarification prompt for unclear answers."""
        prompts = {
            "programming_languages": "Could you list the programming languages you know, separated by commas? For example: Python, JavaScript, Java",
            "frameworks": "Which frameworks have you used? (e.g., React, Django, Spring Boot)",
            "projects": "Tell me about a project: What was it called? What did it do? What technologies did you use? Do you have a GitHub link?",
            "experience": "Describe your internship or work experience: Company name, your role, when you worked there, and what you did.",
            "cgpa": "What is your current CGPA on a 10-point scale? (e.g., 8.5)",
            "graduation_year": "What year do you expect to graduate? (e.g., 2025)",
        }
        return prompts.get(field, f"Could you provide more details about {field}?")

    def generate_welcome_message(self, profile_data: Dict, missing_count: int) -> str:
        """Generate welcome message for conversation start."""
        name = profile_data.get("personal_info", {}).get("name", "there")
        sources = []
        if profile_data.get("_sources", {}).get("linkedin"):
            sources.append("LinkedIn")
        if profile_data.get("_sources", {}).get("github"):
            sources.append("GitHub")
        if profile_data.get("_sources", {}).get("resume"):
            sources.append("resume")

        source_text = ", ".join(sources) if sources else "the information you provided"

        return f"""Hi {name}! 👋 I've analyzed your {source_text} and extracted your profile information.

I found your education, skills, and experience, but I need a few more details to complete your profile. There are **{missing_count} fields** I'd like to confirm or fill in.

I'll ask one question at a time. You can skip optional questions by typing "skip". Let's get started!"""