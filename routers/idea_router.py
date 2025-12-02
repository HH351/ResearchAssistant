from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
import logging
import sys
sys.path.append('..')
from database import get_db
from models import User, Paper, IdeaCard, IdeaGenerationTask
from schemas import (
    AIIdeaRequest, NoveltyCheckRequest, IdeaCardCreate, IdeaCardResponse,
    TaskConfig, TaskStatusResponse, TaskFeedbackRequest,
    IdeaGenerationTaskCreate, IdeaGenerationTaskResponse
)
from auth import get_current_user, auth_integral_consume
from config import settings
from dependencies import get_idea_service, get_search_service
from services.idea_service import IdeaService
from services.search_service import SearchService
from services.ai_service_client import AIServiceError, ServiceTimeoutError, ServiceRateLimitError, ServiceError, ServiceClientError
from services.task_queue import QueueFullError
from typing import List
import uuid

router = APIRouter(prefix="/ideas", tags=["研究想法"])

logger = logging.getLogger(__name__)

@router.post("/generate", response_model=IdeaGenerationTaskResponse)
async def generate_ai_ideas(
    request: AIIdeaRequest,
    idea_service: IdeaService = Depends(get_idea_service),
    current_user: User = Depends(get_current_user),
    auth_result: dict = Depends(auth_integral_consume(event_value=settings.PHOTON_COST_IDEA_GENERATE)),
    db: Session = Depends(get_db)
):
    """
    提交研究想法生成任务到Idea API（基于单篇论文）

    当任务队列启用时，返回值包含队列位置信息：
    - queue_position: 当前队列位置 (1表示即将处理)
    - estimated_wait_seconds: 预估等待时间
    """
    try:
        # 验证论文存在
        paper = db.query(Paper).filter(Paper.id == request.paper_id).first()
        if not paper:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"论文不存在: {request.paper_id}"
            )

        # 构建任务配置（遵循 Idea_API.md）
        task_description = paper.title
        domain = paper.title
        background = paper.abstract or paper.title  # 使用摘要，如果没有摘要则用标题
        constraints = [request.constraints] if request.constraints else []

        task_config = {
            "task_description": task_description,
            "domain": domain,
            "background": background,
            "constraints": constraints
        }

        logger.info(f"Submitting idea generation task for paper: {paper.title[:50]}...")

        # Check if task queue is enabled
        if settings.ENABLE_TASK_QUEUE:
            return await _submit_idea_via_queue(
                paper_id=request.paper_id,
                task_config=task_config,
                user_id=current_user.user_id,
                user_db_id=current_user.id,
                workspace_id=paper.workspace_id
            )

        # Direct submission (queue disabled)
        idea_task_id = await idea_service.submit_task(task_config)

        # 创建本地任务记录
        local_task = IdeaGenerationTask(
            task_id=idea_task_id,
            user_id=current_user.id,
            workspace_id=paper.workspace_id,
            status='pending',
            config=task_config,
            current_progress=None,
            ideas_result=None
        )
        db.add(local_task)
        db.commit()
        db.refresh(local_task)

        logger.info(f"Task created: local_id={local_task.id}, idea_task_id={idea_task_id}")

        return IdeaGenerationTaskResponse(
            task_id=idea_task_id,
            message="Idea generation task started",
            status_url=f"/api/v1/ideas/tasks/{idea_task_id}"
        )

    except QueueFullError:
        # Return 503 with Retry-After header when queue is full
        return JSONResponse(
            status_code=503,
            content={
                "detail": "服务繁忙，请稍后重试",
                "retry_after": 120,
                "message": "当前想法生成任务队列已满，请120秒后重试"
            },
            headers={"Retry-After": "120"}
        )
    except ServiceTimeoutError as e:
        logger.error(f"Idea API timeout: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="连接Idea服务失败，请检查网络"
        )
    except ServiceRateLimitError as e:
        logger.error(f"Idea API rate limit: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="请求过于频繁，请稍后重试"
        )
    except ServiceError as e:
        logger.error(f"Idea API service error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="想法生成服务暂时不可用"
        )
    except ServiceClientError as e:
        logger.error(f"Idea API client error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"请求参数错误: {e.message}"
        )
    except AIServiceError as e:
        logger.error(f"Idea API error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"生成想法失败: {str(e)}"
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error in generate_ai_ideas: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"生成想法失败: {str(e)}"
        )


