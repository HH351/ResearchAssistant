# Phase 0：环境与配置基线实施指南

## 1. 目标

- 建立统一的 Python 运行环境与依赖管理方案。
- 明确配置项来源（环境变量 / `.env` / 配置文件）。
- 搭建基础日志体系，确保后续阶段可复用。

## 2. 前置条件

- 本地已安装 Python 3.10+。
- 拥有 MinerU API Token（后续阶段需要，可先在配置中预留占位）。
- 已克隆 `paperreader` 仓库。

## 3. 实施步骤

### 3.1 依赖与环境管理
> 当前已存在名为 **`paperreader`** 的 Python 虚拟环境，可直接复用；若需要在其它机器上复刻本项目，请参考以下步骤。

1. 创建或更新 `pyproject.toml`，包含核心依赖：`langgraph`、`pydantic`、`httpx`、`requests`、`python-dotenv`（如需）、`pytest` 等。
2. 选择 `poetry` 或 `pip + venv`：
   - 推荐直接在既有环境 `paperreader` 中执行 `pip install -e .` 或 `poetry install`。
   - 若需重新创建环境：使用 `python -m venv .venv` 或 `conda create -n paperreader python=3.10`。
3. 确认 `pytest`, `ruff` 等开发依赖写入 `pyproject.toml` 的 `tool.poetry.group.dev` 或 `requirements-dev.txt`。

### 3.2 配置管理
1. 在 `config.py` 定义配置数据结构，例如：
   ```python
   from pydantic import BaseSettings, Field

   class Settings(BaseSettings):
       mineru_token: str = Field(default="", env="MINERU_TOKEN")
       llm_api_key: str = Field(default="", env="LLM_API_KEY")
       llm_base_url: str = Field(default="https://api.your-llm-provider.com", env="LLM_BASE_URL")
       llm_model: str = Field(default="gpt-4o-mini", env="LLM_MODEL")
       request_timeout: int = 30
       poll_max_retry: int = 40
       download_dir: str = "data/downloads"
       upload_temp_dir: str = "data/uploads"

       class Config:
           env_file = ".env"
           env_file_encoding = "utf-8"

   settings = Settings()
   ```
2. 如果使用 `.env`，添加示例模板 `.env.example`，包含：
   ```ini
   MINERU_TOKEN=your-mineru-token
   LLM_API_KEY=your-llm-key
   LLM_BASE_URL=https://api.your-llm-provider.com
   LLM_MODEL=gpt-4o-mini
   UPLOAD_TEMP_DIR=data/uploads
   ```
3. 在 `README` 或 `doc/pdf_to_mindmap_plan.md` 中标注配置加载方式。

### 3.3 日志初始化
1. 新建 `utils/logging.py`（或在 `config.py` 中直接实现）：
   ```python
   import logging

   def setup_logging(level: str = "INFO") -> None:
       logging.basicConfig(
           level=getattr(logging, level.upper(), logging.INFO),
           format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
       )
   ```
2. 在 `demo.py` 或 `__main__` 入口调用 `setup_logging()`。
3. 约定各模块使用 `logger = logging.getLogger(__name__)`。

### 3.4 目录准备
1. 创建 `data/downloads/`（或配置指定目录）用于存放 MinerU 下载的 ZIP/JSON。
2. 将临时文件夹添加到 `.gitignore`。

## 4. 验证清单

- [ ] 运行 `poetry install` 或 `pip install -e .` 成功。
- [ ] 执行 `python -m paperreader.demo --help` 或 `python demo.py --help` 正常打印帮助信息。
- [ ] 设置 `MINERU_TOKEN`、`LLM_API_KEY`、`LLM_BASE_URL`、`UPLOAD_TEMP_DIR` 后，`Settings()` 能读取到对应值。
- [ ] 日志输出格式符合预期，默认 INFO 级别。
- [ ] `.gitignore` 中排除了 `data/downloads/` 等临时目录。

## 5. 交付物

- 更新后的 `pyproject.toml` / `requirements*.txt`。
- `config.py` 配置结构与 `.env.example`。
- 基础日志初始化代码。
- 如果可能，提供 README 新增内容或 Phase 0 完成说明。

## 6. 注意事项

- 若团队成员使用不同的包管理工具，需在 README 中明确推荐方案或提供多种指引。
- `MINERU_TOKEN`、`LLM_API_KEY` 等敏感信息不得提交至版本控制。
- 上传目录如 `UPLOAD_TEMP_DIR` 建议设置到 `.gitignore`，避免大文件意外入库。
- 如需使用代理或自定义 CA 证书，可在配置中预留相关字段。
