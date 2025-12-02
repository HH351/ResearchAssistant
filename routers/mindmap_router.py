import logging
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
import sys
from pathlib import Path

# 配置日志
logger = logging.getLogger(__name__)
sys.path.append('..')
from database import get_db
from models import User, Paper, MindmapNode, MindmapSummary, MindmapArrow, NodeNote, PaperFigure, Session as SessionModel
from schemas import ParsePDFRequest, MindmapNodeResponse
from auth import get_current_user, auth_integral_consume
from config import settings
from dependencies import get_mind_service
from services.ai_service_client import (
    AIServiceError,
    ServiceClientError,
    ServiceError,
    ServiceTimeoutError,
    ServiceRateLimitError
)
from services.mind_service import MindService
from services.task_queue import QueueFullError
from typing import List, Dict
from urllib.parse import urlparse
from utils.file_storage import save_node_content, save_node_bounding_box

router = APIRouter(prefix="/mindmap", tags=["思维导图"])


def is_http_url(url: str) -> bool:
    """
    检查字符串是否为 HTTP/HTTPS URL。

    Args:
        url: 要检查的 URL 字符串

    Returns:
        True 如果是 HTTP/HTTPS URL，False 否则
    """
    if not url:
        return False
    parsed = urlparse(url)
    return bool(parsed.scheme and parsed.netloc and parsed.scheme in ['http', 'https'])


def is_file_path(path: str) -> bool:
    """
    检查字符串是否为文件系统路径。

    Args:
        path: 要检查的路径字符串

    Returns:
        True 如果是文件路径（以 '/' 开头或者是本地文件路径），False 否则
    """
    if not path:
        return False
    # 以 '/' 开头，或者是相对路径（如 'uploads/paper.pdf'）
    return path.startswith('/') or '/' in path or path.startswith('.') or '\\' in path

# 节点ID计数器工厂（请求级隔离，避免并发冲突）
def create_node_id_generator():
    """创建请求级别的节点ID生成器（闭包方式实现线程安全）"""
    counter = [0]  # 使用可变容器实现闭包
    def generate():
        counter[0] += 1
        return f"node_{counter[0]}"
    return generate

# 转换Mind API节点格式到内部格式
def transform_mind_api_node(api_node: Dict, level: int, generate_node_id) -> Dict:
    """将Mind API节点格式转换为内部格式

    Args:
        api_node: Mind API返回的节点数据
        level: 节点层级
        generate_node_id: 节点ID生成函数（由create_node_id_generator创建）
    """
    return {
        'id': generate_node_id(),  # Generate short unique ID using request-scoped generator
        'topic': api_node.get('label', ''),
        'content': api_node.get('sourceText', api_node.get('label', '')),
        'bounding_box': api_node.get('bbox', {}),
        'page_number': api_node.get('pages', [])[0] if api_node.get('pages') else None,
        'source_ids': api_node.get('sourceId', []),  # e.g., ["P1.B3", "P1.B8"]
        'tags': None,  # Mind API doesn't provide tags
        'emoji': None, # Mind API doesn't provide emoji
        'children': [transform_mind_api_node(child, level + 1, generate_node_id) for child in api_node.get('children', [])]
    }

# 递归处理节点树并存储
async def process_nodes(
    db: Session,
    paper_id: str,
    node: Dict,
    node_id_map: Dict[str, str],
    parent_db_id: str = None,
    level: int = 1,
    order_index: int = 0
):
    """递归处理节点树并存储（使用文件系统存储大型内容）"""
    # 准备文件路径字段
    content_path = None
    bounding_box_path = None

    # 生成节点ID用于文件命名
    new_node_id = node['id']

    try:
        # 保存内容到文件（如果存在）
        content_data = node.get('content', node.get('topic', ''))
        if content_data:
            content_path = save_node_content(paper_id, new_node_id, content_data)
            logger.debug(f"Saved content for node {new_node_id} to {content_path}")

        # 保存边界框到文件（如果存在）
        bbox_data = node.get('bounding_box')
        if bbox_data:
            bounding_box_path = save_node_bounding_box(paper_id, new_node_id, bbox_data)
            logger.debug(f"Saved bounding box for node {new_node_id} to {bounding_box_path}")

    except Exception as e:
        logger.error(f"Failed to save files for node {new_node_id}: {e}")
        # 回滚文件系统操作（如果需要）
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save mindmap node files: {str(e)}"
        )

    # 创建数据库记录（仅存储元数据和文件路径）
    new_node = MindmapNode(
        paper_id=paper_id,
        node_id=new_node_id,
        level=level,
        node_type='root' if level == 1 else 'main' if level == 2 else 'sub',
        title=node['topic'],
        content_path=content_path,  # 文件路径替代直接存储内容
        bounding_box_path=bounding_box_path,  # 文件路径替代直接存储边界框
        source_ids=node.get('source_ids'),  # e.g., ["P1.B3", "P1.B8"]
        tags=node.get('tags'),
        emoji=node.get('emoji'),
        page_number=node.get('page_number'),
        parent_node_id=parent_db_id,
        order_index=order_index
    )
    db.add(new_node)
    db.flush()

    # 保存映射
    node_id_map[new_node_id] = new_node.id

    # 递归处理子节点
    if node.get('children'):
        for i, child in enumerate(node['children']):
            await process_nodes(
                db, paper_id, child, node_id_map,
                new_node.id, level + 1, i
            )

