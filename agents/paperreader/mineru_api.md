为了帮助你更好地理解和使用文档内容，我已经将你提供的文档解析成了清晰的 Markdown 格式，并根据主题重新组织了结构。

-----

# 文档解析

本文档介绍了如何通过 API 调用，实现单个文件或批量文件的解析任务。

## 单个文件解析

### 创建解析任务

这是一个通过 URL 创建解析任务的接口。

#### 接口说明

  - **URL:** `https://mineru.net/api/v4/extract/task`
  - **方法:** `POST`
  - **限制:**
      - 单个文件大小不超过 **200MB**，页数不超过 **600页**。
      - 每个账号每天有 **2000页** 的最高优先级解析额度。
      - 不支持直接上传文件。
  - **Header:** 必须包含 `Authorization: Bearer <Token>`。

#### Python 请求示例

```python
import requests

token = "官网申请的api token"
url = "https://mineru.net/api/v4/extract/task"
header = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {token}"
}
data = {
    "url": "https://cdn-mineru.openxlab.org.cn/demo/example.pdf",
    "is_ocr": True,
    "enable_formula": False,
}

res = requests.post(url, headers=header, json=data)
print(res.status_code)
print(res.json())
print(res.json()["data"])
```

#### CURL 请求示例

```bash
curl --location --request POST 'https://mineru.net/api/v4/extract/task' \
--header 'Authorization: Bearer ***' \
--header 'Content-Type: application/json' \
--header 'Accept: */*' \
--data-raw '{
    "url": "https://cdn-mineru.openxlab.org.cn/demo/example.pdf",
    "is_ocr": true,
    "enable_formula": false
}'
```

#### 请求体参数说明

| 参数 | 类型 | 是否必选 | 示例 | 描述 |
| :--- | :--- | :--- | :--- | :--- |
| **url** | `string` | 是 | `https://static.openxlab.org.cn/opendatalab/pdf/demo.pdf` | 文件 URL，支持多种格式。 |
| **is\_ocr** | `bool` | 否 | `false` | 是否启用 OCR 功能，默认 `false`。 |
| **enable\_formula** | `bool` | 否 | `true` | 是否开启公式识别，默认 `true`。 |
| **enable\_table** | `bool` | 否 | `true` | 是否开启表格识别，默认 `true`。 |
| **language** | `string` | 否 | `ch` | 指定文档语言，默认 `ch`。 |
| **data\_id** | `string` | 否 | `abc` | 您的业务数据 ID，用于唯一标识解析对象。 |
| **callback** | `string` | 否 | `http://127.0.0.1/callback` | 解析结果回调通知 URL。如果为空，需定时轮询。 |
| **seed** | `string` | 否 | `abc` | 随机字符串，用于回调通知请求的签名校验。当使用 `callback` 时必须提供。 |
| **extra\_formats**| `[string]`| 否 | `["docx","html"]`| 额外导出格式，支持 `docx`, `html`, `latex`。`markdown` 和 `json` 为默认格式。 |
| **page\_ranges**| `string`| 否 | `1-600` | 指定页码范围，例如 `"2,4-6"`。 |
| **model\_version**| `string`| 否 | `vlm` | 模型版本，可选 `pipeline` 或 `vlm`，默认 `pipeline`。|

#### 请求体示例

```json
{
  "url": "https://static.openxlab.org.cn/opendatalab/pdf/demo.pdf",
  "is_ocr": true,
  "data_id": "abcd"
}
```

#### 响应参数说明

| 参数 | 类型 | 示例 | 描述 |
| :--- | :--- | :--- | :--- |
| **code** | `int` | `0` | 接口状态码，`0` 表示成功。 |
| **msg** | `string` | `ok` | 接口处理信息。 |
| **trace\_id** | `string` | `c876cd60b202f2396de1f9e39a1b0172` | 请求 ID。 |
| **data.task\_id** | `string` | `a90e6ab6-44f3-4554-b459-b62fe4c6b436` | 提取任务 ID，可用于查询结果。|

#### 响应示例

```json
{
  "code": 0,
  "data": {
    "task_id": "a90e6ab6-44f3-4554-b459-b62fe4c6b436"
  },
  "msg": "ok",
  "trace_id": "c876cd60b202f2396de1f9e39a1b0172"
}
```

