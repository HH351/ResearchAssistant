from datetime import datetime, timedelta
from typing import Optional
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from database import get_db
from models import User
from config import settings
from http.cookies import SimpleCookie
import requests
import time
import json
import logging
from bohrium_open_sdk import OpenSDK

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 密码加密上下文
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# HTTP Bearer认证
security = HTTPBearer()

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """验证密码"""
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str) -> str:
    """生成密码哈希"""
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """创建访问令牌"""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    return encoded_jwt

def decode_token(token: str) -> dict:
    """解码令牌"""
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        return payload
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效的认证令牌",
            headers={"WWW-Authenticate": "Bearer"},
        )

def get_ak_info_from_request(request: Request):
    cookie = request.headers.get("cookie")
    access_key = None
    app_key = None
    if cookie:
        simple_cookie = SimpleCookie()
        simple_cookie.load(cookie)

        access_key = simple_cookie["appAccessKey"].value 
        app_key = simple_cookie["clientName"].value
    return access_key, app_key

    
async def get_current_user(
    request: Request,
    db: Session = Depends(get_db)
) -> User:
    """通过 userId cookie 获取当前用户"""
    # CORS 预检请求跳过认证
    if request.method == "OPTIONS":
        # 返回一个临时用户对象，不会实际使用
        return None
    
    # 从 cookie 中获取认证信息
    logging.info(f"Auth request: method={request.method}, headers={dict(request.headers)}")
    access_key, app_key = get_ak_info_from_request(request)



    if not access_key or not app_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="缺少认证信息：appAccessKey 或 appKey"
        )

    client = OpenSDK(access_key=access_key, app_key=app_key)
    user_info = client.user.get_info()

    if not user_info or 'data' not in user_info:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无法获取用户信息"
        )

    user_id = user_info['data'].get("user_id")
    name = user_info['data'].get("name")
    
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="缺少 userId",
        )
    
    # 查找用户
    user = db.query(User).filter(User.user_id == user_id).first()

    # 如果用户不存在,自动创建新用户 (使用 cookie 中的 userId 作为 user_id)
    if user is None:
        user = User(user_id=user_id, full_name=name)
        db.add(user)
        db.commit()
        db.refresh(user)

    return user


def auth_integral_consume(event_value: int = 0):
    """
    积分消费鉴权依赖工厂函数

    Args:
        event_value: 事件值，默认为 0

    Returns:
        一个依赖函数，用于 FastAPI 的 Depends()
    """
    async def dependency(request: Request) -> dict:
        """
        积分消费鉴权函数

        Args:
            request: FastAPI Request 对象

        Returns:
            dict: 返回 API 响应的 JSON 数据

        Raises:
            HTTPException: 当鉴权失败时抛出 401 异常
        """
        # 如果付费功能未启用，跳过积分消费
        if not settings.ENABLE_PAID_FEATURES:
            logger.info(f"付费功能已禁用，跳过积分消费 - 请求路径: {request.url.path}")
            return {"code": 0, "message": "付费功能已禁用", "skipped": True}

        # 从 cookies 中获取认证信息
        access_key = request.cookies.get("appAccessKey")
        client_name = request.cookies.get("clientName")
        
        if not access_key or not client_name:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="缺少认证信息：appAccessKey 或 clientName"
            )
        
        # 设置请求参数
        sku_id = 18918
        biz_no = int(time.time())
        
        url = "https://openapi.dp.tech/openapi/v1/api/integral/consume"
        headers = {
            "accessKey": access_key,
            "x-app-key": client_name,
            "Content-Type": "application/json"
        }
        payload = {
            "bizNo": biz_no,
            "changeType": 1,
            "eventValue": event_value,
            "skuId": sku_id,
            "scene": "appCustomizeCharge"
        }
        
        try:
            # 调用积分消费 API
            resp = requests.post(url, headers=headers, json=payload, timeout=10)
            result = resp.json()
            
            # 判断 code 是否为 0（鉴权成功）
            if result.get("code") != 0:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail=f"积分消费鉴权失败：{result.get('message', '未知错误')}"
                )

            # 记录扣费成功日志
            logger.info(f"积分消费成功 - 请求路径: {request.url.path}, 扣除积分: {event_value}, 客户端: {client_name}")
            
            return result
            
        except requests.exceptions.RequestException as e:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"积分消费服务异常：{str(e)}"
            )
        except json.JSONDecodeError:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="积分消费服务返回数据格式错误"
            )
    
    return dependency


