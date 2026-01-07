"""外部AI服务通信的基础客户端，统一接口，包含错误处理、重试、连接池等。"""
import logging
import asyncio
from typing import Dict, Any, Optional
import httpx

logger = logging.getLogger(__name__)


class AIServiceError(Exception):
    """AI服务错误的基类"""
    pass


class ServiceTimeoutError(AIServiceError):
    """当服务请求超时时抛出"""
    def __init__(self, message: str = "服务请求超时"):
        self.message = message
        super().__init__(self.message)


class ServiceRateLimitError(AIServiceError):
    """当服务返回 429（请求过多）时抛出"""
    def __init__(self, message: str = "服务请求次数超限"):
        self.message = message
        super().__init__(self.message)


class ServiceError(AIServiceError):
    """当服务返回 5xx 错误时抛出"""
    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        self.message = message
        super().__init__(f"服务错误 {status_code}: {message}")


class ServiceClientError(AIServiceError):
    """当服务返回 4xx 错误时抛出"""
    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        self.message = message
        super().__init__(f"客户端错误 {status_code}: {message}")


class AIServiceClient:
    """
    用于外部AI服务通信的基类客户端。
    提供统一接口，具备自动重试、错误处理和连接池功能。
    """

    def __init__(
        self,
        base_url: str,
        api_key: str,
        timeout: float = 30.0,
        max_retries: int = 3
    ):
        """
        初始化 AI 服务客户端。

        参数:
            base_url: 服务的基本 URL
            api_key: API 密钥，用于身份验证
            timeout: 请求超时时间（默认：30.0秒）
            max_retries: 最大重试次数（默认：3次）
        """
        self.base_url = base_url.rstrip('/')
        self.api_key = api_key
        self.timeout = timeout
        self.max_retries = max_retries

        # 初始化 httpx 客户端，支持连接池
        self.client = httpx.AsyncClient(
            timeout=httpx.Timeout(timeout),
            limits=httpx.Limits(max_connections=100)
        )

    async def request(
        self,
        method: str,
        endpoint: str,
        **kwargs
    ) -> Dict[str, Any]:
        """
        向服务发起请求，自动重试并处理错误。

        参数:
            method: HTTP 请求方法（GET, POST 等）
            endpoint: API 端点（将被附加到 base_url 后）
            **kwargs: 传递给 httpx 请求的其他参数

        返回:
            JSON 响应，格式为字典

        异常:
            ServiceTimeoutError: 如果请求超时
            ServiceRateLimitError: 如果服务返回 429 错误
            ServiceError: 如果服务返回 5xx 错误
            ServiceClientError: 如果服务返回 4xx 错误
        """
        url = f"{self.base_url}/{endpoint.lstrip('/')}"

        # 确保存在请求头
        if 'headers' not in kwargs:
            kwargs['headers'] = {}

        # 如果提供了 API 密钥，加入请求头
        if self.api_key:
            kwargs['headers']['Authorization'] = f"Bearer {self.api_key}"

        last_exception = None

        # 实现重试逻辑，采用指数退避（Exponential Backoff）
        for attempt in range(self.max_retries):
            try:
                logger.debug(f"发送 {method} 请求到 {url} (尝试 {attempt + 1}/{self.max_retries})")

                response = await self.client.request(method, url, **kwargs)

                logger.debug(f"收到响应: {response.status_code}")

                # 处理不同的状态码
                if response.status_code in (200, 202):
                    # 200 OK: 请求成功
                    # 202 Accepted: 请求已接受，等待异步处理
                    return response.json()

                elif response.status_code == 429:
                    # 请求过多错误
                    if attempt < self.max_retries - 1:
                        wait_time = 2 ** attempt  # 指数退避：1秒，2秒，4秒
                        logger.warning(f"被限速。{wait_time}秒后重试...")
                        await asyncio.sleep(wait_time)
                        continue
                    else:
                        raise ServiceRateLimitError(f"超出请求次数限制，重试 {self.max_retries} 次后失败")

                elif 400 <= response.status_code < 500:
                    # 客户端错误
                    raise ServiceClientError(response.status_code, response.text)

                elif 500 <= response.status_code < 600:
                    # 服务器错误
                    if attempt < self.max_retries - 1:
                        wait_time = 2 ** attempt  # 指数退避：1秒，2秒，4秒
                        logger.warning(f"服务器错误 {response.status_code}。{wait_time}秒后重试...")
                        await asyncio.sleep(wait_time)
                        continue
                    else:
                        raise ServiceError(response.status_code, response.text)

                else:
                    # 未知的状态码
                    raise AIServiceError(f"意外的状态码: {response.status_code}")

            except httpx.TimeoutException as e:
                last_exception = e
                if attempt < self.max_retries - 1:
                    wait_time = 2 ** attempt  # 指数退避：1秒，2秒，4秒
                    logger.warning(f"超时错误。{wait_time}秒后重试...")
                    await asyncio.sleep(wait_time)
                else:
                    raise ServiceTimeoutError(f"请求超时，重试 {self.max_retries} 次后失败")

            except httpx.HTTPError as e:
                last_exception = e
                logger.error(f"HTTP 错误: {str(e)}")
                raise AIServiceError(f"HTTP 请求失败: {str(e)}")

        # 如果所有重试都失败，抛出最后的异常
        if last_exception:
            raise AIServiceError(f"所有重试失败。最后的错误: {str(last_exception)}")
        else:
            raise AIServiceError("所有重试失败")

    async def close(self):
        """关闭客户端并释放资源。"""
        logger.debug("关闭 AIServiceClient")
        await self.client.aclose()
