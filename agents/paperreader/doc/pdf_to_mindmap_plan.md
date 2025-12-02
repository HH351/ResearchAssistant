# PDF 转思维导图单 Agent 实现计划（结构化版）

坚持“单 Agent 完成 PDF→思维导图”的整体思路，在清晰的目录与分阶段目标下推进，实现每一阶段皆可验证、可交付。每个阶段的操作细节和检查清单在 `doc/phases/` 文件夹中有专门文档，执行前请先查阅对应阶段说明。当前项目已准备虚拟环境 `paperreader`，尚未安装依赖，可直接在该环境中执行 Phase 0 的安装步骤。

## 1. 项目目录结构

```
paperreader/
├── agents/
│   ├── mindmap_agent.py        # 单 Agent：封装 PDF→Mindmap 全流程
│   └── __init__.py
├── pipelines/
│   ├── pdf_to_mindmap.py       # LangGraph 入口，挂载 MindmapAgent
│   └── __init__.py
├── services/
│   ├── mineru.py               # MinerU API 封装
│   ├── llm.py                  # LLM 调用封装
│   ├── mermaid.py              # Mermaid 校验与辅助工具
│   └── __init__.py
├── parsers/
│   ├── pdf_structures.py       # MinerU dataclass 定义与索引修复
│   ├── sttf_builder.py         # STTF 文本构建
│   ├── mindmap_parser.py       # Mermaid → JSON、SourceID 校验
│   └── __init__.py
├── utils/
│   ├── traceability.py         # SourceID 与原文映射、bbox 工具
│   └── __init__.py
├── config.py                   # 配置与常量集中管理
├── demo.py                     # CLI 示例入口
├── tests/
│   ├── __init__.py
│   ├── fixtures/
│   │   └── sample_mineru.json
│   ├── test_parsers.py
│   ├── test_services.py        # 可选，覆盖 MinerU/LLM mock
│   └── test_pipeline.py
├── doc/
│   └── pdf_to_mindmap_plan.md
├── doc.md                      # MinerU 结构说明（原有文档）
└── pyproject.toml
```

## 2. 分阶段实施计划（目标 / 任务 / 验证）

| 阶段 | 目标 | 主要产出 | 验证与里程碑 | 详细文档 |
| --- | --- | --- | --- | --- |
| **Phase 0：环境与配置基线** | 能够安装运行项目、读取配置、打印日志 | `pyproject.toml`、`config.py`、基础 `logging` | 运行 `poetry install`/`pip install -e .` 成功；`python -m paperreader.demo --help` 正常输出 | [phase0_env_setup.md](phases/phase0_env_setup.md) |
| **Phase 1：MinerU API 封装** | 获取任务、轮询状态、拉取结果 ZIP | `services/mineru.py`、错误码映射、下载 & 解压工具 | `pytest tests/test_services.py::TestMinerUClient`（使用 mock）通过；手动验证请求头/参数与 `mineru_api.md` 一致 | [phase1_mineru_api.md](phases/phase1_mineru_api.md) |
| **Phase 2：解析与溯源工具** | 将 MinerU JSON 转 dataclass，生成 STTF & SourceMap | `pdf_structures.py`、`sttf_builder.py`、`traceability.py` | `pytest tests/test_parsers.py`；人工检查 `[Px.By]` 映射原文片段是否正确 | [phase2_parsing_traceability.md](phases/phase2_parsing_traceability.md) |
| **Phase 3：MindmapAgent + Pipeline** | 单 Agent 串联 MinerU→STTF→LLM→校验→JSON | `mindmap_agent.py`、`pdf_to_mindmap.py`、状态定义 | `pytest tests/test_pipeline.py`（mock LLM/MinerU）；日志中可见每步状态 | [phase3_agent_pipeline.md](phases/phase3_agent_pipeline.md) |
| **Phase 4：LLM Prompt & Mermaid 校验** | 完成思维导图生成、语法校验、JSON 转换 | `services/llm.py`、`services/mermaid.py`、`mindmap_parser.py` | 运行 Mermaid CLI 校验通过；`pytest tests/test_mindmap_parser.py`；集成测试验证 SourceID | [phase4_llm_mermaid.md](phases/phase4_llm_mermaid.md) |
| **Phase 5：CLI & 人工验收** | 提供可演示 CLI，输出 Mermaid / JSON / 溯源信息 | `demo.py`、可选 `artifacts/` 输出机制、文档示例 | `python demo.py --pdf <url>` 生成可用思维导图；人工核对节点与原文一致；撰写 README 片段 | [phase5_cli_acceptance.md](phases/phase5_cli_acceptance.md) |

