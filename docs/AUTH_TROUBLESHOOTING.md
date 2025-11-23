# 认证问题排查指南

## 问题现象

```
INFO: 127.0.0.1:57173 - "OPTIONS /auth/me HTTP/1.1" 400 Bad Request
```

## 问题原因

### 1. 缺少函数定义（已修复）
`get_ak_info_from_request` 函数在 `auth.py` 中被调用但未定义。

### 2. 认证机制说明

应用使用 **Bohrium Open SDK** 进行认证，需要以下 cookies：
- `appAccessKey`: Bohrium 平台的访问密钥
- `appKey`: Bohrium 平台的应用密钥

### 3. OPTIONS 请求问题

当浏览器向 `/auth/me` 发送 OPTIONS 预检请求时（CORS），可能出现以下情况：
- 缺少必需的认证 cookies
- CORS 配置与请求不匹配

## 解决方案

### 方案 1：开发环境绕过认证（推荐用于本地开发）

如果你在本地开发环境中使用，可以添加开发模式认证绕过：

```python
# 在 auth.py 的 get_current_user 函数中添加
async def get_current_user(
    request: Request,
    db: Session = Depends(get_db)
) -> User:
    """通过 userId cookie 获取当前用户"""
    # 开发环境：允许使用 DEV_USER_ID
    if settings.ENVIRONMENT == "development":
        dev_user_id = request.cookies.get("userId") or settings.DEV_USER_ID
        if dev_user_id:
            user = db.query(User).filter(User.user_id == dev_user_id).first()
            if user is None:
                user = User(user_id=dev_user_id, full_name="开发用户")
                db.add(user)
                db.commit()
                db.refresh(user)
            return user
    
    # 生产环境：使用 Bohrium SDK 认证
    access_key, app_key = get_ak_info_from_request(request)
    # ... 其余认证逻辑
```

### 方案 2：前端设置认证 Cookies

如果你的应用运行在 Bohrium 平台上，需要在前端设置认证 cookies：

```typescript
// 在应用初始化时设置 cookies
document.cookie = `appAccessKey=${yourAccessKey}; path=/; SameSite=Lax`;
document.cookie = `appKey=${yourAppKey}; path=/; SameSite=Lax`;
```

### 方案 3：检查 CORS 配置

确保 `backend/main.py` 中的 CORS 配置正确：

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],  # 确保包含 OPTIONS
    allow_headers=["*"],
)
```

## 调试步骤

### 1. 检查浏览器控制台

打开浏览器开发者工具：
- **Network** 标签：查看请求详情
- **Console** 标签：查看错误信息
- **Application > Cookies**：检查 cookies 是否设置

### 2. 查看后端日志

```bash
cd backend
python main.py
# 观察控制台输出的详细错误信息
```

### 3. 测试认证接口

```bash
# 不带认证信息
curl -X GET http://localhost:8006/auth/me -v

# 带认证信息（开发模式）
curl -X GET http://localhost:8006/auth/me \
  -H "Cookie: userId=0000000" -v

# 带认证信息（生产模式）
curl -X GET http://localhost:8006/auth/me \
  -H "Cookie: appAccessKey=your-key; appKey=your-app-key" -v
```

## 环境配置

### 开发环境 (backend/.env)

```env
ENVIRONMENT=development
DEV_USER_ID=0000000
```

### 生产环境 (backend/.env)

```env
ENVIRONMENT=production
# Bohrium 认证信息将从 cookies 中获取
```

## 相关代码位置

- 认证逻辑: `backend/auth.py`
- 认证路由: `backend/routers/auth_router.py`
- CORS 配置: `backend/main.py`
- 前端 API 客户端: `src/lib/api.ts`
- 前端认证上下文: `src/contexts/AuthContext.tsx`

## 常见错误

### 400 Bad Request
- 缺少必需的 cookies
- 请求格式不正确
- CORS 预检失败

### 401 Unauthorized
- 认证信息无效
- Bohrium SDK 认证失败
- Token 过期

### 403 Forbidden
- 权限不足
- 积分不足（如果使用积分鉴权）

## 后续建议

1. **统一认证机制**：决定是使用 userId 还是 Bohrium SDK
2. **环境区分**：开发环境使用简化认证，生产环境使用完整认证
3. **错误处理**：提供更友好的错误提示
4. **文档完善**：更新 README.md 说明认证流程
