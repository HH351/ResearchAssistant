from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy.sql import func
import httpx
import json
import sys
sys.path.append('..')
from database import get_db
from models import User, Paper, Conversation, Session as SessionModel, MindmapNode, NodeNote
from schemas import ChatRequest, ConversationResponse
import uuid
from auth import get_current_user, auth_integral_consume
from config import settings
from typing import AsyncGenerator

router = APIRouter(prefix="/chat", tags=["对话"])

async def stream_llm_response(
    prompt: str,
    system_prompt: str,
    temperature: float = 0.7
) -> AsyncGenerator[str, None]:
    """流式调用LLM API"""
    async with httpx.AsyncClient(timeout=120.0) as client:
        async with client.stream(
            'POST',
            f"{settings.LLM_API_BASE_URL.rstrip('/')}/chat/completions",
            headers={
                'Authorization': f'Bearer {settings.LLM_API_KEY}',
                'Content-Type': 'application/json',
            },
            json={
                'model': settings.LLM_MODEL,
                'messages': [
                    {'role': 'system', 'content': system_prompt},
                    {'role': 'user', 'content': prompt}
                ],
                'temperature': temperature,
                'max_tokens': 2000,
                'stream': True
            }
        ) as response:
            if response.status_code != 200:
                error_text = await response.aread()
                #raise Exception(f"LLM API请求失败: {response.status_code} - {error_text.decode()}")
                raise Exception(f"LLM API请求失败: {response.status_code} - {error_text.decode()} -{settings.LLM_MODEL}")
            
            async for line in response.aiter_lines():
                if line.startswith('data: '):
                    data = line[6:]
                    if data != '[DONE]':
                        try:
                            json_data = json.loads(data)
                            content = json_data['choices'][0]['delta'].get('content', '')
                            if content:
                                yield content
                        except:
                            pass

@router.post("/")
async def chat_with_paper(
    request: ChatRequest,
    current_user: User = Depends(get_current_user),
    auth_result: dict = Depends(auth_integral_consume(event_value=settings.PHOTON_COST_CHAT)),
    db: Session = Depends(get_db)
):
    """与论文对话（流式响应）"""
    try:
        user_id = current_user.id
        session_id = request.session_id
        paper_id = request.paper_id

        # 验证论文存在
        paper = db.query(Paper).filter(Paper.id == paper_id).first()
        if not paper:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="论文不存在"
            )
        
        # 验证会话存在
        session = db.query(SessionModel).filter(SessionModel.id == session_id).first()
        if not session:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="会话不存在"
            )
        
        # 如果需要生成标题
        if request.generate_title:
            try:
                title_prompt = f'Summarize the following query into a concise title of no more than 8 words. Respond in the same language as the query. Respond with only the title text, no extra words or quotes. Query: "{request.question}"'
                
                async with httpx.AsyncClient(timeout=30.0) as client:
                    title_response = await client.post(
                        f"{settings.LLM_API_BASE_URL.rstrip('/')}/chat/completions",
                        headers={
                            'Authorization': f'Bearer {settings.LLM_API_KEY}',
                            'Content-Type': 'application/json',
                        },
                        json={
                            'model': settings.LLM_MODEL,
                            'messages': [{'role': 'user', 'content': title_prompt}],
                            'temperature': 0.3,
                            'max_tokens': 20
                        }
                    )
                    
                    if title_response.status_code == 200:
                        title_data = title_response.json()
                        generated_title = title_data['choices'][0]['message']['content'].strip().replace('"', '')
                        if generated_title:
                            session.title = generated_title
                            db.commit()
            except Exception as e:
                print(f"生成标题失败（非致命错误）: {e}")
        
        # 构建系统提示词
        system_prompt = (
            "你是一位资深的科研助手，能够精准、深入地回答关于学术论文的问题。请基于提供的章节内容和你的知识库，用中文清晰、有条理地回答用户的问题。如果内容不足，可以结合外部知识。"
            if request.conversation_type == 'qa'
            else "你是一位富有创意的科研顾问，擅长激发新的研究思路。请基于用户提供的论文内容和研究方向，提出3个具体、新颖、可行的研究想法。每个想法应包含：1) 核心问题, 2) 创新点, 3) 简要方法。"
        )
        
        # 构建用户提示词
        if request.conversation_type == 'qa':
            context_part = f'章节内容：\n{request.context}\n\n' if request.context else ''
            user_prompt = f"{context_part}用户问题：{request.question}\n\n请提供详细的解答。"
        else:
            context_part = f'论文内容参考：\n{request.context}\n\n' if request.context else ''
            user_prompt = f"{context_part}用户需求：{request.question}\n\n请生成创新的研究想法。"
        
        temperature = 0.7 if request.conversation_type == 'qa' else 0.8
        
        # 保存用户消息
        user_conversation = Conversation(
            paper_id=paper_id,
            node_id=request.node_id,
            user_id=user_id,
            session_id=session_id,
            role='user',
            content=request.question,
            conversation_type=request.conversation_type
        )
        db.add(user_conversation)
        db.commit()
        
        # 流式响应
        full_response = []
        
        async def generate():
            async for chunk in stream_llm_response(user_prompt, system_prompt, temperature):
                full_response.append(chunk)
                yield chunk
            
            # 保存助手回复
            assistant_conversation = Conversation(
                paper_id=paper_id,
                node_id=request.node_id,
                user_id=user_id,
                session_id=session_id,
                role='assistant',
                content=''.join(full_response),
                conversation_type=request.conversation_type
            )
            db.add(assistant_conversation)
            
            # 更新会话时间
            db.query(SessionModel).filter(SessionModel.id == session_id).update({"updated_at": func.now()})
            db.commit()
        
        return StreamingResponse(generate(), media_type="text/plain; charset=utf-8")
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"对话失败: {str(e)}"
        )

