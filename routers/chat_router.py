from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy.sql import func
import httpx
import json
import sys
sys.path.append('..')
from database import get_db
from models import User, Paper, Conversation, Session as SessionModel
from schemas import ChatRequest, ConversationResponse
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
            f"{settings.LLM_API_BASE_URL}/chat/completions",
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
                raise Exception(f"LLM API请求失败: {response.status_code} - {error_text.decode()}")
            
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
                        f"{settings.LLM_API_BASE_URL}/chat/completions",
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
