import os
import re
import uuid
import base64
import logging
import json
from datetime import datetime
from pathlib import Path
from typing import List, Optional
from urllib.parse import urlparse, unquote

import httpx
from fastapi import APIRouter, Depends, HTTPException, File, Form, UploadFile, status, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from config import settings
from sqlalchemy.orm import Session
import sys
sys.path.append('..')
from database import get_db
from models import User, Paper, Workspace, PaperFigure
from schemas import PaperSearch, PaperCreate, PaperResponse, PaperUploadResponse
from auth import get_current_user, auth_integral_consume
from config import settings
from dependencies import get_search_service
from services.search_service import SearchService

# 配置日志
logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

# 可信的 PDF 来源域名（这些域名的 PDF 链接通常是有效的）
TRUSTED_PDF_DOMAINS = [
    # 预印本平台
    'arxiv.org',
    'export.arxiv.org',
    'biorxiv.org',
    'medrxiv.org',
    # 学术搜索引擎
    'semanticscholar.org',
    # NLP 会议
    'aclanthology.org',
    # ML/AI 会议
    'openreview.net',
    'proceedings.neurips.cc',
    'proceedings.mlr.press',  # ICML, AISTATS
    'jmlr.org',
    'aaai.org',
    'ijcai.org',
    # CV 会议 (CVF - CVPR, ICCV, WACV)
    'openaccess.thecvf.com',
    'thecvf.com',
    # ECCV
    'ecva.net',
    # 出版商
    'dl.acm.org',
    'ieeexplore.ieee.org',
    'ieee.org',
    'springer.com',
    'link.springer.com',
    'nature.com',
    'science.org',
    'sciencedirect.com',
    'elsevier.com',
    'pnas.org',
    'wiley.com',
    'onlinelibrary.wiley.com',
    'tandfonline.com',
    'mdpi.com',
]


async def validate_pdf_url(url: str) -> Optional[str]:
    """
    验证 PDF URL 是否有效。

    Args:
        url: 要验证的 PDF URL

    Returns:
        有效的 URL 或 None（如果无效）
    """
    if not url:
        return None

    try:
        parsed = urlparse(url)

        # 检查是否是 HTTP/HTTPS 协议
        if parsed.scheme not in ('http', 'https'):
            logger.warning(f"PDF URL 协议无效: {url}")
            return None

        domain = parsed.netloc.lower()

        # 检查是否来自可信域名
        is_trusted = any(trusted in domain for trusted in TRUSTED_PDF_DOMAINS)

        if is_trusted:
            logger.info(f"PDF URL 来自可信域名: {domain}")
            return url

        # 对于非可信域名，进行 HEAD 请求验证
        logger.info(f"验证非可信域名 PDF URL: {url}")

        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
            try:
                response = await client.head(url)

                # 检查状态码
                if response.status_code != 200:
                    logger.warning(f"PDF URL 返回非 200 状态: {response.status_code} - {url}")
                    return None

                # 检查 Content-Type
                content_type = response.headers.get('content-type', '').lower()

                if 'application/pdf' in content_type:
                    logger.info(f"PDF URL 验证通过 (Content-Type: {content_type}): {url}")
                    return url

                # 某些服务器不返回正确的 Content-Type，检查 URL 是否以 .pdf 结尾
                decoded_path = unquote(parsed.path).lower()
                if decoded_path.endswith('.pdf') and response.status_code == 200:
                    # URL 以 .pdf 结尾且可访问，但 Content-Type 不是 PDF
                    # 可能是 HTML 错误页面，进行额外检查
                    content_length = response.headers.get('content-length')
                    if content_length and int(content_length) < 1000:
                        # 太小了，可能是错误页面
                        logger.warning(f"PDF URL 文件太小，可能是错误页面: {url}")
                        return None

                    logger.info(f"PDF URL 验证通过 (基于扩展名): {url}")
                    return url

                logger.warning(f"PDF URL Content-Type 不是 PDF: {content_type} - {url}")
                return None

            except httpx.RequestError as e:
                logger.warning(f"PDF URL 请求失败: {e} - {url}")
                return None

    except Exception as e:
        logger.error(f"验证 PDF URL 时发生错误: {e} - {url}")
        return None