-----

### 获取任务结果

通过 `task_id` 查询任务进度和结果。

#### 接口说明

  - **URL:** `https://mineru.net/api/v4/extract/task/{task_id}`
  - **方法:** `GET`
  - **Header:** 必须包含 `Authorization: Bearer <Token>`。

#### Python 请求示例

```python
import requests

token = "官网申请的api token"
url = f"https://mineru.net/api/v4/extract/task/{task_id}"
header = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {token}"
}

res = requests.get(url, headers=header)
print(res.status_code)
print(res.json())
print(res.json()["data"])
```

#### CURL 请求示例

```bash
curl --location --request GET 'https://mineru.net/api/v4/extract/task/{task_id}' \
--header 'Authorization: Bearer *****' \
--header 'Accept: */*'
```

#### 响应参数说明

| 参数 | 类型 | 示例 | 描述 |
| :--- | :--- | :--- | :--- |
| **code** | `int` | `0` | 接口状态码，`0` 表示成功。 |
| **msg** | `string` | `ok` | 接口处理信息。 |
| **trace\_id** | `string` | `c876cd60b202f2396de1f9e39a1b0172` | 请求 ID。 |
| **data.task\_id** | `string` | `abc` | 任务 ID。 |
| **data.data\_id** | `string` | `abc` | 对应的业务数据 ID。 |
| **data.state** | `string` | `done` | 任务处理状态，包括 `done`、`pending`、`running`、`failed`、`converting`。 |
| **data.full\_zip\_url** | `string` | `https://cdn-mineru.openxlab.org.cn/pdf/018e53ad-d4f1-475d-b380-36bf24db9914.zip` | 解析结果压缩包的 URL。 |
| **data.err\_msg** | `string` | `文件格式不支持` | 解析失败原因，仅在 `state=failed` 时有效。 |
| **data.extract\_progress.extracted\_pages**| `int`| `1` | 已解析页数，仅在 `state=running` 时有效。|
| **data.extract\_progress.start\_time**| `string`| `2025-01-20 11:43:20`| 解析开始时间，仅在 `state=running` 时有效。|
| **data.extract\_progress.total\_pages**| `int`| `2` | 文档总页数，仅在 `state=running` 时有效。|

#### 响应示例

**任务进行中：**

```json
{
  "code": 0,
  "data": {
    "task_id": "47726b6e-46ca-4bb9-******",
    "state": "running",
    "err_msg": "",
    "extract_progress": {
      "extracted_pages": 1,
      "total_pages": 2,
      "start_time": "2025-01-20 11:43:20"
    }
  },
  "msg": "ok",
  "trace_id": "c876cd60b202f2396de1f9e39a1b0172"
}
```

**任务完成：**

```json
{
  "code": 0,
  "data": {
    "task_id": "47726b6e-46ca-4bb9-******",
    "state": "done",
    "full_zip_url": "https://cdn-mineru.openxlab.org.cn/pdf/018e53ad-d4f1-475d-b380-36bf24db9914.zip",
    "err_msg": ""
  },
  "msg": "ok",
"trace_id": "c876cd60b202f2396de1f9e39a1b0172"
}
```

> 📌 **网络 / TLS 提示**
>
> - CDN 要求 TLS≥1.2。大多数环境无需额外设置；若遇持续的 `SSLEOFError`，可尝试：
>   ```bash
>   export MINERU_TLS_FORCE_V12=1          # 可选
>   export MINERU_TLS_CIPHERS="DEFAULT:@SECLEVEL=1"
>   ```
> - 当 `requests` 多次失败时，客户端会自动回退到 `curl`。请确保系统安装了 `curl`；仍失败时，可手动执行 `curl -k --tlsv1.2 <full_zip_url>` 验证网络连通性。

-----

## 批量文件解析

### 文件批量上传解析

适用于本地文件上传，先申请上传链接，再上传文件。

#### 接口说明

  - **URL:** `https://mineru.net/api/v4/file-urls/batch`
  - **方法:** `POST`
  - **限制:**
      - 上传链接有效期为 **24小时**。
      - 无需设置 `Content-Type` 请求头。
      - 上传完成后，系统会自动提交解析任务。
      - 单次最多申请 **200个** 链接。
  - **Header:** 必须包含 `Authorization: Bearer <Token>`。