> 如需调整阶段顺序或拆分任务，可在执行前确认。

### Phase 0：环境与配置基线（详见 [Phase 0 文档](phases/phase0_env_setup.md)）
- **任务**：配置依赖、建立 `.env` 或环境变量读取、初始化日志格式。
- **验证**：命令行帮助输出；读取配置（例如 MinerU Token 缺失时给出明确报错）。

### Phase 1：MinerU API 封装（详见 [Phase 1 文档](phases/phase1_mineru_api.md)）
- **任务**：
  - 远程 PDF（URL）：调用 `POST /api/v4/extract/task` 创建任务，使用 `GET /api/v4/extract/task/{task_id}` 轮询，完成后下载结果 ZIP。
  - 本地 PDF（文件路径）：调用 `POST /api/v4/file-urls/batch` 申请上传链接与 `batch_id`，通过预签名 URL `PUT` 上传文件，随后使用 `GET /api/v4/extract-results/batch/{batch_id}` 轮询结果，最后下载 ZIP。
  - 封装统一接口，自动根据输入类型选择流程，并复用公共配置（OCR、公式识别等）。
  - 错误码策略（`mineru_api.md`）与重试机制（指数退避、超时）。
- **验证**：Mock HTTP 单测覆盖 URL 解析与文件上传两种流程；打印请求调试日志（可开关）。

### Phase 2：解析与溯源工具（详见 [Phase 2 文档](phases/phase2_parsing_traceability.md)）
- **任务**：
  - 定义 MinerU dataclass（利用 `doc.md`）并修复 block index。
  - 生成 `[Px.By]` 标记的完整 STTF 文本（例如 `sttf_full_text`）。
  - 构建 `source_map`（文本、页码、bbox）。
- **验证**：单测断言首尾段落是否与样例一致；`traceability.get_text_by_source_id("P1.B2")` 返回正确内容，确保 STTF 与原文段落一一对应。

### Phase 3：MindmapAgent + Pipeline（详见 [Phase 3 文档](phases/phase3_agent_pipeline.md)）
- **任务**：
  - 实现 `MindmapAgent.run(state)`，按步骤更新状态字典。
  - 当 `pdf_source` 为本地路径时执行上传流程，为 URL 时执行直接解析流程，统一产出 `task_id` 或 `batch_id`。
  - 定义 LangGraph `StateGraph`，挂载单节点。
- 状态字段示例：`pdf_source`、`task_id`、`batch_id`、`root`、`sttf_full_text`、`mindmap_mermaid_raw`、`mindmap_mermaid_valid`、`mindmap_json`、`validation_report`。
- **验证**：集成测试模拟两类输入（mock LLM/MinerU）；检查状态日志与错误上报（若失败进入重试/终止）。

### Phase 4：LLM Prompt & Mermaid 校验（详见 [Phase 4 文档](phases/phase4_llm_mermaid.md)）
- **任务**：
  - 使用 Phase 2 生成的完整 STTF 文本设计 Prompt，明确不得截断原文。
  - 编写 Prompt 模板，约束节点格式与 `SourceID` 列表。
  - `services/mermaid.check_syntax` 调用 CLI 或 Python 库。
  - `mindmap_parser.mermaid_to_tree` 将 mindmap 转嵌套 JSON 并验证 `SourceID` 有效性。
