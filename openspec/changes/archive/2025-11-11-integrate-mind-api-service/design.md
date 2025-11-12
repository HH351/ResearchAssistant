# 集成 Mind API 服务 - 架构设计

## 1. 系统架构概述

### 1.1 整体架构

```
┌─────────────────────────────────────────────────────────────┐
│                    Frontend (React)                         │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐  │
│  │  Paper List  │    │   Mindmap    │    │   PDF View   │  │
│  │              │───▶│   Canvas     │───▶│              │  │
│  └──────────────┘    └──────────────┘    └──────────────┘  │
└─────────────────────────────────────────────────────────────┘
                                   │ (REST API + WebSocket)
                                   ▼
┌─────────────────────────────────────────────────────────────┐
│                 Backend (FastAPI)                           │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐  │
│  │  Mindmap     │    │   Task       │    │    PDF       │  │
│  │   Router     │    │  Management  │    │  Upload      │  │
│  └──────┬───────┘    └──────┬───────┘    └──────┬───────┘  │
└─────────┼───────────────────┼───────────────────┼──────────┘
          │                   │                   │
          ▼                   ▼                   ▼
┌──────────────────── ┌──────────────  ┌──────────────┐
│  MindmapService    │  MindmapTask   │   Paper      │
│                    │   Service      │  Service     │
└──────────┬─────────└────────┬───────└──────┬───────┘
           │                  │              │
           │                  │              │
┌──────────▼──────────────────▼──────────────▼───────┐
│       Database (MySQL + Redis Cache)             │
│  ┌──────────┐   ┌──────────┐   ┌──────────┐     │
│  │ Papers   │   │ Mindmap  │   │ Mindmap  │     │
│  │          │   │  Nodes   │   │  Tasks   │     │
│  └──────────┘   └──────────┘   └──────────┘     │
└───────────────────────────────────────────────────┘
           │
           │ (HTTP)
           │
┌──────────▼────────────────────────────────────────┐
│         Mind API Service (外部服务)               │
│  ┌──────────┐   ┌──────────┐   ┌──────────┐      │
│  │  Upload  │   │   Task   │   │  Parse   │      │
│  │  Endpoint│   │  Status  │   │ Engine   │      │
│  └──────────┘   └──────────┘   └──────────┘      │
└───────────────────────────────────────────────────┘
```

### 1.2 核心组件说明

| 组件 | 职责 | 技术栈 |
|------|------|--------|
| Frontend | 用户界面、任务轮询、PDF 预览 | React, TypeScript, PDF.js |
| Backend API | REST API 路由、请求处理 | FastAPI, SQLAlchemy |
| MindmapService | 调用 Mind API、数据转换 | Python, httpx |
| TaskService | 任务状态管理、轮询、重试 | Python, asyncio |
| Database | 数据持久化 | MySQL (SQLAlchemy ORM) |
| Redis Cache | 缓存 mindmap 数据（可选） | Redis |
| Mind API | PDF 解析、思维导图生成 | 外部 FastAPI 服务 |

## 2. 数据流设计

### 2.1 PDF 解析完整流程