#### Python 请求示例

```python
import requests

token = "官网申请的api token"
url = "https://mineru.net/api/v4/file-urls/batch"
header = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {token}"
}
data = {
    "enable_formula": True,
    "language": "ch",
    "enable_table": True,
    "files": [
        {"name":"demo.pdf", "is_ocr": True, "data_id": "abcd"}
    ]
}
file_path = ["demo.pdf"]
try:
    response = requests.post(url, headers=header, json=data)
    if response.status_code == 200:
        result = response.json()
        print('response success. result:{}'.format(result))
        if result["code"] == 0:
            batch_id = result["data"]["batch_id"]
            urls = result["data"]["file_urls"]
            print('batch_id:{},urls:{}'.format(batch_id, urls))
            for i in range(0, len(urls)):
                with open(file_path[i], 'rb') as f:
                    res_upload = requests.put(urls[i], data=f)
                    if res_upload.status_code == 200:
                        print(f"{urls[i]} upload success")
                    else:
                        print(f"{urls[i]} upload failed")
        else:
            print('apply upload url failed,reason:{}'.format(result.msg))
    else:
        print('response not success. status:{} ,result:{}'.format(response.status_code, response))
except Exception as err:
    print(err)
```

#### CURL 请求示例

**申请上传链接：**

```bash
curl --location --request POST 'https://mineru.net/api/v4/file-urls/batch' \
--header 'Authorization: Bearer ***' \
--header 'Content-Type: application/json' \
--header 'Accept: */*' \
--data-raw '{
    "enable_formula": true,
    "language": "ch",
    "enable_table": true,
    "files": [
        {"name":"demo.pdf", "is_ocr": true, "data_id": "abcd"}
    ]
}'
```

**文件上传：**

```bash
curl -X PUT -T /path/to/your/file.pdf 'https://****'
```

#### 请求体参数说明

| 参数 | 类型 | 是否必选 | 示例 | 描述 |
| :--- | :--- | :--- | :--- | :--- |
| **enable\_formula** | `bool` | 否 | `true` | 是否开启公式识别，默认 `true`。 |
| **enable\_table** | `bool` | 否 | `true` | 是否开启表格识别，默认 `true`。 |
| **language** | `string` | 否 | `ch` | 指定文档语言，默认 `ch`。 |
| **file.name** | `string` | 是 | `demo.pdf` | 文件名，支持多种格式。 |
| **file.is\_ocr** | `bool` | 否 | `true` | 是否启动 OCR 功能，默认 `false`。 |
| **file.data\_id** | `string` | 否 | `abc` | 您的业务数据 ID。 |
| **file.page\_ranges**| `string`| 否 | `1-600` | 指定页码范围，例如 `"2,4-6"`。 |
| **callback** | `string` | 否 | `http://127.0.0.1/callback` | 解析结果回调通知 URL。 |
| **seed** | `string` | 否 | `abc` | 随机字符串，用于回调通知请求的签名校验。当使用 `callback` 时必须提供。 |
| **extra\_formats**| `[string]`| 否 | `["docx","html"]`| 额外导出格式，支持 `docx`, `html`, `latex`。 |
| **model\_version**| `string`| 否 | `vlm` | 模型版本，可选 `pipeline` 或 `vlm`，默认 `pipeline`。|

#### 请求体示例

```json
{
  "enable_formula": true,
  "language": "ch",
  "enable_table": true,
  "files": [{ "name": "demo.pdf", "is_ocr": true, "data_id": "abcd" }]
}
```

#### 响应参数说明

| 参数 | 类型 | 示例 | 描述 |
| :--- | :--- | :--- | :--- |
| **code** | `int` | `0` | 接口状态码，`0` 表示成功。 |
| **msg** | `string` | `ok` | 接口处理信息。 |
| **trace\_id** | `string` | `c876cd60b202f2396de1f9e39a1b0172` | 请求 ID。 |
| **data.batch\_id** | `string` | `2bb2f0ec-a336-4a0a-b61a-****` | 批量提取任务 ID，可用于批量查询结果。|
| **data.files** | `[string]`| `["https://mineru.oss-cn-shanghai.aliyuncs.com/api-upload/***"]` | 文件上传链接。|

