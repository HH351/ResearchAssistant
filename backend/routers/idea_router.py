from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
import logging
import sys
sys.path.append('..')
from database import get_db
from models import User, Paper, IdeaCard
from schemas import AIIdeaRequest, NoveltyCheckRequest, IdeaCardCreate, IdeaCardResponse
from auth import get_current_user
from config import settings
from dependencies import get_idea_service, get_search_service
from services.ai_service_client import AIServiceError, ServiceTimeoutError
from services.idea_service import IdeaService
from services.search_service import SearchService
from typing import List

router = APIRouter(prefix="/ideas", tags=["研究想法"])

logger = logging.getLogger(__name__)

@router.post("/generate")
async def generate_ai_ideas(
    request: AIIdeaRequest,
    idea_service: IdeaService = Depends(get_idea_service),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """AI协同生成研究想法（使用mock数据）"""
    try:
        # 验证输入
        if not request.papers or len(request.papers) == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="请至少选择一篇论文作为基础"
            )

        # 限制最大论文数量（避免token限制）
        max_papers = 10
        if len(request.papers) > max_papers:
            logger.info(f"Truncating paper list from {len(request.papers)} to {max_papers}")
            request.papers = request.papers[:max_papers]

        # 验证论文ID存在
        valid_papers = []
        for paper_id in request.papers:
            paper = db.query(Paper).filter(Paper.id == paper_id).first()
            if paper:
                valid_papers.append({
                    'paper_id': paper.id,
                    'title': paper.title,
                    'abstract': paper.abstract or ''
                })
            else:
                logger.info(f"Paper {paper_id} not found, skipping")

        if len(valid_papers) == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="未找到有效的论文"
            )

        # 使用 IdeaService 生成想法（当前为mock数据）
        ideas = await idea_service.generate_research_ideas(
            papers=valid_papers,
            research_interests=request.research_interests or ""
        )

        return {
            'data': {
                'ideas': ideas,
                'message': '这是示例Idea。实际部署中，此处会调用LLM API根据您选择的论文和研究兴趣生成定制化的研究想法。'
            }
        }

    except AIServiceError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"生成想法失败: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"生成想法失败: {str(e)}"
        )

@router.post("/novelty-check")
async def check_novelty(
    request: NoveltyCheckRequest,
    search_service: SearchService = Depends(get_search_service),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """检查研究想法的新颖性"""
    try:
        if not request.idea_title:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="缺少想法标题"
            )

        # 使用 SearchService 搜索相似论文
        results = await search_service.search_papers(
            query=request.idea_title,
            limit=10,
            offset=0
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

    except AIServiceError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"新颖性检查失败: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"新颖性检查失败: {str(e)}"
        )

@router.post("/", response_model=IdeaCardResponse)
async def create_idea_card(
    idea_data: IdeaCardCreate,
    current_user: User = Depends(get_current_user),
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
