from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
import httpx
import sys
sys.path.append('..')
from database import get_db
from models import User, IdeaCard
from schemas import AIIdeaRequest, NoveltyCheckRequest, IdeaCardCreate, IdeaCardResponse
from auth import get_current_user
from config import settings
from typing import List

router = APIRouter(prefix="/ideas", tags=["研究想法"])

@router.post("/generate")
async def generate_ai_ideas(
    request: AIIdeaRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """AI协同生成研究想法"""
    try:
        if not request.papers or len(request.papers) == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="请至少选择一篇论文作为基础"
            )
        
        # 这里返回示例数据，实际部署中可以调用LLM API生成
        ideas = [
            {
                'title': '基于多模态学习的论文理解系统',
                'description': '结合视觉和文本信息，使用多模态Transformer架构，提升对论文图表和公式的理解能力。',
                'methodology': '1. 使用LayoutLM提取文档结构\n2. 融合图像编码器处理图表\n3. 设计跨模态注意力机制',
                'novelty_score': 4,
                'feasibility_score': 3
            },
            {
                'title': '层级化知识图谱构建方法',
                'description': '从论文中自动提取实体和关系，构建多层级的知识图谱，支持从宏观到微观的知识导航。',
                'methodology': '1. 使用NER识别专业术语\n2. 应用关系抽取算法\n3. 构建层级化图结构',
                'novelty_score': 3,
                'feasibility_score': 4
            },
            {
                'title': '个性化论文推荐系统',
                'description': '基于用户阅读历史和研究兴趣，使用协同过滤和内容分析相结合的方法，推荐相关论文。',
                'methodology': '1. 构建用户-论文交互矩阵\n2. 使用BERT编码论文语义\n3. 设计混合推荐算法',
                'novelty_score': 2,
                'feasibility_score': 5
            }
        ]
        
        return {
            'data': {
                'ideas': ideas,
                'message': '这是示例Idea。实际部署中，此处会调用LLM API根据您选择的论文和研究兴趣生成定制化的研究想法。'
            }
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"生成想法失败: {str(e)}"
        )

@router.post("/novelty-check")
async def check_novelty(
    request: NoveltyCheckRequest,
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
        
        # 调用Semantic Scholar搜索相似论文
        search_url = (
            f"https://api.semanticscholar.org/graph/v1/paper/search"
            f"?query={request.idea_title}"
            f"&limit=10"
            f"&fields=paperId,title,abstract,year,citationCount"
        )
        
        headers = {'Accept': 'application/json'}
        
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(search_url, headers=headers)
        
        if response.status_code != 200:
            raise Exception(f"Semantic Scholar API error: {response.status_code}")
        
        data = response.json()
        similar_papers = data.get('data', [])
        
        # 计算新颖性评分（简化算法）
        novelty_score = 5
        paper_count = len(similar_papers)
        if paper_count > 20:
            novelty_score = 1
        elif paper_count > 10:
            novelty_score = 2
        elif paper_count > 5:
            novelty_score = 3
        elif paper_count > 2:
            novelty_score = 4
        
        # 格式化相似论文
        formatted_papers = [
            {
                'title': p.get('title'),
                'year': p.get('year'),
                'citation_count': p.get('citationCount'),
                'abstract': (p.get('abstract', '')[:200] if p.get('abstract') else '')
            }
            for p in similar_papers[:5]
        ]
        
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

@router.get("/workspace/{workspace_id}", response_model=List[IdeaCardResponse])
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