```mermaid
sequenceDiagram
    participant User
    participant Frontend
    participant MindmapRouter
    participant TaskService
    participant MindmapService
    participant MindAPI
    participant Database

    User->>Frontend: 点击论文的"解析"按钮
    Frontend->>MindmapRouter: POST /mindmap/parse {paper_id}

    Note over MindmapRouter: 验证 Paper 存在且属于当前用户

    MindmapRouter->>Database: 查询 Paper.pdf_storage_url
    Database-->>MindmapRouter: 返回文件路径

    MindmapRouter->>TaskService: create_task(paper_id, pdf_path)
    TaskService->>Database: 创建 MindmapTask (status: pending)

    MindmapRouter->>MindmapService: upload_pdf(pdf_path)
    MindmapService->>MindAPI: POST /api/v1/mindmap/upload
    MindAPI-->>MindmapService: 返回 {task_id, status: pending}

    MindmapService->>TaskService: update_task(mindapi_task_id)
    TaskService->>Database: 更新 task.mindapi_task_id

    MindmapRouter-->>Frontend: 返回 {task_id, status: pending}

    Note over Frontend: 开始轮询 (3-5s 间隔)

    loop 直到任务完成
        Frontend->>MindmapRouter: GET /mindmap/tasks/{task_id}
        MindmapRouter->>TaskService: get_task_status()
        TaskService->>MindAPI: GET /api/v1/tasks/{mindapi_task_id}
        MindAPI-->>TaskService: 返回 {status, mindmap_json?}

        alt status == completed
            TaskService->>Database: 更新 status=completed
            TaskService->>Database: 存储 mindmap_json, source_map
            TaskService-->>MindmapRouter: completed
            MindmapRouter-->>Frontend: completed
            Frontend: 停止轮询
        else status == failed
            TaskService->>Database: 更新 status=failed
            TaskService-->>MindmapRouter: failed
            MindmapRouter-->>Frontend: failed
            Frontend: 显示重试按钮
        else
            TaskService-->>MindmapRouter: pending/processing
            MindmapRouter-->>Frontend: pending/processing
        end
    end

    User->>Frontend: 点击思维导图节点
    Frontend->>Database: 查询节点 source_text, bbox
    Database-->>Frontend: 返回节点数据
    Frontend->>PDFViewer: 渲染 PDF 第 X 页
    Frontend->>PDFViewer: 高亮 bbox 区域
```

### 2.2 并发控制流程

```mermaid
graph TD
    A[用户提交解析请求] --> B{当前并发数 < MAX_CONCURRENT?}
    B -->|是| C[直接调用 Mind API]
    B -->|否| D[加入请求队列]
    D --> E[等待信号量]
    E --> C
    C --> F[解析完成]
    F --> G[释放信号量]
    G --> H{队列中有等待请求?}
    H -->|是| I[唤醒下一个请求]
    H -->|否| J[结束]
    I --> C
```

## 3. 数据库设计

### 3.1 现有表结构

```sql
-- Papers 表（现有，保持不变）
CREATE TABLE papers (
    id VARCHAR(36) PRIMARY KEY,
    workspace_id VARCHAR(36) NOT NULL,
    title TEXT NOT NULL,
    authors JSON,
    abstract TEXT,
    publication_year INTEGER,
    venue VARCHAR(255),
    citation_count INTEGER DEFAULT 0,
    pdf_url TEXT,              -- 外部 PDF URL
    pdf_storage_url TEXT,      -- 本地存储路径
    semantic_scholar_id VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

-- MindmapNodes 表（现有）
CREATE TABLE mindmap_nodes (
    id VARCHAR(36) PRIMARY KEY,
    paper_id VARCHAR(36) NOT NULL,
    node_id VARCHAR(50),       -- LLM 生成的节点 ID
    level INTEGER NOT NULL,
    node_type VARCHAR(50),     -- root, main, sub
    title VARCHAR(500) NOT NULL,
    content TEXT,
    tags JSON,
    emoji VARCHAR(10),
    bounding_box JSON,
    page_number INTEGER,
    parent_node_id VARCHAR(36),
    order_index INTEGER DEFAULT 0,
    position_x FLOAT,
    position_y FLOAT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### 3.2 扩展设计

```sql
-- 扩展 MindmapNodes 表
ALTER TABLE mindmap_nodes
ADD COLUMN source_id JSON,           -- 源文本 ID 数组 ["P1.B1", "P2.B3"]
ADD COLUMN source_text TEXT,         -- 完整的源文本
ADD COLUMN source_markers JSON,      -- 源文本标记数组
ADD COLUMN pages JSON,               -- PDF 页码数组 [1, 2, 3]
ADD COLUMN source_data JSON;         -- 完整的源数据（冗余，便于查询）

