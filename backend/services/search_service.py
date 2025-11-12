"""
Search service adapter for Semantic Scholar API.
Provides unified interface for academic paper search functionality.
"""

import logging
import sys
sys.path.append('..')
from typing import List, Dict, Any, Optional
from services.ai_service_client import AIServiceClient

logger = logging.getLogger(__name__)


class PaperSearchResult:
    """Result structure for paper search"""
    def __init__(
        self,
        semantic_scholar_id: str,
        title: str,
        authors: List[Dict[str, Any]],
        abstract: str,
        publication_year: Optional[int],
        venue: Optional[str],
        citation_count: int,
        pdf_url: Optional[str]
    ):
        self.semantic_scholar_id = semantic_scholar_id
        self.title = title
        self.authors = authors
        self.abstract = abstract
        self.publication_year = publication_year
        self.venue = venue
        self.citation_count = citation_count
        self.pdf_url = pdf_url
        self.importance_score = citation_count  # Use citation count as importance score


class SearchService:
    """
    Adapter for Semantic Scholar API.
    Provides methods for searching academic papers and retrieving paper details.
    """

    def __init__(self, client: AIServiceClient):
        """
        Initialize SearchService with AIServiceClient.

        Args:
            client: AIServiceClient instance for making HTTP requests
        """
        self.client = client

    async def search_papers(
        self,
        query: str,
        limit: int = 10,
        offset: int = 0
    ) -> List[PaperSearchResult]:
        """
        Search for academic papers using Semantic Scholar API.

        Args:
            query: Search query string
            limit: Maximum number of results to return (default: 10)
            offset: Number of results to skip (default: 0)

        Returns:
            List of PaperSearchResult objects

        Raises:
            AIServiceError: If API request fails
        """
        logger.debug(f"Searching papers with query: '{query}', limit: {limit}, offset: {offset}")

        # Build API URL with query parameters
        fields = "paperId,title,abstract,authors,year,venue,citationCount,externalIds"
        endpoint = f"/paper/search?query={query}&limit={limit}&offset={offset}&fields={fields}"

        try:
            # Make request via AIServiceClient
            response = await self.client.request("GET", endpoint)

            # Extract papers from response
            papers_data = response.get('data', [])

            # Convert to PaperSearchResult objects
            results = []
            for paper in papers_data:
                result = self._format_paper(paper)
                if result:
                    results.append(result)

            logger.debug(f"Found {len(results)} papers")
            return results

        except Exception as e:
            logger.error(f"Search failed: {str(e)}")
            raise

    def _format_paper(self, paper: Dict[str, Any]) -> Optional[PaperSearchResult]:
        """
        Format raw paper data from API into PaperSearchResult.

        Args:
            paper: Raw paper data from Semantic Scholar API

        Returns:
            PaperSearchResult object or None if formatting fails
        """
        try:
            # Extract basic fields
            paper_id = paper.get('paperId')
            title = paper.get('title', 'Unknown Title')
            abstract = paper.get('abstract', '')
            publication_year = paper.get('year')
            venue = paper.get('venue')
            citation_count = paper.get('citationCount', 0)

            # Extract authors
            authors = paper.get('authors', [])

            # Generate PDF URL from arXiv ID if available
            pdf_url = None
            external_ids = paper.get('externalIds', {})
            if external_ids and 'ArXiv' in external_ids:
                arxiv_id = external_ids['ArXiv']
                pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"

            return PaperSearchResult(
                semantic_scholar_id=paper_id,
                title=title,
                authors=authors,
                abstract=abstract,
                publication_year=publication_year,
                venue=venue,
                citation_count=citation_count,
                pdf_url=pdf_url
            )

        except Exception as e:
            logger.warning(f"Failed to format paper: {str(e)}")
            return None

    async def get_paper_details(self, paper_id: str) -> Optional[PaperSearchResult]:
        """
        Get detailed information for a specific paper.

        Args:
            paper_id: Semantic Scholar paper ID

        Returns:
            PaperSearchResult object or None if not found
        """
        logger.debug(f"Fetching details for paper: {paper_id}")

        endpoint = f"/paper/{paper_id}?fields=paperId,title,abstract,authors,year,venue,citationCount,externalIds"

        try:
            response = await self.client.request("GET", endpoint)
            return self._format_paper(response)

        except Exception as e:
            logger.error(f"Failed to fetch paper details: {str(e)}")
            return None