@router.post("/parse")
async def parse_pdf_to_mindmap(
    request: ParsePDFRequest,
    mind_service: MindService = Depends(get_mind_service),
    current_user: User = Depends(get_current_user),
    auth_result: dict = Depends(auth_integral_consume(event_value=settings.PHOTON_COST_MINDMAP)),
    db: Session = Depends(get_db)
):
    """
    解析PDF生成思维导图（调用Mind API服务）- 异步模式

    提交任务后立即返回task_id，前端需要轮询 /mindmap/progress/{task_id} 查询进度

    支持两种PDF来源：
    1. HTTP/HTTPS URL - 在线PDF文件，直接使用URL提交
    2. 文件系统路径 - 本地PDF文件，通过文件上传方式

    不支持：相对API endpoint路径（如 /papers/xxx/pdf），
    因为这些endpoint可能需要认证，Mind API无法访问

    当任务队列启用时，返回值包含队列位置信息：
    - queue_position: 当前队列位置 (1表示即将处理)
    - estimated_wait_seconds: 预估等待时间
    """
    try:
        # 获取论文信息
        paper = db.query(Paper).filter(Paper.id == request.paper_id).first()
        if not paper:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="论文不存在"
            )

        # Use pdf_file_path (local file) or pdf_url (remote URL) for Mind API
        # Priority: pdf_file_path > pdf_storage_url > pdf_url
        pdf_source = paper.pdf_file_path or paper.pdf_storage_url or paper.pdf_url

        # Resolve storage path to absolute when needed
        if paper.pdf_storage_url and not paper.pdf_file_path:
            storage_path = Path(paper.pdf_storage_url)
            if not storage_path.is_absolute():
                storage_path = storage_path.resolve()
            pdf_source = str(storage_path)

        if not pdf_source:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="无可用的PDF来源。该论文既没有本地文件也没有远程URL。"
            )

        # Validate local file existence
        source_is_url = is_http_url(pdf_source)
        if not source_is_url:
            local_path = Path(pdf_source)
            if not local_path.is_file():
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="本地PDF文件不存在或无法访问，请重新上传后重试。"
                )
            pdf_source = str(local_path)

        # Prefer queue if可用，否则回退为直接提交
        use_queue = settings.ENABLE_TASK_QUEUE
        if use_queue:
            try:
                from services.task_queue_manager import get_queue_manager
                queue_manager = get_queue_manager()
                stats = await queue_manager.get_stats_async()
                workers = stats.get("workers", {})
                queues = stats.get("queues", {})
                mindmap_worker_running = workers.get("mindmap", {}).get("running")
                mindmap_queue_ready = queues.get("mindmap") is not None
                if not (mindmap_worker_running and mindmap_queue_ready):
                    logger.warning("Mindmap queue not running, fallback to direct submission")
                    use_queue = False
            except Exception as e:
                logger.warning(f"Queue status check failed, fallback to direct submission: {e}")
                use_queue = False

        if use_queue:
            try:
                return await _submit_via_queue(
                    paper_id=request.paper_id,
                    pdf_source=pdf_source,
                    is_url=source_is_url,
                    user_id=current_user.user_id,
                    db=db,
                    force=request.force
                )
            except Exception as e:
                logger.warning(f"Queue submission failed, fallback to direct submission: {e}")
                use_queue = False

        # Direct submission (queue disabled)
        # Determine PDF source type and use appropriate Mind API method
        if source_is_url:
            # HTTP/HTTPS URL - use submit_pdf_url (e.g., https://arxiv.org/pdf/...)
            task_info = await mind_service.submit_pdf_url(pdf_source)
        else:
            # File system path - use upload_pdf_file (e.g., /home/user/project/uploads/file.pdf)
            task_info = await mind_service.upload_pdf_file(pdf_source)

        task_id = task_info.get('task_id')
        if not task_id:
            raise Exception('Mind API did not return a task_id')

        # 将 task_id 保存到 paper，支持页面刷新后恢复进度
        paper.mindmap_task_id = task_id
        db.commit()

        # 立即返回task_id，不等待完成
        return {
            'data': {
                'task_id': task_id,
                'status': 'pending',
                'message': '思维导图生成任务已提交，请轮询进度'
            }
        }

    except QueueFullError:
        # Return 503 with Retry-After header when queue is full
        return JSONResponse(
            status_code=503,
            content={
                "detail": "服务繁忙，请稍后重试",
                "retry_after": 60,
                "message": "当前思维导图任务队列已满，请60秒后重试"
            },
            headers={"Retry-After": "60"}
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"提交思维导图生成任务失败: {str(e)}"
        )


