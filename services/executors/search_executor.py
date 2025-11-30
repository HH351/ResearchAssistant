"""
Search Executor - Processes search tasks from the queue.

Creates search tasks via search agent API.
"""
import logging
from typing import Any

from services.task_queue import QueuedTask
from dependencies import get_search_service

logger = logging.getLogger(__name__)


async def search_executor(task: QueuedTask) -> Any:
    """
    Execute search task.

    This executor creates a search task via the search agent API.

    Args:
        task: QueuedTask with params containing:
            - query: Search query string
            - limit: Maximum results to return

    Returns:
        Dict with search agent task_id
    """
    query = task.params.get('query')
    limit = task.params.get('limit', 10)

    logger.info(f"Search executor starting: task_id={task.task_id}, query={query[:50] if query else ''}...")

    # Get Search service
    search_service = get_search_service()

    try:
        # Create async search task
        search_task_id = await search_service.create_task_async(
            query=query,
            limit=limit
        )

        logger.info(f"Search executor completed: task_id={task.task_id}, search_task_id={search_task_id}")

        return {
            'search_task_id': search_task_id,
            'query': query,
            'status': 'submitted'
        }

    except Exception as e:
        logger.error(f"Search executor failed: task_id={task.task_id}, error={e}")
        raise
