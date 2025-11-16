"""Unit tests for MinerU client success paths."""
import pytest
import responses
import zipfile
from pathlib import Path
from paperreader.services.mineru import MinerUClient


@pytest.fixture
def mock_task_response():
    """Mock successful task creation response."""
    return {
        "code": 0,
        "data": {"task_id": "test-task-123"},
        "msg": "ok",
        "trace_id": "abc123"
    }


@pytest.fixture
def mock_task_done():
    """Mock completed task response."""
    return {
        "code": 0,
        "data": {
            "task_id": "test-task-123",
            "state": "done",
            "full_zip_url": "https://example.com/result.zip",
            "err_msg": ""
        },
        "msg": "ok",
        "trace_id": "def456"
    }


class TestURLWorkflow:
    """Test URL-based PDF parsing workflow."""

    @responses.activate
    def test_create_task_success(self):
        """Test successful task creation from URL."""
        responses.add(
            responses.POST,
            "https://mineru.net/api/v4/extract/task",
            json={"code": 0, "data": {"task_id": "task-123"}, "msg": "ok", "trace_id": "abc"},
            status=200
        )

        client = MinerUClient()
        task_id = client.create_extract_task({"url": "https://example.com/paper.pdf"})
        assert task_id == "task-123"

    @responses.activate
    def test_get_task_success(self):
        """Test retrieving task status."""
        responses.add(
            responses.GET,
            "https://mineru.net/api/v4/extract/task/task-123",
            json={
                "code": 0,
                "data": {"task_id": "task-123", "state": "running"},
                "msg": "ok",
                "trace_id": "def"
            },
            status=200
        )

        client = MinerUClient()
        task_data = client.get_task("task-123")
        assert task_data["state"] == "running"

    @responses.activate
    def test_poll_task_immediate_completion(self):
        """Test polling when task completes immediately."""
        responses.add(
            responses.GET,
            "https://mineru.net/api/v4/extract/task/task-123",
            json={
                "code": 0,
                "data": {
                    "task_id": "task-123",
                    "state": "done",
                    "full_zip_url": "https://example.com/result.zip"
                },
                "msg": "ok",
                "trace_id": "ghi"
            },
            status=200
        )

        client = MinerUClient()
        result = client.poll_task("task-123", timeout=10)
        assert result["state"] == "done"
        assert "full_zip_url" in result

    @responses.activate
    def test_poll_task_with_retries(self):
        """Test polling with multiple attempts before completion."""
        # First two polls: task still running
        responses.add(
            responses.GET,
            "https://mineru.net/api/v4/extract/task/task-123",
            json={
                "code": 0,
                "data": {"task_id": "task-123", "state": "running"},
                "msg": "ok",
                "trace_id": "jkl"
            },
            status=200
        )
        responses.add(
            responses.GET,
            "https://mineru.net/api/v4/extract/task/task-123",
            json={
                "code": 0,
                "data": {"task_id": "task-123", "state": "converting"},
                "msg": "ok",
                "trace_id": "mno"
            },
            status=200
        )
        # Third poll: task done
        responses.add(
            responses.GET,
            "https://mineru.net/api/v4/extract/task/task-123",
            json={
                "code": 0,
                "data": {
                    "task_id": "task-123",
                    "state": "done",
                    "full_zip_url": "https://example.com/result.zip"
                },
                "msg": "ok",
                "trace_id": "pqr"
            },
            status=200
        )

        client = MinerUClient()
        result = client.poll_task("task-123", timeout=60, initial_interval=1)
        assert result["state"] == "done"


