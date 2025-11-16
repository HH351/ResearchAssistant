# Phase 5：CLI 与人工验收实施指南

## 1. 目标

- 提供可直接运行的 CLI 脚本，完成 PDF → 思维导图流程演示。
- 输出 Mermaid、嵌套 JSON 及溯源信息，便于人工验证。
- 总结阶段成果，形成用户手册或 README 片段。

## 2. 前置条件

- Phase 0~4 均已完成，可通过 Pipeline 获取完整思维导图结果。
- 已准备至少一份可公开使用的 PDF 样例，用于演示。

## 3. CLI 设计

### 3.1 参数约定
- `demo.py` 或 `scripts/run_pipeline.py` 支持以下参数：
  - `--pdf <path_or_url>`：必填，输入 PDF。
  - `--output-dir <dir>`：可选，指定结果输出目录（默认 `artifacts/<timestamp>`）。
  - `--model <name>`、`--dry-run` 等可选参数（按需求扩展）。
  - 可选暴露 `--llm-base-url`、`--llm-api-key`，默认读取 `Settings`，用于临时切换 LLM 服务。
- 根据 `--pdf` 是否为本地路径自动决定调用上传流程或 URL 流程，必要时提示用户文件大小/页数限制。

### 3.2 执行流程
1. 初始化日志与配置。
2. 调用 `run_pipeline(pdf_source)`，获取 `MindmapState`。
3. 根据 state 输出以下内容：
   - 控制台打印：论文标题、节点数量、失败报告（如有）。
   - 文件写入：
     - `mindmap.mmd`：Mermaid 原文。
     - `mindmap.json`：嵌套 JSON（含溯源信息）。
     - `source_map.json`（可选）：SourceID → 原文映射。
     - `validation_report.json`：若有错误或重试信息。
4. 打印输出路径，引导用户后续查看。

### 3.3 错误处理
- 若 Pipeline 抛出异常，CLI 应捕获并友好提示（包含 `trace_id`、`task_id`）。
- 对常见错误，如 MinerU 限额、网络问题，给出建议处理方式。

## 4. 人工验收步骤

1. 运行 CLI，确认流程无报错。
2. 打开生成的 `mindmap.mmd`（可使用 Mermaid Live Editor 或 VSCode 插件）检查结构是否合理。
3. 对主要节点比对 `mindmap.json` 中的 `original_text`，确认 SourceID 溯源正确。
4. 检查 `validation_report.json`，确认 LLM 输出没有格式错误或已成功重试。
5. 如涉及多模型或不同参数，记录结果差异。

## 5. 验证清单

- [ ] `python demo.py --pdf <url>` 运行成功，生成输出文件。
- [ ] Mermaid 文件通过 `mmdc --check mindmap.mmd` 校验。
- [ ] JSON 结构符合预期（无空节点、SourceID 列表非空）。
- [ ] README 或文档中加入示例输出说明。
- [ ] 若 CLI 支持覆盖 LLM Base URL / API Key，验证命令行参数优先级高于环境变量。
- [ ] 使用本地文件与远程 URL 各执行一次，确认结果一致且上传流程顺利完成（检查 `batch_id` 打印或日志）。
- [ ] 若处于 Dry Run 模式，CLI 能给出明确提示。

## 6. 交付物

- CLI 脚本（`demo.py` 或 `scripts/run_pipeline.py`）。
- 示例输出（可放置在 `artifacts/sample/` 或文档中）。
- README 更新：运行步骤、输入要求、输出说明。

## 7. 注意事项

- CLI 的用户体验应尽量友好，避免暴露堆栈信息给最终用户。
- 对大型 PDF，需提醒用户处理时间或提供进度输出。
- 可在文档中说明如何扩展到批量处理或后台服务形态。