async def _submit_via_queue(
    paper_id: str,
    pdf_source: str,
    is_url: bool,
    user_id: str,
    db: Session,
    force: bool = False
) -> dict:
    """Submit mindmap task via queue system."""
    from services.task_queue_manager import get_queue_manager

    queue_manager = get_queue_manager()

    # Submit to queue
    result = await queue_manager.submit(
        task_type="mindmap",
        user_id=user_id,
        resource_id=paper_id,
        params={
            "paper_id": paper_id,
            "pdf_source": pdf_source,
            "is_url": is_url
        },
        force=force
    )

    # Build response with queue info
    response_data = {
        'task_id': result.task_id,
        'status': result.status,
        'message': result.message
    }

    # Include queue position info if available
    if result.queue_position is not None:
        response_data['queue_position'] = result.queue_position
    if result.estimated_wait_seconds is not None:
        response_data['estimated_wait_seconds'] = result.estimated_wait_seconds

    # Indicate if this is a duplicate request
    if result.is_duplicate:
        response_data['is_duplicate'] = True
        response_data['message'] = '已有相同任务在处理中'

    return {'data': response_data}


@router.get("/progress/{task_id}")
async def get_mindmap_progress(
    task_id: str,
    mind_service: MindService = Depends(get_mind_service),
    current_user: User = Depends(get_current_user),
    # auth_result: dict = Depends(auth_integral_consume()),
    db: Session = Depends(get_db)
):
    """
    查询思维导图生成进度

    返回格式：
    {
        "data": {
            "task_id": "xxx",
            "status": "queued" | "pending" | "processing" | "completed" | "failed",
            "progress": 0-100,
            "message": "状态描述",
            "queue_position": 可选，队列位置,
            "estimated_wait_seconds": 可选，预估等待时间
        }
    }
    """
    try:
        # Check if this is a queue task (starts with "task_")
        if settings.ENABLE_TASK_QUEUE and task_id.startswith("task_"):
            from services.task_queue_manager import get_queue_manager

            queue_manager = get_queue_manager()
            queue_status = await queue_manager.get_status(task_id)

            if queue_status:
                # If queue task completed successfully with a mind_task_id,
                # we need to check the actual Mind API task status
                if queue_status.status == 'completed' and queue_status.result:
                    mind_task_id = queue_status.result.get('mind_task_id')
                    if mind_task_id:
                        # Query Mind API for the real task status
                        try:
                            mind_status = await mind_service.get_task_status(mind_task_id, detail=False)
                            status_value = mind_status.get('status', 'unknown')
                            logger.info(f"[mindmap_progress] queue_task={task_id}, mind_task={mind_task_id}, mind_status={status_value}")

                            return {
                                'data': {
                                    'task_id': task_id,
                                    'mind_task_id': mind_task_id,
                                    'status': status_value,
                                    'progress': _calculate_progress(status_value),
                                    'message': mind_status.get('message', '思维导图生成中')
                                }
                            }
                        except ServiceClientError as e:
                            # Mind API task not found (404) - task expired
                            if getattr(e, 'status_code', None) == 404:
                                logger.warning(f"Mind API task {mind_task_id} expired, returning failed status")
                                # Clear the expired task_id from database and dedup cache
                                try:
                                    paper = db.query(Paper).filter(Paper.mindmap_task_id == mind_task_id).first()
                                    if paper:
                                        paper.mindmap_task_id = None
                                        db.commit()
                                        logger.info(f"Cleared expired mindmap_task_id from paper {paper.id}")

                                        # Clear dedup cache to allow new task submission
                                        if settings.ENABLE_TASK_QUEUE:
                                            try:
                                                from services.task_queue_manager import get_queue_manager
                                                from services.dedup_cache import DedupCache
                                                queue_manager = get_queue_manager()
                                                if queue_manager._dedup_cache:
                                                    dedup_key = DedupCache.make_key(
                                                        current_user.user_id, paper.id, "mindmap"
                                                    )
                                                    await queue_manager._dedup_cache.delete(dedup_key)
                                                    logger.info(f"Cleared dedup cache for paper {paper.id}")
                                            except Exception as dedup_err:
                                                logger.warning(f"Failed to clear dedup cache: {dedup_err}")
                                except Exception as clear_err:
                                    logger.warning(f"Failed to clear expired task_id: {clear_err}")
                                return {
                                    'data': {
                                        'task_id': task_id,
                                        'mind_task_id': mind_task_id,
                                        'status': 'failed',
                                        'progress': 0,
                                        'message': '思维导图任务已过期，请重新生成'
                                    }
                                }
                            logger.warning(f"Failed to get Mind API status for {mind_task_id}: {e}")
                        except Exception as e:
                            logger.warning(f"Failed to get Mind API status for {mind_task_id}: {e}")

                response_data = {
                    'task_id': task_id,
                    'status': queue_status.status,
                    'progress': _calculate_progress(queue_status.status),
                    'message': queue_status.message
                }

                # Include queue position if still queued
                if queue_status.queue_position is not None:
                    response_data['queue_position'] = queue_status.queue_position
                if queue_status.estimated_wait_seconds is not None:
                    response_data['estimated_wait_seconds'] = queue_status.estimated_wait_seconds

                # If completed, include result info
                if queue_status.result:
                    mind_task_id = queue_status.result.get('mind_task_id')
                    if mind_task_id:
                        response_data['mind_task_id'] = mind_task_id

                # If failed, include error
                if queue_status.error:
                    response_data['error'] = queue_status.error

                return {'data': response_data}

        # Query Mind API task status directly
        task_status = await mind_service.get_task_status(task_id, detail=False)

        # 转换Mind API状态格式到统一格式
        status_value = task_status.get('status', 'unknown')
        logger.info(f"[mindmap_progress] task_id={task_id} status={status_value}")

        return {
            'data': {
                'task_id': task_id,
                'status': status_value,
                'progress': _calculate_progress(status_value),
                'message': task_status.get('message', '')
            }
        }

    except ServiceClientError as e:
        # 任务不存在或已过期，返回失败状态避免前端500
        if getattr(e, 'status_code', None) == 404:
            logger.warning(f"Mindmap task not found or expired: {task_id}")
            # Clear the expired task_id from database
            try:
                paper = db.query(Paper).filter(Paper.mindmap_task_id == task_id).first()
                if paper:
                    paper.mindmap_task_id = None
                    db.commit()
                    logger.info(f"Cleared expired mindmap_task_id from paper {paper.id}")
            except Exception as clear_err:
                logger.warning(f"Failed to clear expired task_id: {clear_err}")
            return {
                'data': {
                    'task_id': task_id,
                    'status': 'failed',
                    'progress': 0,
                    'message': '思维导图任务不存在或已过期，请重新生成'
                }
            }
        logger.error(f"Mind API client error when querying progress: {e}")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"查询进度失败: {getattr(e, 'message', str(e))}"
        )
    except (ServiceError, ServiceTimeoutError, ServiceRateLimitError, AIServiceError) as e:
        logger.error(f"Mind API error when querying progress for task {task_id}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"查询进度失败: {str(e)}"
        )
    except Exception as e:
        logger.exception(f"Unexpected error when querying mindmap progress for task {task_id}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"查询进度失败: {str(e)}"
        )