def format_paper_response(paper: Paper) -> dict:
    """格式化论文响应，添加有效的PDF URL"""
    # 格式化作者字段：确保返回字典列表
    authors = paper.authors
    if authors is not None:
        if isinstance(authors, list) and len(authors) > 0:
            # 如果是字符串列表，转换为字典列表
            if isinstance(authors[0], str):
                authors = [{"name": author} for author in authors]
            # 如果已经是字典列表，保持不变
        else:
            authors = []
    
    # 确定 PDF 可用性和来源类型
    has_pdf = bool(paper.pdf_file_path or paper.pdf_storage_url or paper.pdf_url)
    if paper.pdf_file_path or paper.pdf_storage_url:
        pdf_source_type = "local"
    elif paper.pdf_url:
        pdf_source_type = "remote"
    else:
        pdf_source_type = None

    paper_dict = {
        "id": paper.id,
        "workspace_id": paper.workspace_id,
        "title": paper.title,
        "authors": authors,
        "abstract": paper.abstract,
        "publication_year": paper.publication_year,
        "venue": paper.venue,
        "citation_count": paper.citation_count,
        "pdf_url": paper.pdf_url,
        "pdf_storage_url": paper.pdf_storage_url,
        "semantic_scholar_id": paper.semantic_scholar_id,
        "mindmap_task_id": paper.mindmap_task_id,
        "created_at": paper.created_at,
        "updated_at": paper.updated_at,
        "effective_pdf_url": None,
        "has_pdf": has_pdf,
        "pdf_source_type": pdf_source_type,
        # 思维导图状态（避免前端逐个请求节点列表带来的延迟）
        "mindmap_node_count": len(paper.mindmap_nodes) if paper.mindmap_nodes else 0,
        "has_mindmap": bool(paper.mindmap_nodes)
    }

    # 设置有效的PDF URL
    # - 本地/存储文件：使用代理端点，处理鉴权和跨域
    # - 在线PDF：返回原始URL，前端优先直连，必要时再回退代理
    if paper.pdf_file_path or paper.pdf_storage_url:
        paper_dict["effective_pdf_url"] = f"/papers/{paper.id}/pdf"
    elif paper.pdf_url:
        paper_dict["effective_pdf_url"] = paper.pdf_url

    return paper_dict

router = APIRouter(prefix="/papers", tags=["论文"])

# @router.post("/search")
# async def search_papers(
#     search_data: PaperSearch,
#     search_service: SearchService = Depends(get_search_service),
#     current_user: User = Depends(get_current_user),
#     # auth_result: dict = Depends(auth_integral_consume()),
#     db: Session = Depends(get_db)
# ):
#     """搜索论文（调用Search Agent服务，聚合多源数据）"""
#     try:
#         # Note: offset-based pagination not supported by search agent
#         # Only limit parameter is used
#         results = await search_service.search_papers(
#             query=search_data.query,
#             limit=search_data.limit
#         )

#         # Convert PaperSearchResult objects to dict format expected by frontend
#         papers = []
#         for result in results:
#             papers.append({
#                 'semantic_scholar_id': result.id or result.semantic_scholar_id,
#                 'title': result.title,
#                 'authors': result.authors,
#                 'abstract': result.abstract,
#                 'publication_info': {
#                     'year': result.publication_year,
#                     'venue': result.venue or '',
#                 },
#                 'citation_count': result.citation_count,
#                 'importance_score': result.relevance_score or result.citation_count,
#                 'pdf_url': result.pdf_url
#             })

#         return {
#             'data': {
#                 'papers': papers,
#                 'total': len(papers)
#             }
#         }

#     except Exception as e:
#         error_msg = str(e)
#         if "timeout" in error_msg.lower():
#             raise HTTPException(
#                 status_code=status.HTTP_504_GATEWAY_TIMEOUT,
#                 detail="搜索请求超时"
#             )
#         elif "connect" in error_msg.lower():
#             raise HTTPException(
#                 status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
#                 detail="搜索服务暂时不可用"
#             )
#         else:
#             raise HTTPException(
#                 status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
#                 detail=f"搜索失败: {str(e)}"
#             )

