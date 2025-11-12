"""
Mind service adapter for Mind API integration.
Handles PDF-to-mindmap conversion via external Mind API service.
"""

import logging
import sys
sys.path.append('..')
from typing import Dict, Any, Union
from pathlib import Path

logger = logging.getLogger(__name__)


class MindService:
    """
    Adapter for Mind API service integration.

    Provides methods to submit PDFs for mindmap generation via external Mind API.
    Mind API uses async processing - you must poll for results using the returned task_id.
    """

    def __init__(self, client):
        """
        Initialize MindService.

        Args:
            client: AIServiceClient instance configured for Mind API
        """
        self.client = client
        logger.debug("MindService initialized")

    async def upload_pdf_file(
        self,
        file_path: Union[str, Path]
    ) -> Dict[str, Any]:
        """
        Upload a local PDF file to Mind API for mindmap generation.

        This uses multipart/form-data which is equivalent to:
        curl -X POST -F "file=@/path/to/paper.pdf" http://mind-api:8000/api/v1/mindmap/upload

        Args:
            file_path: Path to the PDF file

        Returns:
            Task information including task_id:
            {
                "task_id": "550e8400-e29b-41d4-a716-446655440000",
                "status": "pending",
                "message": "File uploaded successfully"
            }
        """
        file_path = Path(file_path)
        logger.debug(f"Uploading PDF file: {file_path}")

        if not file_path.exists():
            raise FileNotFoundError(f"PDF file not found: {file_path}")

        # Using multipart/form-data with httpx
        # The 'files' parameter creates a multipart/form-data request
        # This is functionally equivalent to curl -F "file=@..."
        files = {
            'file': open(file_path, 'rb')  # Simple form: field name is 'file'
        }

        # Alternative explicit form with filename and content-type:
        # files = {
        #     'file': (file_path.name, open(file_path, 'rb'), 'application/pdf')
        # }

        try:
            return await self.client.request(
                method="POST",
                endpoint="/api/v1/mindmap/upload",
                files=files
            )
        finally:
            # Close the file handle
            files['file'].close()


    async def submit_pdf_url(
        self, pdf_url: str
    ) -> Dict[str, Any]:
        """
        Submit a PDF URL to Mind API for mindmap generation.

        Args:
            pdf_url: URL to the PDF file

        Returns:
            Task information including task_id:
            {
                "task_id": "550e8400-e29b-41d4-a716-446655440000",
                "status": "pending",
                "message": "URL submitted successfully"
            }
        """
        logger.debug(f"Submitting PDF URL: {pdf_url}")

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
        Get task status from Mind API.

        Args:
            task_id: Mind API task ID
            detail: If True, request detailed response with mindmap_json, source_map, etc.

        Returns:
            Task status and results (if completed)
        """
        logger.debug(f"Getting task status: {task_id}, detail={detail}")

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
        Poll task status until completion or timeout.

        Args:
            task_id: Mind API task ID
            poll_interval: Seconds between polls
            timeout: Maximum seconds to wait

        Returns:
            Final task status with results (when status is 'completed')

        Raises:
            TimeoutError: If task does not complete within timeout
            Exception: If task fails
        """
        import asyncio

        logger.debug(f"Waiting for task completion: {task_id}")

        elapsed = 0.0
        while elapsed < timeout:
            status = await self.get_task_status(task_id)

            if status.get("status") == "completed":
                # Get detailed results
                return await self.get_task_status(task_id, detail=True)
            elif status.get("status") == "failed":
                raise Exception(f"Task failed: {status.get('message', 'Unknown error')}")

            await asyncio.sleep(poll_interval)
            elapsed += poll_interval

        raise TimeoutError(f"Task did not complete within {timeout} seconds")

    def transform_mindmap_response(self, api_response: Dict[str, Any]) -> Dict[str, Any]:
        """
        Transform Mind API response format to internal format.

        Mind API returns:
        - mindmap_json: Tree structure with nested nodes
        - source_map: Mapping of source markers to text/bbox info

        Internal format expects:
        - nodeData: Flattened nodes with node metadata
        - summaries: Summary nodes (if any)
        - arrows: Arrow connections (if any)

        Args:
            api_response: Full response from Mind API (with detail=True)

        Returns:
            Transformed response in internal format

        Example:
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
                "arrows": [...]
            }
        """
        mindmap_json = api_response.get("mindmap_json", {})

        # Mind API already returns the nested structure - just wrap it
        return {
            "nodeData": mindmap_json,
            "summaries": [],  # Currently no summaries from Mind API
            "arrows": []      # Currently no arrows from Mind API
        }