-- 新建 MindmapTasks 表（存储异步任务）
CREATE TABLE mindmap_tasks (
    id VARCHAR(36) PRIMARY KEY,
    paper_id VARCHAR(36) NOT NULL,
    mindapi_task_id VARCHAR(255),    -- Mind API 返回的 task_id
    status VARCHAR(50) NOT NULL,     -- pending, processing, completed, failed
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    completed_at TIMESTAMP,
    error_message TEXT,              -- 失败时的错误消息
    mindmap_json JSON,               -- 完整的 mindmap 数据（完成后存储）
    source_map JSON,                 -- 源文本映射
    validation_report JSON,          -- 验证报告
    pdf_metadata JSON,               -- PDF 元数据

    FOREIGN KEY (paper_id) REFERENCES papers(id) ON DELETE CASCADE,
    INDEX idx_task_status (status),
    INDEX idx_task_paper (paper_id),
    INDEX idx_task_updated (updated_at)
);
```

### 3.3 数据映射逻辑

```python
# Mind API 响应示例
{
    "mindmap_json": {
        "label": "Understanding Transformer Efficiency",
        "sourceId": ["P1.B1", "P8.B4"],
        "sourceText": "Abstract: This paper introduces...",
        "sourceMarkers": ["P1.B1", "P1.B2", "P2.B1"],
        "bbox": {"1": [[50, 60, 540, 140]], "2": [[48, 70, 538, 160]]},
        "pages": [1, 2],
        "level": 0,
        "children": [...]
    },
    "source_map": {
        "P1.B1": {"text": "Introduction...", "page": 1, "bbox": [48, 160, 540, 200]},
        "P2.B4": {"text": "We analyze...", "page": 2, "bbox": [50, 210, 520, 250]}
    }
}

# 映射到 MindmapNode
mindmap_node = {
    "id": "uuid...",
    "paper_id": "paper_uuid...",
    "node_id": "node_1",  # 从 Mind API 获取或生成
    "level": mindmap_json["level"],
    "node_type": determine_type(mindmap_json["level"]),
    "title": mindmap_json["label"],
    "content": mindmap_json["sourceText"],
    "source_id": mindmap_json["sourceId"],  # JSON array
    "source_text": mindmap_json["sourceText"],
    "source_markers": mindmap_json["sourceMarkers"],  # JSON array
    "bbox": mindmap_json["bbox"],  # JSON object
    "pages": mindmap_json["pages"],  # JSON array
    "source_data": {  # 冗余存储完整数据
        "bbox": mindmap_json["bbox"],
        "source_markers": mindmap_json["sourceMarkers"],
        "from_source_map": source_map  # 关联的 source_map 条目
    }
}
```

## 4. 并发控制设计

### 4.1 请求队列实现

```python
import asyncio
from typing import Optional

class MindmapTaskService:
    def __init__(self, max_concurrent: int = 5):
        self.max_concurrent = max_concurrent
        self.semaphore = asyncio.Semaphore(max_concurrent)
        self.queue = asyncio.Queue()
        self.active_tasks = 0

    async def submit_task(self, paper_id: str, pdf_path: str) -> str:
        """提交解析任务到队列"""
        task_id = str(uuid.uuid4())

        # 创建任务记录
        await self.create_task_record(task_id, paper_id)

        # 加入队列
        await self.queue.put({
            "task_id": task_id,
            "paper_id": paper_id,
            "pdf_path": pdf_path
        })

        # 如果未达到并发限制，立即处理
        if self.active_tasks < self.max_concurrent:
            asyncio.create_task(self.process_queue())

        return task_id

    async def process_queue(self):
        """处理队列中的任务"""
        while not self.queue.empty():
            async with self.semaphore:
                self.active_tasks += 1
                try:
                    task = await self.queue.get()
                    await self.process_task(task)
                finally:
                    self.active_tasks -= 1
                    self.queue.task_done()

    async def process_task(self, task: dict):
        """执行单个任务"""
        try:
            # 更新状态为 processing
            await self.update_task_status(task["task_id"], "processing")

            # 调用 Mind API
            mindapi_result = await self.call_mind_api(task["pdf_path"])

            # 存储结果
            await self.store_mindmap_data(task["task_id"], mindapi_result)

            # 更新状态为 completed
            await self.update_task_status(task["task_id"], "completed")

        except Exception as e:
            # 更新状态为 failed
            await self.update_task_status(task["task_id"], "failed", str(e))

            # 清理数据（删除 Paper 记录）
            await self.cleanup_failed_task(task["paper_id"])

    async def call_mind_api(self, pdf_path: str) -> dict:
        """调用 Mind API 服务"""
        # 实现文件上传和状态轮询
        # 使用 ai_service_client 进行请求
        pass
