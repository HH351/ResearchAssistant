"""
Idea Executor - Processes idea generation tasks from the queue.

Submits tasks to Idea API and tracks the resulting task.
"""
import logging
from typing import Any

from database import SessionLocal
from models import IdeaGenerationTask
from services.task_queue import QueuedTask
from dependencies import get_idea_service

logger = logging.getLogger(__name__)


async def idea_executor(task: QueuedTask) -> Any:
    """
    Execute idea generation task.

    This executor submits the task to Idea API and creates
    a local IdeaGenerationTask record.

    IMPORTANT: Uses queue task_id for local record to enable frontend polling.
    The Idea API's task_id is stored in config['external_task_id'].

    Args:
        task: QueuedTask with params containing:
            - task_config: Dict with task_description, domain, background, constraints
            - user_id: User ID (database ID)
            - workspace_id: Workspace ID

    Returns:
        Dict with Idea API task_id
    """
    task_config = task.params.get('task_config')
    user_db_id = task.params.get('user_db_id')
    workspace_id = task.params.get('workspace_id')

    logger.info(f"Idea executor starting: task_id={task.task_id}")

    # Get Idea service
    idea_service = get_idea_service()

    try:
        # Submit to Idea API
        idea_api_task_id = await idea_service.submit_task(task_config)

        # Store Idea API task ID in config for later status queries
        config_with_external_id = {
            **task_config,
            'external_task_id': idea_api_task_id
        }

        # Create local task record using QUEUE task_id (not Idea API task_id)
        # This enables frontend polling with the queue-generated ID
        db = SessionLocal()
        try:
            local_task = IdeaGenerationTask(
                task_id=task.task_id,  # Use queue task_id for frontend polling
                user_id=user_db_id,
                workspace_id=workspace_id,
                status='pending',
                config=config_with_external_id,
                current_progress=None,
                ideas_result=None
            )
            db.add(local_task)
            db.commit()
            logger.info(f"Created IdeaGenerationTask: local_id={local_task.id}, queue_task_id={task.task_id}, idea_api_task_id={idea_api_task_id}")
        finally:
            db.close()

        logger.info(f"Idea executor completed: queue_task_id={task.task_id}, idea_api_task_id={idea_api_task_id}")

        return {
            'idea_task_id': idea_api_task_id,
            'queue_task_id': task.task_id,
            'status': 'submitted'
        }

    except Exception as e:
        logger.error(f"Idea executor failed: task_id={task.task_id}, error={e}")
        raise