def _calculate_progress(status: str) -> int:
    """Calculate progress percentage based on status."""
    progress_map = {
        'queued': 5,
        'pending': 10,
        'running': 30,
        'processing': 50,
        'completed': 100,
        'failed': 0
    }
    return progress_map.get(status, 0)


@router.post("/complete/{task_id}")
async def complete_mindmap_generation(
    task_id: str,
    paper_id: str,
    mind_service: MindService = Depends(get_mind_service),
    current_user: User = Depends(get_current_user),
    # auth_result: dict = Depends(auth_integral_consume()),
    db: Session = Depends(get_db)
):
    """
    完成思维导图生成，保存结果到数据库

    当前端轮询发现任务完成后，调用此接口保存结果
    """
    try:
        # 获取论文信息
        paper = db.query(Paper).filter(Paper.id == paper_id).first()
        if not paper:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="论文不存在"
            )

        # 确定真正的 Mind API task_id
        # 如果传入的是队列任务ID（以 task_ 开头），需要获取真正的 mind_task_id
        actual_task_id = task_id
        if task_id.startswith("task_"):
            # 优先使用 paper.mindmap_task_id
            if paper.mindmap_task_id:
                actual_task_id = paper.mindmap_task_id
                logger.info(f"Using paper.mindmap_task_id={actual_task_id} instead of queue task_id={task_id}")
            else:
                # paper.mindmap_task_id 为空，尝试从队列状态获取
                if settings.ENABLE_TASK_QUEUE:
                    from services.task_queue_manager import get_queue_manager
                    queue_manager = get_queue_manager()
                    queue_status = await queue_manager.get_status(task_id)
                    if queue_status and queue_status.result:
                        mind_task_id = queue_status.result.get('mind_task_id')
                        if mind_task_id:
                            actual_task_id = mind_task_id
                            logger.info(f"Using mind_task_id={actual_task_id} from queue result for task_id={task_id}")

        # 获取任务结果（详细信息）
        try:
            result = await mind_service.get_task_status(actual_task_id, detail=True)
        except ServiceClientError as e:
            # 任务不存在/过期
            if getattr(e, 'status_code', None) == 404:
                paper.mindmap_task_id = None
                db.commit()
                logger.warning(f"Mind API task {actual_task_id} not found, cleared paper.mindmap_task_id")

                # 清除 dedup cache 以允许重新生成
                try:
                    if settings.ENABLE_TASK_QUEUE:
                        from services.task_queue_manager import get_queue_manager
                        from services.dedup_cache import DedupCache
                        queue_manager = get_queue_manager()
                        if queue_manager._dedup_cache:
                            dedup_key = DedupCache.make_key(current_user.user_id, paper_id, "mindmap")
                            await queue_manager._dedup_cache.delete(dedup_key)
                            logger.info(f"Cleared dedup cache after 404 in complete: paper_id={paper_id}")
                except Exception as cache_err:
                    logger.warning(f"Failed to clear dedup cache in complete 404: {cache_err}")

                raise HTTPException(
                    status_code=status.HTTP_410_GONE,
                    detail="思维导图生成任务已过期，请重新生成"
                )
            logger.error(f"Mind API client error when fetching task result: {e}")
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"获取任务结果失败: {getattr(e, 'message', str(e))}"
            )
        except (ServiceError, ServiceTimeoutError, ServiceRateLimitError, AIServiceError) as e:
            logger.error(f"Mind API error when fetching task result for {actual_task_id}", exc_info=True)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"获取任务结果失败: {str(e)}"
            )
        except Exception as e:
            logger.exception(f"Unexpected error when fetching task result for {actual_task_id}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"获取任务结果失败: {str(e)}"
            )

        # Transform Mind API response to internal format
        mindmap_data = mind_service.transform_mindmap_response(result)

        if not mindmap_data.get('nodeData'):
            raise Exception('Mind API did not return valid mindmap data')

        # Transform Mind API node format to internal format
        # Mind API returns nodes with 'label', 'children', etc.
        # Internal format expects 'id', 'topic', 'children', etc.

        # Create request-scoped node ID generator (thread-safe, no race condition)
        generate_node_id = create_node_id_generator()

        transformed_node = transform_mind_api_node(mindmap_data['nodeData'], 1, generate_node_id)

        # 删除旧数据
        db.query(MindmapNode).filter(MindmapNode.paper_id == paper_id).delete()
        db.query(MindmapSummary).filter(MindmapSummary.paper_id == paper_id).delete()
        db.query(MindmapArrow).filter(MindmapArrow.paper_id == paper_id).delete()
        db.query(PaperFigure).filter(PaperFigure.paper_id == paper_id).delete()

        # 存储节点
        node_id_map = {}
        await process_nodes(db, paper_id, transformed_node, node_id_map)

        # 存储总结节点
        if mindmap_data.get('summaries'):
            for summary in mindmap_data['summaries']:
                new_summary = MindmapSummary(
                    paper_id=paper_id,
                    summary_id=summary['id'],
                    label=summary['label'],
                    parent_node_id=summary['parent'],
                    start_index=summary['start'],
                    end_index=summary['end']
                )
                db.add(new_summary)

        # 存储箭头连接（如果外部服务提供）
        if mindmap_data.get('arrows'):
            for arrow in mindmap_data['arrows']:
                new_arrow = MindmapArrow(
                    paper_id=paper_id,
                    arrow_id=arrow['id'],
                    label=arrow['label'],
                    from_node_id=arrow['from'],
                    to_node_id=arrow['to'],
                    delta1=arrow.get('delta1', {'x': 50, 'y': 50}),
                    delta2=arrow.get('delta2', {'x': 50, 'y': 50}),
                    bidirectional=arrow.get('bidirectional', False)
                )
                db.add(new_arrow)

        # 从父子关系自动生成箭头（补充Mind API未提供的arrows）
        # 查询所有有父节点的节点
        logger.debug("=" * 80)
        logger.debug(f"Starting arrow generation for paper_id: {paper_id}")
        logger.debug("=" * 80)

        nodes_with_parent = db.query(MindmapNode).filter(
            MindmapNode.paper_id == paper_id,
            MindmapNode.parent_node_id.isnot(None)
        ).all()

        logger.debug(f"Found {len(nodes_with_parent)} nodes with parent_node_id")

        if len(nodes_with_parent) == 0:
            logger.warning("No nodes with parent_node_id found!")
            # 检查所有节点的parent_node_id
            all_nodes = db.query(MindmapNode).filter(
                MindmapNode.paper_id == paper_id
            ).all()
            logger.debug(f"Total nodes for paper: {len(all_nodes)}")
            for i, n in enumerate(all_nodes[:10]):  # 输出前10个节点查看
                logger.debug(f"Node {i+1}: id={n.id}, node_id={n.node_id}, parent_node_id={n.parent_node_id}")

        # 为每个父子关系创建箭头
        arrow_counter = 1
        arrows_created = 0

        for i, node in enumerate(nodes_with_parent):
            logger.debug(f"Processing node {i+1}/{len(nodes_with_parent)}:")
            logger.debug(f"  Node ID (db): {node.id}")
            logger.debug(f"  Node ID (node_id): {node.node_id}")
            logger.debug(f"  Parent Node ID (db): {node.parent_node_id}")

            # 获取父节点的node_id
            parent_node = db.query(MindmapNode).filter(
                MindmapNode.id == node.parent_node_id
            ).first()

            if not parent_node:
                logger.error("Parent node not found in database!")
                continue

            logger.debug(f"  Found parent node:")
            logger.debug(f"    Parent ID (db): {parent_node.id}")
            logger.debug(f"    Parent ID (node_id): {parent_node.node_id}")

            if parent_node and parent_node.node_id:
                arrow_id = f"arrow_{arrow_counter}"
                logger.debug(f"  Creating arrow: {arrow_id}")
                logger.debug(f"    from_node_id: {parent_node.node_id}")
                logger.debug(f"    to_node_id: {node.node_id}")

            if parent_node and parent_node.node_id:
                arrow_id = f"arrow_{arrow_counter}"
                new_arrow = MindmapArrow(
                    paper_id=paper_id,
                    arrow_id=arrow_id,
                    label=None,  # 层级关系箭头不需要标签
                    from_node_id=parent_node.node_id,
                    to_node_id=node.node_id,
                    delta1=None,
                    delta2=None,
                    bidirectional=False
                )
                db.add(new_arrow)
                arrow_counter += 1
                arrows_created += 1
            else:
                logger.warning("Parent node has no node_id! Skipping.")

        logger.debug("=" * 80)
        logger.info(f"Arrow generation complete: created {arrows_created} arrows")
        logger.debug("=" * 80)

        # 存储提取的Figure元数据（用于图文总结功能）
        figures_saved = 0
        if mindmap_data.get('figures'):
            for fig in mindmap_data['figures']:
                new_figure = PaperFigure(
                    paper_id=paper_id,
                    figure_number=fig.get('figure_number', 0),
                    image_path=fig.get('image_path', ''),
                    caption=fig.get('caption'),
                    page_number=fig.get('page_number'),
                    source_id=fig.get('source_id')  # e.g., "P1.B5"
                )
                db.add(new_figure)
                figures_saved += 1
            logger.info(f"Saved {figures_saved} figures for paper {paper_id}")

        # 任务完成，清除 task_id
        paper.mindmap_task_id = None
        db.commit()

        # 清除 dedup cache 以允许后续重新生成
        try:
            if settings.ENABLE_TASK_QUEUE:
                from services.task_queue_manager import get_queue_manager
                from services.dedup_cache import DedupCache
                queue_manager = get_queue_manager()
                if queue_manager._dedup_cache:
                    dedup_key = DedupCache.make_key(current_user.user_id, paper_id, "mindmap")
                    await queue_manager._dedup_cache.delete(dedup_key)
                    logger.info(f"Cleared dedup cache after complete success: paper_id={paper_id}")
        except Exception as cache_err:
            logger.warning(f"Failed to clear dedup cache in complete: {cache_err}")

        return {
            'data': {
                'success': True,
                'message': '思维导图保存成功',
                'nodeCount': len(mindmap_data.get('nodeData', {}).get('children', []))
            }
        }

    except HTTPException:
        db.rollback()
        # 任务失败时也清除 task_id
        try:
            paper.mindmap_task_id = None
            db.commit()
        except:
            pass
        raise
    except Exception as e:
        db.rollback()
        # 任务失败时也清除 task_id
        try:
            paper.mindmap_task_id = None
            db.commit()
        except:
            pass
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"保存思维导图失败: {str(e)}"
        )

