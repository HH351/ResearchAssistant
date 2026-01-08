import logging
import sys
sys.path.append('..')
from typing import Dict, Any
from services.ai_service_client import AIServiceClient, AIServiceError

logger = logging.getLogger(__name__)


class IdeaService(AIServiceClient):
    """
    通过外部 Idea API 提供研究创意生成服务。

    继承自 AIServiceClient，
    提供基于异步任务的创意生成，并支持多会话的细化。
    """

    def __init__(self, base_url: str, timeout: float = 30.0, max_retries: int = 3):
        """
        初始化 IdeaService。

        参数:
            base_url: 外部 Idea API 基础 URL
            timeout: 请求超时时间（单位：秒，默认值：30.0）
            max_retries: 最大重试次数（默认值：3）
        """
        super().__init__(base_url, api_key="", timeout=timeout, max_retries=max_retries)
        logger.info(f"IdeaService 初始化，base_url={base_url}")

    async def submit_task(self, task_config: Dict[str, Any]) -> str:
        """
        将创意生成任务提交给外部 Idea API。

        参数:
            task_config: 任务配置，包含以下内容：
                - task_description: 任务描述（论文标题）
                - domain: 研究领域（论文标题）
                - background: 背景知识（论文内容）
                - constraints: 可选的用户约束列表

        返回:
            Idea API 返回的任务 ID 字符串

        异常:
            AIServiceError: 如果提交失败
        """
        logger.info("将创意生成任务提交给 Idea API")
        logger.debug(f"任务配置: {task_config}")

        try:
            response = await self.request(
                method="POST",
                endpoint="/api/v1/ideas/generate",
                json={"task_config": task_config}
            )

            task_id = response.get("task_id")
            if not task_id:
                raise AIServiceError("Idea API 响应缺少 task_id")

            logger.info(f"任务提交成功: task_id={task_id}")
            return task_id

        except AIServiceError:
            raise
        except Exception as e:
            logger.error(f"任务提交失败: {str(e)}")
            raise AIServiceError(f"任务提交失败: {str(e)}")

    async def get_task_status(self, task_id: str) -> Dict[str, Any]:
        """
        从外部 Idea API 获取任务状态。

        参数:
            task_id: 从 submit_task 获取的任务 ID

        返回:
            任务状态，包含以下内容：
                - task_id: 任务 ID
                - status: 任务状态（pending, running, awaiting_feedback, completed, failed）
                - current_progress: 可选的当前进度信息
                - current_ideas: 可选的生成创意

        异常:
            AIServiceError: 如果状态查询失败
        """
        logger.debug(f"获取任务状态: task_id={task_id}")

        try:
            response = await self.request(
                method="GET",
                endpoint=f"/api/v1/tasks/{task_id}"
            )

            status = response.get("status")
            if not status:
                raise AIServiceError("Idea API 响应缺少 status")

            logger.debug(f"任务状态: {status}")
            return response

        except AIServiceError:
            raise
        except Exception as e:
            logger.error(f"获取任务状态失败: {str(e)}")
            raise AIServiceError(f"状态查询失败: {str(e)}")

    async def submit_feedback(self, task_id: str, feedback: Dict[str, str]) -> Dict[str, Any]:
        """
        提交用户反馈以继续任务处理。

        参数:
            task_id: 任务 ID
            feedback: 包含以下内容的反馈对象：
                - content: 用户反馈内容

        返回:
            反馈提交响应，包含以下内容：
                - task_id: 任务 ID
                - message: 成功信息
                - status_url: 状态查询的 URL

        异常:
            AIServiceError: 如果反馈提交失败
        """
        logger.info(f"提交任务反馈: task_id={task_id}")
        logger.debug(f"反馈内容: {feedback}")

        try:
            response = await self.request(
                method="POST",
                endpoint=f"/api/v1/tasks/{task_id}/feedback",
                json={
                    "task_id": task_id,
                    "feedback": feedback
                }
            )

            logger.info(f"任务反馈成功提交，task_id={task_id}")
            return response

        except AIServiceError:
            raise
        except Exception as e:
            logger.error(f"提交反馈失败: {str(e)}")
            raise AIServiceError(f"反馈提交失败: {str(e)}")