- **验证**：Mermaid 文本能通过 `mmdc --check`；当 `SourceID` 缺失时，`validation_report` 记录并触发重试；确认 LLM 输入为完整 STTF 文本。

### Phase 5：CLI & 人工验收（详见 [Phase 5 文档](phases/phase5_cli_acceptance.md)）
- **任务**：
  - `demo.py` 支持本地路径 / URL 输入，打印 mindmap 概览与输出文件路径。
  - 可选将 Mermaid、JSON、溯源索引写入 `artifacts/<paper_id>/`。
  - 编写 README 片段，说明使用方法和样例结果。
  - 支持在 CLI 层覆盖默认 LLM 配置（如 `--llm-base-url`、`--llm-api-key`），方便快速切换后端服务。
- **验证**：真实调用（或在有额度下调用 MinerU），人工核对 mindmap 与原文一致；提交示例截图或 JSON。

## 3. MindmapAgent 工作流

`mindmap_agent.py` 承担全部流程，内部按照以下顺序执行（与阶段产出对应）：

1. **接收输入**：解析 CLI 或 API 调用传入的 `pdf_source`、配置选项，初始化状态。
2. **调用 MinerU**：根据 `pdf_source` 类型选择 URL 解析或文件上传流程，通过 `services.mineru` 提交任务、轮询 `task_id`/`batch_id`，下载结果 ZIP。
3. **解析 JSON**：`parsers.pdf_structures` 产出 `Root` dataclass，修复索引。
4. **生成 STTF**：`parsers.sttf_builder` 输出带 `[Px.By]` 的完整 STTF 文本，并生成 `source_map`。
5. **LLM 生成思维导图**：`services.llm.generate_mindmap` 使用 Prompt + `sttf_full_text`，返回 `mermaid_text`。
6. **校验与修正**：
   - `services.mermaid.check_syntax`
   - `parsers.mindmap_parser.validate_source_ids`
   - 失败时记录 `validation_report`，按设定重试。
7. **Mermaid → JSON**：`mermaid_to_tree` + `traceability.attach_original_text` 构造可溯源 mindmap。
8. **输出阶段**：返回或落盘 `{"mermaid": ..., "mindmap_tree": ..., "source_map": ...}`，供 CLI/UI 使用。

## 4. MinerU API 集成要点

- **认证与限额**
  - Header 必须包含 `Authorization: Bearer <TOKEN>`。
  - 单文件 ≤ 200MB / 600 页；每日高优先级额度 2000 页。建议在提交前做文件检测或给出提示。
  - `config.py` 集中管理 Token、超时时间、最大重试次数、文件缓存路径。

- **任务创建**
  - URL 场景：直接调用 `POST /api/v4/extract/task` 或批量接口 `POST /api/v4/extract/task/batch`。
  - 本地文件场景：使用 `POST /api/v4/file-urls/batch` 获取预签名 URL，完成 `PUT` 上传后等待系统自动建任务。
  - 可选参数：`is_ocr`、`enable_formula`、`language`、`data_id`、`callback`、`extra_formats` 等。
  - 默认采用轮询方式；若启用回调，需要额外的 `seed` 进行签名验证（当前计划暂不实现回调）。

- **任务轮询**
  - `GET /api/v4/extract/task/{task_id}` 返回 `state`：`waiting-file` / `pending` / `running` / `converting` / `done` / `failed`。
  - `state="running"` 时关注 `extract_progress`；超过设定超时（例如 10 分钟）判定为失败。
  - 轮询间隔：初次 5s，指数退避至 30s 上限。

- **结果下载与解析**
  - 无论 URL 还是文件上传，最终都可从 `full_zip_url` 获取结果 ZIP（包含 `json/layout.json`、`markdown.md` 等文件）。
  - `services.minoru.download_extract_zip` 负责下载、缓存、解压，返回 JSON 路径。
  - 若后续需要更复杂的批量任务，可扩展 `POST /api/v4/extract/task/batch` 与 `GET /api/v4/extract-results/batch/{batch_id}`。