```

### 4.2 速率限制处理

```python
# 在 ai_service_client.py 中已实现
class AIServiceClient:
    async def request(self, method: str, endpoint: str, **kwargs) -> dict:
        for attempt in range(self.max_retries):
            try:
                response = await self.client.request(method, url, **kwargs)

                if response.status_code == 200:
                    return response.json()

                elif response.status_code == 429:  # Rate limit
                    if attempt < self.max_retries - 1:
                        wait_time = 2  ** attempt  # 指数退避
                        await asyncio.sleep(wait_time)
                        continue
                    else:
                        raise ServiceRateLimitError()

                # ... 其他错误处理
```

## 5. 前端设计

### 5.1 状态管理（React Context）

```typescript
// MindmapTaskContext.tsx
interface MindmapTaskContextType {
  task: MindmapTask | null;
  isPolling: boolean;
  startPolling: (taskId: string) => void;
  stopPolling: () => void;
  retryTask: () => Promise<void>;
}

const MindmapTaskContext = createContext<MindmapTaskContextType | undefined>(undefined);

export const MindmapTaskProvider: React.FC = ({ children }) => {
  const [task, setTask] = useState<MindmapTask | null>(null);
  const [isPolling, setIsPolling] = useState(false);
  const intervalRef = useRef<NodeJS.Timeout | null>(null);

  const startPolling = async (taskId: string) => {
    setIsPolling(true);

    // 立即查询一次
    const initialTask = await api.getMindmapTaskStatus(taskId);
    setTask(initialTask);

    // 如果未完成，开始轮询
    if (initialTask.status === 'pending' || initialTask.status === 'processing') {
      intervalRef.current = setInterval(async () => {
        const updatedTask = await api.getMindmapTaskStatus(taskId);
        setTask(updatedTask);

        // 完成或失败时停止轮询
        if (updatedTask.status === 'completed' || updatedTask.status === 'failed') {
          stopPolling();
        }
      }, 3000); // 3 秒间隔
    }
  };

  const stopPolling = () => {
    setIsPolling(false);
    if (intervalRef.current) {
      clearInterval(intervalRef.current);
      intervalRef.current = null;
    }
  };

  const retryTask = async () => {
    if (task) {
      const newTask = await api.retryMindmapTask(task.id);
      setTask(newTask);
      startPolling(newTask.id);
    }
  };

  useEffect(() => {
    return () => {
      stopPolling();
    };
  }, []);

  return (
    <MindmapTaskContext.Provider value={{ task, isPolling, startPolling, stopPolling, retryTask }}>
      {children}
    </MindmapTaskContext.Provider>
  );
};
```

### 5.2 UI 组件结构

```tsx
// PaperReadingPage.tsx
const PaperReadingPage: React.FC = () => {
  const { task, isPolling, startPolling, retryTask } = useMindmapTask();
  const [paper, setPaper] = useState<Paper | null>(null);

  const handleParse = async () => {
    const result = await api.parsePDFToMindmap(paper.id);
    startPolling(result.task_id);
  };

  if (isPolling || (task && (task.status === 'pending' || task.status === 'processing'))) {
    return <TaskProgressIndicator task={task} />;
  }

  if (task?.status === 'failed') {
    return <TaskErrorCard task={task} onRetry={retryTask} />;
  }

  return (
    <div className="flex h-full">
      {/* 左侧：思维导图 */}
      <div className="w-3/5">
        <MindmapCanvas nodes={task?.mindmap_json} onNodeClick={handleNodeClick} />
      </div>

      {/* 右侧：PDF 预览 */}
      <div className="w-2/5 border-l">
        <PDFViewer paperId={paper.id} pageNumber={selectedPage} bbox={selectedBbox} />
      </div>
    </div>
  );
};
```

## 6. 错误处理与边界情况

### 6.1 Mind API 错误码映射

| Mind API 状态码 | 含义 | 后端处理 | 前端显示 |
|----------------|------|----------|----------|
| 200 | 成功 | 正常处理 | - |
| 202 | 已接受 | 继续轮询 | 显示"任务已提交，正在处理..." |
| 400 | 无效 URL | 记录错误，标记失败 | 显示"PDF URL 无效，请检查链接" |
| 413 | 文件过大（> 50MB） | 记录错误，删除文件 | 显示"文件超过 50MB 限制" |
| 422 | 无效文件类型 | 记录错误，删除文件 | 显示"不支持该文件格式，请上传 PDF" |
| 429 | 速率限制 | 指数退避重试 | 显示"请求过于频繁，请稍后再试..." |
| 500-599 | 服务器错误 | 重试 3 次后标记失败 | 显示"解析服务暂时不可用" |
| 网络超时 | 请求超时（30s） | 重试 3 次后标记失败 | 显示"请求超时，请重试" |

### 6.2 失败任务处理流程

```mermaid
graph TD
    A[任务失败] --> B{失败原因?}

    B -->|文件问题<br/>(413, 422)| C[删除上传的 PDF]
    B -->|服务问题<br/>(429, 5xx)| D[保留 PDF，可重试]
    B -->|网络/超时| D

    C --> E[删除 Paper 记录]
    D --> F[更新 Task 状态为 failed]
    E --> F

    F --> G[记录 error_message]
    G --> H[前端显示错误和重试按钮]

    H --> I{用户点击重试?}
    I -->|是| J[重新调用 /mindmap/parse]
    I -->|否| K[结束]
