先说结论：是的，这份 README 确实已经有不少地方和你现在的代码结构不完全一致了，尤其是下面这些点。

---

## 一、需要更新的地方（总结）

我帮你归一下主要“过时 / 不准确”的部分：

1. **项目目录结构不一致**

   * README 里写的是 `easy_agent/` 直接放 `main.py` 等文件；
   * 实际是：`backend/agents/paperfinder/main.py` 这一套结构。

2. **启动命令与端口不一致**

   * README 示例是：`uvicorn main:app --reload --port 8000`
   * 实际你常用的是：
     `uvicorn backend.agents.paperfinder.main:app --host 0.0.0.0 --port 8066`
     或在 `paperfinder` 目录直接 `python main.py`（内部再起 uvicorn）。

3. **文件名 / 模块有调整**

   * README 写的是 `fill_author_citation_info.py`，你现在用的是 `author_hindex.py`（或两者只保留一个）。
   * 增加了 `llm_filter.py` 做 LLM 相关性过滤，这在 README 里还没体现。

4. **环境变量说明不完整 / 偏旧**

   * 现在除了 `OPENAI_*`, `S2_API_KEY` 外，还有：

     * OpenAlex 作者接口相关：`OPENALEX_AUTHORS`, `OPENALEX_MAILTO` 等；
   * README 里没提这些可选配置。

5. **接口返回结构描述有点不一致**

   * README 里示例里有 `stats` 字段，但你现在 `main.py` 返回的是：

     ```json
     {
       "query": "...",
       "normalized_intent": {...},
       "api_params": {...},
       "counts": {...},
       "results": [...]
     }
     ```
   * 异步任务接口 `/tasks/{task_id}` 的阶段现在其实多了 `filtering`、`filling_H_index` 两个阶段，README 还只写到 `parsing/searching/ranking/completed/failed`。

6. **启动位置说明不清晰**

   * README 默认读者在含 `main.py` 的目录启动；
   * 你现在更合理的做法是：在项目根目录 `easy_research/` 用包路径启动，或在 `paperfinder/` 下单独调试——这可以在 README 里明确写两种用法。

下面给你一份**按你现在 PaperFinder 目录结构重写的 README**，你可以直接作为 `backend/agents/paperfinder/README.md` 使用，或者稍微改下名字。

---

## 新版 README（建议版）

````markdown
# PaperFinder Agent

一个轻量级的**多来源学术论文检索服务**，基于 FastAPI + 多数据源聚合 + LLM 语义解析与过滤。

支持：

- 自然语言查询 → 结构化检索意图（SearchIntent）
- 多数据源聚合（Semantic Scholar 必选，OpenAlex / Crossref / arXiv / PubMed / EuropePMC 可选）
- 统一过滤与去重
- LLM 语义相关性过滤（短名单再精筛）
- 首作者 h-index 填充（OpenAlex）
- 同步检索接口 + 带进度的异步任务接口

---

## 🧱 项目结构（与当前代码保持一致）

本 Agent 放在仓库的：

```text
easy_research/
└─ backend/
   └─ agents/
      └─ paperfinder/
         ├─ __init__.py
         ├─ main.py                      # FastAPI 入口 (/search, /tasks/*)
         ├─ search_multi.py              # 多来源聚合 + 去重 + 过滤
         ├─ llm_parser.py                # 自然语言 → SearchIntent (调用 OpenAI / 兼容 API)
         ├─ ranking.py                   # 排序与截断
         ├─ llm_filter.py                # LLM 语义过滤 shortlist
         ├─ author_hindex.py             # 首作者 h-index（OpenAlex）
         ├─ schemas.py                   # Pydantic 模型（SearchIntent, PaperMetadata, TaskState 等）
         ├─ task_executor.py             # 异步任务执行流水线
         ├─ task_store.py                # 内存 Task 存储 & 进度管理
         ├─ logging_setup.py             # 日志配置
         ├─ config.py                    # 环境变量 & 常量配置
         ├─ test_search.py               # 批量离线测试（生成 JSON/Markdown 报告）
         ├─ test_async_client.py         # 异步任务接口测试客户端
         └─ README.md                    # 本文档
````

---

## 💻 运行环境

* Python **3.10+**（你当前是 3.12 也没问题）
* 推荐使用虚拟环境（`venv` 或 Conda）

安装依赖（在项目根目录 `easy_research/`）：

```bash
# 已经有 .venv 则先激活
# Windows PowerShell:
.\.venv\Scripts\activate

# 然后安装依赖（路径按你实际 requirements 文件位置调整）
pip install -r backend/agents/paperfinder/requirements.txt
```

一个最小 `requirements.txt` 示例：

```txt
fastapi
uvicorn[standard]
httpx
pydantic
python-dotenv
openai
```

---

## 🔐 环境变量配置

在 `backend/agents/paperfinder/` 或项目根目录创建 `.env`（与你的 `config.py` 一致即可），例如：

```env
# ==== LLM 配置（必需）====
OPENAI_API_KEY=your_key_here
OPENAI_MODEL=gpt-4o-mini
OPENAI_BASE_URL=https://api.openai.com/v1
# 若使用 DeepSeek 兼容 API，可改成：
# OPENAI_BASE_URL=https://api.deepseek.com/v1

