# Research Assistant

一个基于 AI 的研究助手平台，帮助用户管理研究工作空间、与学术论文交互，并提供智能协作功能。

## ✨ 功能特性

- 🔐 **用户认证系统**：基于 userId 的 Cookie 认证机制
- 📚 **工作空间管理**：创建和管理多个研究工作空间
- 💬 **智能对话**：与 AI 进行研究相关的对话
- 📄 **论文解析**：支持 PDF 论文上传和智能解析
- 🧠 **思维导图**：可视化研究思路和知识结构
- 🎨 **现代化 UI**：基于 React + TailwindCSS + shadcn/ui 构建

## 🛠️ 技术栈

### 前端
- **框架**：React 18 + TypeScript
- **构建工具**：Vite
- **UI 组件**：shadcn/ui + Radix UI
- **样式**：TailwindCSS
- **路由**：React Router v6
- **图标**：Lucide React
- **PDF 处理**：react-pdf
- **流程图**：ReactFlow

### 后端
- **框架**：FastAPI
- **数据库**：MySQL 8.0+
- **ORM**：SQLAlchemy
- **认证**：JWT + Cookie
- **API 客户端**：httpx
- **异步文件处理**：aiofiles

### 外部服务
- **LLM API**：阿里云通义千问 (Qwen)
- **学术搜索**：Semantic Scholar API
- **Mind API**：思维导图生成服务 (localhost:8008)
- **Summary API**：论文摘要生成服务 (localhost:8000)
- **Search API**：论文搜索代理服务 (localhost:8066)
- **Idea API**：研究想法生成服务 (localhost:8001)

## 📋 前提条件

- Python 3.8+
- Node.js 16+
- MySQL 8.0+
- pnpm (推荐) 或 npm

## 🚀 快速开始

### 1. 克隆项目

```bash
git clone <repository-url>
cd research-assistant
```

### 2. 数据库初始化

```bash
# 连接到 MySQL
mysql -u root -p

# 创建数据库
CREATE DATABASE research_assistant CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

# 执行初始化脚本
source backend/research_assistant.sql;

# 验证表结构
USE research_assistant;
DESCRIBE users;
```

### 3. 后端配置

```bash
cd backend

# 复制环境变量配置文件
cp .env.example .env

# 编辑 .env 文件，配置以下内容：
# - DATABASE_URL: MySQL 数据库连接字符串
# - SECRET_KEY: JWT 密钥
# - OPENAI_API_KEY: 通义千问 API 密钥
# - MINERU_API_TOKEN: MinerU API Token
# - DEV_USER_ID: 开发环境默认用户 ID

# 安装 Python 依赖
pip install -r requirements.txt

# 启动后端服务
python main.py
```

后端将在 http://localhost:8006 启动

### 4. 前端配置

```bash
# 返回项目根目录
cd ..

# 安装前端依赖
pnpm install

# 启动前端开发服务器
pnpm dev
```

前端将在 http://localhost:5173 启动

### 5. 验证安装

1. 打开浏览器访问 http://localhost:5173
2. 打开开发者工具 (F12) → Application → Cookies
3. 确认看到 `userId` cookie（开发环境默认值为 `0000000`）
4. 尝试创建工作空间，测试功能是否正常

## 🧪 测试

### 后端测试

```bash
cd backend
python test_cookie_auth.py
```

预期输出：
```
✓ 用户自动创建成功
✓ 返回相同用户，认证一致
✓ DEV_USER_ID 认证成功
✓ 认证的 API 调用成功
```

### 手动 API 测试

```bash
# 测试获取用户信息
curl -X GET http://localhost:8006/auth/me \
  -H "Cookie: userId=test-user-123"

# 测试创建工作空间
curl -X POST http://localhost:8006/workspaces/ \
  -H "Content-Type: application/json" \
  -H "Cookie: userId=test-user-123" \
  -d '{"name":"测试工作空间","description":"测试"}'

# 测试获取工作空间列表
curl -X GET http://localhost:8006/workspaces/ \
  -H "Cookie: userId=test-user-123"
```

## 📁 项目结构

