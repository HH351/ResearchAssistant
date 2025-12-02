"""
Search Service for paper search operations.
Provides unified interface for searching papers via external search agent.
"""

import logging
import asyncio
import httpx
from typing import List, Dict, Any
from schemas import PaperSearchResult, TaskStatus

logger = logging.getLogger(__name__)


class SearchService:
    """Unified service for search agent operations"""

    def __init__(self, base_url: str, timeout: float = 120.0):
        """
        Initialize SearchService.

        Args:
            base_url: Base URL of search agent service (e.g., http://localhost:8066)
            timeout: Request timeout in seconds (default: 120.0)
        """
        self.base_url = base_url.rstrip('/')
        self.timeout = timeout
        logger.info(f"SearchService initialized with base_url={base_url}, timeout={timeout}s")

    # ============ Public API ============

    async def search_papers(
        self,
        query: str,
        limit: int = 10
    ) -> List[PaperSearchResult]:
        """
        Search for academic papers using the search agent.

        Args:
            query: User search query (natural language or structured)
            limit: Maximum number of results to return

        Returns:
            List of PaperSearchResult with enriched metadata

        Raises:
            Exception: If search task fails or service unavailable
        """
        try:
            logger.info(f"Starting paper search: query='{query[:50]}...', limit={limit}")

            # Step 1: Create search task
            task_id = await self._create_search_task(query, limit)
            logger.debug(f"Search task created: task_id={task_id}")

            # Step 2: Wait for completion with adaptive polling
            result_data = await self._wait_for_completion(task_id)
            logger.info(f"Search completed: task_id={task_id}")

            # Step 3: Extract and map results
            results = result_data.get("results", {})
            papers_data = results.get("results", [])

            if not papers_data:
                logger.warning(f"No papers found for query: '{query}'")
                return []

            # Step 4: Map to PaperSearchResult schema
            papers = [
                self._map_paper_to_result(paper_data)
                for paper_data in papers_data
            ]

            logger.info(f"Successfully mapped {len(papers)} papers from search agent")
            return papers

        except Exception as e:
            logger.error(f"Search failed for query '{query}': {e}")
            raise

    async def create_task_async(self, query: str, limit: int = 10) -> str:
        """
        Create a search task asynchronously without waiting for completion.

        Args:
            query: User search query (natural language or structured)
            limit: Maximum number of results to return

        Returns:
            task_id: UUID of the created search task

        Raises:
            Exception: If task creation fails
        """
        try:
            logger.info(f"Creating async search task: query='{query[:50]}...', limit={limit}")
            task_id = await self._create_search_task(query, limit)
            logger.info(f"Async search task created: task_id={task_id}")
            return task_id
        except Exception as e:
            logger.error(f"Failed to create async search task: {e}")
            raise

    async def get_task_status(self, task_id: str) -> TaskStatus:
        """
        Get status and progress of a search task.

        Args:
            task_id: UUID of the search task

        Returns:
            TaskStatus object with current state

        Raises:
            Exception: If task lookup fails
        """
        try:
            status_data = await self._get_task_status(task_id)
            return TaskStatus(**status_data)
        except Exception as e:
            logger.error(f"Failed to get task status for {task_id}: {e}")
            raise

    # ============ Private HTTP Methods ============

    async def _create_search_task(self, query: str, max_results: int) -> str:
        """
        Create a new search task on the search agent service.

        Args:
            query: User query string (natural language or structured)
            max_results: Maximum number of papers to return

        Returns:
            task_id: UUID of the created task

        Raises:
            httpx.HTTPError: If request fails
        """
        endpoint = f"{self.base_url}/tasks/search"
        payload = {"user_query": query}

        logger.debug(f"Creating search task: query='{query[:50]}...', max_results={max_results}")

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(endpoint, json=payload)
                response.raise_for_status()

                data = response.json()
                task_id = data.get("task_id")

                if not task_id:
                    raise ValueError("Response missing task_id field")

                logger.info(f"Search task created: task_id={task_id}")
                return task_id

        except httpx.ConnectError as e:
            logger.error(f"Failed to connect to search agent at {endpoint}: {e}")
            raise
        except httpx.HTTPStatusError as e:
            logger.error(f"Search agent returned HTTP {e.response.status_code}: {e.response.text}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error creating search task: {e}")
            raise

    async def _get_task_status(self, task_id: str) -> Dict[str, Any]:
        """
        Get status and progress of a search task.
 
        Args:
            task_id: UUID of the search task

        Returns:
            Task status object with fields:
                - task_id: str
                - status: str (created|parsing|searching|ranking|completed|failed)
                - progress: Dict with overall_percent, stage, stage_description, sources
                - results: Dict (only present when completed)
                - error: str (only present when failed)

        Raises:
            httpx.HTTPError: If request fails
        """
        endpoint = f"{self.base_url}/tasks/{task_id}"

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(endpoint)
                response.raise_for_status()

                data = response.json()
                logger.debug(f"Task status: task_id={task_id}, status={data.get('status')}")

                # 转换 sources 格式：字典 -> 数组
                # API 返回格式: {"semantic_scholar": {"fetched": 10, "status": "completed"}}
                # 转换为: [{"source": "semantic_scholar", "result_count": 10, "status": "completed"}]
                if "progress" in data and data["progress"]:
                    progress = data["progress"]
                    if "sources" in progress and isinstance(progress["sources"], dict):
                        sources_dict = progress["sources"]
                        sources_array = []

                        for source_name, source_info in sources_dict.items():
                            sources_array.append({
                                "source": source_name,
                                "status": source_info.get("status", "unknown"),
                                "result_count": source_info.get("fetched"),
                                "error": source_info.get("error")
                            })

                        progress["sources"] = sources_array
                        logger.debug(f"Converted {len(sources_array)} sources from dict to array")

                return data

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                logger.warning(f"Task not found or expired: task_id={task_id}")
            else:
                logger.error(f"Failed to get task status: HTTP {e.response.status_code}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error getting task status: {e}")
            raise

    async def _wait_for_completion(
        self,
        task_id: str,
        poll_interval: float = 1.0,
        max_interval: float = 3.0
    ) -> Dict[str, Any]:
        """
        Wait for search task to complete with adaptive polling.

        Args:
            task_id: UUID of the search task
            poll_interval: Initial polling interval in seconds (default: 1.0)
            max_interval: Maximum polling interval in seconds (default: 3.0)

        Returns:
            Task results when completed

        Raises:
            Exception: If task fails or times out
        """
        interval = poll_interval
        previous_percent = 0

        logger.info(f"Waiting for task completion: task_id={task_id}")

        while True:
            await asyncio.sleep(interval)

            status_data = await self._get_task_status(task_id)
            status = status_data.get("status")
            progress = status_data.get("progress", {}) or {}
            current_percent = progress.get("overall_percent", 0)

            # Check completion
            if status == "completed":
                logger.info(f"Task completed: task_id={task_id}")
                return status_data

            if status == "failed":
                error = status_data.get("error", "Unknown error")
                logger.error(f"Task failed: task_id={task_id}, error={error}")
                raise Exception(f"Search task failed: {error}")

            # Adaptive polling: increase interval if no progress, reset if progress
            if current_percent > previous_percent:
                interval = poll_interval  # Reset to fast polling
            else:
                interval = min(interval * 1.2, max_interval)  # Exponential backoff

            previous_percent = current_percent

            logger.debug(
                f"Task progress: status={status}, "
                f"percent={current_percent}%, "
                f"next_poll={interval:.1f}s"
            )

    # ============ Data Mapping ============

    def _map_paper_to_result(self, paper_data: dict) -> PaperSearchResult:
        """
        Map search agent paper format to PaperSearchResult schema.
        Normalizes field names from search agent to frontend-expected names.

        Args:
            paper_data: Raw paper dict from search agent

        Returns:
            PaperSearchResult with all fields mapped
        """
        # Use DOI as ID if available, otherwise use URL
        paper_id = paper_data.get("doi") or paper_data.get("url")

        return PaperSearchResult(
            id=paper_id,
            title=paper_data.get("title", ""),
            authors=paper_data.get("authors"),  # Already List[str] from API
            abstract=paper_data.get("abstract"),
            # Normalize field names: search agent uses year/journal/citations
            publication_year=paper_data.get("year") or paper_data.get("publication_year"),
            doi=paper_data.get("doi"),
            venue=paper_data.get("journal") or paper_data.get("venue"),
            url=paper_data.get("url"),
            pdf_url=paper_data.get("pdf_url"),
            citation_count=paper_data.get("citations") or paper_data.get("citation_count"),
            influential_citations=paper_data.get("influential_citations"),
            open_access=paper_data.get("open_access"),
            publication_types=paper_data.get("publication_types"),
            publication_date=paper_data.get("publication_date"),
            fields_of_study=paper_data.get("fields_of_study"),
            first_author_hindex=paper_data.get("first_author_hindex")
        )
