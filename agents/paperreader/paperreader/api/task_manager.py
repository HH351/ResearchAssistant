"""Task manager for in-memory task storage and lifecycle management."""

import json
import logging
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional
from concurrent.futures import ThreadPoolExecutor

from paperreader.api.models import TaskStatus, TaskStatusResponse
from paperreader.config import settings
from paperreader.pipelines.pdf_to_mindmap import run_pipeline
from paperreader.utils.logging_config import setup_logging

setup_logging()
logger = logging.getLogger(__name__)


class TaskManager:
    """Manages PDF processing tasks in memory with automatic cleanup."""

    # PDF处理是I/O密集型任务（等待外部API），可以设置较高并发
    DEFAULT_MAX_WORKERS = 10

    def __init__(self):
        """Initialize task manager with in-memory store."""
        self.tasks: Dict[str, TaskStatusResponse] = {}
        self.executor = ThreadPoolExecutor(
            max_workers=self.DEFAULT_MAX_WORKERS,
            thread_name_prefix="task_worker"
        )
        self._setup_directories()

    def _setup_directories(self) -> None:
        """Ensure required directories exist."""
        Path(settings.upload_temp_dir).mkdir(parents=True, exist_ok=True)
        Path(settings.download_dir).mkdir(parents=True, exist_ok=True)

    def cleanup_expired_tasks(self) -> None:
        """Remove tasks older than retention period."""
        cutoff_time = datetime.utcnow() - timedelta(hours=settings.api_task_retention_hours)
        expired_tasks = []

        for task_id, task in self.tasks.items():
            if task.created_at < cutoff_time:
                expired_tasks.append(task_id)

        for task_id in expired_tasks:
            del self.tasks[task_id]

        if expired_tasks:
            logger.info(f"Cleaned up {len(expired_tasks)} expired tasks")

    def create_task(self, pdf_source: str) -> str:
        """Create a new processing task.

        Args:
            pdf_source: PDF file path or URL

        Returns:
            Task ID
        """
        self.cleanup_expired_tasks()

        task_id = str(uuid.uuid4())
        now = datetime.utcnow()

        task = TaskStatusResponse(
            task_id=task_id,
            status=TaskStatus.PENDING,
            created_at=now,
            completed_at=None,
            message="Task created and queued for processing",
        )

        self.tasks[task_id] = task
        return task_id

    def get_task(self, task_id: str) -> Optional[TaskStatusResponse]:
        """Get task by ID.

        Args:
            task_id: Task identifier

        Returns:
            Task response or None if not found
        """
        return self.tasks.get(task_id)

    def update_task_status(self, task_id: str, status: TaskStatus, message: Optional[str] = None) -> None:
        """Update task status.

        Args:
            task_id: Task identifier
            status: New status
            message: Optional status message
        """
        if task_id in self.tasks:
            task = self.tasks[task_id]
            task.status = status
            if message:
                task.message = message

            if status in (TaskStatus.COMPLETED, TaskStatus.FAILED):
                task.completed_at = datetime.utcnow()

    def update_task_result(
        self,
        task_id: str,
        mindmap_summary: Optional[Dict[str, Any]] = None,
        validation_summary: Optional[Dict[str, Any]] = None,
        mindmap_json: Optional[Dict[str, Any]] = None,
        source_map: Optional[Dict[str, Any]] = None,
        validation_report: Optional[Dict[str, Any]] = None,
        pdf_metadata: Optional[Dict[str, Any]] = None,
        figures: Optional[List[Dict[str, Any]]] = None,
    ) -> None:
        """Update task with processing results.

        Args:
            task_id: Task identifier
            mindmap_summary: Summary statistics about mindmap
            validation_summary: Validation report summary
            mindmap_json: Full mindmap tree structure
            source_map: Source ID to content mapping
            validation_report: Complete validation report
            pdf_metadata: PDF metadata information
            figures: Extracted figure metadata list
        """
        if task_id in self.tasks:
            task = self.tasks[task_id]

            if mindmap_summary is not None:
                task.mindmap_summary = mindmap_summary
            if validation_summary is not None:
                task.validation_summary = validation_summary
            if mindmap_json is not None:
                task.mindmap_json = mindmap_json
            if source_map is not None:
                task.source_map = source_map
            if validation_report is not None:
                task.validation_report = validation_report
            if pdf_metadata is not None:
                task.pdf_metadata = pdf_metadata
            if figures is not None:
                task.figures = figures

    def submit_task(self, pdf_source: str, is_url: bool = False) -> str:
        """Submit PDF for processing.

        Args:
            pdf_source: PDF file path or URL
            is_url: Whether source is a URL

        Returns:
            Task ID
        """
        task_id = self.create_task(pdf_source)

        # Submit to thread pool
        self.executor.submit(self._process_pdf, task_id, pdf_source, is_url)

        logger.info(f"Submitted task {task_id} for PDF: {pdf_source}")
        return task_id

    def _process_pdf(self, task_id: str, pdf_source: str, is_url: bool) -> None:
        """Process PDF in background thread.

        Args:
            task_id: Task identifier
            pdf_source: PDF file path or URL
            is_url: Whether source is a URL
        """
        try:
            self.update_task_status(task_id, TaskStatus.PROCESSING, "Processing PDF...")

            # Run the existing pipeline
            state = run_pipeline(pdf_source)

            # Check if processing succeeded
            if state.mindmap_json:
                # Build response data
                mindmap_data = state.mindmap_json

                # Extract summary
                node_count = self._count_nodes(mindmap_data)
                max_depth = self._calculate_depth(mindmap_data)

                mindmap_summary = {
                    "node_count": node_count,
                    "max_depth": max_depth,
                    "has_validation_errors": bool(
                        hasattr(state, 'validation_report') and
                        state.validation_report and
                        state.validation_report.get("errors")
                    ),
                }

                # Extract validation summary
                validation_summary = None
                if hasattr(state, 'validation_report') and state.validation_report:
                    report = state.validation_report
                    validation_summary = {
                        "is_valid": report.get("is_valid", False),
                        "error_count": len(report.get("errors", [])),
                        "warning_count": len(report.get("warnings", [])),
                    }

                # Convert pdf_info to dict format for JSON serialization
                pdf_metadata_dict = self._build_pdf_metadata(state)

                # Extract figure metadata for visual summary
                figures_list = self._extract_figures(state)

                # Update task with results
                logger.info(f"Updating task {task_id} with results:")
                logger.info(f"  - mindmap_summary: {mindmap_summary}")
                logger.info(f"  - mindmap_json length: {len(str(mindmap_data)) if mindmap_data else 'None'}")
                logger.info(f"  - source_map length: {len(state.source_map) if state.source_map else 'None'}")
                if pdf_metadata_dict:
                    logger.info(f"  - pdf_metadata keys: {list(pdf_metadata_dict.keys())}")
                else:
                    logger.info("  - pdf_metadata: None")
                logger.info(f"  - figures count: {len(figures_list) if figures_list else 0}")

                self.update_task_result(
                    task_id=task_id,
                    mindmap_summary=mindmap_summary,
                    validation_summary=validation_summary,
                    mindmap_json=mindmap_data,
                    source_map=state.source_map,
                    validation_report=state.validation_report if hasattr(state, 'validation_report') else None,
                    pdf_metadata=pdf_metadata_dict,
                    figures=figures_list,
                )

                # Verify the update by reading back the values
                updated_task = self.get_task(task_id)
                if updated_task:
                    logger.info(f"Verification after update:")
                    logger.info(f"  - task.mindmap_json is None: {updated_task.mindmap_json is None}")
                    logger.info(f"  - task.source_map is None: {updated_task.source_map is None}")

                self.update_task_status(task_id, TaskStatus.COMPLETED, "Processing completed successfully")
                logger.info(f"Task {task_id} completed successfully")

            else:
                error_msg = "Failed to generate mindmap"
                if hasattr(state, 'validation_report') and state.validation_report and state.validation_report.get("errors"):
                    error_msg = f"Validation failed: {state.validation_report['errors']}"

                self.update_task_status(task_id, TaskStatus.FAILED, error_msg)
                logger.error(f"Task {task_id} failed: {error_msg}")

        except Exception as e:
            logger.exception(f"Task {task_id} failed with exception: {e}")
            self.update_task_status(task_id, TaskStatus.FAILED, f"Processing error: {str(e)}")

    def _count_nodes(self, node: Dict[str, Any]) -> int:
        """Recursively count nodes in mindmap tree.

        Args:
            node: Mindmap node dictionary

        Returns:
            Node count
        """
        count = 1  # Count this node
        if "children" in node and node["children"]:
            for child in node["children"]:
                count += self._count_nodes(child)
        return count

    def _calculate_depth(self, node: Dict[str, Any]) -> int:
        """Calculate maximum depth of mindmap tree.

        Args:
            node: Mindmap node dictionary

        Returns:
            Maximum depth
        """
        if "children" not in node or not node["children"]:
            return 1

        max_child_depth = max(self._calculate_depth(child) for child in node["children"])
        return 1 + max_child_depth

    def _build_pdf_metadata(self, state) -> Optional[Dict[str, Any]]:
        """Summarize PDF metadata from parsed Root dataclass."""
        root = getattr(state, "root", None)
        if not root or not getattr(root, "pdf_info", None):
            return None

        pages_summary: List[Dict[str, Any]] = []
        for page in root.pdf_info:
            para_blocks = page.para_blocks or []
            block_type_counts: Dict[str, int] = {}

            for block in para_blocks:
                block_type_counts[block.type] = block_type_counts.get(block.type, 0) + 1

            pages_summary.append(
                {
                    "page_idx": page.page_idx,
                    "page_size": page.page_size,
                    "block_count": len(para_blocks),
                    "block_types": block_type_counts,
                }
            )

        metadata: Dict[str, Any] = {
            "page_count": len(root.pdf_info),
            "backend": getattr(root, "_backend", None),
            "version": getattr(root, "_version_name", None),
            "pages": pages_summary,
        }
        return metadata

    def _extract_figures(self, state) -> Optional[List[Dict[str, Any]]]:
        """Extract figure metadata from raw MinerU JSON.

        Iterates through all pages, blocks, lines, and spans to find image spans,
        extracting their paths for visual summary generation.

        MinerU structure: pdf_info -> para_blocks -> lines -> spans
        Image spans have type='image' and image_path field.

        Args:
            state: Pipeline state containing raw PDF data (root_raw), task_id or batch_id

        Returns:
            List of figure dictionaries with figure_number, image_path (as URL),
            caption, and page_number, or None if no figures found
        """
        # Use raw JSON instead of parsed dataclass (dataclass doesn't preserve image_path)
        root_raw = getattr(state, "root_raw", None)
        if not root_raw:
            logger.warning("No root_raw in state, cannot extract figures")
            return None

        pdf_info = root_raw.get("pdf_info", [])
        if not pdf_info:
            logger.warning("No pdf_info in root_raw")
            return None

        # Get extraction ID (task_id or batch_id) to construct correct image path
        extract_id = getattr(state, "task_id", None) or getattr(state, "batch_id", None)
        if not extract_id:
            logger.warning("No task_id or batch_id in state, cannot construct image paths")
            return None

        # Images are stored in: download_dir/extract_{id}/images/{filename}
        # Static mount serves from download_dir at /static/images
        # So URL should be: /static/images/extract_{id}/images/{filename}
        image_base_path = f"extract_{extract_id}/images"

        figures: List[Dict[str, Any]] = []
        figure_number = 0
        seen_paths = set()  # Track seen paths to avoid duplicates

        for page in pdf_info:
            page_idx = page.get("page_idx", 0)
            page_num = page_idx + 1  # 1-indexed for source_id
            para_blocks = page.get("para_blocks", [])

            for block in para_blocks:
                block_type = block.get("type", "")
                block_index = int(block.get("index", 0))  # Block index for source_id (convert to int)
                source_id = f"P{page_num}.B{block_index}"

                # Check for image block type
                if block_type == "image":
                    # Image info might be at block level or in spans
                    image_filename = block.get("image_path")

                    # Also check in lines -> spans for image_path
                    if not image_filename:
                        for line in block.get("lines", []):
                            for span in line.get("spans", []):
                                if span.get("type") == "image" and span.get("image_path"):
                                    image_filename = span.get("image_path")
                                    break
                            if image_filename:
                                break

                    if image_filename and image_filename not in seen_paths:
                        seen_paths.add(image_filename)
                        figure_number += 1
                        # Construct full URL path
                        image_url = f"/static/images/{image_base_path}/{image_filename}"
                        figures.append({
                            "figure_number": figure_number,
                            "image_path": image_url,
                            "caption": block.get("caption"),
                            "page_number": page_idx,
                            "source_id": source_id,  # e.g., "P1.B5"
                        })

                # Also scan all spans for images (some MinerU versions put images in text blocks)
                for line in block.get("lines", []):
                    for span in line.get("spans", []):
                        if span.get("type") == "image":
                            span_image_filename = span.get("image_path")
                            if span_image_filename and span_image_filename not in seen_paths:
                                seen_paths.add(span_image_filename)
                                figure_number += 1
                                image_url = f"/static/images/{image_base_path}/{span_image_filename}"
                                figures.append({
                                    "figure_number": figure_number,
                                    "image_path": image_url,
                                    "caption": None,
                                    "page_number": page_idx,
                                    "source_id": source_id,  # Use parent block's source_id
                                })

        if not figures:
            logger.info("No figures found in PDF")
            return None

        logger.info(f"Extracted {len(figures)} figures from PDF (base: {image_base_path})")
        return figures


# Global task manager instance
task_manager = TaskManager()
