# Phase 2：解析与溯源工具实施指南

## 1. 目标

- 将 MinerU 输出的 JSON 结果转为强类型 dataclass，整理页码与块索引。
- 生成带 `[Px.By]` 标记的完整 STTF 文本，在保留论文全部原文的前提下统一格式，便于后续 LLM 使用。
- 构建 `source_map`，提供从 SourceID 到原文、页码、坐标等信息的查询。

## 2. 前置条件

- Phase 1 已完成，能获得 MinerU 输出的原始 JSON。
- 已准备示例 JSON（`tests/fixtures/sample_mineru.json`）。
- 熟悉 `doc.md` 中 MinerU 数据结构。

## 3. 核心设计

### 3.1 dataclass 定义
- 在 `parsers/pdf_structures.py` 中，使用 `dataclasses` 或 `pydantic` 定义：
  - `SpansType`, `LinesType`, `ParaBlocksType`, `PdfInfoType`, `Root` 等。
  - 字段类型、可选项与 `doc.md` 保持一致。
- 提供工厂方法 `parse_pdf_to_dataclass(raw_json: dict) -> Root`。
- 在加载过程中修复 `index` 混乱问题（可根据 `page_idx`、顺序重新编号）。

### 3.2 STTF 构建
- 在 `parsers/sttf_builder.py` 实现：
  - `build_sttf_full_text(root: Root) -> str`
    - 遍历 `Root.pdf_info` → `para_blocks` → `lines`，按顺序拼接原文。
    - 每个 block 生成唯一 ID：`[P{page_idx}.B{block_index}]`。
    - 对不同类型（text/image/table/公式）做格式化处理（例如保留文字、对表格给出占位描述），但不得丢失任何段落信息。
  - 保留必要的换行或分隔符，确保可读性。

### 3.3 溯源工具
- 在 `utils/traceability.py` 提供：
  - `build_source_map(root: Root) -> dict[str, dict]`
    - 返回结构示例：
      ```python
      {
        "P1.B2": {
          "text": "This is a paragraph...",
          "page": 1,
          "bbox": [...],
          "type": "text",
        },
        ...
      }
      ```
  - `get_text_by_source_id(source_map, source_id)`。
  - `attach_original_text(tree, source_map)`（Phase 4/5 使用）。

### 3.4 数据清洗
- 清理 `lines` 中的空白 span 或噪声字符（如多余空格）。
- 可对英文/中文的空格处理预设策略，避免过度压缩。

## 4. 实施步骤

1. 创建 `parsers/pdf_structures.py`，定义 dataclass 与 `parse_pdf_to_dataclass` 函数。
2. 编写索引修复函数，如 `reindex_blocks(root: Root) -> Root`。
3. 在 `parsers/sttf_builder.py` 实现 `build_sttf_full_text`，返回字符串。
4. 在 `utils/traceability.py` 中实现 `build_source_map` 及辅助函数。
5. 将上述函数集成：在后续阶段调用 `parse_pdf_to_dataclass` → `reindex_blocks` → `build_sttf_full_text` → `build_source_map`。

## 5. 验证清单

- [ ] `pytest tests/test_parsers.py::TestPdfStructures` 通过（检查 dataclass 字段、索引修复）。
- [ ] `pytest tests/test_parsers.py::TestSttfBuilder` 通过（断言 `[P1.B1]` 文本正确）。
- [ ] 对样例 JSON 生成的 STTF 全文手动 spot-check（例如首段、尾段）。
- [ ] `source_map["P1.B1"]["text"]` 与原始内容一致；不存在缺失或重复 ID。

## 6. 交付物

- `parsers/pdf_structures.py`、`parsers/sttf_builder.py`、`utils/traceability.py` 的实现。
- `tests/test_parsers.py` 更新，含样例断言。
- 为后续阶段提供的辅助函数文档或注释。

## 7. 注意事项

- MinerU 不同模型版本（`pipeline` / `vlm`）的 JSON 结构可能存在差异，代码中需适当兼容或捕获异常。
- 若某些 block 类型无法直接提取文本（如图片、公式），可在 STTF 中插入占位描述（例如 `[P3.B5] <image>`），以便 LLM 知晓。
- 确保 `build_source_map` 返回的数据结构易于序列化（例如 JSON friendly），方便 Phase 5 输出。
