# 后端 API 规范 - 论文上传

## 能力概述

提供文件上传 API 端点，支持批量上传 PDF 文件，保存到本地存储，并从文件名提取标题创建论文记录。

## ADDED Requirements

### Requirement: 文件上传端点
后端 API SHALL 提供 POST /papers/upload 端点，SHALL 支持批量上传 PDF 文件，MUST 验证文件类型和大小，MUST 验证用户身份（通过 cookie userId），SHALL 验证用户对工作区的访问权限，SHALL 保存文件并创建论文记录。

#### Scenario: 用户上传单个 PDF 文件

```gherkin
Given 用户已登录（有效的 userId cookie）
And 用户是工作区的所有者
And 用户选择了有效的 workspace_id
And 文件是有效的 PDF 格式
And 文件大小不超过 50MB
When 调用 POST /papers/upload with:
  - workspace_id: "workspace-123"
  - files: [paper.pdf]
Then 返回 200 状态码
And 返回响应包含:
  - uploaded_count: 1
  - failed_count: 0
  - papers: [新创建的 Paper 对象]
  - errors: []
And 文件保存在 UPLOAD_DIR 目录
And Paper 记录创建在数据库中
And pdf_storage_url 指向保存的文件
And title 设置为 "paper"（去掉 .pdf 扩展名）
```

#### Scenario: 用户批量上传多个 PDF 文件

```gherkin
Given 用户已登录（有效的 userId cookie）
And 用户是工作区的所有者
And 用户选择了有效的 workspace_id
And 选择了 5 个 PDF 文件（每个都有效且大小符合限制）
When 调用 POST /papers/upload with:
  - workspace_id: "workspace-123"
  - files: [paper1.pdf, paper2.pdf, paper3.pdf, paper4.pdf, paper5.pdf]
Then 返回 200 状态码
And 返回响应包含:
  - uploaded_count: 5
  - failed_count: 0
  - papers: [5 个 Paper 对象]
  - errors: []
And 所有文件都保存在 UPLOAD_DIR 目录
And 所有 Paper 记录都创建在数据库中
And 每个 Paper.title 为对应的文件名（去掉 .pdf）
```

#### Scenario: 用户上传非 PDF 文件

```gherkin
Given 用户已登录（有效的 userId cookie）
And 用户选择了有效的 workspace_id
And 文件不是 PDF 格式（如 .docx 或 .jpg）
When 调用 POST /papers/upload
Then 返回 400 状态码
And 返回错误详情:
  - uploaded_count: 0
  - failed_count: 1
  - papers: []
  - errors: [{
      filename: "document.docx",
      error: "仅支持 PDF 格式文件"
    }]
```

#### Scenario: 用户上传超过大小限制的文件

```gherkin
Given 用户已登录（有效的 userId cookie）
And 用户选择了有效的 workspace_id
And 文件大小超过 MAX_FILE_SIZE (50MB)
When 调用 POST /papers/upload
Then 返回 413 状态码
And 返回错误详情:
  - uploaded_count: 0
  - failed_count: 1
  - papers: []
  - errors: [{
      filename: "large.pdf",
      error: "文件大小超过 50MB 限制"
    }]
```

#### Scenario: 未认证用户尝试上传

```gherkin
Given 用户没有有效的 userId cookie
When 调用 POST /papers/upload
Then 返回 401 状态码
And 返回认证错误信息: "未认证用户"
And 不保存任何文件
```

#### Scenario: 用户尝试上传到无权访问的工作区

```gherkin
Given 用户已登录（有效的 userId cookie）
And workspace_id 属于其他用户
When 调用 POST /papers/upload with that workspace_id
Then 返回 403 状态码
And 返回权限错误信息: "无权访问该工作区"
And 不保存任何文件
```

### Requirement: Schema 定义
MUST 定义 PaperUpload 和 PaperUploadResponse schema，SHALL 用于请求验证和响应格式化。

#### Scenario: PaperUpload schema 验证请求

```gherkin
Given PaperUpload schema 已定义
When 接收到有效的上传请求
Then schema 验证通过
And 提取 workspace_id 和文件列表

When 接收到无效的 workspace_id（空值或非字符串）
Then schema 验证失败
And 返回 422 状态码和验证错误
```

#### Scenario: PaperUploadResponse schema 格式化响应

