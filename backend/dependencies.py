"""
Dependency injection functions for FastAPI.
Provides cached instances of service clients.
"""

from functools import lru_cache
import sys
sys.path.append('..')
from config import settings
from services.ai_service_client import AIServiceClient
from services.search_service import SearchService
from services.mind_service import MindService
from services.idea_service import IdeaService


@lru_cache()
def get_search_service() -> SearchService:
    """
    Get cached SearchService instance.

    Returns:
        SearchService configured for Semantic Scholar API
    """
    base_url = "https://api.semanticscholar.org/graph/v1"
    api_key = settings.SEMANTIC_SCHOLAR_API_KEY

    client = AIServiceClient(
        base_url=base_url,
        api_key=api_key,
        timeout=30.0,
        max_retries=3
    )

    return SearchService(client)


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
        IdeaService for research idea generation
    """
    return IdeaService()