@router.get("/history")
async def get_chat_history(
    session_id: str,
    current_user: User = Depends(get_current_user),
    # auth_result: dict = Depends(auth_integral_consume()),
    db: Session = Depends(get_db)
):
    """获取对话历史"""
    conversations = (
        db.query(Conversation)
        .filter(
            Conversation.session_id == session_id,
            Conversation.user_id == current_user.id
        )
        .order_by(Conversation.created_at.asc())
        .all()
    )
    return {'data': conversations}


@router.post("/sessions/{session_id}/summarize")
async def summarize_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """总结Session对话并保存/更新节点笔记

    逻辑：
    1. 检查是否已有该session的笔记
    2. 如果有笔记且笔记更新时间 >= 最后对话时间，返回无需更新
    3. 否则生成总结+Q&A列表，创建/更新笔记
    """
    # 获取Session
    session = db.query(SessionModel).filter(
        SessionModel.id == session_id,
        SessionModel.user_id == current_user.id
    ).first()

    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="会话不存在"
        )

    # 检查会话是否已被用户标记为不需要总结
    if session.summary_dismissed:
        return {
            "success": True,
            "message": "用户已删除该会话的总结，跳过自动生成",
            "skipped": True
        }

    # 获取该session的所有对话
    conversations = (
        db.query(Conversation)
        .filter(
            Conversation.session_id == session_id,
            Conversation.user_id == current_user.id
        )
        .order_by(Conversation.created_at.asc())
        .all()
    )

    if len(conversations) < 2:  # 至少需要一问一答
        return {
            "success": False,
            "message": "对话内容不足，无需总结",
            "skipped": True
        }

    # 获取关联的节点（优先从session，否则从conversation）
    node_uuid = session.node_id
    if not node_uuid:
        for conv in conversations:
            if conv.node_id:
                node_uuid = conv.node_id
                break

    if not node_uuid:
        return {
            "success": False,
            "message": "会话未关联节点，无法保存总结",
            "skipped": True
        }

    node = db.query(MindmapNode).filter(MindmapNode.id == node_uuid).first()
    if not node or not node.node_id:
        return {
            "success": False,
            "message": "节点不存在",
            "skipped": True
        }

    llm_node_id = node.node_id

    # 查找该session是否已有笔记
    existing_note = db.query(NodeNote).filter(
        NodeNote.session_id == session_id,
        NodeNote.user_id == current_user.id
    ).first()

    # 获取最后一条对话的时间
    last_conversation = conversations[-1]
    last_conv_time = last_conversation.created_at

    # 如果已有笔记且笔记更新时间 >= 最后对话时间，无需更新
    if existing_note and existing_note.updated_at and last_conv_time:
        if existing_note.updated_at >= last_conv_time:
            return {
                "success": True,
                "message": "会话无新对话，无需更新总结",
                "skipped": True,
                "note": {
                    "id": existing_note.id,
                    "node_id": existing_note.node_id,
                    "note_text": existing_note.note_text,
                    "note_type": existing_note.note_type,
                    "created_at": existing_note.created_at.isoformat() if existing_note.created_at else None,
                    "updated_at": existing_note.updated_at.isoformat() if existing_note.updated_at else None
                }
            }

    # 构建Q&A列表
    qa_list = []
    for i in range(0, len(conversations), 2):
        if i + 1 < len(conversations):
            q = conversations[i]
            a = conversations[i + 1]
            if q.role == 'user' and a.role == 'assistant':
                qa_list.append(f"**Q:** {q.content}\n\n**A:** {a.content}")

    qa_text = "\n\n---\n\n".join(qa_list)

    # 构建对话文本用于LLM总结
    conversation_text = "\n\n".join([
        f"{'用户' if c.role == 'user' else '助手'}: {c.content}"
        for c in conversations
    ])

    # 调用LLM生成总结
    system_prompt = "你是一个专业的学术助手。请将以下问答对话总结成简洁的要点（2-4个要点），突出关键信息和结论。使用中文回复，格式清晰。"
    user_prompt = f"请总结以下问答对话的核心内容：\n\n{conversation_text}\n\n请提供简洁的总结要点。"

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{settings.LLM_API_BASE_URL.rstrip('/')}/chat/completions",
                headers={
                    'Authorization': f'Bearer {settings.LLM_API_KEY}',
                    'Content-Type': 'application/json',
                },
                json={
                    'model': settings.LLM_MODEL,
                    'messages': [
                        {'role': 'system', 'content': system_prompt},
                        {'role': 'user', 'content': user_prompt}
                    ],
                    'temperature': 0.3,
                    'max_tokens': 300
                }
            )

            if response.status_code != 200:
                raise Exception(f"LLM API请求失败: {response.status_code}")

            result = response.json()
            summary = result['choices'][0]['message']['content'].strip()

    except Exception as e:
        # LLM失败时，仍然保存Q&A但不包含总结
        summary = "（总结生成失败）"
        print(f"[Summarize] LLM error: {e}")

    # 组合笔记内容：总结 + Q&A列表
    note_text = f"**📝 会话总结**\n\n{summary}\n\n---\n\n**💬 问答记录**\n\n{qa_text}"

    if existing_note:
        # 更新现有笔记
        existing_note.note_text = note_text
        existing_note.node_id = llm_node_id  # 可能节点有变化
        db.commit()
        db.refresh(existing_note)
        note = existing_note
        message = "会话总结已更新"
    else:
        # 创建新笔记
        note = NodeNote(
            id=str(uuid.uuid4()),
            paper_id=session.paper_id,
            node_id=llm_node_id,
            user_id=current_user.id,
            session_id=session_id,
            note_text=note_text,
            note_type="session_summary"
        )
        db.add(note)
        db.commit()
        db.refresh(note)
        message = "会话总结已创建"

    return {
        "success": True,
        "message": message,
        "note": {
            "id": note.id,
            "node_id": note.node_id,
            "session_id": session_id,
            "note_text": note.note_text,
            "note_type": note.note_type,
            "created_at": note.created_at.isoformat() if note.created_at else None,
            "updated_at": note.updated_at.isoformat() if note.updated_at else None
        }
    }