```
research-assistant/
├── backend/                 # 后端服务
│   ├── agents/             # AI 智能体模块
│   │   ├── paperfinder/    # 论文搜索智能体
│   │   ├── paperidea/      # 论文想法生成智能体
│   │   └── paperreader/    # 论文阅读和思维导图生成智能体
│   ├── routers/            # API 路由
│   │   ├── auth_router.py
│   │   ├── chat_router.py
│   │   ├── idea_router.py
│   │   ├── mindmap_router.py
│   │   ├── papers_router.py
│   │   ├── search_router.py    # 论文搜索路由
│   │   ├── session_router.py
│   │   ├── summary_router.py   # 摘要生成路由
│   │   └── workspace_router.py
│   ├── services/           # 服务层
│   │   ├── ai_service_client.py  # AI 服务基础客户端
│   │   ├── idea_service.py       # 想法生成服务
│   │   ├── mind_service.py       # 思维导图服务
│   │   └── search_service.py     # 搜索服务
│   ├── models.py           # 数据模型
│   ├── schemas.py          # Pydantic schemas
│   ├── auth.py             # 认证逻辑
│   ├── config.py           # 配置管理
│   ├── database.py         # 数据库连接
│   ├── dependencies.py     # 依赖注入
│   ├── main.py             # 应用入口
│   ├── research_assistant.sql  # 数据库初始化脚本
│   └── requirements.txt    # Python 依赖
├── src/                    # 前端源码
│   ├── components/         # React 组件
│   ├── contexts/           # React Context
│   ├── hooks/              # 自定义 Hooks
│   ├── lib/                # 工具库
│   ├── pages/              # 页面组件
│   │   ├── APITestPage.tsx
│   │   ├── PaperReadingPage.tsx
│   │   ├── WorkspaceDetailPage.tsx
│   │   └── WorkspacesPage.tsx
│   ├── types/              # TypeScript 类型定义
│   ├── App.tsx             # 应用主组件
│   └── main.tsx            # 应用入口
├── public/                 # 静态资源
├── docs/                   # 文档
├── supabase/              # Supabase 配置（可选）
│   ├── functions/         # Edge Functions
│   ├── migrations/        # 数据库迁移
│   └── tables/            # 表结构定义
├── package.json           # 前端依赖配置
├── vite.config.ts         # Vite 配置
├── tailwind.config.js     # TailwindCSS 配置
└── tsconfig.json          # TypeScript 配置
```

## 🔧 环境变量配置

### 后端 (backend/.env)

```env
# 服务器配置
API_HOST=0.0.0.0
API_PORT=8006

# 数据库配置
DATABASE_URL=mysql+pymysql://root:password@localhost:3306/research_assistant

# JWT 配置
SECRET_KEY=your-secret-key-here-change-in-production
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

# LLM API 配置
OPENAI_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
OPENAI_API_KEY=your-llm-api-key
OPENAI_MODEL=gemini-2.5-flash-lite

# Semantic Scholar API
SEMANTIC_SCHOLAR_API_KEY=your-semantic-scholar-api-key

# Mind API 配置
MIND_API_HOST=localhost
MIND_API_PORT=8008
MIND_API_TIMEOUT=30.0
MIND_API_MAX_RETRIES=3
MIND_API_MAX_CONCURRENT=2

# Summary API 配置
SUMMARY_API_HOST=localhost
SUMMARY_API_PORT=8000

# Search API 配置
SEARCH_API_HOST=localhost
SEARCH_API_PORT=8066
DEFAULT_PAPER_COUNT=10

# Idea API 配置
IDEA_API_HOST=localhost
IDEA_API_PORT=8001

# CORS 配置
CORS_ORIGINS=http://localhost:5173,http://localhost:3000

# 文件存储路径
UPLOAD_DIR=./uploads

# 开发环境默认用户ID
DEV_USER_ID=0000000
```

## 🐛 常见问题

### Q: 数据库迁移失败

**A:** 确保：
1. MySQL 服务正在运行
2. 数据库 `research_assistant` 已创建
3. 用户有足够权限
4. 字符集设置为 utf8mb4

### Q: 后端启动报错 "DEV_USER_ID not found"

**A:** 检查 `backend/.env` 文件是否包含 `DEV_USER_ID=0000000`

### Q: 前端无法连接后端