# ==== Semantic Scholar ====
S2_API_KEY=your_s2_key           # 可选但强烈推荐（提高速率限制）
S2_RPS=2                         # 有 key 建议 2，无 key 默认为 0.5

# ==== OpenAlex（首作者 h-index）====
OPENALEX_AUTHORS=https://api.openalex.org/authors
OPENALEX_MAILTO=your_email@example.com

# ==== 服务配置 ====
HOST=0.0.0.0
PORT=8066
LOG_LEVEL=DEBUG                  # DEBUG / INFO / WARNING / ERROR
MAX_RESULTS_LIMIT=500            # 单次最大返回条数（由 config.py 读取）
```

> 说明：
>
> * `OPENAI_*` 是 llm_parser / llm_filter 用的；
> * `S2_API_KEY` 用于 Semantic Scholar API，没有也能用，但会更慢；
> * `OPENALEX_*` 用于 author_hindex.py，若不需要 h-index，可以不配。

---

## 🚀 启动方式

### 方式一：项目根目录（推荐）

从 `easy_research/` 根目录启动：

```bash
cd easy_research
.\.venv\Scripts\activate

uvicorn backend.agents.paperfinder.main:app --host 0.0.0.0 --port 8066
```

启动后：

* Swagger UI: [http://localhost:8066/docs](http://localhost:8066/docs)
* ReDoc: [http://localhost:8066/redoc](http://localhost:8066/redoc)

### 方式二：在 `paperfinder` 目录开发 / 调试

```bash
cd easy_research/backend/agents/paperfinder
.\.venv\Scripts\activate