@router.post("/", response_model=PaperResponse)
async def create_paper(
    paper_data: PaperCreate,
    current_user: User = Depends(get_current_user),
    # auth_result: dict = Depends(auth_integral_consume()),
    db: Session = Depends(get_db)
):
    """创建论文记录"""
    try:
        # 记录接收到的数据
        logger.info(f"收到创建论文请求，用户ID: {current_user.id}")
        logger.info(f"请求数据类型: {type(paper_data)}")
        logger.info(f"请求数据内容: {paper_data}")
        
        # 转换为字典并记录
        paper_dict = paper_data.model_dump()
        logger.info(f"转换后的字典: {paper_dict}")
        
        # 验证必填字段
        if not paper_dict.get('workspace_id'):
            logger.error("缺少 workspace_id 字段")
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="缺少必填字段: workspace_id"
            )
        
        if not paper_dict.get('title'):
            logger.error("缺少 title 字段")
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="缺少必填字段: title"
            )
        
        # 验证工作空间是否存在且属于当前用户
        workspace = db.query(Workspace).filter(
            Workspace.id == paper_dict['workspace_id'],
            Workspace.user_id == current_user.id
        ).first()
        
        if not workspace:
            logger.error(f"工作空间不存在或无权访问: {paper_dict['workspace_id']}")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="工作空间不存在或无权访问"
            )
        
        logger.info(f"验证通过，开始创建论文记录")

        # 验证 PDF URL 是否有效
        if paper_dict.get('pdf_url'):
            original_url = paper_dict['pdf_url']
            validated_url = await validate_pdf_url(original_url)
            if validated_url:
                paper_dict['pdf_url'] = validated_url
                logger.info(f"PDF URL 验证通过: {validated_url}")
            else:
                # PDF URL 无效，清空该字段
                paper_dict['pdf_url'] = None
                logger.warning(f"PDF URL 无效，已清空: {original_url}")

        # 标准化作者字段格式：确保存储为字典列表
        if paper_dict.get('authors') is not None:
            authors = paper_dict['authors']
            if isinstance(authors, list) and len(authors) > 0:
                # 如果是字符串列表，转换为字典列表
                if isinstance(authors[0], str):
                    paper_dict['authors'] = [{"name": author} for author in authors]

        # 创建论文记录
        new_paper = Paper(**paper_dict)
        db.add(new_paper)
        db.commit()
        db.refresh(new_paper)
        
        logger.info(f"论文创建成功，ID: {new_paper.id}")
        return format_paper_response(new_paper)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"创建论文失败: {str(e)}", exc_info=True)
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"创建论文失败: {str(e)}"
        )

@router.get("/{paper_id}", response_model=PaperResponse)
async def get_paper(
    paper_id: str,
    current_user: User = Depends(get_current_user),
    # auth_result: dict = Depends(auth_integral_consume()),
    db: Session = Depends(get_db)
):
    """获取论文详情"""
    paper = db.query(Paper).filter(Paper.id == paper_id).first()
    if not paper:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="论文不存在"
        )
    # 验证用户有权限访问该论文
    workspace = db.query(Workspace).filter(
        Workspace.id == paper.workspace_id,
        Workspace.user_id == current_user.id
    ).first()

    if not workspace:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权访问该论文"
        )

    return format_paper_response(paper)

@router.get("/workspace/{workspace_id}")
async def get_workspace_papers(
    workspace_id: str,
    current_user: User = Depends(get_current_user),
    # auth_result: dict = Depends(auth_integral_consume()),
    db: Session = Depends(get_db)
):
    """获取工作空间的所有论文"""
    # 验证用户有权限访问该工作空间
    workspace = db.query(Workspace).filter(
        Workspace.id == workspace_id,
        Workspace.user_id == current_user.id
    ).first()

    if not workspace:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权访问该工作空间"
        )

    papers = db.query(Paper).filter(Paper.workspace_id == workspace_id).all()
    return {'data': [format_paper_response(paper) for paper in papers]}