async def _submit_idea_via_queue(
    paper_id: str,
    task_config: dict,
    user_id: str,
    user_db_id: str,
    workspace_id: str
) -> IdeaGenerationTaskResponse:
    """Submit idea generation task via queue system."""
    from services.task_queue_manager import get_queue_manager

    queue_manager = get_queue_manager()

    # Submit to queue
    result = await queue_manager.submit(
        task_type="idea",
        user_id=user_id,
        resource_id=paper_id,
        params={
            "paper_id": paper_id,
            "task_config": task_config,
            "user_db_id": user_db_id,
            "workspace_id": workspace_id
        }
    )

    # Build response with queue info
    message = result.message
    if result.is_duplicate:
        message = '已有相同任务在处理中'

    # Add queue position to message if available
    if result.queue_position and result.queue_position > 1:
        message = f"任务排队中，前方还有 {result.queue_position - 1} 个任务"

    response = IdeaGenerationTaskResponse(
        task_id=result.task_id,
        message=message,
        status_url=f"/api/ideas/tasks/{result.task_id}"
    )

    # Note: IdeaGenerationTaskResponse schema may need to be extended
    # to include queue_position and estimated_wait_seconds
    # For now, we include the info in the message

    return response


@router.get("/tasks/{task_id}", response_model=TaskStatusResponse)
async def get_task_status(
    task_id: str,
    idea_service: IdeaService = Depends(get_idea_service),
    current_user: User = Depends(get_current_user),
    # auth_result: dict = Depends(auth_integral_consume()),
    db: Session = Depends(get_db)
):
    """查询任务状态"""
    try:
        # 从本地数据库查找任务
        local_task = db.query(IdeaGenerationTask).filter(
            IdeaGenerationTask.task_id == task_id
        ).first()

        if not local_task:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="任务不存在"
            )

        # 验证任务所有权
        if local_task.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="任务不存在"  # 不透露任务存在
            )

        # Get external_task_id from config (for queue-submitted tasks)
        # Queue tasks store Idea API task ID in config['external_task_id']
        # Direct tasks use task_id directly
        config = local_task.config or {}
        external_task_id = config.get('external_task_id', task_id)

        # 从Idea API获取最新状态
        status_response = await idea_service.get_task_status(external_task_id)
        logger.info(f"Idea API status response for {external_task_id}: status={status_response.get('status')}, progress={status_response.get('current_progress')[:100] if status_response.get('current_progress') else None}")

        # 更新本地任务记录
        local_task.status = status_response.get('status', local_task.status)
        local_task.current_progress = status_response.get('current_progress')

        # 如果任务完成，存储结果
        if status_response.get('status') == 'completed':
            local_task.ideas_result = status_response.get('current_ideas')

        db.commit()
        db.refresh(local_task)

        return TaskStatusResponse(
            task_id=task_id,  # Return the queue task_id that frontend expects
            status=local_task.status,
            current_progress=local_task.current_progress,
            current_ideas=status_response.get('current_ideas'),
            message=None
        )

    except ServiceClientError as e:
        if e.status_code == 404:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="任务不存在或已过期"
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"查询失败: {e.message}"
        )
    except AIServiceError as e:
        logger.error(f"Idea API error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="查询任务状态失败"
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error in get_task_status: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="查询任务状态失败"
        )


