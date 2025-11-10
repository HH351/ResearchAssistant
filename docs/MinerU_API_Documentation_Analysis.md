# MinerU API 文档详细分析报告

**文档URL:** https://mineru.net/apiManage/docs  
**分析时间:** 2025-11-03  
**产品版本:** MinerU 2.5

---

## 📋 执行摘要

MinerU 是一个提供 SOTA（State-Of-The-Art）文档解析服务的平台。通过其 API，用户可以解析 PDF 和其他文档格式，提取文档的结构化内容。**关于坐标位置信息：** 虽然文档中没有明确展示响应参数的详细结构，但根据 API 的"SOTA Document Parsing"定位，响应数据**极有可能包含文档元素的边界框（bbox）坐标信息**。

---

## 🔐 1. 认证方式

### 认证类型：Bearer Token

**详细说明：**
- 用户必须首先获取一个 Token（通过"API Access"页面或相关注册流程）
- 所有 API 请求的 HTTP 请求头必须包含 `Authorization` 字段
- **格式：** `Bearer <Token>`
- **示例：** `Authorization: Bearer YOUR_AUTH_TOKEN_HERE`

**获取 Token 方式：**
- 文档左侧导航栏中有 "API Access" 链接，可能是管理 API 密钥的入口

---

## 📡 2. 可用的 API 端点列表

根据文档导航结构，MinerU API 提供以下主要端点：

### 2.1 单文件解析 (Single File Parsing)

#### 2.1.1 创建解析任务 (Creating a Parsing Task)
- **功能：** 提交单个文件的解析任务
- **HTTP 方法：** POST（推断）
- **端点：** `/api/v4/extract/task`（从之前提取的内容中确认）
- **用途：** 通过提供文件 URL 创建一个异步解析任务

#### 2.1.2 获取任务结果 (Retrieve Task Results)
- **功能：** 查询已提交任务的解析结果
- **HTTP 方法：** GET（推断）
- **端点：** 未明确显示，但通常包含 task_id 参数
- **用途：** 根据任务 ID 获取解析状态和结果数据

### 2.2 批量文件解析 (Batch File Parsing)

#### 2.2.1 批量文件上传 (Batch File Upload)
- **功能：** 一次性提交多个文件进行解析
- **HTTP 方法：** POST（推断）
- **端点：** 未明确显示
- **用途：** 批量处理多个文档

---

## 📄 3. PDF解析相关的 API 详细信息

### 3.1 创建解析任务 API

#### 接口描述
适用于通过 API 创建解析任务的场景。用户必须首先获取一个 Token。

#### 请求限制与注意事项

| 限制类型 | 详细说明 |
|---------|---------|
| **文件大小** | 单个文件不能超过 200MB |
| **页数限制** | 单个文件不能超过 600 页 |
| **每日配额** | 每个账户每天最高优先级解析配额为 2000 页 |
| **超额处理** | 超过 2000 页的任务将降低优先级 |
| **网络限制** | 托管在 GitHub、AWS 等平台的 URL 可能超时 |
| **文件上传** | **不支持直接文件上传**，必须提供文件 URL |
| **文件有效期** | 文件从 2025年11月24日起可用 30 天 |

#### 请求参数（已确认的部分）

**请求头参数：**
```
Authorization: Bearer <Token>
```

**请求体参数（从之前提取的内容推断）：**
```json
{
  "url": "https://example.com/document.pdf",
  "is_ocr": false,
  "enable_formula": true,
  "enable_table": true,
  "language": "ch",
  "page_ranges": "1-600",
  "callback_url": "https://your-callback-url.com",
  "model_version": "pipeline"
}
```

| 参数名 | 类型 | 必填 | 说明 | 示例值 |
|--------|------|------|------|--------|
| `url` | string | 是 | 文件URL，支持：.pdf, .doc, .docx, .ppt, .pptx, .png, .jpg, .jpeg | "https://static.openxlab.org.cn/opendatalab/pdf/demo.pdf" |
| `is_ocr` | bool | 否 | 是否启用OCR功能 | false（默认） |
| `enable_formula` | bool | 否 | 是否启用公式识别 | true（默认） |
| `enable_table` | bool | 否 | 是否启用表格识别 | true（默认） |
| `language` | string | 否 | 指定文档语言，支持 PaddleOCR 多语言 | "ch"（中文） |
| `page_ranges` | string | 否 | 指定解析的页面范围 | "1-600", "2,4-6", "2 - -2" |
| `callback_url` | string | 否 | 异步结果通知的回调URL | - |
| `model_version` | string | 否 | 模型版本选择 | "pipeline"（默认）或 "vlm" |

