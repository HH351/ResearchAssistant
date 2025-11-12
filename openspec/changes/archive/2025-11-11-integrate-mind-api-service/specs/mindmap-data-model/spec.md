# 思维导图数据模型扩展规范

## 变更说明

根据用户决策，存储 Mind API 返回的完整 mindmap_json 数据，包括 sourceId, sourceText, sourceMarkers, bbox, pages 等所有字段。

---

## ADDED Requirements

### Requirement: 扩展 MindmapNodes 表结构

#### Scenario: 为 mindmap_nodes 表添加源文本映射字段

必须添加以下字段：
- source_id: JSON 数组，存储 ["P1.B1", "P2.B3"]
- source_text: TEXT，存储完整源文本
- source_markers: JSON 数组
- bbox: JSON 对象，存储边界框坐标
- pages: JSON 数组，存储页码列表 [1, 2, 3]
- source_data: JSON 对象，冗余存储完整源数据

验证：
```sql
ALTER TABLE mindmap_nodes
ADD COLUMN source_id JSON,
ADD COLUMN source_text TEXT,
ADD COLUMN source_markers JSON,
ADD COLUMN bbox JSON,
ADD COLUMN pages JSON,
ADD COLUMN source_data JSON;

PRAGMA table_info(mindmap_nodes);
-- 验证所有字段已添加
```

### Requirement: 创建 MindmapTasks 表存储异步任务

#### Scenario: 创建表包含所有任务相关字段

必须创建 mindmap_tasks 表，包含：
id, paper_id, mindapi_task_id, status, created_at, updated_at, completed_at
error_message, mindmap_json, source_map, validation_report, pdf_metadata

验证：
```sql
CREATE TABLE mindmap_tasks (...);
INSERT INTO mindmap_tasks (id, paper_id, status) VALUES ('task-123', 'paper-456', 'pending');
SELECT * FROM mindmap_tasks WHERE id='task-123';
-- 验证记录存在
```

### Requirement: 为 MindmapTasks 表添加索引

#### Scenario: 为常用查询字段添加索引

必须为 status, paper_id, updated_at 字段添加索引

验证：
```sql
CREATE INDEX idx_task_status ON mindmap_tasks(status);
CREATE INDEX idx_task_paper ON mindmap_tasks(paper_id);
CREATE INDEX idx_task_updated ON mindmap_tasks(updated_at);

SELECT * FROM sqlite_master WHERE type='index' AND tbl_name='mindmap_tasks';
-- 验证所有索引已创建
```

### Requirement: 添加外键约束

#### Scenario: 关联 paper_id 到 papers 表

必须添加外键约束，确保 paper_id 引用 papers.id，并设置 ON DELETE CASCADE

验证：
```sql
ALTER TABLE mindmap_tasks
ADD FOREIGN KEY (paper_id) REFERENCES papers(id) ON DELETE CASCADE;

-- 删除 paper 记录，验证关联的 task 也被删除
DELETE FROM papers WHERE id='paper-456';
SELECT * FROM mindmap_tasks WHERE paper_id='paper-456';
-- 验证结果为 0 条记录
```

---

## MODIFIED Requirements

### Requirement: 修改 MindmapNode 模型

#### Scenario: 更新 SQLAlchemy 模型包含新字段

修改 backend/models.py 中的 MindmapNode 类，添加新的字段定义

验证：
```python
class MindmapNode(Base):
    # 现有字段...
    source_id = Column(JSON)
    source_text = Column(Text)
    source_markers = Column(JSON)
    bbox = Column(JSON)
    pages = Column(JSON)
    source_data = Column(JSON)

# 验证模型可以实例化
node = MindmapNode(
    paper_id="paper-123",
    title="Test Node",
    source_id=["P1.B1"],
    source_text="Test text"
)
db.add(node)
db.commit()
```

### Requirement: 添加 MindmapTask 模型

#### Scenario: 创建新的 SQLAlchemy 模型

添加 MindmapTask 模型，映射到 mindmap_tasks 表

验证：
```python
class MindmapTask(Base):
    __tablename__ = "mindmap_tasks"
    id = Column(String(36), primary_key=True)
    paper_id = Column(String(36), ForeignKey("papers.id", ondelete="CASCADE"))
    mindapi_task_id = Column(String(255))
    status = Column(String(50), nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    completed_at = Column(DateTime)
    error_message = Column(Text)
    mindmap_json = Column(JSON)
    source_map = Column(JSON)
    validation_report = Column(JSON)
    pdf_metadata = Column(JSON)

# 验证可以创建记录
task = MindmapTask(paper_id="paper-123", status="pending")
db.add(task)
db.commit()
```

---

## ADDED Requirements - 数据存储

### Requirement: 递归存储 Mindmap JSON

#### Scenario: 存储根节点和所有子节点

