# Phase 4：LLM Prompt 与 Mermaid 校验实施指南

## 1. 目标

- 设计并实现用于生成思维导图的 LLM Prompt。
- 引入 Mermaid 语法校验与结构化解析，确保输出可渲染且可溯源。
- 将结果转换为嵌套 JSON，同时验证 `SourceID` 与原文映射的一致性。

## 2. 前置条件

- Phase 3 已完成，`MindmapAgent` 能输出完整 STTF 文本（`sttf_full_text`）、`source_map`，并调用占位 LLM。
- 已选定使用的 LLM（如 OpenAI、Azure、DeepSeek 等），并在配置中提供 API Key、Base URL（可通过 LangGraph 图构建时注入）。
- 安装 Mermaid 校验工具：可选 CLI `mmdc` 或 Python 库（例如 `py-mermaid`）。

## 3. LLM Prompt 设计

### 3.1 Prompt 要求
- 输入：Phase 2 生成的 **完整 STTF 文本**（带 `[Px.By]` 标记）+ 指令。该文本应覆盖论文每一段原文，仅做必要的格式清洗，不得删减内容。
- 输出：Mermaid mindmap 语法，要求：
  - 使用 `mindmap` 结构。
  - 每个节点包含简洁描述，并附带覆盖的 `SourceID` 列表，例如 `- 节点文字 [P1.B2, P1.B3]`。
  - 根节点为论文标题或摘要字段，可在 Prompt 中要求 LLM 自动提取。
  - 禁止出现不完整的 Mermaid 语法或多余 Markdown。

### 3.2 Prompt 模板示例
```text
你将获得一篇论文的完整正文（包含 SourceID 标记 [Px.By]）。
请生成符合 Mermaid "mindmap" 语法的思维导图，要求：
1. 每个节点必须注明覆盖的 SourceID 列表。
2. 结构遵循章节→小节→要点的层级，节点文字保持简洁明了。
3. 若某部分没有子节点，可直接作为叶子节点。
4. 输出仅包含 Mermaid 代码块，且语法正确。

以下是完整 STTF 文本：
```
{{sttf_full_text}}
```
```

- 可根据实际需要在开头加入样例输出，帮助 LLM 学习格式。

### 3.3 LLM 调用封装
- 在 `services/llm.py` 实现 `LLMService`：
  - `generate_mindmap(prompt: str, sttf_full_text: str) -> str`
  - 从 `Settings` 或环境中读取 `llm_base_url`、`llm_api_key`、`llm_model`，在 LangGraph 中通过依赖注入配置。
  - 支持重试（例如网络故障）。
  - 可添加 `max_tokens`、`temperature` 等参数，允许从 `config.py` 读取。
- 若需要上下文对话，可扩展为 Chat 接口；首版可使用单 prompt。

## 4. Mermaid 校验与解析

### 4.1 语法校验
- `services/mermaid.py` 提供 `check_syntax(mermaid_text: str) -> None`：
  - 若使用 CLI：调用 `subprocess` 执行 `mmdc --check`.
  - 若使用库：调用对应解析函数，捕获异常。
  - 校验失败时返回错误信息，并提示 LLM 重试。

### 4.2 结构化解析
- 在 `parsers/mindmap_parser.py` 实现：
  - `extract_nodes(mermaid_text: str) -> List[Node]`：将 Mermaid 转 AST。
  - `validate_source_ids(nodes, source_map)`：确保每个节点引用的 SourceID 存在且非空。
  - `mermaid_to_tree(mermaid_text: str) -> List[dict]`：返回嵌套 JSON。
- JSON 节点结构建议：
  ```json
  {
    "label": "1. Introduction",
    "sourceId": ["P1.B2", "P1.B3"],
    "children": [...]
  }
  ```

### 4.3 溯源增强
- 调用 Phase 2 的 `attach_original_text(tree, source_map)`，为每个节点增加 `original_text`、`page` 等字段。
- 可扩展字段：`insights`、`qa_hint` 等，便于 future agent 使用。

## 5. 实施步骤

1. 编写 Prompt 模板，放置在 `agents/prompts/mindmap_prompt.txt` 或常量中。
2. 完善 `services/llm.py`，确保接受完整 STTF 文本，返回 Mermaid 文本。
3. 在 `MindmapAgent` 中替换占位 LLM 调用，集成校验与解析流程：
   - 调 LLM → 校验语法 → 校验 SourceID → 生成 JSON。
   - 失败时记录 `validation_report`，并在配置允许范围内重试。
4. 更新状态：`mindmap_mermaid_raw`、`mindmap_mermaid_valid`、`mindmap_json` 等字段。
5. 为 `services/mermaid.py` 与 `parsers/mindmap_parser.py` 编写单元测试。

## 6. 验证清单

- [ ] `pytest tests/test_mindmap_parser.py` 通过，验证 Mermaid → JSON 转换及 SourceID 校验。
- [ ] 集成测试模拟 LLM 返回合法/非法 Mermaid，确保系统能重试或报错。
- [ ] 核实传入 LLM 的文本为完整 STTF（随机抽查 SourceID 对应段落确认未缺失内容）。
- [ ] 在不同环境下测试更换 `LLM_BASE_URL` 与 `LLM_API_KEY`，确认配置热更新或重启后生效。
- [ ] 运行 `python demo.py --pdf <url>`，生成 Mermaid 并通过 `mmdc --check`。
- [ ] 输出的 mindmap JSON 中，随机节点的 `sourceId` 与 `original_text` 一致。
- [ ] `validation_report` 包含失败重试的详细信息。

## 7. 交付物

- 完整的 `services/llm.py`、`services/mermaid.py`、`parsers/mindmap_parser.py` 实现。
- 思维导图 Prompt 模板文件。
- 更新后的 `mindmap_agent.py`（包含 LLM 调用与校验）。
- 新增或更新的测试用例。

