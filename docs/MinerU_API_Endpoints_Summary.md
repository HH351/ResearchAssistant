# MinerU API 端点快速参考

## 🔑 认证
```
Authorization: Bearer YOUR_TOKEN_HERE
```

## 📡 API 端点列表

### 1. 单文件解析

#### 1.1 创建解析任务
```
POST /api/v4/extract/task
```

**请求示例：**
```json
{
  "url": "https://example.com/document.pdf",
  "is_ocr": false,
  "enable_formula": true,
  "enable_table": true,
  "language": "ch",
  "page_ranges": "1-600",
  "model_version": "pipeline"
}
```

**响应示例：**
```json
{
  "task_id": "xxx",
  "status": "pending"
}
```

#### 1.2 获取任务结果
```
GET /api/v4/extract/result/{task_id}
```

**响应示例（推断）：**
```json
{
  "task_id": "xxx",
  "status": "completed",
  "result": {
    "pages": [
      {
        "page_number": 1,
        "width": 595,
        "height": 842,
        "elements": [
          {
            "type": "paragraph",
            "text": "段落内容",
            "bounding_box": [x1, y1, x2, y2]
          }
        ]
      }
    ],
    "sections": [
      {
        "title": "章节标题",
        "level": 1,
        "start_page": 1,
        "bounding_box": [x1, y1, x2, y2]
      }
    ]
  }
}
```

### 2. 批量文件解析

#### 2.1 批量文件上传
```
POST /api/v4/extract/batch
```

## 📏 限制

| 项目 | 限制 |
|------|------|
| 文件大小 | ≤ 200MB |
| 页数 | ≤ 600 页 |
| 每日配额 | 2000 页（高优先级） |
| 批量文件数 | ≤ 200 个 |
| 文件保留期 | 30 天 |

## 🎯 关键参数

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| url | string | ✓ | - | 文件URL |
| is_ocr | bool | ✗ | false | 启用OCR |
| enable_formula | bool | ✗ | true | 公式识别 |
| enable_table | bool | ✗ | true | 表格识别 |
| language | string | ✗ | - | 语言代码 |
| page_ranges | string | ✗ | - | 页面范围 |
| callback_url | string | ✗ | - | 回调URL |
| model_version | string | ✗ | pipeline | 模型版本 |

## ⚠️ 重要提示

1. **不支持直接文件上传**：必须提供文件 URL
2. **避免使用 GitHub/AWS URL**：可能超时
3. **坐标信息**：响应中包含 `bounding_box` 字段（推断）
4. **API 变更**：2025年9月26日 VLM 升级将改变响应格式

## 📞 联系方式
- GitHub: https://github.com/opendatalab/MinerU
- Email: OpenDataLab@pjlab.org.cn