必须递归遍历 mindmap_json.children 并存储每个节点的所有字段

验证：
```python
mindmap_json = {
    "label": "Root Node",
    "sourceId": ["P1.B1"],
    "sourceText": "Abstract...",
    "bbox": {"1": [[50, 60, 540, 140]]},
    "children": [
        {
            "label": "Child Node",
            "sourceId": ["P2.B1"],
            "children": []
        }
    ]
}

await task_service.store_mindmap_tree(paper_id="paper-123", mindmap_json)

# 验证根节点已存储
root = db.query(MindmapNode).filter_by(paper_id="paper-123", level=0).first()
assert root.title == "Root Node"
assert root.source_id == ["P1.B1"]

# 验证子节点已存储
child = db.query(MindmapNode).filter_by(parent_node_id=root.id).first()
assert child.title == "Child Node"
```

### Requirement: 存储所有节点字段

#### Scenario: 存储节点的完整数据

每个节点必须存储：label → title, sourceId → source_id, sourceText → source_text
sourceMarkers → source_markers, bbox, pages, level

验证：
```python
node_data = {
    "label": "Section 1",
    "sourceId": ["P1.B1", "P1.B2"],
    "sourceText": "Introduction text...",
    "sourceMarkers": ["P1.B1", "P1.B2", "P2.B1"],
    "bbox": {"1": [[50, 60, 540, 140]]},
    "pages": [1, 2],
    "level": 1
}

await task_service.store_node(paper_id="paper-456", node_data)

node = db.query(MindmapNode).filter_by(paper_id="paper-456", level=1).first()
assert node.title == "Section 1"
assert node.source_id == ["P1.B1", "P1.B2"]
assert node.source_text == "Introduction text..."
assert node.source_markers == ["P1.B1", "P1.B2", "P2.B1"]
assert node.bbox["1"] == [[50, 60, 540, 140]]
assert node.pages == [1, 2]
```

### Requirement: 存储 source_map

#### Scenario: 存储完整的源文本映射

必须将 Mind API 返回的 source_map 对象存储到 mindmap_tasks.source_map

验证：
```python
source_map = {
    "P1.B1": {"text": "Intro...", "page": 1, "bbox": [48, 160, 540, 200]},
    "P2.B4": {"text": "Method...", "page": 2, "bbox": [50, 210, 520, 250]}
}

task_service.store_source_map(task_id="task-123", source_map)

task = db.query(MindmapTask).filter_by(id="task-123").first()
assert task.source_map == source_map
```

### Requirement: 存储验证报告

#### Scenario: 存储 validation_report

必须将 validation_report 存储到 mindmap_tasks.validation_report

验证：
```python
validation_report = {
    "is_valid": True,
    "errors": [],
    "warnings": [{"code": "overlap", "message": "..."}]
}

task_service.store_validation_report(task_id="task-123", validation_report)

task = db.query(MindmapTask).filter_by(id="task-123").first()
assert task.validation_report["is_valid"] is True
```

### Requirement: 存储 PDF 元数据

#### Scenario: 存储 pdf_metadata

必须将 pdf_metadata 存储到 mindmap_tasks.pdf_metadata

验证：
```python
pdf_metadata = {
    "page_count": 12,
    "pages": [{"page_idx": 0, "block_count": 4}]
}

task_service.store_pdf_metadata(task_id="task-123", pdf_metadata)

task = db.query(MindmapTask).filter_by(id="task-123").first()
assert task.pdf_metadata["page_count"] == 12
```

---

## ADDED Requirements - 数据查询

### Requirement: 查询节点源文本映射

#### Scenario: 根据节点 source_id 查找 source_map

必须提供接口，输入 node_id，返回该节点关联的 source_map 数据

验证：
```python
node = MindmapNode(id="node-123", source_id=["P1.B1", "P2.B3"])

task = MindmapTask(
    paper_id="paper-456",
    source_map={
        "P1.B1": {"text": "Text 1", "page": 1},
        "P2.B3": {"text": "Text 2", "page": 2}
    }
)

source_data = await task_service.get_node_source_data(node.id)
assert "P1.B1" in source_data
assert source_data["P1.B1"]["text"] == "Text 1"
```

---

## MODIFIED Requirements - 查询接口

### Requirement: 修改 GET /mindmap/{paper_id}/nodes 响应

#### Scenario: 包含扩展字段

修改响应格式，包含新增的字段：source_id, source_text, source_markers, bbox, pages

验证：
```typescript
GET /mindmap/paper-123/nodes

Response 200 OK
[
  {
    "id": "node-123",
    "source_id": ["P1.B1", "P8.B4"],
    "source_text": "Abstract...",
    "source_markers": ["P1.B1"],
    "bbox": {"1": [[50, 60, 540, 140]]},
    "pages": [1, 2],
    ...
  }
]
```
