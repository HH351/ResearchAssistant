import logging
import sys
sys.path.append('..')
from typing import Dict, Any, Union
from pathlib import Path

logger = logging.getLogger(__name__)


class MindService:
    """
    用于 Mind API 集成的适配器。

    提供通过外部 Mind API 提交 PDF 文件以生成思维导图的功能。
    Mind API 使用异步处理 - 必须使用返回的 task_id 来轮询结果。
    """

    def __init__(self, client):
        """
        初始化 MindService。

        参数:
            client: 配置好的 AIServiceClient 实例，用于 Mind API
        """
        self.client = client
        logger.debug("MindService 初始化完成")

    async def upload_pdf_file(
        self,
        file_path: Union[str, Path]
    ) -> Dict[str, Any]:
        """
        将本地 PDF 文件上传到 Mind API 进行思维导图生成。

        这使用了 multipart/form-data，相当于：
        curl -X POST -F "file=@/path/to/paper.pdf" http://mind-api:8000/api/v1/mindmap/upload

        参数:
            file_path: PDF 文件的路径

        返回:
            任务信息，包含 task_id：
            {
                "task_id": "550e8400-e29b-41d4-a716-446655440000",
                "status": "pending",
                "message": "文件上传成功"
            }
        """
        file_path = Path(file_path)
        logger.debug(f"上传 PDF 文件: {file_path}")

        if not file_path.exists():
            raise FileNotFoundError(f"未找到 PDF 文件: {file_path}")

        # 使用 multipart/form-data 通过 httpx 进行文件上传
        # 'files' 参数创建一个 multipart/form-data 请求
        # 这相当于 curl -F "file=@..."
        files = {
            'file': open(file_path, 'rb')  # 简单表单：字段名为 'file'
        }

        try:
            return await self.client.request(
                method="POST",
                endpoint="/api/v1/mindmap/upload",
                files=files
            )
        finally:
            # 关闭文件句柄
            files['file'].close()


    async def submit_pdf_url(self, pdf_url: str) -> Dict[str, Any]:
        """
        提交 PDF URL 给 Mind API 进行思维导图生成。

        参数:
            pdf_url: PDF 文件的 URL

        返回:
            任务信息，包含 task_id：
            {
                "task_id": "550e8400-e29b-41d4-a716-446655440000",
                "status": "pending",
                "message": "URL 提交成功"
            }
        """
        logger.debug(f"提交 PDF URL: {pdf_url}")

        payload = {
            "url": pdf_url
        }

        return await self.client.request(
            method="POST",
            endpoint="/api/v1/mindmap/url",
            json=payload
        )

    async def get_task_status(
        self,
        task_id: str,
        detail: bool = False
    ) -> Dict[str, Any]:
        """
        获取 Mind API 任务状态。

        参数:
            task_id: Mind API 任务 ID
            detail: 如果为 True，则请求返回详细信息，包括 mindmap_json、source_map 等。

        返回:
            任务状态和结果（如果已完成）
        """
        logger.debug(f"获取任务状态: {task_id}, detail={detail}")

        params = {}
        if detail:
            params['detail'] = 'full'

        return await self.client.request(
            method="GET",
            endpoint=f"/api/v1/tasks/{task_id}",
            params=params
        )

    async def wait_for_completion(
        self,
        task_id: str,
        poll_interval: float = 2.0,
        timeout: float = 300.0
    ) -> Dict[str, Any]:
        """
        轮询任务状态直到完成或超时。

        参数:
            task_id: Mind API 任务 ID
            poll_interval: 每次轮询的时间间隔（秒）
            timeout: 最大等待时间（秒）

        返回:
            最终任务状态和结果（当状态为 'completed' 时）

        异常:
            TimeoutError: 如果任务在超时内未完成
            Exception: 如果任务失败
        """
        import asyncio

        logger.debug(f"等待任务完成: {task_id}")

        elapsed = 0.0
        while elapsed < timeout:
            status = await self.get_task_status(task_id)

            if status.get("status") == "completed":
                # 获取详细结果
                return await self.get_task_status(task_id, detail=True)
            elif status.get("status") == "failed":
                raise Exception(f"任务失败: {status.get('message', '未知错误')}")

            await asyncio.sleep(poll_interval)
            elapsed += poll_interval

        raise TimeoutError(f"任务未在 {timeout} 秒内完成")

    def transform_mindmap_response(self, api_response: Dict[str, Any]) -> Dict[str, Any]:
        """
        将 Mind API 响应格式转换为内部格式。

        Mind API 返回：
        - mindmap_json: 带有嵌套节点的树形结构
        - source_map: 标记源的文本/边界框信息的映射

        内部格式期望：
        - nodeData: 扁平化的节点数据，包含节点元数据
        - summaries: 摘要节点（如果有）
        - arrows: 箭头连接（如果有）

        参数:
            api_response: 来自 Mind API 的完整响应（包含 detail=True）

        返回:
            转换后的内部格式响应

        示例:
            {
                "nodeData": {
                    "label": "Root",
                    "children": [
                        {
                            "label": "Section 1",
                            "sourceId": ["P1.B1"],
                            "bbox": {"1": [[50, 60, 540, 140]]},
                            "pages": [1],
                            "children: [...]
                        }
                    ]
                },
                "summaries": [...],
                "arrows": [...],
                "figures": [...]
            }
        """
        mindmap_json = api_response.get("mindmap_json", {})
        figures = api_response.get("figures", [])

        # Mind API 已经返回了嵌套结构 - 只需包装它
        return {
            "nodeData": mindmap_json,
            "summaries": [],  # 当前 Mind API 没有返回摘要
            "arrows": [],     # 当前 Mind API 没有返回箭头
            "figures": figures  # 从 MinerU 提取的图形元数据
        }
