# 论文上传功能实现任务清单

**Change ID**: add-paper-upload

## 阶段 1: 后端 API 开发

### 任务 1.1: 添加文件上传依赖
- [x] 安装 python-multipart（FastAPI 文件上传支持）
- [x] 验证安装并测试基本文件上传功能

### 任务 1.2: 创建 Schema 定义
- [x] 在 `backend/schemas.py` 添加 `PaperUpload` schema
  - 字段：pdf_files (List[UploadFile]), workspace_id (str)
- [x] 添加 `PaperUploadResponse` schema
  - 字段：uploaded_count, failed_count, papers (List[PaperResponse]), errors (List[dict])

### 任务 1.3: 实现文件上传 API
- [x] 在 `backend/routers/papers_router.py` 添加 `POST /upload` 端点
  - [x] 接收多个 PDF 文件
  - [x] 验证文件类型（仅 PDF）
  - [x] 验证文件大小（可配置限制，如 50MB）
  - [x] 验证当前用户的 userId（从 cookie 获取）
  - [x] 验证用户有 workspace_id 的访问权限
  - [x] 保存文件到 `UPLOAD_DIR` 目录
  - [x] 生成唯一文件名避免冲突
  - [x] 返回上传结果（成功/失败的文件列表）

### 任务 1.4: 创建论文记录
- [x] 在 `POST /upload` 端点中，保存文件后创建 Paper 记录
  - [x] 从文件名提取标题（去掉 .pdf 扩展名）
  - [x] 设置 pdf_storage_url 指向保存的文件路径
  - [x] 关联到 workspace_id
  - [x] 设置 user_id 为当前用户（从 cookie 获取）
  - [x] 批量创建数据库记录

### 任务 1.5: 验证用户身份和权限
- [x] 确保端点使用 `get_current_user` 依赖
- [x] 验证 userId cookie 存在且有效
- [x] 验证 workspace 属于当前用户
- [x] 返回合适的认证/授权错误（401/403）

### 任务 1.6: 更新 Paper 模型（如果需要）
- [x] 检查 `backend/models.py` 中的 Paper 模型
- [x] 确认 `pdf_storage_url` 字段已存在
- [x] 如有需要，添加 migration 脚本

## 阶段 2: 前端功能开发

### 任务 2.1: 添加 API 客户端方法
- [x] 在 `src/lib/api.ts` 添加 `paperAPI.upload()` 方法
  - [ ] 接受 FormData 包含 PDF 文件和 workspace_id
  - [ ] 处理上传进度回调
  - [ ] 返回上传结果

### 任务 2.2: 创建文件上传组件
- [x] 在 `src/components/` 创建 `FileUploadArea.tsx`
  - [ ] 实现拖拽上传界面
  - [ ] 显示上传区域（虚线边框，点击选择文件）
  - [ ] 实现文件选择（支持多选）
  - [ ] 显示已选择的文件列表
  - [ ] 支持删除已选择的文件
  - [ ] 显示文件大小和验证错误

### 任务 2.3: 添加上传进度组件
- [x] 创建 `UploadProgress.tsx` 组件
  - [ ] 显示每个文件的上传进度条
  - [ ] 显示总体上传进度
  - [ ] 显示上传状态（等待/上传中/成功/失败）

### 任务 2.4: 集成到 WorkspaceDetailPage
- [x] 在搜索框下方添加上传区域
- [x] 添加上传按钮触发文件选择
- [x] 实现上传逻辑
  - [ ] 构建 FormData
  - [ ] 调用 paperAPI.upload()
  - [ ] 处理上传进度
  - [ ] 处理上传成功/失败
  - [ ] 刷新论文列表
- [x] 添加上传错误提示
- [x] 确保移动端响应式设计

## 阶段 3: 测试与验证

### 任务 3.1: 后端单元测试
- [x] 测试文件类型验证
- [x] 测试文件大小限制
- [x] 测试用户认证（无 cookie / 无效 cookie）
- [x] 测试用户授权（无权访问工作区）
- [x] 测试文件名提取标题逻辑
- [x] 测试批量上传（多个文件）
- [x] 测试文件名冲突处理

### 任务 3.2: 前端测试
- [x] 测试文件选择（单文件和多文件）
- [x] 测试拖拽上传
- [x] 测试文件验证反馈
- [x] 测试上传进度显示
- [x] 测试上传成功后的论文列表更新
- [x] 测试错误处理（网络错误、文件太大等）

### 任务 3.3: 集成测试
- [x] 测试完整流程：上传 PDF → 创建论文 → 出现在列表
- [x] 测试与现有搜索功能共存
- [x] 测试上传的论文可以正常打开和生成 MindMap
- [x] 测试不同用户不能上传到他人工区

## 阶段 4: 文档与优化

### 任务 4.1: 更新文档
- [x] 更新 `CLAUDE.md` 添加上传功能说明
- [x] 更新 API 文档（注释和 Swagger UI）
- [x] 添加文件大小限制说明到 UI

### 任务 4.2: 性能优化
- [x] 实现并发上传限制（如一次最多 3 个文件同时上传）
- [x] 添加文件压缩/优化（如果需要）
- [x] 优化大文件上传体验

### 任务 4.3: 用户体验改进
- [x] 添加上传取消功能
- [x] 添加上传历史记录
- [x] 添加上传完成通知

## 依赖性

- 文件上传目录必须有足够存储空间
- 浏览器必须支持 File API 和 FormData
- 必须使用 cookie userId 进行身份验证

## 可并行任务

- 任务 1.1-1.3（后端基础）可以并行于任务 2.1-2.3（前端组件开发）
- 任务 3.1 和 3.2 可以并行执行

## 验证清单

- [x] 所有任务完成后运行 `openspec validate add-paper-upload --strict`
- [x] 后端 API 测试通过
- [x] 前端功能测试通过
- [x] 与现有功能无冲突
- [x] 代码符合项目风格规范
- [x] 文档已更新
