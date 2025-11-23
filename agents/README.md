# Agent 开发指南

本目录用于存放各种 AI Agent 的实现代码。每个 Agent 应该按照以下规范组织和实现。

## 目录结构

每个 Agent 应该创建独立的文件夹，结构如下：

```
agents/
├── README.md (本文件)
├── your_agent_name/
│   ├── __init__.py
│   ├── agent.py (主要实现)
│   ├── config.py (配置文件，可选)
│   ├── prompts.py (提示词模板，可选)
│   ├── requirements.txt (依赖项，可选)
│   └── README.md (Agent 说明文档)
```

## Agent 接口规范

### 必需实现

每个 Agent 必须在其 `agent.py` 文件中实现一个主类，该类需要包含以下方法：

```python
from typing import Dict, Any, AsyncIterator

class YourAgent:
    """
    Agent 的简短描述
    """
    
    def __init__(self, config: Dict[str, Any] = None):
        """
        初始化 Agent
        
        Args:
            config: 配置字典，包含 API keys、模型参数等
        """
        self.config = config or {}
        # 初始化代码
    
    async def process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        处理输入并返回结果（非流式）
        
        Args:
            input_data: 输入数据字典，至少包含:
                - message: str, 用户消息
                - session_id: str, 会话ID（可选）
                - context: Dict, 上下文信息（可选）
        
        Returns:
            Dict[str, Any]: 返回结果，至少包含:
                - response: str, Agent 的响应
                - metadata: Dict, 元数据（可选）
        """
        raise NotImplementedError
    
    async def stream_process(self, input_data: Dict[str, Any]) -> AsyncIterator[Dict[str, Any]]:
        """
        流式处理输入（可选，推荐实现）
        
        Args:
            input_data: 同 process 方法
        
        Yields:
            Dict[str, Any]: 流式返回的数据块
        """
        # 如果不支持流式，可以简单地 yield 完整结果
        result = await self.process(input_data)
        yield result
    
    def get_info(self) -> Dict[str, Any]:
        """
        返回 Agent 的基本信息
        
        Returns:
            Dict[str, Any]: 包含以下字段:
                - name: str, Agent 名称
                - description: str, Agent 描述
                - version: str, 版本号
                - author: str, 作者
                - capabilities: List[str], 能力列表
        """
        return {
            "name": "your_agent_name",
            "description": "Agent 的功能描述",
            "version": "1.0.0",
            "author": "Your Name",
            "capabilities": ["capability1", "capability2"]
        }
```

## 快速开始

### 1. 创建 Agent 文件夹

```bash
mkdir backend/agents/my_agent
cd backend/agents/my_agent
```

### 2. 创建 `__init__.py`

```python
from .agent import MyAgent

__all__ = ['MyAgent']
```

### 3. 实现 `agent.py`

参考上面的接口规范实现你的 Agent 类。

### 4. 创建 `README.md`

说明你的 Agent 的功能、使用方法、配置项等。

### 5. 添加依赖（如果需要）

在 `requirements.txt` 中列出额外的依赖包：

```
openai>=1.0.0
langchain>=0.1.0
```

## 注册 Agent

完成 Agent 开发后，需要在 `backend/agents/__init__.py` 中注册：

```python
from .my_agent import MyAgent

AVAILABLE_AGENTS = {
    "my_agent": MyAgent,
    # 其他 agents...
}
```

## 调用示例

### Python 代码调用

```python
from backend.agents import AVAILABLE_AGENTS

# 获取 Agent 类
AgentClass = AVAILABLE_AGENTS["my_agent"]

# 实例化
agent = AgentClass(config={
    "api_key": "your_api_key",
    "model": "gpt-4"
})

# 调用
result = await agent.process({
    "message": "你好",
    "session_id": "session_123"
})

print(result["response"])
```

### HTTP API 调用

系统会自动为每个注册的 Agent 生成 HTTP 端点：

```bash
# 获取 Agent 信息
GET /api/agents/{agent_name}/info

# 调用 Agent（非流式）
POST /api/agents/{agent_name}/process
Content-Type: application/json

{
  "message": "你的问题",
  "session_id": "optional_session_id",
  "context": {}
}

# 调用 Agent（流式）
POST /api/agents/{agent_name}/stream
Content-Type: application/json

{
  "message": "你的问题",
  "session_id": "optional_session_id",
  "context": {}
}
```

## 最佳实践

1. **错误处理**: 使用 try-except 捕获异常，返回友好的错误信息
2. **日志记录**: 使用 Python logging 模块记录关键操作
3. **配置管理**: 敏感信息（如 API keys）通过环境变量或配置文件管理
4. **测试**: 为你的 Agent 编写单元测试
5. **文档**: 在 README.md 中详细说明使用方法和示例
6. **版本控制**: 使用语义化版本号管理 Agent 版本

## 示例 Agent

参考 `example_agent/` 目录查看完整的示例实现。

## 问题反馈

如有问题，请联系项目维护者或提交 Issue。