#### 响应示例

```json
{
  "code": 0,
  "data": {
    "batch_id": "2bb2f0ec-a336-4a0a-b61a-241afaf9cc87",
    "file_urls": [
        "https://***"
    ]
  },
  "msg": "ok",
  "trace_id": "c876cd60b202f2396de1f9e39a1b0172"
}
```

-----

### URL 批量上传解析

适用于通过 URL 批量创建解析任务。

#### 接口说明

  - **URL:** `https://mineru.net/api/v4/extract/task/batch`
  - **方法:** `POST`
  - **限制:**
      - 单次最多提交 **200个** 文件。
      - 文件大小不超过 **200MB**，页数不超过 **600页**。
  - **Header:** 必须包含 `Authorization: Bearer <Token>`。

#### Python 请求示例

```python
import requests

token = "官网申请的api token"
url = "https://mineru.net/api/v4/extract/task/batch"
header = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {token}"
}
data = {
    "enable_formula": True,
    "language": "ch",
    "enable_table": True,
    "files": [
        {"url":"https://cdn-mineru.openxlab.org.cn/demo/example.pdf", "is_ocr": True, "data_id": "abcd"}
    ]
}
try:
    response = requests.post(url, headers=header, json=data)
    if response.status_code == 200:
        result = response.json()
        print('response success. result:{}'.format(result))
        if result["code"] == 0:
            batch_id = result["data"]["batch_id"]
            print('batch_id:{}'.format(batch_id))
        else:
            print('submit task failed,reason:{}'.format(result.msg))
    else:
        print('response not success. status:{} ,result:{}'.format(response.status_code, response))
except Exception as err:
    print(err)
```

#### CURL 请求示例

```bash
curl --location --request POST 'https://mineru.net/api/v4/extract/task/batch' \
--header 'Authorization: Bearer ***' \
--header 'Content-Type: application/json' \
--header 'Accept: */*' \
--data-raw '{
    "enable_formula": true,
    "language": "ch",
    "enable_table": true,
    "files": [
        {"url":"https://cdn-mineru.openxlab.org.cn/demo/example.pdf", "is_ocr": true, "data_id": "abcd"}
    ]
}'
```

#### 请求体参数说明

与文件批量上传解析的参数大致相同，但这里使用 `file.url` 而非 `file.name`。

#### 请求体示例

```json
{
    "enable_formula": true,
    "language": "ch",
    "enable_table": true,
    "files": [
        {"url":"https://cdn-mineru.openxlab.org.cn/demo/example.pdf", "is_ocr": true, "data_id": "abcd"}
    ]
}
```

#### 响应参数说明

| 参数 | 类型 | 示例 | 描述 |
| :--- | :--- | :--- | :--- |
| **code** | `int` | `0` | 接口状态码，`0` 表示成功。 |
| **msg** | `string` | `ok` | 接口处理信息。 |
| **trace\_id** | `string` | `c876cd60b202f2396de1f9e39a1b0172` | 请求 ID。 |
| **data.batch\_id** | `string` | `2bb2f0ec-a336-4a0a-b61a-****` | 批量提取任务 ID，可用于批量查询结果。|

#### 响应示例

```json
{
  "code": 0,
  "data": {
    "batch_id": "2bb2f0ec-a336-4a0a-b61a-241afaf9cc87"
  },
  "msg": "ok",
  "trace_id": "c876cd60b202f2396de1f9e39a1b0172"
}
```

-----

### 批量获取任务结果

通过 `batch_id` 批量查询任务进度和结果。

#### 接口说明

  - **URL:** `https://mineru.net/api/v4/extract-results/batch/{batch_id}`
  - **方法:** `GET`
  - **Header:** 必须包含 `Authorization: Bearer <Token>`。

#### Python 请求示例

```python
import requests

token = "官网申请的api token"
url = f"https://mineru.net/api/v4/extract-results/batch/{batch_id}"
header = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {token}"
}

res = requests.get(url, headers=header)
print(res.status_code)
print(res.json())
print(res.json()["data"])
```

#### CURL 请求示例