# main.py 里已经加了 uvicorn 启动入口：
python main.py
# 等价于：uvicorn main:app --host 0.0.0.0 --port 8066 --reload
```

VSCode 下可以直接把这个目录当作工作目录，单步调试 main/test_xxx 都很方便。

---

## ✨ 功能概览

* **LLM 意图解析 (`llm_parser.py`)**

  * 将用户自然语言查询（中英皆可）解析为结构化 `SearchIntent`
  * 输出字段包括：

    * `any_groups`（AND of OR 关键词组）
    * `enabled_sources`（s2 / openalex / crossref / arxiv / pubmed / eupmc）
    * `venues`（会议/期刊白名单）
    * 日期范围、文献类型、排序字段、语言等

* **多来源检索与过滤 (`search_multi.py`)**

  * 始终调用 Semantic Scholar（s2），可选合并 OpenAlex / Crossref / arXiv / PubMed / EuropePMC
  * 各来源内部支持服务端过滤（日期 / venue / 类型 等）+ 客户端兜底过滤
  * 跨来源去重（优先级：DOI → URL → 规范化标题+年份）

* **排序 (`ranking.py`)**

  * 支持：`relevance`（默认） / `citationCount` / `publicationDate`

* **LLM 语义过滤 (`llm_filter.py`)**

  * 在 top-K 初筛结果基础上，让 LLM 对每篇论文（标题+摘要）打标签：是否“与用户信息需求高度相关”
  * 只保留 `keep=true` 的论文，大幅减少“主题不对但是关键词对”的噪声

* **首作者 h-index (`author_hindex.py`)**

  * 使用 OpenAlex 作者 API 查询第一作者 h-index
  * 结果写入 `PaperMetadata.first_author_hindex`，无结果时回落为 `1`

* **任务队列 & 进度追踪 (`task_store.py`, `task_executor.py`)**

  * 内存任务存储（UUID4 任务 ID）
  * 状态机：`created → parsing → searching → ranking → filtering → filling_H_index → completed / failed`
  * 支持按来源展示抓取进度（s2/openalex/arxiv/...）

---

## 🔎 同步接口：`GET /search`

**示例请求：**

```bash
curl "http://localhost:8066/search?user_query=强化学习与机器人控制，2025年，按时间排序"
```

**返回结构（节选）：**

```json
{
  "query": "强化学习与机器人控制，2025年，按时间排序",
  "normalized_intent": {
    "any_groups": [["reinforcement learning"], ["robot control"]],
    "enabled_sources": ["s2", "openalex", "arxiv"],
    "venues": [],
    "author": null,
    "date_start": "2025-01-01",
    "date_end": "2025-12-31",
    "must_have_pdf": false,
    "publication_types": [],
    "min_influential_citations": null,
    "max_results": 20,
    "sort_by": "publicationDate",
    "language": null
  },
  "api_params": {
    "endpoint": "graph/v1/paper/search/bulk",
    "query_combinations": 1,
    "queries": [
      "[s2] \"reinforcement learning\" \"robot control\""
    ]
  },
  "counts": {
    "query_combinations": 1,
    "total_raw_fetched": 260,
    "total_raw_unique": 240,
    "final_unique_count": 120,
    "after_rank_cut": 20
  },
  "results": [
    {
      "title": "...",
      "authors": ["Alice", "Bob"],
      "first_author_hindex": 23,
      "year": 2025,
      "publication_date": "2025-03-12",
      "journal": "ICRA",
      "citations": 5,
      "influential_citations": 0,
      "url": "https://...",
      "open_access": true
    }
  ]
}
```

> 注：示例中未单独展示 `stats` 字段，如果你在 `search_multi.py` 中有统计字段，也可以在 `main.py` 中把 `stats` 一并返回。

---

## ⏳ 异步任务接口：`/tasks/*`

### 1）创建任务：`POST /tasks/search`

```bash
curl -X POST "http://localhost:8066/tasks/search" \
  -H "Content-Type: application/json" \
  -d '{"user_query": "深度学习目标检测综述，最近三年，按引用数排序"}'
```

**响应：**

```json
{
  "task_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "created",
  "created_at": "2025-11-15T14:30:00.000000"
}
```

### 2）轮询任务状态：`GET /tasks/{task_id}`

```bash
curl "http://localhost:8066/tasks/550e8400-e29b-41d4-a716-446655440000"
```

**进行中示例：**

```json
{
  "task_id": "550e8400-...",
  "status": "searching",
  "progress": {
    "stage": "searching",
    "stage_description": "正在搜索 Semantic Scholar",
    "overall_percent": 48,
    "sources": {
      "s2": {
        "status": "completed",
        "fetched": 120,
        "total_estimated": null,
        "errors": []
      },
      "openalex": {
        "status": "in_progress",
        "fetched": 40,
        "total_estimated": 80,
        "errors": []
      },
      "arxiv": {
        "status": "pending",
        "fetched": 0,
        "total_estimated": null,
        "errors": []
      }
    }
  },
  "created_at": "2025-11-15T14:30:00.000000",
  "updated_at": "2025-11-15T14:30:05.000000"
}
```

**完成示例：**

```json
{
  "task_id": "550e8400-...",
  "status": "completed",
  "progress": {
    "stage": "completed",
    "stage_description": "搜索完成",
    "overall_percent": 100,
    "sources": {
      "s2": { "status": "completed", "fetched": 120, "errors": [] },
      "openalex": { "status": "completed", "fetched": 60, "errors": [] }
    }
  },
  "results": {
    "query": "深度学习目标检测综述，最近三年，按引用数排序",
    "normalized_intent": { ... },
    "api_params": { ... },
    "counts": { ... },
    "results": [ ... ]
  },
  "created_at": "2025-11-15T14:30:00.000000",
  "updated_at": "2025-11-15T14:30:12.000000",
  "completed_at": "2025-11-15T14:30:12.000000",
  "errors": []
}
```

**任务阶段说明（TaskStatus）：**

* `created`：任务已创建
* `parsing`：LLM 正在解析查询意图
* `searching`：多来源检索中
* `ranking`：排序与初步截断
* `filtering`：LLM 语义过滤（llm_filter）
* `filling_H_index`：填充首作者 h-index
* `completed`：任务完成
* `failed`：任务失败（可查看 `errors` 字段）

---

## 🧪 本地测试脚本

### 1）批量查询测试：`test_search.py`

在 `paperfinder` 目录下：

```bash
cd easy_research/backend/agents/paperfinder
.\.venv\Scripts\activate

python test_search.py
```

* 使用预设的 `TEST_QUERIES` 批量测试
* 记录：

  * LLM 原始 JSON 响应
  * 解析后的 `SearchIntent`
  * 多来源检索统计（抓取 / 去重 / 过滤 / 分页）
  * 排序与截断结果
  * 最终论文列表（含首作者 h-index）
* 输出到 `test_results/` 目录下：

  * `test_results_*.json`
  * `test_results_*.md`

### 2）异步接口测试：`test_async_client.py`

```bash
# 先确保 main.py / uvicorn 已经在 8066 端口运行
python backend/agents/paperfinder/test_async_client.py
```

* 使用 `httpx` 调用 `POST /tasks/search` 创建任务
* 轮询 `GET /tasks/{task_id}`，打印：

  * 当前 status / overall_percent / stage_description
  * 各来源 fetched 条数
* 任务完成后打印前若干篇论文的摘要信息

---

## 📌 使用建议 & 性能提示

* 即时搜索（≤ 50 条）：优先使用 `GET /search`
* 大规模 / 复杂查询（> 50 条）：推荐使用异步接口 `/tasks/search`
* 需要高质量主题相关性：增加 LLM 过滤（现已默认启用 `llm_filter` 阶段）
* 需要考察作者背景：启用 `author_hindex.py` + OpenAlex 配置
* 请求条数特别多（如 200 / 500）时，后端耗时可达数十秒，建议用异步接口并在前端展示进度条。

---

## 📜 License

MIT

```

你可以直接把上面这段保存为 `backend/agents/paperfinder/README.md`，再根据你实际的 `config.py` 和文件命名做一点点微调（比如 `author_hindex.py` / `fill_author_citation_info.py` 最终保留哪一个）。
::contentReference[oaicite:0]{index=0}
```