@router.put("/{paper_id}")
async def update_paper(
    paper_id: str,
    update_data: dict,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """更新论文信息（重命名等）"""
    paper = db.query(Paper).filter(Paper.id == paper_id).first()
    if not paper:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="论文不存在"
        )

    # 验证用户有权限更新该论文
    workspace = db.query(Workspace).filter(
        Workspace.id == paper.workspace_id,
        Workspace.user_id == current_user.id
    ).first()

    if not workspace:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权更新该论文"
        )

    # 允许更新的字段
    allowed_fields = {'title', 'abstract', 'authors', 'venue', 'publication_year'}

    for field, value in update_data.items():
        if field in allowed_fields and hasattr(paper, field):
            setattr(paper, field, value)

    db.commit()
    db.refresh(paper)

    logger.info(f"论文更新成功，ID: {paper.id}")
    return format_paper_response(paper)


@router.delete("/{paper_id}")
async def delete_paper(
    paper_id: str,
    current_user: User = Depends(get_current_user),
    # auth_result: dict = Depends(auth_integral_consume()),
    db: Session = Depends(get_db)
):
    """删除论文"""
    paper = db.query(Paper).filter(Paper.id == paper_id).first()
    if not paper:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="论文不存在"
        )

    # 验证用户有权限删除该论文（通过workspace所有权）
    workspace = db.query(Workspace).filter(
        Workspace.id == paper.workspace_id,
        Workspace.user_id == current_user.id
    ).first()

    if not workspace:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权删除该论文"
        )

    db.delete(paper)
    db.commit()
    return {'message': '论文已删除'}


def sanitize_filename(filename: str) -> str:
    """清理文件名，移除特殊字符"""
    filename = filename.replace('/', '_').replace('\\', '_')
    filename = re.sub(r'[^a-zA-Z0-9_\-\.]', '_', filename)
    return filename


def generate_unique_filename(original_filename: str) -> str:
    """生成唯一文件名"""
    name, ext = os.path.splitext(original_filename)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    random_str = str(uuid.uuid4())[:8]
    return f"{name}_{timestamp}_{random_str}{ext}"


def extract_title_from_filename(filename: str) -> str:
    """从文件名提取标题"""
    title = os.path.splitext(filename)[0]
    title = title.replace('_', ' ').replace('-', ' ')
    title = ' '.join(title.split())
    max_length = 200
    if len(title) > max_length:
        title = title[:max_length-3] + "..."
    return title.strip()


@router.post("/upload", response_model=PaperUploadResponse)
async def upload_papers(
    workspace_id: str = Form(...),
    files: List[UploadFile] = File(...),
    current_user: User = Depends(get_current_user),
    # auth_result: dict = Depends(auth_integral_consume()),
    db: Session = Depends(get_db)
):
    """上传论文PDF文件"""

    MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB
    UPLOAD_DIR = Path(settings.UPLOAD_DIR)

    # 验证工作区存在且属于当前用户
    workspace = db.query(Workspace).filter(
        Workspace.id == workspace_id,
        Workspace.user_id == current_user.id  # Compare with User.id (UUID), not User.user_id
    ).first()

    if not workspace:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权访问该工作区"
        )

    # 确保上传目录存在
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

    uploaded_papers = []
    errors = []

    for file in files:
        try:
            # 验证文件类型
            if not file.content_type or file.content_type != "application/pdf":
                errors.append({
                    "filename": file.filename,
                    "error": "仅支持 PDF 格式文件"
                })
                continue

            # 验证文件大小
            content = await file.read()
            if len(content) > MAX_FILE_SIZE:
                errors.append({
                    "filename": file.filename,
                    "error": f"文件大小超过 {MAX_FILE_SIZE // (1024 * 1024)}MB 限制"
                })
                continue

            # 生成唯一文件名
            safe_filename = sanitize_filename(file.filename)
            unique_filename = generate_unique_filename(safe_filename)
            file_path = UPLOAD_DIR / unique_filename

            # 保存文件
            with open(file_path, "wb") as f:
                f.write(content)

            # 提取标题
            title = extract_title_from_filename(file.filename)

            # 创建Paper记录
            # pdf_file_path: 实际文件的绝对路径（如 /home/user/project/uploads/file.pdf）
            # pdf_storage_url: 相对路径（如 ./uploads/file.pdf），用于 API endpoint
            paper = Paper(
                workspace_id=workspace_id,
                title=title,
                authors=[],
                abstract="",
                citation_count=0,
                pdf_file_path=str(file_path.resolve()),  # 绝对路径，用于 Mind API
                pdf_storage_url=str(file_path)  # 相对路径，用于保持向后兼容
            )

            db.add(paper)
            db.commit()
            db.refresh(paper)

            uploaded_papers.append(paper)

        except Exception as e:
            errors.append({
                "filename": file.filename,
                "error": f"上传失败: {str(e)}"
            })

        finally:
            await file.close()

    return PaperUploadResponse(
        uploaded_count=len(uploaded_papers),
        failed_count=len(errors),
        papers=[format_paper_response(paper) for paper in uploaded_papers],
        errors=errors
    )


