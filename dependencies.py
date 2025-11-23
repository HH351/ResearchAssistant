"""
Dependency injection functions for FastAPI.
Provides cached instances of service clients.
"""

from functools import lru_cache
import sys
sys.path.append('..')
from config import settings
from services.ai_service_client import AIServiceClient
from services.mind_service import MindService
from services.idea_service import IdeaService
from services.search_service import SearchService


@lru_cache()
def get_mind_service() -> MindService:
    """
    Get cached MindService instance.

    Returns:
        MindService configured for Mind API integration
    """
    client = AIServiceClient(
        base_url=f"http://{settings.MIND_API_HOST}:{settings.MIND_API_PORT}",
        api_key="",  # Mind API does not require authentication
        timeout=settings.MIND_API_TIMEOUT,
        max_retries=settings.MIND_API_MAX_RETRIES
    )

    return MindService(client)


@lru_cache()
def get_idea_service() -> IdeaService:
    """
    Get cached IdeaService instance.

    Returns:
        IdeaService configured for Idea API integration
    """
    base_url = f"http://{settings.IDEA_API_HOST}:{settings.IDEA_API_PORT}"
    return IdeaService(
        base_url=base_url,
        timeout=30.0,
        max_retries=3
    )


@lru_cache()
def get_search_service() -> SearchService:
    """
    Get cached SearchService instance.

    Returns:
        SearchService configured for search agent API
    """
    base_url = f"http://{settings.SEARCH_API_HOST}:{settings.SEARCH_API_PORT}"

    return SearchService(
        base_url=base_url,
        timeout=120.0  # Search operations may take longer
    )


