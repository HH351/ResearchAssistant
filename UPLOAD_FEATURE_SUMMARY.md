# 论文上传功能 - 完成状态

## ✅ 已实现功能

### 后端 API (backend/routers/papers_router.py)
- **POST /papers/upload** - 上传PDF论文文件
  - ✅ 支持批量上传多个PDF文件
  - ✅ 验证文件类型（仅PDF）
  - ✅ 验证文件大小（最大50MB）
  - ✅ 验证用户身份（通过cookie userId）
  - ✅ 验证工作区所有权（用户只能上传到自己的workspace）
  - ✅ 清理并生成唯一文件名
  - ✅ 保存文件到UPLOAD_DIR目录
  - ✅ 从文件名提取论文标题（去除扩展名，转换下划线为空格）
  - ✅ 创建Paper数据库记录

### 前端组件
- **FileUploadArea.tsx** - 文件上传组件
  - ✅ 拖拽上传功能
  - ✅ 点击选择文件
  - ✅ 多文件选择
  - ✅ 显示已选择的文件列表
  - ✅ 删除已选择的文件
  - ✅ 文件大小格式化显示
  - ✅ 上传进度状态
  - ✅ 上传按钮

- **api.ts** - API客户端
  - ✅ paperAPI.upload() 方法
  - ✅ 自动处理FormData和Cookie

- **WorkspaceDetailPage.tsx** - 页面集成
  - ✅ 已集成FileUploadArea组件
  - ✅ 上传后自动刷新论文列表
  - ✅ 显示上传成功/失败消息

## 📝 配置文件说明

### Backend (.env)
```
UPLOAD_DIR=./uploads        # 上传文件存储目录
MAX_FILE_SIZE=50MB          # 文件大小限制
DEV_USER_ID=0000000         # 开发环境默认用户ID
```

### Frontend (.env.local)
```
VITE_API_BASE_URL=http://localhost:8000
```

## 🚀 测试步骤

### 1. 启动后端服务器

```bash
cd /mnt/f/mywork/arxiv_proj/research-assistant/backend

# 如果有虚拟环境，激活它
# source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate      # Windows

# 安装依赖（如果还没有安装）
pip install -r requirements.txt

# 确保数据库已配置（检查DATABASE_URL在.env中）

# 启动服务器
python main.py
```

服务器将在 http://localhost:8000 启动

### 2. 验证API文档

打开浏览器访问: http://localhost:8000/docs

查找 `POST /papers/upload` 端点，点击 "Try it out" 进行测试

### 3. 启动前端开发服务器

```bash
cd /mnt/f/mywork/arxiv_proj/research-assistant

# 安装依赖（如果还没有安装）
pnpm install

# 启动开发服务器
pnpm dev
```

前端将在 http://localhost:5173 启动

### 4. 测试文件上传功能

1. 访问工作区页面（例如: http://localhost:5173/workspaces/{workspace-id}）
2. 在搜索框下方找到 "上传PDF论文" 区域
3. 拖拽PDF文件到虚线框区域，或点击"选择文件"
4. 选择要上传的PDF文件（可多选）
5. 点击"上传"按钮
6. 查看上传进度和结果
7. 验证上传成功后，论文是否出现在列表中

## 🧪 API 测试示例

### 使用 curl 测试上传API

```bash
# 创建一个测试PDF文件（如果不存在）
echo "%PDF-1.4 test" > test_paper.pdf

# 上传文件（确保已经登录，有有效的userId cookie）
curl -X POST \
  -F "workspace_id=your-workspace-id" \
  -F "files=@test_paper.pdf" \
  -c cookies.txt \
  http://localhost:8000/papers/upload
```

### 预期响应

```json
{
  "uploaded_count": 1,
  "failed_count": 0,
  "papers": [
    {
      "id": "paper-uuid",
      "workspace_id": "workspace-id",
      "title": "test paper",
      "pdf_storage_url": "./uploads/test_paper_20241110_143022_a1b2c3.pdf",
      "created_at": "2024-11-10T14:30:22"
    }
  ],
  "errors": []
}
```

## 🔒 安全特性

1. **用户身份验证**: 仅允许认证用户上传（通过cookie userId）
2. **工作区权限**: 验证workspace是否属于当前用户
3. **文件类型验证**: 仅接受 application/pdf 类型文件
4. **文件大小限制**: 最大50MB，防止大文件攻击
5. **文件名清理**: 移除特殊字符，防止目录遍历
6. **唯一文件名**: 使用UUID + 时间戳生成唯一文件名

## 📁 文件结构

```
backend/
├── routers/
│   └── papers_router.py      # 上传API实现
├── schemas.py                # PaperUploadResponse schema
└── uploads/                  # 上传文件存储目录（自动创建）

src/
├── components/
│   └── FileUploadArea.tsx    # 文件上传组件
├── pages/
│   └── WorkspaceDetailPage.tsx # 页面集成
└── lib/
    └── api.ts                 # API客户端方法
```

## ⚠️ 注意事项

1. **确保数据库连接正常**: 检查 .env 中的 DATABASE_URL
2. **确保文件上传目录可写**: 运行用户需要有 uploads/ 目录的写入权限
3. **CORS配置**: 确保 CORS_ORIGINS 包含前端地址 (http://localhost:5173)
4. **MySQL服务**: 确保MySQL服务正在运行，且数据库已创建

## 🐛 常见问题

### 后端无法启动
- 检查端口8000是否被占用
- 检查数据库连接配置
- 检查Python依赖是否已安装

### 文件上传失败
- 检查文件是否为PDF格式
- 检查文件大小是否超过50MB
- 检查上传目录权限
- 检查浏览器控制台和backend日志

### 上传后的论文不显示
- 检查数据库中是否创建了Paper记录
- 检查uploads/目录是否有文件
- 检查文件路径是否正确存储在pdf_storage_url字段

## 🔧 待优化项（可选）

1. 批量上传时显示每个文件的单独进度
2. 添加上传取消功能
3. 添加上传历史记录页面
4. 支持拖放文件夹上传
5. 文件大小压缩（对于图片较多的PDF）
6. OCR支持（对于扫描版PDF）
7. 文件上传排队和后台处理
8. 上传完成后自动触发MindMap生成

## 📖 相关文档

- OpenSpec提案: `openspec/changes/add-paper-upload/`
- API文档: http://localhost:8000/docs (Swagger UI)
- 项目文档: CLAUDE.md
