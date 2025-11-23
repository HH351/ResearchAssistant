from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
import sys
sys.path.append('..')
from database import get_db
from models import User, Paper, MindmapNode, MindmapSummary, MindmapArrow
from schemas import ParsePDFRequest, MindmapNodeResponse
from auth import get_current_user, auth_integral_consume
from dependencies import get_mind_service
from services.ai_service_client import AIServiceError
from services.mind_service import MindService
from typing import List, Dict
from urllib.parse import urlparse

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

# 节点ID计数器（用于生成简短的唯一ID）
_node_counter = 0

def _generate_node_id() -> str:
    """生成简短的唯一节点ID"""
    global _node_counter
    _node_counter += 1
    return f"node_{_node_counter}"

# 转换Mind API节点格式到内部格式
def transform_mind_api_node(api_node: Dict, level: int) -> Dict:
    """将Mind API节点格式转换为内部格式"""
    return {
        'id': _generate_node_id(),  # Generate short unique ID instead of using label
        'topic': api_node.get('label', ''),
        'content': api_node.get('sourceText', api_node.get('label', '')),
        'bounding_box': api_node.get('bbox', {}),
        'page_number': api_node.get('pages', [])[0] if api_node.get('pages') else None,
        'tags': None,  # Mind API doesn't provide tags
        'emoji': None, # Mind API doesn't provide emoji
        'children': [transform_mind_api_node(child, level + 1) for child in api_node.get('children', [])]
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
    """递归处理节点树并存储"""
    # 存储节点
    new_node = MindmapNode(
        paper_id=paper_id,
        node_id=node['id'],
        level=level,
        node_type='root' if level == 1 else 'main' if level == 2 else 'sub',
        title=node['topic'],
        content=node.get('content', node['topic']),
        tags=node.get('tags'),
        emoji=node.get('emoji'),
        bounding_box=node.get('bounding_box'),
        page_number=node.get('page_number'),
        parent_node_id=parent_db_id,
        order_index=order_index
    )
    db.add(new_node)
    db.flush()

    # 保存映射
    node_id_map[node['id']] = new_node.id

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
    auth_result: dict = Depends(auth_integral_consume(event_value=5)),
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
    """
    try:
        # 获取论文信息
        paper = db.query(Paper).filter(Paper.id == request.paper_id).first()
        if not paper:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="论文不存在"
            )

        # Use pdf_file_path (absolute file path) for Mind API
        # pdf_file_path stores the full absolute path like /home/user/project/uploads/file.pdf
        pdf_source = paper.pdf_file_path

        if not pdf_source:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="PDF file path not available. Please ensure pdf_file_path is set in the database."
            )

        # Determine PDF source type and use appropriate Mind API method
        if is_http_url(pdf_source):
            # HTTP/HTTPS URL - use submit_pdf_url (e.g., https://arxiv.org/pdf/...)
            task_info = await mind_service.submit_pdf_url(pdf_source)
        elif is_file_path(pdf_source):
            # File system path - use upload_pdf_file (e.g., /home/user/project/uploads/file.pdf)
            task_info = await mind_service.upload_pdf_file(pdf_source)
        else:
            # Unsupported format
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"PDF source must be either an HTTP/HTTPS URL or a file path. Got: {pdf_source}"
            )

        task_id = task_info.get('task_id')
        if not task_id:
            raise Exception('Mind API did not return a task_id')

        # 立即返回task_id，不等待完成
        return {
            'data': {
                'task_id': task_id,
                'status': 'pending',
                'message': '思维导图生成任务已提交，请轮询进度'
            }
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"提交思维导图生成任务失败: {str(e)}"
        )


@router.get("/progress/{task_id}")
async def get_mindmap_progress(
    task_id: str,
    mind_service: MindService = Depends(get_mind_service),
    current_user: User = Depends(get_current_user),
    # auth_result: dict = Depends(auth_integral_consume())
):
    """
    查询思维导图生成进度

    返回格式：
    {
        "data": {
            "task_id": "xxx",
            "status": "pending" | "processing" | "completed" | "failed",
            "progress": 0-100,
            "message": "状态描述"
        }
    }
    """
    try:
        # 查询Mind API的任务状态
        task_status = await mind_service.get_task_status(task_id, detail=False)

        # 转换Mind API状态格式到统一格式
        status_value = task_status.get('status', 'unknown')

        # 根据状态计算进度
        progress = 0
        if status_value == 'pending':
            progress = 10
        elif status_value == 'processing':
            progress = 50
        elif status_value == 'completed':
            progress = 100
        elif status_value == 'failed':
            progress = 0

        return {
            'data': {
                'task_id': task_id,
                'status': status_value,
                'progress': progress,
                'message': task_status.get('message', '')
            }
        }

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"查询进度失败: {str(e)}"
        )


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

        # 获取任务结果（详细信息）
        try:
            result = await mind_service.get_task_status(task_id, detail=True)
        except Exception as e:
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

        # Reset node counter for this paper to ensure consistent IDs
        global _node_counter
        _node_counter = 0

        transformed_node = transform_mind_api_node(mindmap_data['nodeData'], 1)

        # 删除旧数据
        db.query(MindmapNode).filter(MindmapNode.paper_id == paper_id).delete()
        db.query(MindmapSummary).filter(MindmapSummary.paper_id == paper_id).delete()
        db.query(MindmapArrow).filter(MindmapArrow.paper_id == paper_id).delete()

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
        print(f"\n" + "="*80)
        print(f"[Mindmap Debug] Starting arrow generation for paper_id: {paper_id}")
        print(f"="*80)

        nodes_with_parent = db.query(MindmapNode).filter(
            MindmapNode.paper_id == paper_id,
            MindmapNode.parent_node_id.isnot(None)
        ).all()

        print(f"[Mindmap Debug] Found {len(nodes_with_parent)} nodes with parent_node_id")

        if len(nodes_with_parent) == 0:
            print(f"[Mindmap Debug] WARNING: No nodes with parent_node_id found!")
            # 检查所有节点的parent_node_id
            all_nodes = db.query(MindmapNode).filter(
                MindmapNode.paper_id == paper_id
            ).all()
            print(f"[Mindmap Debug] Total nodes for paper: {len(all_nodes)}")
            for i, n in enumerate(all_nodes[:10]):  # 输出前10个节点查看
                print(f"[Mindmap Debug] Node {i+1}: id={n.id}, node_id={n.node_id}, parent_node_id={n.parent_node_id}")

        # 为每个父子关系创建箭头
        arrow_counter = 1
        arrows_created = 0

        for i, node in enumerate(nodes_with_parent):
            print(f"\n[Mindmap Debug] Processing node {i+1}/{len(nodes_with_parent)}:")
            print(f"[Mindmap Debug]   Node ID (db): {node.id}")
            print(f"[Mindmap Debug]   Node ID (node_id): {node.node_id}")
            print(f"[Mindmap Debug]   Parent Node ID (db): {node.parent_node_id}")

            # 获取父节点的node_id
            parent_node = db.query(MindmapNode).filter(
                MindmapNode.id == node.parent_node_id
            ).first()

            if not parent_node:
                print(f"[Mindmap Debug]   ERROR: Parent node not found in database!")
                continue

            print(f"[Mindmap Debug]   Found parent node:")
            print(f"[Mindmap Debug]     Parent ID (db): {parent_node.id}")
            print(f"[Mindmap Debug]     Parent ID (node_id): {parent_node.node_id}")

            if parent_node and parent_node.node_id:
                arrow_id = f"arrow_{arrow_counter}"
                print(f"[Mindmap Debug]   Creating arrow: {arrow_id}")
                print(f"[Mindmap Debug]     from_node_id: {parent_node.node_id}")
                print(f"[Mindmap Debug]     to_node_id: {node.node_id}")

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
                print(f"[Mindmap Debug]   WARNING: Parent node has no node_id! Skipping.")

        print(f"\n" + "="*80)
        print(f"[Mindmap Debug] Arrow generation complete: created {arrows_created} arrows")
        print(f"="*80 + "\n")

        db.commit()

        return {
            'data': {
                'success': True,
                'message': '思维导图保存成功',
                'nodeCount': len(mindmap_data.get('nodeData', {}).get('children', []))
            }
        }

    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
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

    print(f"\n[Mindmap Debug] GET /mindmap/{paper_id}/nodes")
    print(f"[Mindmap Debug] 返回节点数量: {len(nodes)}")
    if nodes:
        print(f"[Mindmap Debug] 样例节点 #1:")
        print(f"  - id: {nodes[0].id}")
        print(f"  - node_id: {nodes[0].node_id}")
        print(f"  - title: {nodes[0].title}")
        print(f"  - parent_node_id: {nodes[0].parent_node_id}")
        if len(nodes) > 1:
            print(f"[Mindmap Debug] 样例节点 #2:")
            print(f"  - id: {nodes[1].id}")
            print(f"  - node_id: {nodes[1].node_id}")
            print(f"  - title: {nodes[1].title}")
            print(f"  - parent_node_id: {nodes[1].parent_node_id}")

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
    return {'data': summaries}

@router.get("/{paper_id}/arrows")
async def get_mindmap_arrows(
    paper_id: str,
    current_user: User = Depends(get_current_user),
    # auth_result: dict = Depends(auth_integral_consume()),
    db: Session = Depends(get_db)
):
    """获取论文的思维导图箭头"""
    print(f"\n[Mindmap Debug] API Call: GET /mindmap/{paper_id}/arrows")
    print(f"[Mindmap Debug] User: {current_user.user_id}")

    arrows = db.query(MindmapArrow).filter(MindmapArrow.paper_id == paper_id).all()

    print(f"[Mindmap Debug] Retrieved {len(arrows)} arrows from database")

    if len(arrows) > 0:
        print(f"[Mindmap Debug] Showing first 5 arrows:")
        for i, arrow in enumerate(arrows[:5]):
            print(f"[Mindmap Debug]   Arrow {i+1}: id={arrow.id}, arrow_id={arrow.arrow_id}")
            print(f"[Mindmap Debug]     from_node_id={arrow.from_node_id}")
            print(f"[Mindmap Debug]     to_node_id={arrow.to_node_id}")
            print(f"[Mindmap Debug]     label={arrow.label}")
    else:
        print(f"[Mindmap Debug] WARNING: No arrows found for this paper!")

    return {'data': arrows}
