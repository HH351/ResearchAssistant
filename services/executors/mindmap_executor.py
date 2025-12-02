"""
Mindmap Executor - Processes mindmap generation tasks from the queue.

Submits PDF to Mind API and tracks the resulting task.
"""
import logging
from typing import Any

from database import SessionLocal
from models import Paper
from services.task_queue import QueuedTask
from services.mind_service import MindService
from dependencies import get_mind_service

logger = logging.getLogger(__name__)


async def mindmap_executor(task: QueuedTask) -> Any:
    """
    Execute mindmap generation task.

    This executor submits the PDF to Mind API and updates
    the paper's mindmap_task_id for frontend polling.

    Args:
        task: QueuedTask with params containing:
            - paper_id: Paper identifier
            - pdf_source: PDF URL or file path
            - is_url: Whether pdf_source is a URL

    Returns:
        Dict with Mind API task_id
    """
    paper_id = task.params.get('paper_id')
    pdf_source = task.params.get('pdf_source')
    is_url = task.params.get('is_url', False)

    logger.info(f"Mindmap executor starting: task_id={task.task_id}, paper_id={paper_id}")

    # Get Mind service
    mind_service = get_mind_service()

    try:
        # Submit to Mind API based on source type
        if is_url:
            task_info = await mind_service.submit_pdf_url(pdf_source)
        else:
            task_info = await mind_service.upload_pdf_file(pdf_source)

        mind_task_id = task_info.get('task_id')
        if not mind_task_id:
            raise Exception('Mind API did not return a task_id')

        # Update paper with Mind API task_id using a new session
        db = SessionLocal()
        try:
            paper = db.query(Paper).filter(Paper.id == paper_id).first()
            if paper:
                paper.mindmap_task_id = mind_task_id
                db.commit()
                logger.info(f"Updated paper {paper_id} with mind_task_id={mind_task_id}")
        finally:
            db.close()

        logger.info(f"Mindmap executor completed: task_id={task.task_id}, mind_task_id={mind_task_id}")

        return {
            'mind_task_id': mind_task_id,
            'paper_id': paper_id,
            'status': 'submitted'
        }

    except Exception as e:
        logger.error(f"Mindmap executor failed: task_id={task.task_id}, error={e}")
        raise