```gherkin
Given PaperUploadResponse schema 已定义
When 上传 API 处理完成
Then 响应符合 schema 结构
And 包含 uploaded_count, failed_count, papers, errors
And papers 数组中的每个元素符合 PaperResponse schema
```

### Requirement: 文件存储
SHALL 将上传的 PDF 文件保存到 UPLOAD_DIR 目录，MUST 生成唯一文件名避免冲突。

#### Scenario: 保存上传的 PDF 文件

```gherkin
Given PDF 文件已接收到服务器
And 文件名是 "My Research Paper.pdf"
When 保存文件到 UPLOAD_DIR
Then 生成唯一文件名避免冲突（如添加时间戳）
And 清理文件名中的特殊字符
And 文件保存在正确的目录
And 在 Paper 记录中存储 pdf_storage_url
```

#### Scenario: 文件名冲突处理

```gherkin
Given 已存在文件 "paper.pdf" 在 UPLOAD_DIR
When 用户上传同名文件 "paper.pdf"
Then 新文件保存为 "paper_20241110_143022.pdf"
And 不覆盖现有文件
And 返回唯一的 pdf_storage_url
```

### Requirement: Paper 记录创建
SHALL 从上传的 PDF 文件创建 Paper 数据库记录，SHALL 设置工作区关联和文件路径，MUST 设置当前用户为论文所有者。

#### Scenario: 从上传的 PDF 创建 Paper 记录

```gherkin
Given PDF 文件已保存到 UPLOAD_DIR
And 原始文件名是 "Attention_Is_All_You_Need.pdf"
When 创建 Paper 记录
Then 设置 workspace_id 从请求参数
And 设置 user_id 为当前用户（从 get_current_user 获取）
And 设置 title:
  - 基础标题："Attention_Is_All_You_Need"
  - 将下划线替换为空格："Attention Is All You Need"
  - 截断过长的标题（如超过 200 字符）
And 设置 pdf_storage_url 指向保存的文件路径
And 设置以下字段使用默认值:
  - authors: []
  - abstract: ""
  - publication_year: null
  - venue: ""
  - citation_count: 0
  - pdf_url: null
  - semantic_scholar_id: null
And 记录创建成功并返回 PaperResponse
```

#### Scenario: 批量创建 Paper 记录（部分失败）

```gherkin
Given 用户批量上传 5 个文件
And 其中 2 个文件保存成功
And 其中 3 个文件失败（各种错误）
When 完成上传和处理
Then 返回 200 状态码
And uploaded_count: 2
And failed_count: 3
And papers: [2 个成功的 Paper 对象]
And errors: [3 个错误详情对象]
And 成功的文件创建了 Paper 记录
And 失败的文件未创建 Paper 记录
```

### Requirement: 错误处理和日志记录
SHALL 处理上传过程中的各种错误情况，MUST 记录日志并返回友好的错误信息。

#### Scenario: 文件保存失败（磁盘满）

```gherkin
Given 磁盘空间不足
When 尝试保存上传的文件
Then 捕获 IOError
And 记录错误日志包含文件名和错误详情
And 返回错误响应:
  - uploaded_count: 0
  - failed_count: 1
  - papers: []
  - errors: [{
      filename: "paper.pdf",
      error: "文件保存失败：磁盘空间不足"
    }]
```

#### Scenario: 数据库操作失败

```gherkin
Given 文件上传成功
And 数据库连接断开
When 尝试创建 Paper 记录
Then 捕获 SQLAlchemy 错误
And 回滚事务
And 清理已保存的文件（防止孤儿文件）
And 记录错误日志
And 返回错误响应:
  - uploaded_count: 0
  - failed_count: 1
  - papers: []
  - errors: [{
      filename: "paper.pdf",
      error: "数据库错误：无法创建论文记录"
    }]
```

### Requirement: Paper 模型验证
SHALL 验证 Paper 模型是否已包含 pdf_storage_url 字段，MUST 确保可以存储上传文件路径。

#### Scenario: Paper 模型已包含必要字段

```gherkin
Given 现有 Paper 模型有字段:
  - id, workspace_id, title, authors, abstract
  - publication_year, venue, citation_count, user_id
  - pdf_url, pdf_storage_url, semantic_scholar_id
  - created_at, updated_at
When 创建上传的 Paper 记录
Then pdf_storage_url 字段可用并存储文件路径
And user_id 字段可用并存储当前用户
And 其他可选字段（authors, abstract 等）可以设置为 None 或默认值
```