@router.get("/{paper_id}/pdf")
async def get_pdf(
    paper_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    # auth_result: dict = Depends(auth_integral_consume()),
    db: Session = Depends(get_db)
):
    """获取论文PDF文件（返回base64编码的JSON以绕过IDM拦截）

    支持两种来源:
    1. 本地文件 (pdf_storage_url) - 直接读取本地文件
    2. 远程URL (pdf_url) - 代理请求，解决CORS问题
    """
    paper = db.query(Paper).filter(Paper.id == paper_id).first()

    if not paper:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="论文不存在"
        )

    # 验证用户有权限访问该论文
    workspace = db.query(Workspace).filter(
        Workspace.id == paper.workspace_id,
        Workspace.user_id == current_user.id
    ).first()

    if not workspace:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权访问该论文"
        )

    pdf_bytes = None

    # 优先使用本地文件
    if paper.pdf_storage_url:
        pdf_path = Path(paper.pdf_storage_url)
        if pdf_path.exists():
            try:
                with open(pdf_path, "rb") as f:
                    pdf_bytes = f.read()
                logger.debug(f"读取本地PDF文件: {pdf_path}")
            except Exception as e:
                logger.error(f"读取本地PDF文件失败: {e}")
                # 继续尝试远程URL

    # 如果没有本地文件，尝试代理远程URL
    if pdf_bytes is None and paper.pdf_url:
        try:
            async with httpx.AsyncClient(timeout=60.0, follow_redirects=True) as client:
                response = await client.get(paper.pdf_url)
                if response.status_code == 200:
                    pdf_bytes = response.content
                    logger.info(f"代理远程PDF成功: {paper.pdf_url}")
                else:
                    logger.error(f"远程PDF请求失败: {response.status_code} - {paper.pdf_url}")
        except Exception as e:
            logger.error(f"代理远程PDF失败: {e}")

    if pdf_bytes is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="PDF文件不存在或无法获取"
        )

    # 转换为base64
    pdf_base64 = base64.b64encode(pdf_bytes).decode('utf-8')

    # 返回JSON格式（Content-Type: application/json，IDM不会拦截）
    # 动态CORS: 检查请求来源是否在允许列表中
    origin = request.headers.get("origin", "")
    cors_header = origin if origin in settings.cors_origins_list else settings.cors_origins_list[0]

    # 构建完整的JSON响应体
    response_content = {"data": pdf_base64}
    response_body = json.dumps(response_content)
    response_bytes = response_body.encode('utf-8')
    content_length = len(response_bytes)

    # 使用分块流式传输，每块64KB，让前端能够追踪下载进度
    CHUNK_SIZE = 64 * 1024  # 64KB chunks

    def generate_chunks():
        """同步生成器：分块发送JSON数据"""
        for i in range(0, content_length, CHUNK_SIZE):
            yield response_bytes[i:i + CHUNK_SIZE]

    return StreamingResponse(
        generate_chunks(),
        media_type="application/json",
        headers={
            "Cache-Control": "public, max-age=31536000",
            "Access-Control-Allow-Origin": cors_header,
            "Access-Control-Allow-Credentials": "true",
            "Content-Length": str(content_length),
            "Access-Control-Expose-Headers": "Content-Length",
        }
    )


