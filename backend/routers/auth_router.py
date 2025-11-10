from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session
import sys
sys.path.append('..')
from database import get_db
from models import User, UserSettings
from schemas import UserResponse
from auth import get_current_user

router = APIRouter(prefix="/auth", tags=["认证"])

@router.get("/me", response_model=UserResponse)
async def get_current_user_info(current_user: User = Depends(get_current_user)):
    """获取当前用户信息（基于 userId cookie）"""
    return UserResponse.from_orm(current_user)

@router.post("/logout")
async def logout():
    """登出（前端清除 cookie）"""
    return {"message": "已登出"}
