# 运行指南

## 环境要求

- Python 3.10+
- Node.js 18+ (pnpm)
- MySQL 8.0+
- Redis 6.0+ (可选，用于分布式队列)
- Docker (可选，用于运行 Redis)

## 快速启动

### 1. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env 配置数据库和API密钥
```

### 2. 安装 Python 依赖

```bash
pip install -r requirements.txt
```

### 3. 编译前端（可选）

```bash
./build_frontend.sh
```

将 `frontend/` 编译到 `static/` 目录。

### 4. 启动 Redis（可选，用于多 Worker 模式）

**方式 A：Docker（推荐）**
```bash
# 启动 Docker 守护进程（WSL2 环境）
dockerd > /tmp/dockerd.log 2>&1 &

# 运行 Redis 容器
docker run -d --name redis -p 6380:6379 --restart unless-stopped redis:alpine

# 验证
redis-cli -p 6380 ping  # 应返回 PONG
```

**方式 B：直接安装**
```bash
# Ubuntu/Debian
apt-get install redis-server -y
service redis-server start

# 验证
redis-cli ping  # 应返回 PONG
```

配置 `.env`：
```bash
# Docker 方式（端口 6380）
REDIS_URL=redis://localhost:6380/0

# 直接安装方式（默认端口 6379）
REDIS_URL=redis://localhost:6379/0
```

> **注意**：不配置 `REDIS_URL` 时使用内存队列（仅支持单 Worker）

### 5. 启动服务

```bash
./starter.sh
```

启动顺序：
1. MySQL 服务
2. 搜索代理 (127.0.0.1:8066)
3. 创意生成代理 (127.0.0.1:8089)
4. 论文阅读代理 (127.0.0.1:8008)
5. 主服务 (0.0.0.0:50001)
   - 有 Redis：4 Worker 模式（分布式队列）
   - 无 Redis：1 Worker 模式（内存队列）

## 访问地址

- 主应用: http://localhost:50001
- API文档: http://localhost:50001/docs
- 队列状态: http://localhost:50001/api/queue/stats

## 任务队列系统

系统内置任务队列用于控制长时间操作（思维导图、创意生成、搜索）的并发。

| 配置 | 说明 |
|------|------|
| `ENABLE_TASK_QUEUE=true` | 启用队列系统 |
| `REDIS_URL` | 设置后启用分布式队列，支持多 Worker |
| `QUEUE_LIMIT_*` | 各任务类型的并发限制 |
| `QUEUE_MAX_SIZE_*` | 各任务类型的队列容量 |

## 日志

- 主服务: `logs/main.log`
- 搜索代理: `logs/search_agent.log`
- 创意生成: `logs/idea_maker.log`
- 论文阅读: `logs/summary_agent.log`