## MODIFIED Requirements

### Requirement: Workspace 查询增强
SHALL 扩展 workspace 查询以验证用户所有权，MUST 确保用户只能访问自己的工作区。

#### Scenario: 验证工作区属于当前用户

```gherkin
Given 当前用户 user_id 为 "user-123"
And workspace_id 为 "workspace-456"
When 查询 workspace 时
Then 验证 workspace.user_id == "user-123"
And 如果不匹配，返回 403 Forbidden
And 如果 workspace 不存在，返回 404 Not Found
```

## 技术实现细节

### 依赖添加

```python
# requirements.txt
python-multipart>=0.0.6  # FastAPI 文件上传支持
```

### API 端点签名

```python
@router.post("/upload")
async def upload_papers(
    workspace_id: str = Form(...),
    files: List[UploadFile] = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> PaperUploadResponse:
    pass
```

### 配置项

```python
# config.py
class Settings(BaseSettings):
    # ... existing settings ...
    UPLOAD_DIR: str = "./uploads"
    MAX_FILE_SIZE: int = 50 * 1024 * 1024  # 50MB
    MAX_BATCH_SIZE: int = 10
```

### 文件命名清理

```python
def sanitize_filename(filename: str) -> str:
    """清理文件名，移除特殊字符"""
    # 移除路径分隔符
    filename = filename.replace('/', '_').replace('\\', '_')
    # 只允许字母、数字、下划线、连字符和点
    filename = re.sub(r'[^a-zA-Z0-9_\-\.]', '_', filename)
    return filename

def generate_unique_filename(original_filename: str) -> str:
    """生成唯一文件名"""
    base, ext = os.path.splitext(original_filename)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    random_str = ''.join(random.choices(string.ascii_lowercase + string.digits, k=6))
    return f"{base}_{timestamp}_{random_str}{ext}"
```

### 标题提取函数

```python
def extract_title_from_filename(filename: str) -> str:
    """从文件名提取标题"""
    # 移除扩展名
    title = os.path.splitext(filename)[0]
    # 将下划线、连字符替换为空格
    title = title.replace('_', ' ').replace('-', ' ')
    # 移除多个空格
    title = ' '.join(title.split())
    # 截断到最大长度（如 200 字符）
    max_length = 200
    if len(title) > max_length:
        title = title[:max_length-3] + "..."
    return title.strip()
```

### 错误码映射

| 场景 | HTTP 状态码 | 错误信息 |
|------|-------------|----------|
| 成功（全部或部分） | 200 | 取决于 uploaded_count 和 failed_count |
| 认证失败（无 cookie） | 401 | "未认证用户" |
| 授权失败（无权访问工作区） | 403 | "无权访问该工作区" |
| 请求参数错误 | 422 | 验证错误详情 |
| 文件类型错误 | 400 | "仅支持 PDF 格式文件" |
| 文件太大 | 413 | "文件大小超过 50MB 限制" |
| 服务器错误 | 500 | "内部服务器错误" |

### 目录结构

```
UPLOAD_DIR/
├── paper_20241110_143022_a1b2c3.pdf
├── attention_is_all_you_need_20241110_143145_d4e5f6.pdf
└── ...
```

### 数据库记录示例

```python
Paper:
  id: "paper-123"
  workspace_id: "workspace-456"
  user_id: "user-789"  # 当前用户
  title: "Attention Is All You Need"
  authors: []
  abstract: ""
  publication_year: None
  venue: ""
  citation_count: 0
  pdf_url: None
  pdf_storage_url: "/uploads/attention_is_all_you_need_20241110_143145_d4e5f6.pdf"
  semantic_scholar_id: None
  created_at: 2024-11-10T14:31:45
  updated_at: 2024-11-10T14:31:45
```

### 日志记录

```python
import logging

logger = logging.getLogger(__name__)

# 成功上传
logger.info(f"User {user_id} uploaded {filename} to workspace {workspace_id}")

# 错误情况
logger.error(f"Failed to save file {filename}: {error}")
logger.error(f"Database error creating Paper record for {filename}: {error}")
```