```

## 7. 安全考虑

### 7.1 API 安全

1. **无需认证**: Mind API 无需认证（根据用户需求）
2. **请求来源限制**: 限制只有后端服务可以访问 Mind API（防火墙规则）
3. **文件验证**: 上传前验证文件类型和大小，避免恶意文件
4. **路径遍历防护**: 清理文件名，防止 `../../etc/passwd` 攻击

### 7.2 数据安全

1. **用户隔离**: Paper 记录必须与 user_id 关联，防止越权访问
2. **任务隔离**: MindmapTask 只能由创建者查询和操作
3. **文件清理**: 失败的 Paper 记录必须删除，避免数据泄露

## 8. 性能优化

### 8.1 数据库索引

```sql
-- MindmapTask 表索引
CREATE INDEX idx_mindmap_task_status ON mindmap_tasks(status);
CREATE INDEX idx_mindmap_task_paper ON mindmap_tasks(paper_id);
CREATE INDEX idx_mindmap_task_updated ON mindmap_tasks(updated_at);

-- MindmapNode 表索引（如果数据量大）
CREATE INDEX idx_mindmap_node_paper ON mindmap_nodes(paper_id);
CREATE INDEX idx_mindmap_node_level ON mindmap_nodes(level);
```

### 8.2 缓存策略

```python
# 对于已完成的 mindmap 数据，缓存 1 小时
@cached(ttl=3600)
async def get_mindmap_by_paper_id(paper_id: str):
    return await db.query(MindmapNode).filter_by(paper_id=paper_id).all()
