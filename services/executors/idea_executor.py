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
        idea_task_id = await idea_service.submit_task(task_config)

        # Create local task record using a new session
        db = SessionLocal()
        try:
            local_task = IdeaGenerationTask(
                task_id=idea_task_id,
                user_id=user_db_id,
                workspace_id=workspace_id,
                status='pending',
                config=task_config,
                current_progress=None,
                ideas_result=None
            )
            db.add(local_task)
            db.commit()
            logger.info(f"Created IdeaGenerationTask: local_id={local_task.id}, idea_task_id={idea_task_id}")
        finally:
            db.close()

        logger.info(f"Idea executor completed: task_id={task.task_id}, idea_task_id={idea_task_id}")

        return {
            'idea_task_id': idea_task_id,
            'status': 'submitted'
        }

    except Exception as e:
        logger.error(f"Idea executor failed: task_id={task.task_id}, error={e}")
        raise
