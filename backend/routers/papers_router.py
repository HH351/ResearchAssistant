from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
import httpx
import sys
sys.path.append('..')
from database import get_db
from models import User, Paper
from schemas import PaperSearch, PaperCreate, PaperResponse
from auth import get_current_user
from config import settings

router = APIRouter(prefix="/papers", tags=["论文"])

@router.post("/search")
async def search_papers(
    search_data: PaperSearch,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """搜索论文（调用Semantic Scholar API）"""
    try:
        search_url = (
            f"https://api.semanticscholar.org/graph/v1/paper/search"
            f"?query={search_data.query}"
            f"&limit={search_data.limit}"
            f"&offset={search_data.offset}"
            f"&fields=paperId,title,abstract,authors,year,venue,citationCount,externalIds"
        )
        
        headers = {
            'Accept': 'application/json',
            'x-api-key': settings.SEMANTIC_SCHOLAR_API_KEY
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.get(search_url, headers=headers, timeout=30.0)
            
        if response.status_code != 200:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Semantic Scholar API错误: {response.status_code}"
            )
        
        data = response.json()
        
        # 格式化数据
        papers = []
        for paper in data.get('data', []):
            papers.append({
                'semantic_scholar_id': paper.get('paperId'),
                'title': paper.get('title'),
                'authors': paper.get('authors', []),
                'abstract': paper.get('abstract', ''),
                'publication_info': {
                    'year': paper.get('year'),
                    'venue': paper.get('venue', ''),
                },
                'citation_count': paper.get('citationCount', 0),
                'importance_score': paper.get('citationCount', 0),
                'pdf_url': (
                    f"https://arxiv.org/pdf/{paper['externalIds']['ArXiv']}.pdf"
                    if paper.get('externalIds', {}).get('ArXiv')
                    else None
                )
            })
        
        return {
            'data': {
                'papers': papers,
                'total': data.get('total', 0)
            }
        }
        
    except httpx.TimeoutException:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="搜索请求超时"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"搜索失败: {str(e)}"
        )

@router.post("/", response_model=PaperResponse)
async def create_paper(
    paper_data: PaperCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """创建论文记录"""
    new_paper = Paper(**paper_data.dict())
    db.add(new_paper)
    db.commit()
    db.refresh(new_paper)
    return new_paper

@router.get("/{paper_id}", response_model=PaperResponse)
async def get_paper(
    paper_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """获取论文详情"""
    paper = db.query(Paper).filter(Paper.id == paper_id).first()
    if not paper:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="论文不存在"
        )
    return paper

@router.get("/workspace/{workspace_id}")
async def get_workspace_papers(
    workspace_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """获取工作空间的所有论文"""
    papers = db.query(Paper).filter(Paper.workspace_id == workspace_id).all()
    return {'data': papers}

@router.delete("/{paper_id}")
async def delete_paper(
    paper_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """删除论文"""
    paper = db.query(Paper).filter(Paper.id == paper_id).first()
    if not paper:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="论文不存在"
        )
    db.delete(paper)
    db.commit()
    return {'message': '论文已删除'}
