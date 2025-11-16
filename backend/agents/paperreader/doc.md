# PDF转为可溯源思维导图的完整工作流

1. 根据上传PDF还是给定PDF链接，调用minerU API完成PDF解析，并监控进度

2. 将解析 PDF的结果转为结构化数据结构，具体定义为##minerU 返回结果解析存储的数据结构##：

   - `root = parse_pdf_to_dataclass(pdf_file)`

3. 根据结构化数据结构，重新生成带有STTF标记的论文全文：

   - `lean_sttf = convert_root_to_lean_sttf(root)`
   - STTF标记的格式为`[P5.B1]`，表示第5页第1个block，该block的所有行都使用该标记，利用该标记可以在minerU 返回结果解析存储的数据结构中找到对应Para_blocksType。

4. 输入带有STTF标记的论文全文，调用 LLM一次性生成思维导图：

   - 将 `lean_sttf` 文本（现在 Token 大幅减少）作为输入，连同你的 Prompt 一起发送给 LLM。
   - **Prompt (示例)：** "...请基于以下 '精简 STTF' 格式的论文内容，生成 Mermaid 思维导图。**关键要求**：每个节点必须包含其 `SourceID` 标签，例如 `[P5.B1]`。"

5. LLM 返回结果：

   - LLM 会返回 Mermaid 格式的文本，具有明确的思维导图关系，并且每个节点包括该节点概括的所有的`SourceID` 标签，是一个列表。

6. 调用LLM对返回的mermaid格式的思维导图进行二次验证和修正，确保最终生成正确的mermaid格式的思维导图。

7. 利用minerU 返回结果解析存储的数据结构，将 Mermaid 文本转为“嵌套式”的可溯源 JSON 树，最终返回的 JSON，其结构就是**层层嵌套**的，完美对应了思维导图的父子关系。


```json
[
  {
    "label": "1. 引言",
    "sourceId": ["P1.B2","P1.B3"],
    "children": [
      {
        "label": "1.1 挑战",
        "sourceId": ["P1.B2"],
        "children": []
      }
    ]
  }
]
```

-----------

# minerU 返回结果解析存储的数据结构

```
from typing import List, Optional, Any, Dict
from dataclasses import dataclass
from dataclasses_json import dataclass_json

@dataclass_json
@dataclass
class SpansType:
    bbox: List[int] # 表示包裹当前span的坐标，多数情况下和行的bbox相同
    score: float # 忽略
    content: str # 表示当前span的具体内容
    type: str # 忽略

@dataclass_json
@dataclass
class LinesType:
    bbox: List[int] # 表示包裹当前行的坐标
    spans: List[SpansType] # 表示当前行的内容，通常只有一个元素
    index: int # 索引，但是很混乱，需要重新生成

@dataclass_json
@dataclass
class Preproc_blocksType:
    type: str
    bbox: List[int]
    lines: List[LinesType]
    index: int

@dataclass_json
@dataclass
class Para_blocksType:
    type: str # 区分当前blcok的类型，例如段落(text)、插图(image)、表格(table)、公式(interline_equation)
    bbox: List[int] # 表示包裹当前block的坐标
    lines: List[LinesType] # 表示当前block的所有行元素，一个元素表示一行
    index: int # 索引，但是很混乱，需要重新生成

@dataclass_json
@dataclass
class Pdf_infoType:
    preproc_blocks: List[Preproc_blocksType] # 忽略，不需要解析
    page_idx: int # 当前页编号
    page_size: List[int] # 忽略
    discarded_blocks: List[Any] # 忽略
    para_blocks: List[Para_blocksType] # 包含待解析的当前页内容，一个元素表示一个block（例如段落(text)、插图(image)、表格(table)、公式(interline_equation)）

@dataclass_json
@dataclass
class Root:
    pdf_info: List[Pdf_infoType] # 包含待解析的全文内容，一个元素表示一页
    _backend: str # 忽略
    _version_name: str # 忽略
```

