# llm_filter.py

import json
from typing import List
from datetime import datetime


try:
    from .schemas import PaperMetadata
    from .llm_parser import client, _safe_json  # 复用你已有的 client 和 JSON 解析
    from .config import OPENAI_MODEL  # 或者单独配一个 OPENAI_MODEL_FILTER
except ImportError:
    from schemas import PaperMetadata
    from llm_parser import client, _safe_json  # 复用你已有的 client 和 JSON 解析
    from config import OPENAI_MODEL  # 或者单独配一个 OPENAI_MODEL_FILTER
LLM_FILTER_SYSTEM_PROMPT = """


You are an expert research assistant for academic paper search.

You must filter a SHORTLIST of candidate papers and KEEP ONLY papers that are
directly, explicitly, and centrally about the user's information need.

You will receive:
- "user_query": the natural language query.

- "candidates": a JSON array of papers with fields:
  - "id"
  - "title"
  - "abstract"
  - "year"
  - "venue"

=========================
STRICT RELEVANCE CRITERIA
=========================

Mark keep = true ONLY if ALL of the following are true:

1. **The paper’s main topic directly matches the user’s query**  
   (not just mentioned in passing, not just a side topic).

2. The match is **central, explicit, and prominent** in the title or abstract.

3. If the user intent specifies:
   - a domain (e.g., energy storage, object detection)
   - a method (e.g., deep learning, reinforcement learning)
   - a material/task/application
   - a publication type (e.g., review, survey)
   - a narrower subtopic
   then the paper must **clearly satisfy all of them** to be kept.

4. A knowledgeable researcher searching for this exact topic  
   **would be satisfied reading the paper**.

=========================
HARD EXCLUSION RULES
=========================

Mark keep = false if ANY of the following are true:

- The topic is only tangentially related or appears only in background sections.
- The paper focuses mainly on a different topic, method, or application.
- The relevance is partial, ambiguous, or not clearly central.
- The query’s key constraints (domain, method, type, etc.) are not met.
- The paper is too generic and not specific to the user’s topic.

When uncertain, default to keep = false.  
Borderline papers must be excluded.

=========================
OUTPUT FORMAT
=========================

Return ONLY valid JSON:

{
  "papers": [
    { "id": <int>, "keep": true/false },
    ...
  ]
}

No explanations, no commentary, no additional keys.

"""


async def filter_papers_with_llm(
    query: str,
    papers: List[PaperMetadata],
    max_papers_per_call: int = 20,
) -> List[PaperMetadata]:
    """
    使用 LLM 对候选论文做语义过滤：
    - 输入：用户 query、已解析的 intent、候选论文列表
    - 输出：只保留符合主题的论文列表
    """
    if not papers:
        return papers

    kept_indices: set[int] = set()

    # 按一定 batch 分块，避免一次性塞太多 token
    def chunk_list(lst, n):
        for i in range(0, len(lst), n):
            yield lst[i : i + n]

    for chunk_start, chunk in enumerate(chunk_list(papers, max_papers_per_call)):
        candidates = []
        for local_idx, p in enumerate(chunk):
            # 为了在全局 papers 里定位，用全局 index
            global_idx = chunk_start * max_papers_per_call + local_idx
            candidates.append(
                {
                    "id": global_idx,
                    "title": p.title or "",
                    "abstract": (p.abstract or p.title or "")[:3000],  # 摘要过长截断一下
                    "year": p.year,
                    "venue": p.journal,
                }
            )

        user_payload = {
            "user_query": query,
           
            "candidates": candidates,
        }

        messages = [
            {"role": "system", "content": LLM_FILTER_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": json.dumps(user_payload, ensure_ascii=False),
            },
        ]

        resp = client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=messages,
            temperature=0.0,
        )
        raw = (resp.choices[0].message.content or "").strip()
        data = _safe_json(raw)

        papers_info = data.get("papers", [])
        for item in papers_info:
            try:
                pid = int(item.get("id"))
            except (TypeError, ValueError):
                continue
            if item.get("keep") is True:
                kept_indices.add(pid)

    # 根据 kept_indices 过滤
    filtered = [
        p for i, p in enumerate(papers) if i in kept_indices
    ]
    return filtered