@router.post("/tasks/{task_id}/feedback")
async def submit_task_feedback(
    task_id: str,
    request: TaskFeedbackRequest,
    idea_service: IdeaService = Depends(get_idea_service),
    current_user: User = Depends(get_current_user),
    # auth_result: dict = Depends(auth_integral_consume()),
    db: Session = Depends(get_db)
):
    """提交用户反馈"""
    try:
        # 从本地数据库查找任务
        local_task = db.query(IdeaGenerationTask).filter(
            IdeaGenerationTask.task_id == task_id
        ).first()

        if not local_task:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="任务不存在"
            )

        # 验证任务所有权
        if local_task.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="任务不存在"
            )

        # 验证任务状态
        if local_task.status != 'awaiting_feedback':
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="任务状态不是 awaiting_feedback"
            )

        # Get external_task_id from config (for queue-submitted tasks)
        config = local_task.config or {}
        external_task_id = config.get('external_task_id', task_id)

        # 提交反馈到Idea API
        feedback_response = await idea_service.submit_feedback(
            task_id=external_task_id,
            feedback=request.feedback
        )

        # 更新本地任务状态
        local_task.status = 'running'
        db.commit()

        logger.info(f"Feedback submitted for task_id={task_id}")

        return {
            "task_id": task_id,
            "message": "Feedback submitted, processing in background",
            "status_url": f"/api/v1/ideas/tasks/{task_id}"
        }

    except ServiceClientError as e:
        if e.status_code == 404:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="任务不存在"
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"提交反馈失败: {e.message}"
        )
    except AIServiceError as e:
        logger.error(f"Idea API error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="提交反馈失败"
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error in submit_task_feedback: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="提交反馈失败"
        )


@router.post("/novelty-check")
async def check_novelty(
    request: NoveltyCheckRequest,
    search_service: SearchService = Depends(get_search_service),
    current_user: User = Depends(get_current_user),
    auth_result: dict = Depends(auth_integral_consume(event_value=settings.PHOTON_COST_IDEA_FEEDBACK)),
    db: Session = Depends(get_db)
):
    """检查研究想法的新颖性（使用Search Agent多源搜索）"""
    try:
        if not request.idea_title:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="缺少想法标题"
            )

        # 使用 SearchService 搜索相似论文
        results = await search_service.search_papers(
            query=request.idea_title,
            limit=10
        )

        # 计算新颖性评分（简化算法）
        paper_count = len(results)
        if paper_count > 20:
            novelty_score = 1
        elif paper_count > 10:
            novelty_score = 2
        elif paper_count > 5:
            novelty_score = 3
        elif paper_count > 2:
            novelty_score = 4
        else:
            novelty_score = 5

        # 格式化相似论文
        formatted_papers = []
        for result in results[:5]:
            formatted_papers.append({
                'title': result.title,
                'year': result.publication_year,
                'citation_count': result.citation_count,
                'abstract': (result.abstract[:200] if result.abstract else '')
            })

        return {
            'data': {
                'novelty_score': novelty_score,
                'similar_papers': formatted_papers,
                'message': f'发现 {paper_count} 篇相关论文'
            }
        }

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"新颖性检查失败: {str(e)}"
        )


@router.post("/", response_model=IdeaCardResponse)
async def create_idea_card(
    idea_data: IdeaCardCreate,
    current_user: User = Depends(get_current_user),
    # auth_result: dict = Depends(auth_integral_consume()),
    db: Session = Depends(get_db)
):
    """创建想法卡片"""
    new_idea = IdeaCard(
        **idea_data.dict(),
        user_id=current_user.id
    )
    db.add(new_idea)
    db.commit()
    db.refresh(new_idea)
    return new_idea


@router.get("/cards", response_model=List[IdeaCardResponse])
async def get_workspace_ideas(
    workspace_id: str,
    current_user: User = Depends(get_current_user),
    # auth_result: dict = Depends(auth_integral_consume()),
    db: Session = Depends(get_db)
):
    """获取工作空间的所有想法卡片"""
    ideas = db.query(IdeaCard).filter(
        IdeaCard.workspace_id == workspace_id,
        IdeaCard.user_id == current_user.id
    ).all()
    return ideas


@router.delete("/{idea_id}")
async def delete_idea_card(
    idea_id: str,
    current_user: User = Depends(get_current_user),
    # auth_result: dict = Depends(auth_integral_consume()),
    db: Session = Depends(get_db)
):
    """删除想法卡片"""
    idea = db.query(IdeaCard).filter(
        IdeaCard.id == idea_id,
        IdeaCard.user_id == current_user.id
    ).first()

    if not idea:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="想法卡片不存在"
        )

    db.delete(idea)
    db.commit()
    return {'message': '想法卡片已删除'}
