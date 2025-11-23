# Phase 1：MinerU API 封装实施指南

## 1. 目标

- 完成与 MinerU 提取服务的接口对接，包括任务创建、轮询、结果下载。
- 实现统一的错误处理与重试策略，确保后续阶段可直接调用。
- 通过单元测试验证 API 封装的正确性。

## 2. 前置条件

- Phase 0 已完成（环境、配置、日志）。
- `MINERU_TOKEN` 已配置在环境变量或 `.env` 中。
- 熟悉 `mineru_api.md` 文档提供的接口规范。

## 3. 核心设计

### 3.1 模块结构
- `services/mineru.py` 内部建议实现 `MinerUClient` 类，封装以下职责：
  - 认证头注入：`{"Authorization": f"Bearer {token}"}`。
  - 基础 HTTP 调用，可使用 `httpx`（推荐异步）或 `requests`（同步）。
  - 针对 URL 与本地文件两类输入提供统一的提取接口。
  - 错误码映射与重试策略。
  - 下载 ZIP 并解压的辅助方法。

### 3.2 主要接口

**URL 解析流程**
1. `create_extract_task(payload: dict) -> str`
   - 请求 `POST https://mineru.net/api/v4/extract/task`。
   - 需要对 payload 进行校验（例如 `url` 必填、布尔参数等）。
   - 返回 `task_id`。

2. `get_task(task_id: str) -> dict`
   - 请求 `GET https://mineru.net/api/v4/extract/task/{task_id}`。
   - 返回完整响应，包含 `state`、`extract_result`（若已完成）。
   - 对 `code != 0` 的情况解析并抛出自定义异常。

3. `poll_task(task_id: str, *, timeout: int, interval: int) -> dict`
   - 在 `timeout` 时间内循环调用 `get_task`。
   - 间隔使用指数退避：`interval`, `interval * 1.5`, … 直至上限（不超过 30s）。
   - 若状态为 `failed`，捕获 `err_msg` 并返回/抛出。

**本地文件上传流程**
4. `apply_upload_urls(files: list[UploadRequest]) -> UploadPlan`
   - 请求 `POST https://mineru.net/api/v4/file-urls/batch`。
   - 返回 `UploadPlan(batch_id, file_urls)`，每个 `file_url` 为一次性预签名 URL。

5. `upload_file(presigned_url: str, file_path: Path) -> None`
   - 使用 `PUT` 将本地文件上传到 MinerU 指定的对象存储。
   - 需处理网络/重试，并校验返回码。

6. `poll_batch(batch_id: str, *, timeout: int, interval: int) -> dict`
   - 请求 `GET https://mineru.net/api/v4/extract-results/batch/{batch_id}`。
   - 循环至全部文件 `state` 为 `done/failed`。
   - 返回的 `extract_result` 列表与单文件任务结构一致，可直接复用下载逻辑。

**通用辅助**
7. `download_extract_zip(zip_url: str, *, target_dir: Path) -> Path`
   - 下载 ZIP 文件到临时目录，解压后返回 JSON/Markdown 所在路径。
   - 处理网络错误与文件损坏，必要时重试。

8. `get_extract_json(task_info: dict) -> dict`
   - 根据 `extract_result.full_zip_url` 下载并解析 JSON。
   - 选择内部主要文件（如 `json/layout.json`），返回 Python dict。

### 3.3 错误处理策略
- 定义自定义异常：
  - `MinerUAuthError` → 认证失败（`A0202`, `A0211`）。
  - `MinerUQuotaError` → 限额超出（`-60005`, `-60006` 等）。
  - `MinerUServiceError` → 其它服务端错误。
- 在日志中记录 `trace_id`、`task_id`，方便排查。
- 对 `-60009`（队列已满）等可重试错误，按设定重试次数。

## 4. 实施步骤

1. 在 `services/mineru.py` 编写 `MinerUClient` 类，构造函数注入配置（token、超时、下载目录、文件上传临时目录）。
2. 实现 URL 解析接口：`create_extract_task`、`poll_task` 等。
3. 实现文件上传接口：`apply_upload_urls`、`upload_file`、`poll_batch`，并支持多文件批量上传。
4. 提供统一入口方法（例如 `fetch_result(pdf_source: str, options: MinerUOptions)`），根据输入自动选择 URL/上传流程，并返回 `task_id` / `batch_id` 与结果元数据。
5. 处理下载 ZIP：可借助 `zipfile` 模块，解压到临时目录（使用 `tempfile` 或配置目录）。
6. 对 JSON 解析进行健壮性处理（检查文件存在、编码等）。
7. 编写辅助函数 `sanitize_payload`，确保布尔值、枚举值符合要求。

## 5. 验证清单

- [ ] `pytest tests/test_services.py::TestMinerUClient` 通过（使用 `responses`/`requests-mock` 等模拟 URL 与上传流程）。
- [ ] 人工检查日志：提交/轮询/上传/下载各环节均打印关键信息。
- [ ] 对常见错误码能正确抛出自定义异常并附带错误信息。
- [ ] 下载的 ZIP 文件在解析后能得到预期 JSON 文件。
- [ ] 本地文件上传后生成的 `batch_id` 能成功轮询并获取结果。
- [ ] 所有临时文件在任务结束后正确清理或存放于配置目录。

## 6. 交付物

- 完整的 `services/mineru.py` 实现。
- 对应的测试文件 `tests/test_services.py`。
- 如有必要，更新 `doc/pdf_to_mindmap_plan.md` 中的接口引用（或添加 FAQ）。

## 7. 注意事项

- 轮询间隔与超时时间应可配置，以便在不同运行环境下调整。
- 下载大文件时需关注磁盘占用，可在配置中增加最大缓存大小。
- 如后续支持批量接口，建议提前预留方法签名或独立类，避免大规模重构。
- 上传接口返回的预签名 URL 有效期 24 小时；上传成功后系统会自动排队解析，但仍需使用 `batch_id` 轮询状态并下载结果。