## 8. 注意事项

- LLM 成本控制：可在配置中添加 `DRY_RUN` 模式，绕过真实调用用于测试。
- Mermaid 解析需考虑特殊字符（如 `[`、`]`、`:`），必要时在 Prompt 中要求 LLM 转义。
- 对于 DeepSeek 等模型，可能需要逐步调整 Prompt，使其生成符合语法的 mindmap。
- 如果 Mermaid 输出过长，可考虑拆分层级或限制节点数量。

## 9. Implementation Summary (Completed 2025-11-06)

### 9.1 Completed Components

#### LLM Service (`paperreader/services/llm.py`)
- Full OpenAI-compatible API integration with httpx
- Exponential backoff retry logic (3 attempts, 500ms → 2s → 8s delays)
- Comprehensive error handling:
  - Non-retryable: 400 (bad request), 401 (auth), 403 (quota), 404
  - Retryable: 429 (rate limit), 500+ (server errors), network timeouts
- Mermaid extraction from code blocks and plain text
- Token limit warnings and request/response logging
- Configuration via Settings: `llm_base_url`, `llm_api_key`, `llm_model`, `request_timeout`

**Test Coverage**: 27 unit tests covering initialization, generation, retries, errors, extraction

#### Mermaid Validator (`paperreader/services/mermaid.py`)
- Regex-based syntax validation with optional CLI fallback
- Validation checks:
  - Mindmap keyword presence (case-insensitive)
  - 2-space indentation consistency (no tabs, no odd spaces, no skipped levels)
  - SourceID format: `[P\d+.B\d+]` or `[P\d+.B\d+, P\d+.B\d+, ...]`
  - Minimum content (root + 1 child)
- Optional mmdc CLI validation with 5s timeout
- Detailed error messages with line numbers and text snippets

**Test Coverage**: 39 unit tests covering init, keywords, indentation, SourceIDs, content, CLI, errors, edge cases

#### Mindmap Parser (`paperreader/parsers/mindmap_parser.py`)
- Mermaid mindmap to nested tree structure conversion
- SourceID extraction with regex: `\[P\d+\.B\d+(?:,\s*P\d+\.B\d+)*\]`
- Tree building with depth-based hierarchy
- SourceID validation against source_map
- Source text enrichment with original content and page numbers

**Test Coverage**: 35 unit tests covering error handling, node parsing, tree building, SourceID validation, enrichment

#### MindmapAgent Step 5 (`paperreader/agents/mindmap_agent.py`)
- Replaced placeholder with real LLM workflow:
  1. Call LLM with STTF text (3 retry attempts)
  2. Extract Mermaid from response
  3. Validate Mermaid syntax
  4. Parse to tree structure
  5. Validate SourceIDs against source_map
  6. Enrich tree with source text
  7. Convert to JSON
- Comprehensive error handling with validation_report
- Integration with LLMService and MermaidValidator

### 9.2 Test Results

**Total Tests**: 218 passing (100% success rate)
- LLM Service: 27 tests
- Mermaid Validator: 39 tests
- Mindmap Parser: 35 tests
- MindmapAgent: 12 tests (updated with LLM mocking)
- Pipeline Integration: 11 tests (updated with LLM mocking)
- Other components: 94 tests

**Key Fixes During Implementation**:
1. Tab detection bug in validator (line 154-164 in mermaid.py)
2. Error truncation in MermaidValidationError (line 27-32 in mermaid.py)
3. Test fixture indentation corrections (root nodes at depth 0)
4. LLM service mocking in integration tests

### 9.3 Prompt Design

**Location**: Inline in `paperreader/services/llm.py:_build_prompt()`

**Structure**:
```
You are a research paper analyst. Create a Mermaid mindmap...

Requirements:
1. Use `mindmap` syntax with 2-space indentation
2. Attach SourceID markers [Px.By] to each node
3. Hierarchical: Root → Sections → Subsections → Key points
4. Extract paper title/topic as root node
5. Output only valid Mermaid code

Input STTF text:
{sttf_text}
```

### 9.4 Verification Checklist

- [x] All 218 tests passing with 100% success rate
- [x] LLM service handles retries, timeouts, and error codes correctly
- [x] Mermaid validator catches syntax errors with detailed messages
- [x] Parser converts valid Mermaid to JSON tree with SourceID preservation
- [x] MindmapAgent Step 5 integrates all components with proper error handling
- [x] Pipeline integration tests mock LLM service successfully
- [x] SourceID validation ensures all references exist in source_map
- [x] Source text enrichment adds original content and page numbers to JSON nodes

### 9.5 Configuration

**Environment Variables** (`.env`):
```ini
LLM_BASE_URL=https://api.openai.com/v1  # Or OpenRouter, Azure, etc.
LLM_API_KEY=your-api-key
LLM_MODEL=gpt-4o-mini  # Or any compatible model
REQUEST_TIMEOUT=300  # 5 minutes for large papers
```

**Settings Class** (`paperreader/config.py`):
- Reads from environment with `pydantic-settings`
- Validates configuration on startup
- Provides sensible defaults

### 9.6 Known Limitations

1. No cost control/DRY_RUN mode for testing (can use mocked LLM service in tests)
2. No support for very long papers that exceed LLM context limits (may need chunking)
3. Mermaid special characters handled by LLM prompt instructions (not escaped by code)
4. CLI validation (mmdc) optional - falls back to regex validation if unavailable

### 9.7 Next Steps

Phase 4 is **complete and tested**. Ready for:
- Manual acceptance testing with real PDFs
- Performance optimization if needed
- Additional features (e.g., progressive enhancement, human-in-the-loop validation)