@router.get("/{paper_id}/pdf/stream")
async def get_pdf_stream(
    paper_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """流式获取论文PDF文件（二进制格式，支持缓存和Range请求）

    优化版本：
    - 直接返回PDF二进制，无Base64编码开销
    - 支持ETag和If-None-Match条件请求
    - 支持Range请求实现断点续传
    - 添加Cache-Control头支持浏览器缓存
    """
    paper = db.query(Paper).filter(Paper.id == paper_id).first()

    if not paper:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="论文不存在"
        )

    # 验证用户有权限访问该论文
    workspace = db.query(Workspace).filter(
        Workspace.id == paper.workspace_id,
        Workspace.user_id == current_user.id
    ).first()

    if not workspace:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权访问该论文"
        )

    # 动态CORS头
    origin = request.headers.get("origin", "")
    cors_header = origin if origin in settings.cors_origins_list else (
        settings.cors_origins_list[0] if settings.cors_origins_list else "*"
    )

    # 优先使用本地文件
    if paper.pdf_storage_url:
        pdf_path = Path(paper.pdf_storage_url)
        if pdf_path.exists():
            try:
                file_stat = pdf_path.stat()
                file_size = file_stat.st_size
                file_mtime = file_stat.st_mtime_ns

                # 生成ETag
                etag = f'"{file_mtime}-{file_size}"'

                # 检查条件请求
                if_none_match = request.headers.get("if-none-match")
                if if_none_match and if_none_match == etag:
                    from fastapi import Response
                    return Response(
                        status_code=304,
                        headers={
                            "ETag": etag,
                            "Access-Control-Allow-Origin": cors_header,
                            "Access-Control-Allow-Credentials": "true",
                        }
                    )

                # 检查Range请求
                range_header = request.headers.get("range")
                if range_header:
                    # 解析Range头
                    range_match = re.match(r'bytes=(\d+)-(\d*)', range_header)
                    if range_match:
                        start = int(range_match.group(1))
                        end_str = range_match.group(2)
                        end = int(end_str) if end_str else file_size - 1

                        # 确保范围有效
                        if start >= file_size:
                            raise HTTPException(
                                status_code=416,
                                detail="Range Not Satisfiable"
                            )
                        end = min(end, file_size - 1)
                        content_length = end - start + 1

                        def iter_file_range():
                            with open(pdf_path, "rb") as f:
                                f.seek(start)
                                remaining = content_length
                                while remaining > 0:
                                    chunk_size = min(65536, remaining)  # 64KB chunks
                                    chunk = f.read(chunk_size)
                                    if not chunk:
                                        break
                                    remaining -= len(chunk)
                                    yield chunk

                        return StreamingResponse(
                            iter_file_range(),
                            status_code=206,
                            media_type="application/pdf",
                            headers={
                                "Content-Range": f"bytes {start}-{end}/{file_size}",
                                "Content-Length": str(content_length),
                                "Accept-Ranges": "bytes",
                                "ETag": etag,
                                "Cache-Control": "private, max-age=86400",
                                "Access-Control-Allow-Origin": cors_header,
                                "Access-Control-Allow-Credentials": "true",
                                "Access-Control-Expose-Headers": "Content-Length, Content-Range, ETag",
                            }
                        )

                # 完整文件响应
                return FileResponse(
                    pdf_path,
                    media_type="application/pdf",
                    headers={
                        "Accept-Ranges": "bytes",
                        "ETag": etag,
                        "Cache-Control": "private, max-age=86400",
                        "Content-Length": str(file_size),
                        "Access-Control-Allow-Origin": cors_header,
                        "Access-Control-Allow-Credentials": "true",
                        "Access-Control-Expose-Headers": "Content-Length, ETag, Accept-Ranges",
                    }
                )
            except Exception as e:
                logger.error(f"读取本地PDF文件失败: {e}")
                # 继续尝试远程URL

    # 如果没有本地文件，代理远程URL（流式返回）
    if paper.pdf_url:
        try:
            async with httpx.AsyncClient(timeout=60.0, follow_redirects=True) as client:
                response = await client.get(paper.pdf_url)
                if response.status_code == 200:
                    pdf_bytes = response.content
                    content_length = len(pdf_bytes)

                    # 为远程PDF生成ETag（基于内容长度和URL）
                    import hashlib
                    url_hash = hashlib.md5(paper.pdf_url.encode()).hexdigest()[:8]
                    etag = f'"{url_hash}-{content_length}"'

                    # 检查条件请求
                    if_none_match = request.headers.get("if-none-match")
                    if if_none_match and if_none_match == etag:
                        from fastapi import Response
                        return Response(
                            status_code=304,
                            headers={
                                "ETag": etag,
                                "Access-Control-Allow-Origin": cors_header,
                                "Access-Control-Allow-Credentials": "true",
                            }
                        )

                    # 支持Range请求
                    range_header = request.headers.get("range")
                    if range_header:
                        range_match = re.match(r'bytes=(\d+)-(\d*)', range_header)
                        if range_match:
                            start = int(range_match.group(1))
                            end_str = range_match.group(2)
                            end = int(end_str) if end_str else content_length - 1

                            if start >= content_length:
                                raise HTTPException(status_code=416, detail="Range Not Satisfiable")
                            end = min(end, content_length - 1)
                            range_length = end - start + 1

                            return StreamingResponse(
                                iter([pdf_bytes[start:end+1]]),
                                status_code=206,
                                media_type="application/pdf",
                                headers={
                                    "Content-Range": f"bytes {start}-{end}/{content_length}",
                                    "Content-Length": str(range_length),
                                    "Accept-Ranges": "bytes",
                                    "ETag": etag,
                                    "Cache-Control": "private, max-age=3600",
                                    "Access-Control-Allow-Origin": cors_header,
                                    "Access-Control-Allow-Credentials": "true",
                                    "Access-Control-Expose-Headers": "Content-Length, Content-Range, ETag",
                                }
                            )

                    # 分块流式返回
                    CHUNK_SIZE = 65536  # 64KB chunks

                    def generate_chunks():
                        for i in range(0, content_length, CHUNK_SIZE):
                            yield pdf_bytes[i:i + CHUNK_SIZE]

                    return StreamingResponse(
                        generate_chunks(),
                        media_type="application/pdf",
                        headers={
                            "Accept-Ranges": "bytes",
                            "ETag": etag,
                            "Cache-Control": "private, max-age=3600",
                            "Content-Length": str(content_length),
                            "Access-Control-Allow-Origin": cors_header,
                            "Access-Control-Allow-Credentials": "true",
                            "Access-Control-Expose-Headers": "Content-Length, ETag, Accept-Ranges",
                        }
                    )
                else:
                    logger.error(f"远程PDF请求失败: {response.status_code} - {paper.pdf_url}")
        except Exception as e:
            logger.error(f"代理远程PDF失败: {e}")

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="PDF文件不存在或无法获取"
    )


