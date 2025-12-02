from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session as DBSession
from datetime import datetime
import sys
sys.path.append('..')
from database import get_db
from models import User, Session as SessionModel
from schemas import SessionCreate, SessionUpdate, SessionResponse
from auth import get_current_user, auth_integral_consume
from typing import List

router = APIRouter(prefix="/sessions", tags=["会话管理"])

@router.post("/", response_model=SessionResponse)
async def create_session(
    session_data: SessionCreate,
    current_user: User = Depends(get_current_user),
    # auth_result: dict = Depends(auth_integral_consume()),
    db: DBSession = Depends(get_db)
):
    """创建会话"""
    default_title = (
        f"New Idea Session {datetime.now().strftime('%Y-%m-%d')}"
        if session_data.conversation_type == 'idea_generation'
        else f"New Q&A Session {datetime.now().strftime('%Y-%m-%d')}"
    )
    
    new_session = SessionModel(
        paper_id=session_data.paper_id,
        user_id=current_user.id,
        node_id=session_data.node_id,
        conversation_type=session_data.conversation_type,
        title=session_data.title or default_title
    )
    db.add(new_session)
    db.commit()
    db.refresh(new_session)
    return new_session

@router.get("/", response_model=List[SessionResponse])
async def list_sessions(
    paper_id: str,
    conversation_type: str = None,
    current_user: User = Depends(get_current_user),
    # auth_result: dict = Depends(auth_integral_consume()),
    db: DBSession = Depends(get_db)
):
    """列出会话"""
    query = db.query(SessionModel).filter(
        SessionModel.paper_id == paper_id,
        SessionModel.user_id == current_user.id
    )
    
    if conversation_type:
        query = query.filter(SessionModel.conversation_type == conversation_type)
    
    sessions = query.order_by(SessionModel.updated_at.desc()).all()
    return sessions

@router.patch("/{session_id}", response_model=SessionResponse)
async def update_session(
    session_id: str,
    session_data: SessionUpdate,
    current_user: User = Depends(get_current_user),
    # auth_result: dict = Depends(auth_integral_consume()),
    db: DBSession = Depends(get_db)
):
    """更新会话（重命名）"""
    session = db.query(SessionModel).filter(
        SessionModel.id == session_id,
        SessionModel.user_id == current_user.id
    ).first()
    
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="会话不存在"
        )
    
    session.title = session_data.title
    session.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(session)
    return session

@router.delete("/{session_id}")
async def delete_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
    # auth_result: dict = Depends(auth_integral_consume()),
    db: DBSession = Depends(get_db)
):
    """删除会话"""
    session = db.query(SessionModel).filter(
        SessionModel.id == session_id,
        SessionModel.user_id == current_user.id
    ).first()
    
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="会话不存在"
        )
    
    db.delete(session)
    db.commit()
    return {'message': 'Session deleted successfully'}