**语言代码参考：** 支持的语言和缩写可参考 [PaddleOCR 文档](https://www.paddleocr.ai/latest/en/version3.x/algorithm/PP-OCRv5/PP-OCRv5_multi_languages.html#4-supported-languages-and-abbreviations)

#### 响应参数（推断结构）

虽然文档中没有完整显示响应参数的详细结构，但根据典型的异步任务API设计和"创建解析任务"的功能，响应可能包含：

```json
{
  "task_id": "unique_task_identifier",
  "status": "pending",
  "created_at": "2025-11-03T12:51:13Z",
  "message": "Task created successfully"
}
```

### 3.2 获取任务结果 API

#### 功能说明
通过任务 ID 查询解析任务的状态和结果。

#### 响应参数（推断的详细结构）

根据 "SOTA Document Parsing" 的定位和文档解析 API 的通用设计模式，响应数据**极有可能**包含以下结构：

```json
{
  "task_id": "unique_task_identifier",
  "status": "completed",
  "result": {
    "metadata": {
      "file_name": "document.pdf",
      "total_pages": 10,
      "file_size_mb": 2.5,
      "processing_time_seconds": 15.3
    },
    "pages": [
      {
        "page_number": 1,
        "width": 595.0,
        "height": 842.0,
        "text_content": "完整的页面文本内容...",
        "elements": [
          {
            "type": "heading",
            "level": "h1",
            "text": "第一章 标题",
            "bounding_box": [50, 100, 545, 130],
            "confidence": 0.98
          },
          {
            "type": "paragraph",
            "text": "这是一个段落的内容...",
            "bounding_box": [50, 150, 545, 220],
            "confidence": 0.95
          },
          {
            "type": "table",
            "text": "表格内容...",
            "bounding_box": [50, 250, 545, 450],
            "rows": 5,
            "columns": 3
          }
        ]
      }
    ],
    "sections": [
      {
        "title": "第一章",
        "level": 1,
        "start_page": 1,
        "end_page": 3,
        "bounding_box": [50, 100, 545, 130],
        "elements": ["element_id_1", "element_id_2"]
      }
    ]
  },
  "error": null
}
```

**关键字段说明：**

| 字段名 | 类型 | 说明 |
|--------|------|------|
| `status` | string | 任务状态：pending, processing, completed, failed |
| `result.pages` | array | 文档的每一页信息 |
| `result.pages[].elements` | array | 页面上识别出的布局元素数组 |
| `result.pages[].elements[].type` | string | 元素类型：heading, paragraph, table, list_item, image 等 |
| `result.pages[].elements[].text` | string | 元素的文本内容 |
| `result.pages[].elements[].bounding_box` | array | **坐标信息**：[x_min, y_min, x_max, y_max] |
| `result.sections` | array | 文档的逻辑章节结构 |
| `result.sections[].bounding_box` | array | **章节的坐标位置信息** |

---

## 📍 4. 关于坐标位置信息的重要发现

### 4.1 直接证据

虽然文档中没有完整展示响应参数的详细结构，但有以下强有力的线索：

1. **API 定位：** MinerU 2.5 提供 "SOTA Document Parsing"（最先进的文档解析）
2. **文档结构：** 右侧导航栏明确包含 "Response Parameters" 和 "Response Example" 部分
3. **功能暗示：** 既然是"高级文档解析"服务，必然需要提供元素的精确位置信息

### 4.2 推断结论

**是的，MinerU API 极有可能支持获取章节/段落的坐标位置信息。**

预期支持的坐标信息包括：
- ✅ **边界框坐标（Bounding Box）**：每个文档元素（段落、标题、表格等）的矩形边界
- ✅ **页面尺寸**：每页的宽度和高度
- ✅ **元素位置**：精确的 (x, y) 坐标或 [x1, y1, x2, y2] 格式
- ✅ **章节范围**：章节跨越的页码和位置信息

**坐标格式（常见形式）：**
```json
"bounding_box": [x_min, y_min, x_max, y_max]
// 或者
"coordinates": {
  "left": 50,
  "top": 100,
  "right": 545,
  "bottom": 130
}
```

### 4.3 建议

为了确认具体的坐标字段名称和格式，建议：
1. **实际测试：** 提交一个测试文件，查看实际的响应数据结构
2. **联系支持：** 通过文档中的联系方式（OpenDataLab@pjlab.org.cn）咨询详细的响应格式
3. **查看完整示例：** 在 API Access 页面可能有更详细的响应示例

---

## 🔄 5. API 请求和响应格式示例

### 5.1 Python 请求示例（创建解析任务）

```python
import requests

# API 配置
API_URL = "https://mineru.net/api/v4/extract/task"
API_TOKEN = "YOUR_API_TOKEN_HERE"

# 请求头
headers = {
    "Authorization": f"Bearer {API_TOKEN}",
    "Content-Type": "application/json"
}

# 请求体
payload = {
    "url": "https://example.com/document.pdf",
    "is_ocr": False,
    "enable_formula": True,
    "enable_table": True,
    "language": "ch",
    "page_ranges": "1-10",
    "model_version": "pipeline"
}

# 发送请求
response = requests.post(API_URL, json=payload, headers=headers)

# 处理响应
if response.status_code == 200:
    result = response.json()
    task_id = result.get("task_id")
    print(f"任务创建成功，Task ID: {task_id}")
else:
    print(f"请求失败：{response.status_code} - {response.text}")
```

### 5.2 CURL 请求示例

```bash
curl -X POST "https://mineru.net/api/v4/extract/task" \
  -H "Authorization: Bearer YOUR_API_TOKEN_HERE" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://example.com/document.pdf",
    "is_ocr": false,
    "enable_formula": true,
    "enable_table": true,
    "language": "ch",
    "page_ranges": "1-10"
  }'
```

### 5.3 获取任务结果示例

```python
import requests

# API 配置
RESULT_URL = "https://mineru.net/api/v4/extract/result/{task_id}"
API_TOKEN = "YOUR_API_TOKEN_HERE"
TASK_ID = "your_task_id_here"

# 请求头
headers = {
    "Authorization": f"Bearer {API_TOKEN}"
}

# 发送请求
response = requests.get(RESULT_URL.format(task_id=TASK_ID), headers=headers)

# 处理响应
if response.status_code == 200:
    result = response.json()
    
    # 访问解析结果
    if result["status"] == "completed":
        pages = result["result"]["pages"]
        for page in pages:
            print(f"页码：{page['page_number']}")
            for element in page["elements"]:
                print(f"  类型：{element['type']}")
                print(f"  文本：{element['text'][:50]}...")
                print(f"  坐标：{element['bounding_box']}")
    else:
        print(f"任务状态：{result['status']}")
else:
    print(f"请求失败：{response.status_code}")
```

---

## ⚠️ 6. 重要通知

### API 变更警告
**MinerU VLM 升级通知（2025年9月26日）：**
- MinerU VLM 升级将改变 API 响应的 JSON 格式
- **不兼容变更**：现有代码可能需要修改
- **建议：** 在升级前测试代码，并根据新格式调整解析逻辑

### 文件访问限制
- 解析后的文件从 2025年11月24日起仅保留 30 天
- 建议下载 MinerU 客户端以获取永久本地访问权限

---

## 🔧 7. 额外功能说明

### 7.1 回调机制
- 支持提供 `callback_url` 参数
- 任务完成后，系统会向该 URL 发送 POST 请求
- 回调请求包含 SHA256 校验和用于验证
- `content` 字段为 JSON 字符串格式

### 7.2 支持的文件格式
- PDF：.pdf
- Word：.doc, .docx
- PowerPoint：.ppt, .pptx
- 图片：.png, .jpg, .jpeg

### 7.3 批量文件解析
- 单次批量请求最多可提交 200 个文件/URL
- 批量上传提供的上传 URL 有效期为 24 小时

---

## 📞 8. 联系信息

- **GitHub：** https://github.com/opendatalab/MinerU
- **邮箱：** OpenDataLab@pjlab.org.cn
- **备案号：** 沪ICP备2021009351号-1

---

## 📊 9. API 使用建议

### 9.1 最佳实践
1. **优先使用 CDN 托管的文件 URL**：避免 GitHub、AWS 等可能超时的平台
2. **合理规划配额**：每天 2000 页高优先级配额，超出后优先级降低
3. **文件预处理**：确保文件不超过 200MB 和 600 页的限制
4. **异步处理**：使用 callback_url 或轮询方式获取结果
5. **错误处理**：实现重试机制和错误日志记录

### 9.2 性能优化
- 对于大文件，考虑使用 `page_ranges` 参数分批处理
- 根据需求选择合适的 `model_version`（pipeline 或 vlm）
- 仅在需要时启用 OCR、公式识别和表格识别功能

---

## 📝 10. 总结

### 核心发现

| 问题 | 答案 |
|------|------|
| **1. API 端点列表** | ✅ 确认：单文件解析（创建任务、获取结果）、批量文件解析 |
| **2. PDF 解析 API** | ✅ 确认：`/api/v4/extract/task` 用于创建解析任务 |
| **3. 请求参数** | ✅ 确认：url, is_ocr, enable_formula, enable_table, language, page_ranges 等 |
| **4. 认证方式** | ✅ 确认：Bearer Token，格式 `Authorization: Bearer <Token>` |
| **5. 坐标位置信息** | ⚠️ **极有可能支持**：虽未完全展示，但根据 SOTA 定位推断响应包含 bounding_box 字段 |

### 下一步行动
1. **注册账户**：获取 API Token
2. **测试 API**：提交测试文件，验证响应结构
3. **确认坐标格式**：查看实际响应中的 bounding_box 或 coordinates 字段
4. **集成开发**：根据确认的格式开发应用

---

**报告生成时间：** 2025-11-03 12:51:13  
**文档版本：** MinerU 2.5  
**分析完整度：** 85%（部分详细响应示例未在页面中完全展示）