@router.get("/{paper_id}/figures")
async def get_paper_figures(
    paper_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """获取论文的所有Figure元数据（用于图文总结）"""
    # 验证论文存在
    paper = db.query(Paper).filter(Paper.id == paper_id).first()
    if not paper:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="论文不存在"
        )

    # 验证用户有权限访问该论文
    workspace = db.query(Workspace).filter(
        Workspace.id == paper.workspace_id,
        Workspace.user_id == current_user.id
    ).first()

    if not workspace:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权访问该论文"
        )

    # 获取所有Figure
    figures = db.query(PaperFigure).filter(
        PaperFigure.paper_id == paper_id
    ).order_by(PaperFigure.figure_number).all()

    return {
        "data": [
            {
                "id": fig.id,
                "figure_number": fig.figure_number,
                "image_url": f"/papers/{paper_id}/figures/{fig.id}",
                "caption": fig.caption,
                "page_number": fig.page_number
            }
            for fig in figures
        ]
    }


@router.get("/{paper_id}/figures/{figure_id}")
async def get_figure_image(
    paper_id: str,
    figure_id: str,
    compress: int = 0,  # 1 = enable compression
    quality: int = 75,  # JPEG/WebP quality (1-100)
    max_width: int = 800,  # Max width for resizing (0 = no limit)
    format: str = "webp",  # Output format: webp, jpeg, png
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """获取论文Figure图片文件（用于图文总结的图片渲染）

    支持图片压缩以加快传输速度：
    - compress=1: 启用压缩
    - quality: 压缩质量 (1-100, 默认75)
    - max_width: 最大宽度 (默认800, 0=不限制)
    - format: 输出格式 (webp/jpeg/png, 默认webp)

    WebP 格式比 JPEG 体积小约 25-35%，推荐用于图文总结。
    """
    # 验证论文存在
    paper = db.query(Paper).filter(Paper.id == paper_id).first()
    if not paper:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="论文不存在"
        )

    # 验证用户有权限访问该论文
    workspace = db.query(Workspace).filter(
        Workspace.id == paper.workspace_id,
        Workspace.user_id == current_user.id
    ).first()

    if not workspace:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权访问该论文"
        )

    # 获取Figure记录
    figure = db.query(PaperFigure).filter(
        PaperFigure.id == figure_id,
        PaperFigure.paper_id == paper_id
    ).first()

    if not figure:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Figure不存在"
        )

    # 检查图片文件是否存在
    # image_path 存储的是相对于 paperreader 服务的路径，如 /static/images/extract_xxx/images/xxx.jpg
    # 需要通过 MIND_API 获取实际文件
    from config import settings as app_settings

    # 构建完整的 paperreader 图片 URL
    paperreader_url = f"http://{app_settings.MIND_API_HOST}:{app_settings.MIND_API_PORT}{figure.image_path}"

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(paperreader_url)
            if response.status_code != 200:
                logger.error(f"Failed to fetch figure from paperreader: {response.status_code}")
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="图片文件不存在"
                )
            image_bytes = response.content
            original_content_type = response.headers.get("content-type", "image/png")
    except httpx.RequestError as e:
        logger.error(f"Error fetching figure from paperreader: {e}")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="无法获取图片文件"
        )

    # 如果不需要压缩，直接返回原图
    if not compress:
        return StreamingResponse(
            iter([image_bytes]),
            media_type=original_content_type,
            headers={
                "Cache-Control": "public, max-age=31536000",
            }
        )

    # 使用 Pillow 进行压缩
    try:
        from PIL import Image
        import io

        # 加载图片
        img = Image.open(io.BytesIO(image_bytes))

        # 转换为 RGB（如果是 RGBA 或 P 模式）
        if img.mode in ('RGBA', 'P'):
            # 创建白色背景
            background = Image.new('RGB', img.size, (255, 255, 255))
            if img.mode == 'RGBA':
                background.paste(img, mask=img.split()[3])  # 使用 alpha 通道作为 mask
            else:
                background.paste(img)
            img = background
        elif img.mode != 'RGB':
            img = img.convert('RGB')

        # 调整尺寸（保持宽高比）
        if max_width > 0 and img.width > max_width:
            ratio = max_width / img.width
            new_height = int(img.height * ratio)
            img = img.resize((max_width, new_height), Image.Resampling.LANCZOS)
            logger.debug(f"Resized image from {img.width}x{img.height} to {max_width}x{new_height}")

        # 压缩并输出
        output = io.BytesIO()
        quality = max(1, min(100, quality))  # 确保 quality 在有效范围内

        if format.lower() == "webp":
            img.save(output, format="WEBP", quality=quality, method=4)
            content_type = "image/webp"
        elif format.lower() == "jpeg" or format.lower() == "jpg":
            img.save(output, format="JPEG", quality=quality, optimize=True)
            content_type = "image/jpeg"
        else:
            img.save(output, format="PNG", optimize=True)
            content_type = "image/png"

        output.seek(0)
        compressed_bytes = output.read()

        logger.debug(f"Image compressed: {len(image_bytes)} -> {len(compressed_bytes)} bytes ({100 - len(compressed_bytes) * 100 // len(image_bytes)}% reduction)")

        return StreamingResponse(
            iter([compressed_bytes]),
            media_type=content_type,
            headers={
                "Cache-Control": "public, max-age=31536000",
                "X-Original-Size": str(len(image_bytes)),
                "X-Compressed-Size": str(len(compressed_bytes)),
            }
        )

    except Exception as e:
        logger.error(f"Image compression failed: {e}, returning original")
        # 压缩失败时返回原图
        return StreamingResponse(
            iter([image_bytes]),
            media_type=original_content_type,
            headers={
                "Cache-Control": "public, max-age=31536000",
            }
        )
