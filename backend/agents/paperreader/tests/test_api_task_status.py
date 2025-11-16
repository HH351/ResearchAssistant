"""Tests for task status API endpoint detail handling."""

from datetime import datetime, timedelta

from fastapi.testclient import TestClient

from paperreader.api.main import create_app
from paperreader.api.models import TaskStatus, TaskStatusResponse
from paperreader.api.dependencies import get_task_manager


def _build_completed_task() -> TaskStatusResponse:
    """Create a completed TaskStatusResponse with summary + detailed data."""
    now = datetime.utcnow()
    return TaskStatusResponse(
        task_id="test-task-123",
        status=TaskStatus.COMPLETED,
        created_at=now - timedelta(minutes=5),
        completed_at=now,
        message="Processing completed successfully",
        mindmap_summary={"node_count": 3, "max_depth": 2, "has_validation_errors": False},
        validation_summary={"is_valid": True, "error_count": 0, "warning_count": 0},
        mindmap_json={
            "title": "Root",
            "source_id": ["P1.B1", "P2.B3"],
            "children": [
                {"title": "Introduction", "source_id": ["P1.B1", "P1.B3"], "children": []}
            ],
        },
        source_map={"P1.B1": {"text": "Intro"}},
        validation_report={"is_valid": True, "errors": [], "warnings": []},
        pdf_metadata={"page_count": 12},
    )


class _DummyTaskManager:
    """Simple stand-in for TaskManager that always returns the same task."""

    def __init__(self, task: TaskStatusResponse):
        self._task = task

    def get_task(self, task_id: str) -> TaskStatusResponse:
        return self._task


def _get_test_client(task: TaskStatusResponse):
    app = create_app()
    dummy_manager = _DummyTaskManager(task)
    app.dependency_overrides[get_task_manager] = lambda: dummy_manager
    client = TestClient(app)
    return client, app


def test_task_status_basic_response_excludes_detailed_fields():
    """Basic detail level should omit mindmap_json/source_map keys entirely."""
    task = _build_completed_task()
    client, app = _get_test_client(task)

    try:
        response = client.get(f"/api/v1/tasks/{task.task_id}")
        assert response.status_code == 200

        payload = response.json()
        assert payload["task_id"] == task.task_id
        assert "mindmap_json" not in payload
        assert "source_map" not in payload
        assert "validation_report" not in payload
        assert "pdf_metadata" not in payload
        assert payload["mindmap_summary"]["node_count"] == 3
    finally:
        app.dependency_overrides.clear()


def test_task_status_full_response_includes_detailed_fields():
    """detail=full should return complete mindmap, source map, and metadata."""
    task = _build_completed_task()
    client, app = _get_test_client(task)

    try:
        response = client.get(f"/api/v1/tasks/{task.task_id}", params={"detail": "full"})
        assert response.status_code == 200

        payload = response.json()
        assert payload["mindmap_json"]["title"] == "Root"
        assert payload["source_map"]["P1.B1"]["text"] == "Intro"
        assert payload["validation_report"]["is_valid"] is True
        assert payload["pdf_metadata"]["page_count"] == 12
    finally:
        app.dependency_overrides.clear()



test_task_status_full_response_includes_detailed_fields()