**A:** 确保：
1. 后端正在运行 (http://localhost:8006)
2. CORS 配置正确
3. 检查浏览器控制台错误信息
4. 防火墙未阻止端口

### Q: Cookie 未设置

**A:** 检查：
1. 浏览器是否阻止了 cookie
2. 是否在隐私模式/无痕模式
3. 浏览器控制台是否有错误
4. 后端 CORS 配置是否正确

### Q: 401 认证失败

**A:** 
1. 清除浏览器 cookie
2. 刷新页面
3. 检查后端日志
4. 确认 userId cookie 已正确设置

### Q: LLM API 调用失败

**A:**
1. 检查 API 密钥是否正确
2. 确认账户余额充足
3. 检查网络连接
4. 查看后端日志获取详细错误信息

### Q: 部署到云服务器后出现跨域或连接错误

**A:** 前端仍在尝试连接 localhost，需要配置正确的后端地址：

**方法一：使用环境变量（推荐）**
```bash
# 在项目根目录创建 .env 文件
echo "VITE_API_BASE_URL=http://your-server-ip:8006" > .env

# 或者修改为域名
echo "VITE_API_BASE_URL=https://api.yourdomain.com" > .env

# 重新构建前端
pnpm build
```

**方法二：构建时指定环境变量**
```bash
# Linux/Mac
VITE_API_BASE_URL=http://your-server-ip:8006 pnpm build

# Windows PowerShell
$env:VITE_API_BASE_URL="http://your-server-ip:8006"; pnpm build

# Windows CMD
set VITE_API_BASE_URL=http://your-server-ip:8006 && pnpm build
```

**方法三：使用生产环境配置文件**
```bash
# 创建 .env.production 文件
cp .env.example .env.production

# 编辑 .env.production，修改为你的服务器地址
# VITE_API_BASE_URL=http://your-server-ip:8006

# 构建时会自动使用 .env.production
pnpm build
```

**注意事项：**
1. 确保后端服务器的防火墙已开放 8006 端口
2. 如果使用 HTTPS，需要配置 SSL 证书
3. 确保后端 CORS 配置允许前端域名
4. 部署后需要重新构建前端 (`pnpm build`)

## 📚 相关文档

- [快速启动指南](./QUICK_START.md) - 详细的启动步骤
- [API 文档](http://localhost:8006/docs) - FastAPI 自动生成的 API 文档
- [MinerU API 文档](./docs/MinerU_API_Documentation_Analysis.md)
- [研究总结](./docs/Research_Summary.md)

## 🔄 开发命令

### 前端

```bash
# 安装依赖
pnpm install

# 启动开发服务器
pnpm dev

# 构建生产版本
pnpm build

# 预览生产构建
pnpm preview

# 代码检查
pnpm lint

# 清理依赖
pnpm clean
```

### 后端

```bash
# 启动开发服务器
python main.py

# 运行测试
python test_cookie_auth.py

# 查看数据库
mysql -u root -p research_assistant
```

## 🗄️ 数据库管理

### 查看用户表

```sql
SELECT id, full_name, created_at FROM users;
```

### 查看工作空间

```sql
SELECT id, name, user_id FROM workspaces;
```

### 备份数据库

```bash
mysqldump -u root -p research_assistant > backup.sql
```

### 恢复数据库

```bash
mysql -u root -p research_assistant < backup.sql
```

## 🔐 安全建议

1. **生产环境**：
   - 修改 `SECRET_KEY` 为强随机字符串
   - 使用 HTTPS
   - 配置适当的 CORS 策略
   - 定期更新依赖包

2. **API 密钥**：
   - 不要将 `.env` 文件提交到版本控制
   - 使用环境变量或密钥管理服务
   - 定期轮换 API 密钥

3. **数据库**：
   - 使用强密码
   - 限制数据库访问权限
   - 定期备份数据

## 🤝 贡献指南

欢迎提交 Issue 和 Pull Request！

1. Fork 本仓库
2. 创建特性分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 开启 Pull Request

## 📄 许可证

[MIT License](LICENSE)

## 📞 支持

如有问题，请：
- 查看后端日志
- 检查浏览器控制台
- 查看数据库日志
- 提交 Issue

## 🙏 致谢

- [FastAPI](https://fastapi.tiangolo.com/)
- [React](https://react.dev/)
- [shadcn/ui](https://ui.shadcn.com/)
- [TailwindCSS](https://tailwindcss.com/)
- [阿里云通义千问](https://dashscope.aliyun.com/)
