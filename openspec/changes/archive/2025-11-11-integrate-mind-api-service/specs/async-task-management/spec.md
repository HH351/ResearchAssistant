# 异步任务管理规范

## 变更说明

根据用户决策，保持手动触发解析流程，并实现完整的异步任务状态持久化到数据库。

---

## ADDED Requirements

### Requirement: 创建 MindmapTasks 表存储异步任务

#### Scenario: 创建表包含所有必要字段

必须创建 `mindmap_tasks` 表，包含以下字段：
- id (主键), paper_id (外键), mindapi_task_id, status
- created_at, updated_at, completed_at
- error_message, mindmap_json, source_map, validation_report, pdf_metadata

验证：
```sql
CREATE TABLE mindmap_tasks (...);
INSERT INTO mindmap_tasks (id, paper_id, status) VALUES ('task-123', 'paper-456', 'pending');
SELECT * FROM mindmap_tasks WHERE id='task-123';
-- 成功返回插入的记录
```

### Requirement: 实现任务状态转换

#### Scenario: 任务状态按顺序转换

TaskService 必须支持以下状态转换：pending → processing → completed 或 failed

验证：
```python
task_id = task_service.create_task('paper-123', '/path/to/pdf.pdf')
assert task_service.get_status(task_id) == 'pending'

task_service.update_status(task_id, 'processing')
assert task_service.get_status(task_id) == 'processing'

task_service.complete_task(task_id, mindmap_data)
assert task_service.get_status(task_id) == 'completed'
```

### Requirement: 实现任务轮询接口

#### Scenario: 查询任务状态返回完整数据

GET /mindmap/tasks/{task_id} 必须返回任务当前状态和所有数据

验证：
```http
GET /mindmap/tasks/task-123

Response 200 OK
{
  "id": "task-123",
  "status": "completed",
  "mindmap_json": {...},
  "source_map": {...},
  "error_message": null
}
```

### Requirement: 实现失败任务处理

#### Scenario: 失败时标记状态并清理数据

当任务失败时，系统必须更新状态为 failed 并根据失败类型决定是否删除 Paper 记录

验证：
```python
# 文件问题导致的失败（删除记录）
task_service.fail_task(task_id, "Invalid PDF", cleanup_data=True)
# 验证 Paper 记录已删除

# 服务问题导致的失败（保留记录）
task_service.fail_task(task_id, "Service error", cleanup_data=False)
# 验证 Paper 记录保留，可重试
```

### Requirement: 实现任务重试功能

#### Scenario: 重新提交失败的任务

POST /mindmap/tasks/{task_id}/retry 必须创建新任务并返回 new_task_id

验证：
```http
POST /mindmap/tasks/task-123/retry

Response 200 OK
{
  "new_task_id": "task-789",
  "status": "pending"
}
```

### Requirement: 实现并发控制

#### Scenario: 限制最大并发请求数为 5

TaskService 必须使用信号量限制并发，超过限制的请求加入队列

验证：
```python
# 提交 8 个任务（max_concurrent=5）
task_ids = []
for i in range(8):
    task_id = await task_service.submit_task(f"paper-{i}", "/path.pdf")
    task_ids.append(task_id)

# 验证 5 个正在处理，3 个在队列
assert task_service.active_tasks == 5
assert task_service.queue.qsize() == 3
```

### Requirement: 实现速率限制重试

#### Scenario: 处理 429 错误并指数退避

AIServiceClient 必须检测 429 响应并重试，使用指数退避（1s, 2s, 4s）

验证：
```python
with patch('httpx.AsyncClient.post', side_effect=[
    Response(429), Response(429), Response(200, json={"task_id": "mind-123"})
]):
    result = await ai_client.post('/api/v1/mindmap/upload', ...)
    assert result["task_id"] == "mind-123"
    # 验证重试间隔: 1s, 2s
```

### Requirement: 实现定期清理任务

#### Scenario: 删除超过 24 小时的失败任务

必须每天运行清理任务，删除超过 24 小时的失败任务记录（保留最近的 100 条）

验证：
```python
# 创建 30 小时前的失败任务
old_task = MindmapTask(
    id="old-task",
    status="failed",
    created_at=datetime.now() - timedelta(hours=30)
)

# 运行清理
await task_service.cleanup_old_tasks(retention_hours=24, keep_last=100)

# 验证任务已删除
assert db.query(MindmapTask).filter_by(id="old-task").first() is None
```

---

## ADDED Requirements - 接口

### Requirement: 提供任务状态查询 API

#### Scenario: 返回任务完整状态和数据

GET /mindmap/tasks/{task_id} 响应必须包含所有字段

验证：
```http
GET /mindmap/tasks/task-123

Response 200 OK
{
  "id": "task-123",
  "paper_id": "paper-456",
  "mindapi_task_id": "mind-789",
  "status": "completed",
  "created_at": "2025-11-11T10:00:00Z",
  "updated_at": "2025-11-11T10:02:30Z",
  "completed_at": "2025-11-11T10:02:30Z",
  "error_message": null,
  "mindmap_json": {...},
  "source_map": {...},
  "validation_report": {...},
  "pdf_metadata": {...}
}
```

### Requirement: 提供任务重试 API

#### Scenario: 创建新任务并返回 ID

POST /mindmap/tasks/{task_id}/retry 必须使用相同 paper_id 创建新任务

验证：
```python
old_task = db.query(MindmapTask).filter_by(id=task_id).first()
old_paper_id = old_task.paper_id

new_task_id = await task_service.retry_task(task_id)

new_task = db.query(MindmapTask).filter_by(id=new_task_id).first()
assert new_task.paper_id == old_paper_id
assert new_task.status == "pending"
assert new_task.id != old_task.id
```

---

## MODIFIED Requirements

### Requirement: 修改 /mindmap/parse 端点

#### Scenario: 返回 task_id 而不是立即处理

修改 POST /mindmap/parse，调用 Mind API 后返回异步任务 ID，而不是同步返回结果

验证：
```http
POST /mindmap/parse
{"paper_id": "paper-123"}

Response 202 Accepted
{
  "task_id": "task-456",
  "status": "pending",
  "message": "Task submitted successfully"
}
```