```

### 8.3 轮询优化

- 指数退避：pending 状态（5 秒）→ processing 状态（3 秒）
- 超时检测：如果最后一次更新超过 10 分钟，提示用户刷新

## 9. 替代方案

### 9.1 WebSocket 通知（可选改进）

```typescript
// 替代轮询的 WebSocket 方案
const ws = new WebSocket('ws://localhost:8000/ws/mindmap-tasks');

ws.onmessage = (event) => {
  const message = JSON.parse(event.data);

  if (message.type === 'task_completed') {
    setTask(message.task);
  } else if (message.type === 'task_failed') {
    setTask(message.task);
  }
};
```

### 9.2 手动触发 vs 自动触发

根据用户需求，采用手动触发（用户点击"解析"按钮）。替代方案：

- **自动触发**: 上传 PDF 后立即调用 Mind API（可能导致大量并发）
- **异步后台处理**: 上传到消息队列（Celery + Redis），后台 worker 处理（复杂度高）

当前方案平衡用户体验和系统负载。

## 10. 监控与告警

### 10.1 指标收集

```python
# 在 MindmapService 中添加指标
class MindmapService:
    async def call_mind_api(self, pdf_path: str):
        start_time = time.time()

        try:
            response = await self.client.post('/api/v1/mindmap/upload', ...)

            # 记录指标
            metrics.record_mindapi_request(
                status=response.status_code,
                duration=time.time() - start_time,
                file_size=os.path.getsize(pdf_path)
            )

            return response.json()
        except Exception as e:
            metrics.record_mindapi_error(type(e).__name__)
            raise
```

### 10.2 关键指标

| 指标 | 类型 | 告警阈值 |
|------|------|----------|
| Mind API 请求成功率 | Gauge | < 95% 告警 |
| 平均响应时间 | Histogram | > 30s 告警 |
| 速率限制触发次数 | Counter | > 10 次/小时 告警 |
| 解析失败率 | Gauge | > 10% 告警 |
| 活跃任务数 | Gauge | > 50 个 警告 |

## 11. 部署方案

### 11.1 本地开发

```bash
# 1. Mind API 服务已运行在 http://localhost:8008/
# 根据 @docs/Mind_API_USAGE.md 启动服务

# 2. 更新 backend/.env
MIND_API_HOST=localhost
MIND_API_PORT=8008
MIND_API_MAX_CONCURRENT=2  # 并发限制，根据 Mind API 性能调整

# 3. 启动后端
cd backend
python main.py

# 4. 启动前端
cd ../
pnpm install          # 安装 pdfjs-dist 和 @types/pdfjs-dist
pnpm dev
```

### 11.2 生产部署

```yaml
# docker-compose.yml
version: '3.8'
services:
  mind-api:
    image: mind-api:latest
    ports:
      - "8000:8000"
    environment:
      - MINERU_TOKEN=${MINERU_TOKEN}
      - LLM_API_KEY=${LLM_API_KEY}
    deploy:
      resources:
        limits:
          cpus: '4'
          memory: 8G

  backend:
    image: research-assistant-backend:latest
    environment:
      - MIND_API_HOST=mind-api
      - MIND_API_PORT=8000
      - MIND_API_MAX_CONCURRENT=10
    depends_on:
      - mind-api
```

## 12. 未来发展

### 12.1 可能的扩展

1. **批量处理**: 支持一次性解析整个工作空间的所有论文
2. **优先级队列**: 重要论文优先处理
3. **结果缓存**: 缓存 Mind API 结果到 Redis，避免重复解析
4. **增量解析**: 只解析新增或修改的章节（需要 Mind API 支持）
5. **多格式支持**: 支持 DOCX, LaTeX 等格式（取决于 MinerU 支持）

### 12.2 性能扩展

- **水平扩展**: 增加 Mind API 实例，使用负载均衡
- **异步队列**: 使用 Celery + Redis/RabbitMQ 管理任务队列
- **CDN**: 缓存解析结果，加速全球访问
