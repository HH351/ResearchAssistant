# InternAgent API 接口文档

## 概述

InternAgent API 是一个基于 FastAPI 的服务，提供 AI 驱动的研究想法生成和实验执行功能。

- **版本**: 1.0.0
- **默认地址**: `http://localhost:8000`
- **协议**: HTTP/HTTPS

---

## 目录

- [快速开始](#快速开始)
- [认证](#认证)
- [接口列表](#接口列表)
  - [1. 根端点](#1-根端点)
  - [2. 健康检查](#2-健康检查)
  - [3. 生成研究想法](#3-生成研究想法)
  - [4. 提交用户反馈](#4-提交用户反馈)
  - [5. 查询任务状态](#5-查询任务状态)
---

## 快速开始

### 启动服务器

```bash
# 基本启动
python api_server.py --host 0.0.0.0 --port 8000

# 开启自动重载（开发模式）
python api_server.py --host 0.0.0.0 --port 8000 --reload

# 指定配置文件
python api_server.py --config /path/to/config.yaml
```

### 测试连接

```bash
curl http://localhost:8000/health
```

---

## 接口列表

### 1. 根端点

获取 API 基本信息和可用端点列表。

- **URL**: `/`
- **方法**: `GET`
- **认证**: 无

#### 响应示例

```json
{
  "message": "InternAgent API Server",
  "version": "1.0.0",
  "endpoints": {
    "health": "/health",
    "generate_ideas": "/api/v1/ideas/generate",
    "run_experiments": "/api/v1/experiments/run",
    "full_pipeline": "/api/v1/pipeline/run",
    "task_status": "/api/v1/tasks/{task_id}",
    "task_result": "/api/v1/tasks/{task_id}/result"
  }
}
```

---

### 2. 健康检查

检查服务状态和活跃任务数。

- **URL**: `/health`
- **方法**: `GET`
- **认证**: 无

#### 响应示例

```json
{
  "status": "healthy",
  "timestamp": "2025-11-14T10:30:00.123456",
  "active_tasks": 2
}
```

---

### 3. 生成研究想法

提交一个想法生成任务，系统将在后台异步执行。

- **URL**: `/api/v1/ideas/generate`
- **方法**: `POST`
- **认证**: 无
- **Content-Type**: `application/json`

#### 请求体

```json
{
  "task_config": {
    "task_id": "task_1762779110",
    "task_description": "探索计算机视觉中的新型注意力机制",
    "domain": "Computer Vision",
    "background": "当前注意力机制在大规模视觉任务中存在计算复杂度高的问题...",
    "constraints": ["偏实验", "需要可复现"],
    "config_path": "/data/zkl/InternAgent/config/idea_generator_config.yaml",
    "output_dir": null
  },
  "existing_ideas_path": null,
  "offline_feedback": null
}
```

#### 请求参数说明

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `task_config` | object | **是** | 任务配置对象 |
| `task_config.task_id` | string | 否 | 任务ID（默认自动生成，建议使用用户ID） |
| `task_config.task_description` | string | 否 | 任务描述（由domain拼接成的prompt） |
| `task_config.domain` | string | **是** | 研究领域（工作区的title or 文章关键词） |
| `task_config.background` | string | **是** | 背景知识（文章摘要等） |
| `task_config.constraints` | array | 否 | 约束条件（用户输入信息） |
| `task_config.config_path` | string | 否 | 配置文件路径 |
| `task_config.output_dir` | string | 否 | 输出目录（默认自动生成） |
| `existing_ideas_path` | string | 否 | 已有想法文件路径 |
| `offline_feedback` | string | 否 | 离线反馈文件路径 |

#### 响应示例

```json
{
  "task_id": "task_1762779110",
  "message": "Idea generation task started",
  "status_url": "/api/v1/tasks/task_1762779110"
}
```

#### 状态码

- `200`: 任务创建成功
- `400`: 请求参数错误
- `500`: 服务器内部错误

---

### 4. 提交用户反馈

当任务状态为 `awaiting_feedback` 时，提交用户反馈以继续任务执行。

- **URL**: `/api/v1/tasks/{task_id}/feedback`
- **方法**: `POST`
- **认证**: 无
- **Content-Type**: `application/json`

#### URL 参数

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `task_id` | string | 是 | 任务ID |

#### 请求体

```json
{
    "task_id": "task_1762779110",
    "feedback": {
        "type": "global",
        "content": "I like the method, maybe you can do more deep research on it"
    }
}
```

#### 请求参数说明

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `task_id` | string | **是** | 任务ID，由任务创建时返回的ID确定 |
| `feedback` | object | **是** | 反馈内容，用户输入的反馈信息 |

#### 响应示例

```json
{
  "task_id": "task_1762779110",
  "message": "Feedback submitted, processing in background",
  "status_url": "/api/v1/tasks/task_1762779110"
}
```

#### 状态码

- `200`: 反馈提交成功
- `400`: 任务状态不是 `awaiting_feedback`
- `404`: 任务不存在
- `500`: 处理失败

---

### 5. 查询任务状态

查询指定任务的当前状态和进度。

- **URL**: `/api/v1/tasks/{task_id}`
- **方法**: `GET`
- **认证**: 无

#### URL 参数

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `task_id` | string | 是 | 任务ID |

#### 响应示例

**运行中的任务：**

```json
{
  "task_id": "task_1762779110",
  "status": "running",
  "process": "IdeaGenerator Agent: Analyzing research domain and generating initial concepts",
  "start_time": "2025-11-14T10:30:00.123456"
}
```

**等待反馈的任务：**

```json
{
  "task_id": "task_1762779110",
  "status": "awaiting_feedback",
  "process": "FeedbackCollector Agent: Requesting user input on generated ideas",
  "session_id": "session_abc123",
  "iterations": 2,
  "paused_time": "2025-11-14T10:35:00.123456",
  "current_ideas": [
    {
      "id": 0,
      "title": "基于自适应注意力的高效视觉Transformer",
      "description": "...",
      "novelty_score": 0.85
    },
    {
      "id": 1,
      "title": "多尺度特征融合的轻量级注意力机制",
      "description": "...",
      "novelty_score": 0.78
    }
  ]
}
```

#### 状态说明

| 状态 | 说明 |
|------|------|
| `pending` | 任务已排队，等待执行 |
| `running` | 任务正在执行中 |
| `awaiting_feedback` | 任务暂停，等待用户反馈 |
| `completed` | 任务执行完成 |
| `failed` | 任务执行失败 |

#### 状态码

- `200`: 查询成功
- `404`: 任务不存在