@router.get("/{paper_id}/nodes", response_model=List[MindmapNodeResponse])
async def get_mindmap_nodes(
    paper_id: str,
    current_user: User = Depends(get_current_user),
    # auth_result: dict = Depends(auth_integral_consume()),
    db: Session = Depends(get_db)
):
    """获取论文的思维导图节点"""
    nodes = db.query(MindmapNode).filter(MindmapNode.paper_id == paper_id).all()

    logger.debug(f"GET /mindmap/{paper_id}/nodes")
    logger.debug(f"返回节点数量: {len(nodes)}")
    if nodes:
        logger.debug(f"样例节点 #1: id={nodes[0].id}, node_id={nodes[0].node_id}, title={nodes[0].title}, parent_node_id={nodes[0].parent_node_id}")
        if len(nodes) > 1:
            logger.debug(f"样例节点 #2: id={nodes[1].id}, node_id={nodes[1].node_id}, title={nodes[1].title}, parent_node_id={nodes[1].parent_node_id}")

    return nodes

@router.get("/{paper_id}/summaries")
async def get_mindmap_summaries(
    paper_id: str,
    current_user: User = Depends(get_current_user),
    # auth_result: dict = Depends(auth_integral_consume()),
    db: Session = Depends(get_db)
):
    """获取论文的思维导图总结节点"""
    summaries = db.query(MindmapSummary).filter(MindmapSummary.paper_id == paper_id).all()
    return summaries

