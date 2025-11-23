"""
Idea service for research idea generation.
Handles AI-powered research idea generation by calling external Idea API.
"""

import logging
import sys
sys.path.append('..')
from typing import Dict, Any
from services.ai_service_client import AIServiceClient, AIServiceError

logger = logging.getLogger(__name__)


class IdeaService(AIServiceClient):
    """
    Service for research idea generation via external Idea API.

    Extends AIServiceClient to provide async task-based idea generation
    with multi-session refinement support.
    """

    def __init__(self, base_url: str, timeout: float = 30.0, max_retries: int = 3):
        """
        Initialize IdeaService.

        Args:
            base_url: External Idea API base URL
            timeout: Request timeout in seconds (default: 30.0)
            max_retries: Maximum retry attempts (default: 3)
        """
        super().__init__(base_url, api_key="", timeout=timeout, max_retries=max_retries)
        logger.info(f"IdeaService initialized with base_url={base_url}")

    async def submit_task(self, task_config: Dict[str, Any]) -> str:
        """
        Submit idea generation task to external Idea API.

        Args:
            task_config: Task configuration containing:
                - task_description: Task description (paper title)
                - domain: Research domain (paper title)
                - background: Background knowledge (paper content)
                - constraints: Optional user constraints list

        Returns:
            Task ID string from Idea API

        Raises:
            AIServiceError: If submission fails
        """
        logger.info("Submitting idea generation task to Idea API")
        logger.debug(f"Task config: {task_config}")

        try:
            response = await self.request(
                method="POST",
                endpoint="/api/v1/ideas/generate",
                json={"task_config": task_config}
            )

            task_id = response.get("task_id")
            if not task_id:
                raise AIServiceError("Idea API response missing task_id")

            logger.info(f"Task submitted successfully: task_id={task_id}")
            return task_id

        except AIServiceError:
            raise
        except Exception as e:
            logger.error(f"Failed to submit task: {str(e)}")
            raise AIServiceError(f"Task submission failed: {str(e)}")

    async def get_task_status(self, task_id: str) -> Dict[str, Any]:
        """
        Poll task status from external Idea API.

        Args:
            task_id: Task ID from submit_task

        Returns:
            Task status containing:
                - task_id: Task ID
                - status: Task status (pending, running, awaiting_feedback, completed, failed)
                - current_progress: Optional progress message
                - current_ideas: Optional generated ideas

        Raises:
            AIServiceError: If status polling fails
        """
        logger.debug(f"Polling task status: task_id={task_id}")

        try:
            response = await self.request(
                method="GET",
                endpoint=f"/api/v1/tasks/{task_id}"
            )

            status = response.get("status")
            if not status:
                raise AIServiceError("Idea API response missing status")

            logger.debug(f"Task status: {status}")
            return response

        except AIServiceError:
            raise
        except Exception as e:
            logger.error(f"Failed to get task status: {str(e)}")
            raise AIServiceError(f"Status polling failed: {str(e)}")

    async def submit_feedback(self, task_id: str, feedback: Dict[str, str]) -> Dict[str, Any]:
        """
        Submit user feedback to continue task processing.

        Args:
            task_id: Task ID
            feedback: Feedback object containing:
                - content: User feedback content

        Returns:
            Feedback submission response containing:
                - task_id: Task ID
                - message: Success message
                - status_url: Status polling URL

        Raises:
            AIServiceError: If feedback submission fails
        """
        logger.info(f"Submitting feedback for task: task_id={task_id}")
        logger.debug(f"Feedback: {feedback}")

        try:
            response = await self.request(
                method="POST",
                endpoint=f"/api/v1/tasks/{task_id}/feedback",
                json={
                    "task_id": task_id,
                    "feedback": feedback
                }
            )

            logger.info(f"Feedback submitted successfully for task_id={task_id}")
            return response

        except AIServiceError:
            raise
        except Exception as e:
            logger.error(f"Failed to submit feedback: {str(e)}")
            raise AIServiceError(f"Feedback submission failed: {str(e)}")