- **错误处理**
  - 参考 `mineru_api.md` 的错误码：`A0202`（Token 错误）、`-60005`（文件超限）、`-60010`（解析失败）等。
  - 根据错误类别决定是否重试或立即终止，并在日志与 `validation_report` 中记录详细信息。

## 5. LangGraph 集成

- `pipelines/pdf_to_mindmap.py` 定义 `StateGraph`，起点为初始 state。
- 仅注册 `MindmapAgent` 一个节点，保持流程简单；未来新增 Agent 时可在此扩展。
- 可在状态中保留 `retry_count`、`start_time` 等元信息，便于监控与调试。

## 6. 配置与日志

- `config.py` 建议包含：
  - MinerU API 配置：`MINERU_TOKEN`、`REQUEST_TIMEOUT`、`POLL_MAX_RETRY`、`DOWNLOAD_DIR`、`UPLOAD_TEMP_DIR` 等。
  - LLM 配置：`LLM_API_KEY`、`LLM_BASE_URL`、`LLM_MODEL`、温度、最大 token、重试次数。
  - 验证配置：Mermaid CLI 路径、重试开关。
- 在构建 LangGraph 时，将 `Settings()` 注入节点（例如通过 `graph.configure` 或实例化 `MindmapAgent` 时传入），确保不同环境可通过配置动态切换 LLM 的 Base URL 与 API Key。
- 日志统一采用标准库 `logging`，设置模块级 logger（例如 `paperreader.services.mineru`）。关键节点记录：任务提交、轮询结果、LLM 调用、校验失败原因。

## 7. 测试与验证策略

- **单元测试**
  - `tests/test_services.py`：mock MinerU API / LLM，测试请求参数、错误码处理、重试逻辑。
- `tests/test_parsers.py`：验证 JSON 解析、索引修复、`sttf_full_text` 与 `source_map` 输出。
  - `tests/test_mindmap_parser.py`：确保 Mermaid → JSON 正确，`SourceID` 校验准确。
- **配置验证**
  - 针对 LLM，增加测试/脚本验证不同 `LLM_BASE_URL`、`LLM_API_KEY` 配置下能正确建立连接（可通过 mock endpoint）。
- **集成测试**
  - `tests/test_pipeline.py`：串联 mock MinerU & LLM，验证状态流转和最终 mindmap。
- **人工验证**
  - 运行 `python demo.py --pdf <url>`，核对 Mermaid 思维导图与原文对应段落。
  - 检查 `validation_report` 与日志，确保错误信息易于定位。
- **CI 建议**
  - 引入 `ruff` / `black` / `mypy` 等静态检查（可在后续阶段执行）。

## 8. 后续扩展思路

- 当需要多 Agent 协作（如问答、术语解释等）时，直接在 `agents/` 中新增文件，并在 `pipelines/` 里添加节点。
- 可将 `services/` 拆分为子目录（如 `services/mineru/client.py`），当功能变复杂时仍保持清晰。
- 结合 Web 服务（FastAPI 等）提供 REST 接口；或引入数据库/缓存实现任务排队、状态持久化。
- 对接 UI：可将 mindmap JSON 输出给前端框架（如 mind-elixir、React Flow）进行展示。

## 9. 下一步

1. 按 Phase 0 要求初始化依赖、配置与日志骨架（详见 [Phase 0 文档](phases/phase0_env_setup.md)）。
2. 实现 Phase 1 的 MinerU 封装，并通过单元测试验证参数与错误处理（详见 [Phase 1 文档](phases/phase1_mineru_api.md)）。
3. 在此基础上推进 Phase 2~5，执行前请阅读对应阶段文档，确保每阶段均有可验证的产出与文档记录。

若在实现过程中遇到 MinerU API 限额或模型选择等问题，请及时确认，以便调整计划。