```bash
curl --location --request GET 'https://mineru.net/api/v4/extract-results/batch/{batch_id}' \
--header 'Authorization: Bearer *****' \
--header 'Accept: */*'
```

#### 响应参数说明

| 参数 | 类型 | 示例 | 描述 |
| :--- | :--- | :--- | :--- |
| **code** | `int` | `0` | 接口状态码，`0` 表示成功。 |
| **msg** | `string` | `ok` | 接口处理信息。 |
| **trace\_id** | `string` | `c876cd60b202f2396de1f9e39a1b0172` | 请求 ID。 |
| **data.batch\_id** | `string` | `2bb2f0ec-a336-4a0a-b61a-241afaf9cc87`| 批量任务 ID。|
| **data.extract\_result.file\_name** | `string`| `demo.pdf` | 文件名。|
| **data.extract\_result.state** | `string`| `done` | 任务处理状态，包括 `done`、`waiting-file`、`pending`、`running`、`failed`、`converting`。|
| **data.extract\_result.full\_zip\_url**| `string`| `https://cdn-mineru.openxlab.org.cn/pdf/018e53ad-d4f1-475d-b380-36bf24db9914.zip` | 解析结果压缩包的 URL。|
| **data.extract\_result.err\_msg**| `string`| `文件格式不支持` | 解析失败原因，仅在 `state=failed` 时有效。|
| **data.extract\_result.data\_id**| `string`| `abc` | 对应的业务数据 ID。|
| **data.extract\_result.extract\_progress** | | | 提取进度信息，仅在 `state=running` 时有效。|

#### 响应示例

```json
{
  "code": 0,
  "data": {
    "batch_id": "2bb2f0ec-a336-4a0a-b61a-241afaf9cc87",
    "extract_result": [
      {
        "file_name": "example.pdf",
        "state": "done",
        "err_msg": "",
        "full_zip_url": "https://cdn-mineru.openxlab.org.cn/pdf/018e53ad-d4f1-475d-b380-36bf24db9914.zip"
      },
      {
        "file_name":"demo.pdf",
        "state": "running",
        "err_msg": "",
        "extract_progress": {
          "extracted_pages": 1,
          "total_pages": 2,
          "start_time": "2025-01-20 11:43:20"
        }
      }
    ]
  },
  "msg": "ok",
  "trace_id": "c876cd60b202f2396de1f9e39a1b0172"
}
```

-----

## 常见错误码

| 错误码 | 说明 | 解决建议 |
| :--- | :--- | :--- |
| **A0202** | Token 错误 | 检查 Token 是否正确，并确认包含 `Bearer` 前缀。 |
| **A0211** | Token 过期 | 更换新的 Token。 |
| **-500** | 传参错误 | 确保参数类型和 `Content-Type` 正确。 |
| **-10001**| 服务异常 | 请稍后再试。 |
| **-10002**| 请求参数错误 | 检查请求参数格式。 |
| **-60001**| 生成上传 URL 失败 | 请稍后再试。 |
| **-60002**| 获取匹配的文件格式失败| 检查文件名及链接是否包含正确后缀名，并确认文件类型。|
| **-60003**| 文件读取失败 | 检查文件是否损坏并重新上传。|
| **-60004**| 空文件 | 上传有效文件。|
| **-60005**| 文件大小超出限制 | 文件最大支持 200MB。|
| **-60006**| 文件页数超过限制 | 请拆分文件后重试。|
| **-60007**| 模型服务暂时不可用 | 请稍后重试或联系技术支持。|
| **-60008**| 文件读取超时 | 检查 URL 可访问性。|
| **-60009**| 任务提交队列已满 | 请稍后再试。|
| **-60010**| 解析失败 | 请稍后再试。|
| **-60011**| 获取有效文件失败 | 确保文件已上传。|
| **-60012**| 找不到任务 | 确保 `task_id` 有效且未被删除。|
| **-60013**| 没有权限访问该任务| 只能访问自己提交的任务。|
| **-60014**| 删除运行中的任务| 运行中的任务暂不支持删除。|
| **-60015**| 文件转换失败 | 可手动将文件转为 PDF 后再上传。|
| **-60016**| 文件转换失败 | 可以尝试其他格式导出或重试。|