class TestFileUploadWorkflow:
    """Test local file upload workflow."""

    @responses.activate
    def test_apply_upload_urls(self):
        """Test requesting presigned upload URLs."""
        responses.add(
            responses.POST,
            "https://mineru.net/api/v4/file-urls/batch",
            json={
                "code": 0,
                "data": {
                    "batch_id": "batch-456",
                    "file_urls": ["https://s3.example.com/upload1"]
                },
                "msg": "ok",
                "trace_id": "stu"
            },
            status=200
        )

        client = MinerUClient()
        upload_data = client.apply_upload_urls([
            {"filename": "paper.pdf", "file_size": 1000000}
        ])

        assert upload_data["batch_id"] == "batch-456"
        assert len(upload_data["file_urls"]) == 1

    @responses.activate
    def test_upload_file(self, tmp_path):
        """Test uploading file to presigned URL."""
        responses.add(
            responses.PUT,
            "https://s3.example.com/upload",
            status=200
        )

        # Create test PDF
        test_pdf = tmp_path / "test.pdf"
        test_pdf.write_bytes(b"%PDF-1.4 test content")

        client = MinerUClient()
        client.upload_file("https://s3.example.com/upload", test_pdf)  # Should not raise

    @responses.activate
    def test_create_extract_batch(self):
        """Test creating batch extract task."""
        responses.add(
            responses.POST,
            "https://mineru.net/api/v4/extract/task/batch",
            json={
                "code": 0,
                "data": {"batch_id": "batch-789"},
                "msg": "ok",
                "trace_id": "vwx"
            },
            status=200
        )

        client = MinerUClient()
        batch_id = client.create_extract_batch("batch-789", {"is_ocr": False})
        assert batch_id == "batch-789"

    @responses.activate
    def test_poll_batch_success(self):
        """Test polling batch until all files complete."""
        # First poll: some files still processing
        responses.add(
            responses.GET,
            "https://mineru.net/api/v4/extract-results/batch/batch-123",
            json={
                "code": 0,
                "data": {
                    "batch_id": "batch-123",
                    "extract_result": [
                        {"file_name": "file1.pdf", "state": "done", "full_zip_url": "https://example.com/1.zip"},
                        {"file_name": "file2.pdf", "state": "running"}
                    ]
                },
                "msg": "ok",
                "trace_id": "yz1"
            },
            status=200
        )
        # Second poll: all files done
        responses.add(
            responses.GET,
            "https://mineru.net/api/v4/extract-results/batch/batch-123",
            json={
                "code": 0,
                "data": {
                    "batch_id": "batch-123",
                    "extract_result": [
                        {"file_name": "file1.pdf", "state": "done", "full_zip_url": "https://example.com/1.zip"},
                        {"file_name": "file2.pdf", "state": "done", "full_zip_url": "https://example.com/2.zip"}
                    ]
                },
                "msg": "ok",
                "trace_id": "234"
            },
            status=200
        )

        client = MinerUClient()
        results = client.poll_batch("batch-123", timeout=60, initial_interval=1)
        assert len(results["extract_result"]) == 2
        assert all(r["state"] == "done" for r in results["extract_result"])


class TestZIPDownload:
    """Test ZIP download and extraction."""

    @responses.activate
    def test_download_extract_zip(self, tmp_path):
        """Test downloading and extracting ZIP file."""
        # Create test ZIP
        zip_path = tmp_path / "test.zip"
        with zipfile.ZipFile(zip_path, "w") as zf:
            zf.writestr("result.json", '{"pages": []}')

        # Mock ZIP download
        responses.add(
            responses.GET,
            "https://example.com/result.zip",
            body=zip_path.read_bytes(),
            status=200,
            stream=True
        )

        client = MinerUClient()
        extract_dir = client.download_extract_zip(
            "https://example.com/result.zip",
            tmp_path,
            "task-123"
        )

        assert extract_dir.exists()
        assert (extract_dir / "result.json").exists()
        assert not (tmp_path / "extract_task-123.zip").exists()  # ZIP cleaned up


class TestConvenienceMethod:
    """Test high-level convenience methods."""

    def test_get_extract_json(self, tmp_path, monkeypatch):
        """Test extracting JSON from task results."""
        client = MinerUClient()
        monkeypatch.setattr(client, "download_dir", tmp_path)

        # Create fake extracted directory with JSON
        extract_dir = tmp_path / "extract_task-123"
        extract_dir.mkdir()
        json_file = extract_dir / "result.json"
        json_file.write_text('{"pages": [{"page_no": 0}]}')

        # Mock download to return our test directory
        def mock_download(full_zip_url, target_dir, task_id):
            return extract_dir

        monkeypatch.setattr(client, "download_extract_zip", mock_download)

        task_data = {
            "task_id": "task-123",
            "state": "done",
            "full_zip_url": "https://example.com/result.zip",
            "err_msg": ""
        }
        result = client.get_extract_json(task_data)
        assert "pages" in result
        assert len(result["pages"]) == 1
