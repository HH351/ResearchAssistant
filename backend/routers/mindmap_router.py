from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.orm import Session
import httpx
import asyncio
import json
import sys
sys.path.append('..')
from database import get_db
from models import User, Paper, MindmapNode, MindmapSummary, MindmapArrow
from schemas import ParsePDFRequest, MindmapNodeResponse
from auth import get_current_user
from config import settings
from typing import List, Dict, Any

router = APIRouter(prefix="/mindmap", tags=["思维导图"])

# 生成思维导图提示词
def get_mindmap_prompt(raw_nodes: List[Dict]) -> str:
    chapters_content = "\n".join([
        f"### 章节 {idx + 1}\n标题：{node['title']}\n内容：{node['content'][:500]}{'...' if len(node['content']) > 500 else ''}"
        for idx, node in enumerate(raw_nodes)
    ])
    
    return f"""你是一个专业的学术论文思维导图生成助手。

## 输入数据
以下是从 PDF 论文中提取的章节内容：

{chapters_content}

## 数据结构
```typescript
interface NodeObj {{
  topic: string;       // 节点标题
  id: string;          // 节点ID（使用递增数字，从1开始）
  tags?: string[];     // 标签数组：['核心', '案例', '实践', '金句']
  emoji?: string;      // 表达节点内涵的 emoji
  children?: NodeObj[];  // 子节点
}}

interface Summary {{
  id: string;          // 总结ID
  label: string;       // 总结文本
  parent: string;      // 父节点ID
  start: number;       // 起始子节点索引
  end: number;         // 结束子节点索引
}}
```

## 输出格式
请严格按照以下 JSON 格式回复（不要添加任何其他文字）：
```json
{{
  "nodeData": {{
    "topic": "论文标题",
    "id": "1",
    "emoji": "📄",
    "children": [...]
  }},
  "summaries": [...]
}}
```

## 生成规则
1. **层级优化**：不要一味使用兄弟节点，适当应用父子级别的分层（最多3层）
2. **标签分类**：为关键节点添加标签
   - '核心'：核心概念、主要理论
   - '案例'：实验、案例研究
   - '实践'：方法、技术、实践应用
   - '金句'：重要结论、关键发现
3. **总结节点**：适当添加 Summary，总结多个同父节点的子节点（不要过多）
4. **Emoji**：为重要节点添加表达其内涵的 emoji（不要过多）
5. **金句提取**：在适当位置添加标记为'金句'的节点，记录论文中的关键结论
6. **ID规则**：使用递增数字作为节点ID（1, 2, 3...）
7. **JSON格式**：确保输出是有效的JSON，不要返回任何JSON以外的内容
8. **跳过无关内容**：如果检测到致谢、目录、参考文献等，可以省略或简化

请为这篇学术论文生成结构化的思维导图。"""

# 生成箭头提示词
def get_arrow_prompt(node_data: Dict) -> str:
    return f"""你需要为已有的思维导图添加箭头连接，以显示不同节点之间的关联关系。

## 思维导图数据
{json.dumps(node_data, ensure_ascii=False, indent=2)}

## 数据结构
```typescript
interface Arrow {{
  id: string;
  label: string;      // 关系说明
  from: string;       // 起始节点ID
  to: string;         // 目标节点ID
  delta1?: {{ x: number; y: number }};  // 默认 {{x: 50, y: 50}}
  delta2?: {{ x: number; y: number }};  // 默认 {{x: 50, y: 50}}
  bidirectional?: boolean;  // 是否双向
}}
```

## 输出格式
```json
{{
  "arrows": [
    {{
      "id": "arrow1",
      "label": "关系说明",
      "from": "起始节点ID",
      "to": "目标节点ID",
      "delta1": {{ "x": 50, "y": 50 }},
      "delta2": {{ "x": 50, "y": 50 }},
      "bidirectional": false
    }}
  ]
}}
```

## 生成规则
1. **直接的父子关系不需要使用 Arrow 链接**
2. **只添加 6 条以下 Arrow**，对最关键的节点关系进行链接
3. **label 应该简洁说明两个节点的关系**（如"基于"、"应用于"、"验证"等）
4. 确保JSON格式正确，不要返回任何JSON以外的内容

请为这个思维导图添加关键的箭头连接。"""

# 调用LLM API
async def call_llm(prompt: str) -> str:
    """调用LLM API"""
    async with httpx.AsyncClient(timeout=120.0) as client:
        response = await client.post(
            f"{settings.LLM_API_BASE_URL}/chat/completions",
            headers={
                'Authorization': f'Bearer {settings.LLM_API_KEY}',
                'Content-Type': 'application/json',
            },
            json={
                'model': settings.LLM_MODEL,
                'messages': [
                    {
                        'role': 'system',
                        'content': '你是一个专业的学术论文分析助手，擅长生成结构化的思维导图。请严格按照JSON格式输出，不要添加任何解释性文字。'
                    },
                    {
                        'role': 'user',
                        'content': prompt
                    }
                ],
                'temperature': 0.7,
                'response_format': {'type': 'json_object'}
            }
        )
        
        if response.status_code != 200:
            raise Exception(f"LLM API调用失败: {response.status_code} - {response.text}")
        
        result = response.json()
        return result['choices'][0]['message']['content']

