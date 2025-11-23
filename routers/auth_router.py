from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session
import sys
sys.path.append('..')
from database import get_db
from models import User, UserSettings
from schemas import UserResponse
from auth import get_current_user
from typing import Optional

router = APIRouter(prefix="/auth", tags=["认证"])

@router.api_route("/me", methods=["GET", "OPTIONS"])
async def get_current_user_info(
    request: Request,
    current_user: Optional[User] = Depends(get_current_user)
):
    """获取当前用户信息（基于 userId cookie）"""
    # OPTIONS 请求直接返回空响应（CORS 中间件会添加必要的头部）
    if request.method == "OPTIONS":
        return Response(status_code=200)
    
    # GET 请求返回用户信息
    if current_user is None:
        return Response(status_code=401)
    
    return UserResponse.from_orm(current_user)

@router.post("/logout")
async def logout():
    """登出（前端清除 cookie）"""
    return {"message": "已登出"}
