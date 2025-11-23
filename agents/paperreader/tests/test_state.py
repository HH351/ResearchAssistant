"""Tests for MindmapState Pydantic model."""

import pytest
import json
from pydantic import ValidationError

from paperreader.agents.state import MindmapState
from paperreader.parsers.pdf_structures import Root, Pdf_infoType


class TestMindmapStateValidation:
    """Test Pydantic validation and field types."""

    def test_create_state_with_pdf_source(self):
        """Test creating state with required pdf_source field."""
        state = MindmapState(pdf_source="https://example.com/paper.pdf")
        assert state.pdf_source == "https://example.com/paper.pdf"
        assert state.retries == 0
        assert state.task_id is None
        assert state.validation_report is None

    def test_create_state_without_pdf_source_fails(self):
        """Test that pdf_source is required."""
        with pytest.raises(ValidationError):
            MindmapState()

    def test_optional_fields_default_to_none(self):
        """Test that optional fields default to None."""
        state = MindmapState(pdf_source="test.pdf")
        assert state.task_id is None
        assert state.batch_id is None
        assert state.root_raw is None
        assert state.root is None
        assert state.sttf_full_text is None
        assert state.source_map is None
        assert state.mindmap_mermaid_raw is None
        assert state.mindmap_mermaid_valid is None
        assert state.mindmap_json is None
        assert state.validation_report is None

    def test_retries_defaults_to_zero(self):
        """Test that retries counter defaults to 0."""
        state = MindmapState(pdf_source="test.pdf")
        assert state.retries == 0

    def test_set_phase1_fields(self):
        """Test setting Phase 1 tracking fields."""
        state = MindmapState(pdf_source="https://example.com/paper.pdf")
        state.task_id = "task_123"
        state.batch_id = "batch_456"
        state.root_raw = {"pdf_info": []}

        assert state.task_id == "task_123"
        assert state.batch_id == "batch_456"
        assert state.root_raw == {"pdf_info": []}

    def test_set_phase2_fields(self):
        """Test setting Phase 2 output fields."""
        state = MindmapState(pdf_source="test.pdf")
        state.sttf_full_text = "[P1.B1] Test content"
        state.source_map = {"P1.B1": {"text": "Test", "page": 1}}

        assert state.sttf_full_text == "[P1.B1] Test content"
        assert state.source_map == {"P1.B1": {"text": "Test", "page": 1}}

    def test_set_phase4_fields(self):
        """Test setting Phase 4 placeholder fields."""
        state = MindmapState(pdf_source="test.pdf")
        state.mindmap_mermaid_raw = "mindmap\n  root"
        state.mindmap_mermaid_valid = "mindmap\n  root"
        state.mindmap_json = {"root": {"children": []}}

        assert state.mindmap_mermaid_raw == "mindmap\n  root"
        assert state.mindmap_mermaid_valid == "mindmap\n  root"
        assert state.mindmap_json == {"root": {"children": []}}

    def test_set_error_tracking_fields(self):
        """Test setting error tracking fields."""
        state = MindmapState(pdf_source="test.pdf")
        state.validation_report = "Error occurred"
        state.retries = 2

        assert state.validation_report == "Error occurred"
        assert state.retries == 2


class TestMindmapStateSerialization:
    """Test JSON serialization and deserialization."""

    def test_state_to_dict(self):
        """Test converting state to dictionary."""
        state = MindmapState(
            pdf_source="https://example.com/paper.pdf",
            task_id="task_123",
            retries=1
        )
        state_dict = state.model_dump()

        assert isinstance(state_dict, dict)
        assert state_dict["pdf_source"] == "https://example.com/paper.pdf"
        assert state_dict["task_id"] == "task_123"
        assert state_dict["retries"] == 1
        assert state_dict["batch_id"] is None

    def test_state_from_dict(self):
        """Test creating state from dictionary."""
        state_dict = {
            "pdf_source": "test.pdf",
            "task_id": "task_456",
            "batch_id": None,
            "root_raw": {"pdf_info": []},
            "root": None,
            "sttf_full_text": None,
            "source_map": None,
            "mindmap_mermaid_raw": None,
            "mindmap_mermaid_valid": None,
            "mindmap_json": None,
            "validation_report": None,
            "retries": 0
        }

        state = MindmapState(**state_dict)
        assert state.pdf_source == "test.pdf"
        assert state.task_id == "task_456"
        assert state.root_raw == {"pdf_info": []}

    def test_state_json_serialization(self):
        """Test full JSON serialization round-trip."""
        state = MindmapState(
            pdf_source="https://example.com/paper.pdf",
            task_id="task_789",
            root_raw={"pdf_info": []},
            sttf_full_text="[P1.B1] Content",
            source_map={"P1.B1": {"text": "Content"}},
            retries=2
        )

        # Serialize to JSON
        json_str = json.dumps(state.model_dump())
        assert isinstance(json_str, str)

        # Deserialize from JSON
        loaded_dict = json.loads(json_str)
        loaded_state = MindmapState(**loaded_dict)

        assert loaded_state.pdf_source == state.pdf_source
        assert loaded_state.task_id == state.task_id
        assert loaded_state.root_raw == state.root_raw
        assert loaded_state.sttf_full_text == state.sttf_full_text
        assert loaded_state.retries == state.retries

    def test_state_with_root_dataclass(self):
        """Test state with Root dataclass (Phase 2 field)."""
        # Create minimal Root dataclass
        root = Root(
            pdf_info=[],
            _backend="test",
            _version_name="v1.0"
        )

        state = MindmapState(pdf_source="test.pdf", root=root)
        assert state.root is not None
        assert isinstance(state.root, Root)
        assert state.root._backend == "test"


class TestMindmapStateWorkflowProgression:
    """Test state progression through workflow stages."""

    def test_initial_state(self):
        """Test initial state with only pdf_source."""
        state = MindmapState(pdf_source="https://example.com/paper.pdf")

        # Only pdf_source and retries are set
        assert state.pdf_source == "https://example.com/paper.pdf"
        assert state.retries == 0

        # All other fields are None
        assert state.task_id is None
        assert state.root_raw is None
        assert state.sttf_full_text is None
        assert state.mindmap_mermaid_raw is None

    def test_state_after_submission(self):
        """Test state after PDF submission (Step 1)."""
        state = MindmapState(pdf_source="https://example.com/paper.pdf")
        state.task_id = "task_abc"

        assert state.task_id == "task_abc"
        assert state.root_raw is None  # Not yet polled

    def test_state_after_polling(self):
        """Test state after MinerU polling (Step 2)."""
        state = MindmapState(pdf_source="https://example.com/paper.pdf")
        state.task_id = "task_abc"
        state.root_raw = {"pdf_info": [{"page_idx": 0}]}

        assert state.task_id == "task_abc"
        assert state.root_raw is not None
        assert state.root is None  # Not yet parsed

    def test_state_after_sttf_generation(self):
        """Test state after STTF generation (Step 4)."""
        state = MindmapState(pdf_source="test.pdf")
        state.task_id = "task_abc"
        state.root_raw = {"pdf_info": []}
        state.sttf_full_text = "[P1.B1] Introduction"
        state.source_map = {"P1.B1": {"text": "Introduction", "page": 1}}

        assert state.sttf_full_text is not None
        assert state.source_map is not None
        assert len(state.source_map) == 1

    def test_state_with_error(self):
        """Test state with error tracking."""
        state = MindmapState(pdf_source="test.pdf")
        state.validation_report = "Authentication failed"
        state.retries = 3

        assert state.validation_report == "Authentication failed"
        assert state.retries == 3