# 解析JSON
def parse_json(text: str) -> Any:
    """解析JSON（处理代码块）"""
    cleaned = text.strip()
    if cleaned.startswith('```json'):
        cleaned = cleaned.replace('```json', '', 1).replace('```', '', 1)
    elif cleaned.startswith('```'):
        cleaned = cleaned.replace('```', '', 1).replace('```', '', 1)
    return json.loads(cleaned.strip())

# 递归处理节点树并存储
async def process_nodes(
    db: Session,
    paper_id: str,
    node: Dict,
    raw_nodes: List[Dict],
    node_id_map: Dict[str, str],
    parent_db_id: str = None,
    level: int = 1,
    order_index: int = 0
):
    """递归处理节点树并存储"""
    # 简单匹配：使用第一个原始节点的内容
    matched_content = raw_nodes[0]['content'] if raw_nodes else node['topic']
    matched_bbox = raw_nodes[0].get('bounding_box') if raw_nodes else None
    matched_page = raw_nodes[0].get('page_number') if raw_nodes else None
    
    # 存储节点
    new_node = MindmapNode(
        paper_id=paper_id,
        node_id=node['id'],
        level=level,
        node_type='root' if level == 1 else 'main' if level == 2 else 'sub',
        title=node['topic'],
        content=matched_content,
        tags=node.get('tags'),
        emoji=node.get('emoji'),
        bounding_box=matched_bbox,
        page_number=matched_page,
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
                db, paper_id, child, raw_nodes, node_id_map,
                new_node.id, level + 1, i
            )

@router.post("/parse")
async def parse_pdf_to_mindmap(
    request: ParsePDFRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """解析PDF生成思维导图"""
    try:
        # 获取论文信息
        paper = db.query(Paper).filter(Paper.id == request.paper_id).first()
        if not paper:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="论文不存在"
            )
        
        pdf_url = request.pdf_url or paper.pdf_storage_url or paper.pdf_url
        if not pdf_url:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="论文没有可用的PDF链接"
            )
        
        # 简化方案：直接使用论文标题和摘要作为原始内容
        raw_nodes = [{
            'title': paper.title,
            'content': paper.abstract or '论文内容',
            'bounding_box': [0, 0, 100, 100],
            'page_number': 1
        }]
        
        # 调用LLM生成思维导图
        mindmap_prompt = get_mindmap_prompt(raw_nodes)
        llm_response = await call_llm(mindmap_prompt)
        mindmap_data = parse_json(llm_response)
        
        if not mindmap_data.get('nodeData'):
            raise Exception('LLM未返回有效的思维导图数据')
        
        # 删除旧数据
        db.query(MindmapNode).filter(MindmapNode.paper_id == request.paper_id).delete()
        db.query(MindmapSummary).filter(MindmapSummary.paper_id == request.paper_id).delete()
        db.query(MindmapArrow).filter(MindmapArrow.paper_id == request.paper_id).delete()
        
        # 存储节点
        node_id_map = {}
        await process_nodes(db, request.paper_id, mindmap_data['nodeData'], raw_nodes, node_id_map)
        
        # 存储总结节点
        if mindmap_data.get('summaries'):
            for summary in mindmap_data['summaries']:
                new_summary = MindmapSummary(
                    paper_id=request.paper_id,
                    summary_id=summary['id'],
                    label=summary['label'],
                    parent_node_id=summary['parent'],
                    start_index=summary['start'],
                    end_index=summary['end']
                )
                db.add(new_summary)
        
        # 生成箭头连接
        try:
            arrow_prompt = get_arrow_prompt(mindmap_data['nodeData'])
            arrow_response = await call_llm(arrow_prompt)
            arrow_data = parse_json(arrow_response)
            
            if arrow_data.get('arrows'):
                for arrow in arrow_data['arrows']:
                    new_arrow = MindmapArrow(
                        paper_id=request.paper_id,
                        arrow_id=arrow['id'],
                        label=arrow['label'],
                        from_node_id=arrow['from'],
                        to_node_id=arrow['to'],
                        delta1=arrow.get('delta1', {'x': 50, 'y': 50}),
                        delta2=arrow.get('delta2', {'x': 50, 'y': 50}),
                        bidirectional=arrow.get('bidirectional', False)
                    )
                    db.add(new_arrow)
        except Exception as e:
            print(f"生成箭头失败（非致命错误）: {e}")
        
        db.commit()
        
        return {
            'data': {
                'success': True,
                'message': '思维导图生成成功',
                'nodeCount': len(raw_nodes)
            }
        }
        
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"思维导图生成失败: {str(e)}"
        )

@router.get("/{paper_id}/nodes", response_model=List[MindmapNodeResponse])
async def get_mindmap_nodes(
    paper_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """获取论文的思维导图节点"""
    nodes = db.query(MindmapNode).filter(MindmapNode.paper_id == paper_id).all()
    return nodes

@router.get("/{paper_id}/summaries")
async def get_mindmap_summaries(
    paper_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """获取论文的思维导图总结节点"""
    summaries = db.query(MindmapSummary).filter(MindmapSummary.paper_id == paper_id).all()
    return {'data': summaries}

@router.get("/{paper_id}/arrows")
async def get_mindmap_arrows(
    paper_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """获取论文的思维导图箭头"""
    arrows = db.query(MindmapArrow).filter(MindmapArrow.paper_id == paper_id).all()
    return {'data': arrows}