@router.get("/{paper_id}/arrows")
async def get_mindmap_arrows(
    paper_id: str,
    current_user: User = Depends(get_current_user),
    # auth_result: dict = Depends(auth_integral_consume()),
    db: Session = Depends(get_db)
):
    """获取论文的思维导图箭头"""
    logger.debug(f"API Call: GET /mindmap/{paper_id}/arrows")
    logger.debug(f"User: {current_user.user_id}")

    arrows = db.query(MindmapArrow).filter(MindmapArrow.paper_id == paper_id).all()

    logger.debug(f"Retrieved {len(arrows)} arrows from database")

    if len(arrows) > 0:
        logger.debug(f"Showing first 5 arrows:")
        for i, arrow in enumerate(arrows[:5]):
            logger.debug(f"  Arrow {i+1}: id={arrow.id}, arrow_id={arrow.arrow_id}, from={arrow.from_node_id}, to={arrow.to_node_id}, label={arrow.label}")
    else:
        logger.warning("No arrows found for this paper!")

    return arrows


# ============== Node Notes API ==============

@router.get("/{paper_id}/notes")
async def get_paper_notes(
    paper_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """获取论文的所有节点笔记"""
    notes = db.query(NodeNote).filter(
        NodeNote.paper_id == paper_id,
        NodeNote.user_id == current_user.id
    ).order_by(NodeNote.updated_at.desc()).all()

    return [
        {
            "id": note.id,
            "paper_id": note.paper_id,
            "node_id": note.node_id,
            "note_text": note.note_text,
            "note_type": note.note_type,
            "created_at": note.created_at.isoformat() if note.created_at else None,
            "updated_at": note.updated_at.isoformat() if note.updated_at else None
        }
        for note in notes
    ]


@router.get("/{paper_id}/nodes/{node_id}/notes")
async def get_node_notes(
    paper_id: str,
    node_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """获取特定节点的笔记"""
    notes = db.query(NodeNote).filter(
        NodeNote.paper_id == paper_id,
        NodeNote.node_id == node_id,
        NodeNote.user_id == current_user.id
    ).order_by(NodeNote.updated_at.desc()).all()

    return [
        {
            "id": note.id,
            "paper_id": note.paper_id,
            "node_id": note.node_id,
            "note_text": note.note_text,
            "note_type": note.note_type,
            "created_at": note.created_at.isoformat() if note.created_at else None,
            "updated_at": note.updated_at.isoformat() if note.updated_at else None
        }
        for note in notes
    ]


@router.post("/{paper_id}/nodes/{node_id}/notes")
async def create_node_note(
    paper_id: str,
    node_id: str,
    note_data: dict,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """创建节点笔记"""
    # 验证论文存在
    paper = db.query(Paper).filter(Paper.id == paper_id).first()
    if not paper:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="论文不存在"
        )

    note_text = note_data.get("note_text", "").strip()
    if not note_text:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="笔记内容不能为空"
        )

    new_note = NodeNote(
        paper_id=paper_id,
        node_id=node_id,
        user_id=current_user.id,
        note_text=note_text,
        note_type=note_data.get("note_type", "note")
    )
    db.add(new_note)
    db.commit()
    db.refresh(new_note)

    return {
        "id": new_note.id,
        "paper_id": new_note.paper_id,
        "node_id": new_note.node_id,
        "note_text": new_note.note_text,
        "note_type": new_note.note_type,
        "created_at": new_note.created_at.isoformat() if new_note.created_at else None,
        "updated_at": new_note.updated_at.isoformat() if new_note.updated_at else None
    }


@router.put("/notes/{note_id}")
async def update_node_note(
    note_id: str,
    note_data: dict,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """更新节点笔记"""
    note = db.query(NodeNote).filter(
        NodeNote.id == note_id,
        NodeNote.user_id == current_user.id
    ).first()

    if not note:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="笔记不存在"
        )

    note_text = note_data.get("note_text", "").strip()
    if not note_text:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="笔记内容不能为空"
        )

    note.note_text = note_text
    if "note_type" in note_data:
        note.note_type = note_data["note_type"]

    db.commit()
    db.refresh(note)

    return {
        "id": note.id,
        "paper_id": note.paper_id,
        "node_id": note.node_id,
        "note_text": note.note_text,
        "note_type": note.note_type,
        "created_at": note.created_at.isoformat() if note.created_at else None,
        "updated_at": note.updated_at.isoformat() if note.updated_at else None
    }


@router.delete("/notes/{note_id}")
async def delete_node_note(
    note_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """删除节点笔记

    如果删除的是会话总结类型的笔记（session_summary），则标记该会话为 summary_dismissed，
    表示用户不想要这个会话的自动总结。
    """
    note = db.query(NodeNote).filter(
        NodeNote.id == note_id,
        NodeNote.user_id == current_user.id
    ).first()

    if not note:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="笔记不存在"
        )

    # 如果是会话总结类型的笔记，标记对应会话为已忽略
    if note.note_type == "session_summary" and note.session_id:
        session = db.query(SessionModel).filter(SessionModel.id == note.session_id).first()
        if session:
            session.summary_dismissed = True

    db.delete(note)
    db.commit()

    return {"message": "笔记已删除"}
