# Phase 3：MindmapAgent 与管线封装实施指南

**状态：✅ 已完成 (2025-11-05)**

本阶段已完成所有实施目标，包括：
- ✅ LangGraph 单节点工作流集成
- ✅ Pydantic 状态模型定义
- ✅ MindmapAgent 完整实现（5 个步骤）
- ✅ 综合测试套件（48 个测试全部通过）

## 1. 目标

- 将 Phase 1 和 Phase 2 的功能串联为一个 LangGraph Agent。
- 定义统一的状态结构，确保流程中各步骤可读写共享数据。
- 实现最小可运行管线（Pipeline），支持后续扩展。

## 2. 前置条件

- Phase 1 和 Phase 2 已完成，实现了 MinerU API 与解析工具。
- 已引入 `langgraph` 依赖，并理解其基本用法（StateGraph、节点函数等）。

## 3. 状态设计

- 推荐在 `agents/mindmap_agent.py` 或 `core/models/states.py` 定义状态数据结构，示例（Pydantic）：

  ```python
  from typing import Optional, Dict, Any, List
  from pydantic import BaseModel

  class MindmapState(BaseModel):
      pdf_source: str
      task_id: Optional[str] = None
      batch_id: Optional[str] = None
      root_raw: Optional[Dict[str, Any]] = None
      root: Optional[Root] = None
      sttf_full_text: Optional[str] = None
      source_map: Optional[Dict[str, Any]] = None
      mindmap_mermaid_raw: Optional[str] = None
      mindmap_mermaid_valid: Optional[str] = None
      mindmap_json: Optional[List[Dict[str, Any]]] = None
      validation_report: Optional[Dict[str, Any]] = None
      retries: int = 0
  ```

- 注意：
  - `Root` 类型来自 Phase 2。
  - 当 `task_id` 为空但 `batch_id` 存在时，表示当前流程处于文件上传模式。
  - `mindmap_json` 的类型可在后续阶段定义精确模型。

## 4. Agent 实现步骤

1. **创建 `MindmapAgent` 类**
   - 提供 `__init__` 注入依赖（MinerUClient、LLMService、MermaidValidator 等）。
   - `LLMService` 实例化时从 `Settings` 读取 `llm_base_url`、`llm_api_key`、`llm_model`，LangGraph 可通过依赖注入或 `graph.configure` 将配置传递给 Agent。
   - 核心方法 `run(state: MindmapState) -> MindmapState` 按步骤更新状态。

2. **步骤顺序**
    1. 根据 `pdf_source` 类型决定调用 `create_extract_task`（URL）或 `apply_upload_urls` + `upload_file`（本地文件），保存 `task_id` 或 `batch_id`。
    2. 轮询 `mineru_client.poll_task` 或 `mineru_client.poll_batch` 获取结果，当状态为 `done` 时下载并解析 JSON，存入 `root_raw`。
   3. 调用 `parse_pdf_to_dataclass`、`reindex_blocks`，写入 `state.root`。
   4. 调用 `build_sttf_full_text` 与 `build_source_map`，更新 `sttf_full_text`、`source_map`。
   5. 调用占位的 LLM 接口（Phase 4 将完善），暂可使用 mock 或输出固定字符串。
   6. 将结果写回状态并返回。

3. **错误处理**
   - 捕获 MinerU 异常，写入 `validation_report`，并决定是否抛出或返回状态。
   - 使用 `state.retries` 统计重试次数，为后续阶段做准备。
   - 对 LLM 调用失败，需结合 `Settings` 中的 Base URL 与 API Key 输出清晰错误信息，方便排查配置问题。

## 5. Pipeline 实现步骤

1. 在 `pipelines/pdf_to_mindmap.py` 中：
   - 创建 `StateGraph`，初始化状态（`MindmapState(pdf_source=...)`）。
   - 注册单节点：`graph.add_node("mindmap", mindmap_agent.run)`。
   - 设置入口与出口：`graph.set_entry_point("mindmap")`、`graph.add_edge("mindmap", END)`。
2. 提供 `run_pipeline(pdf_source: str) -> MindmapState` 包装函数，供 CLI 调用。

## 6. 验证清单

- [x] `pytest tests/test_pipeline.py` 通过，使用 mock 替代真实 MinerU/LLM（覆盖 URL 与本地文件两种输入）。
- [x] 日志中能看到步骤顺序（任务创建→轮询→解析→构建 STTF 全文）。
- [x] 状态对象在每一步更新正确，没有遗漏关键字段。
- [x] 当模拟失败场景时，`validation_report` 捕获错误信息。

**测试结果：**
- `tests/test_state.py`: 17/17 通过 ✅
- `tests/test_mindmap_agent.py`: 22/22 通过 ✅
- `tests/test_pipeline.py`: 9/9 通过 ✅
- **总计：48/48 测试全部通过**

## 7. 交付物

- ✅ `agents/state.py` - MindmapState Pydantic 状态模型
- ✅ `agents/mindmap_agent.py` - MindmapAgent 完整实现（包含 Step 5 LLM 占位符）
- ✅ `pipelines/pdf_to_mindmap.py` - run_pipeline 函数与 LangGraph 集成
- ✅ `tests/test_state.py` - 状态模型验证测试（17 个测试）
- ✅ `tests/test_mindmap_agent.py` - Agent 单元测试（22 个测试）
- ✅ `tests/test_pipeline.py` - 管线集成测试（9 个测试）

## 8. 注意事项

- 由于 Phase 4 才引入真实 LLM 调用与 Mermaid 校验，当前阶段可先使用占位实现，但需保留接口和状态字段。
- 确保状态对象序列化友好，便于后续调试或持久化。
- 如未来引入多 Agent，需提前考虑状态字段命名避免冲突。
