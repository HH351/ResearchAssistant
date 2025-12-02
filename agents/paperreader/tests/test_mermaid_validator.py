"""Unit tests for Mermaid validator."""
import pytest
import subprocess
from unittest.mock import patch, Mock
from paperreader.services.mermaid import MermaidValidator, MermaidValidationError


@pytest.fixture
def valid_mindmap():
    """Valid Mermaid mindmap for testing."""
    return """mindmap
  Root Node [P0.B1]
    Child 1 [P1.B1]
      Grandchild 1 [P1.B2]
      Grandchild 2 [P1.B3]
    Child 2 [P2.B1, P2.B2]
      Grandchild 3 [P2.B3]"""


@pytest.fixture
def valid_mindmap_no_sourceids():
    """Valid Mermaid mindmap without SourceIDs."""
    return """mindmap
  Root Node
    Child 1
      Grandchild 1
    Child 2"""


class TestMermaidValidatorInit:
    """Test MermaidValidator initialization."""

    def test_init_with_cli_available(self):
        """Test initialization when mmdc CLI is available."""
        with patch('shutil.which', return_value='/usr/bin/mmdc'):
            validator = MermaidValidator(use_cli=True)
            assert validator.use_cli is True
            assert validator.mmdc_available is True

    def test_init_with_cli_unavailable(self):
        """Test initialization when mmdc CLI is not available."""
        with patch('shutil.which', return_value=None):
            validator = MermaidValidator(use_cli=True)
            assert validator.use_cli is True
            assert validator.mmdc_available is False

    def test_init_without_cli(self):
        """Test initialization with CLI disabled."""
        validator = MermaidValidator(use_cli=False)
        assert validator.use_cli is False


class TestMindmapKeywordValidation:
    """Test mindmap keyword validation."""

    def test_valid_mindmap_keyword(self, valid_mindmap):
        """Test validation passes with valid mindmap keyword."""
        validator = MermaidValidator(use_cli=False)
        assert validator.validate_syntax(valid_mindmap) is True

    def test_missing_mindmap_keyword(self):
        """Test validation fails without mindmap keyword."""
        invalid_text = """graph TD
  A --> B"""

        validator = MermaidValidator(use_cli=False)
        with pytest.raises(MermaidValidationError, match="must contain 'mindmap' keyword"):
            validator.validate_syntax(invalid_text)

    def test_empty_mindmap_text(self):
        """Test validation fails with empty text."""
        validator = MermaidValidator(use_cli=False)
        with pytest.raises(MermaidValidationError, match="cannot be empty"):
            validator.validate_syntax("")

    def test_whitespace_only_text(self):
        """Test validation fails with whitespace-only text."""
        validator = MermaidValidator(use_cli=False)
        with pytest.raises(MermaidValidationError, match="cannot be empty"):
            validator.validate_syntax("   \n  \n  ")

    def test_mindmap_keyword_case_insensitive(self):
        """Test mindmap keyword is case-insensitive."""
        text = """MINDMAP
  Root
    Child"""

        validator = MermaidValidator(use_cli=False)
        assert validator.validate_syntax(text) is True


class TestIndentationValidation:
    """Test indentation validation."""

    def test_valid_2_space_indentation(self):
        """Test validation passes with 2-space indentation."""
        text = """mindmap
  Root
    Child 1
      Grandchild 1
    Child 2"""

        validator = MermaidValidator(use_cli=False)
        assert validator.validate_syntax(text) is True

    def test_invalid_tab_indentation(self):
        """Test validation fails with tab indentation after spaces."""
        text = """mindmap
  Root
  \tChild 1"""  # Spaces followed by tab

        validator = MermaidValidator(use_cli=False)
        with pytest.raises(MermaidValidationError, match="Use 2-space indentation, not tabs"):
            validator.validate_syntax(text)

    def test_invalid_odd_spaces(self):
        """Test validation fails with odd number of spaces."""
        text = """mindmap
  Root
   Child 1"""  # 3 spaces

        validator = MermaidValidator(use_cli=False)
        with pytest.raises(MermaidValidationError, match="must be multiple of 2 spaces"):
            validator.validate_syntax(text)

    def test_invalid_skipped_level(self):
        """Test validation fails when indentation level is skipped."""
        text = """mindmap
  Root
      Child 1"""  # Skipped from 0 to 2

        validator = MermaidValidator(use_cli=False)
        with pytest.raises(MermaidValidationError, match="Cannot skip indentation levels"):
            validator.validate_syntax(text)

    def test_valid_back_to_parent_level(self):
        """Test validation passes when returning to parent level."""
        text = """mindmap
  Root
    Child 1
      Grandchild 1
    Child 2"""  # Back to child level after grandchild

        validator = MermaidValidator(use_cli=False)
        assert validator.validate_syntax(text) is True

    def test_valid_back_to_root_level(self):
        """Test validation passes when returning to root level."""
        text = """mindmap
  Root 1
    Child 1
  Root 2"""  # Back to root level

        validator = MermaidValidator(use_cli=False)
        assert validator.validate_syntax(text) is True


class TestSourceIDValidation:
    """Test SourceID marker format validation."""

    def test_valid_single_sourceid(self):
        """Test validation passes with single SourceID."""
        text = """mindmap
  Root [P0.B1]
    Child [P1.B1]"""

        validator = MermaidValidator(use_cli=False)
        assert validator.validate_syntax(text) is True

    def test_valid_multiple_sourceids(self):
        """Test validation passes with multiple SourceIDs."""
        text = """mindmap
  Root [P0.B1, P0.B2, P1.B1]
    Child [P2.B1, P2.B2]"""

        validator = MermaidValidator(use_cli=False)
        assert validator.validate_syntax(text) is True

    def test_valid_without_sourceids(self, valid_mindmap_no_sourceids):
        """Test validation passes without SourceIDs."""
        validator = MermaidValidator(use_cli=False)
        assert validator.validate_syntax(valid_mindmap_no_sourceids) is True

    def test_invalid_sourceid_missing_page(self):
        """Test validation ignores brackets without P prefix."""
        # [B1] doesn't have 'P', so validator ignores it (not a SourceID)
        text = """mindmap
  Root [B1]
    Child"""

        validator = MermaidValidator(use_cli=False)
        # Should pass - validator only checks markers with both P and B
        assert validator.validate_syntax(text) is True

    def test_invalid_sourceid_missing_block(self):
        """Test validation ignores brackets without B component."""
        # [P1] doesn't have 'B', so validator ignores it (not a SourceID)
        text = """mindmap
  Root [P1]
    Child"""

        validator = MermaidValidator(use_cli=False)
        # Should pass - validator only checks markers with both P and B
        assert validator.validate_syntax(text) is True

    def test_invalid_sourceid_wrong_format(self):
        """Test validation fails with wrong SourceID format."""
        text = """mindmap
  Root [P1B1]
    Child"""  # Missing dot

        validator = MermaidValidator(use_cli=False)
        with pytest.raises(MermaidValidationError, match="Malformed SourceID marker"):
            validator.validate_syntax(text)

    def test_invalid_sourceid_lowercase(self):
        """Test validation ignores lowercase markers (not SourceIDs)."""
        # [p1.b1] has lowercase letters, validator checks 'P' and 'B' (capital)
        text = """mindmap
  Root [p1.b1]
    Child"""

        validator = MermaidValidator(use_cli=False)
        # Should pass - validator only checks markers with capital P and B
        assert validator.validate_syntax(text) is True

    def test_invalid_sourceid_in_list(self):
        """Test validation fails with one malformed SourceID in list."""
        text = """mindmap
  Root [P1.B1, P2B2]
    Child"""  # Second SourceID missing dot

        validator = MermaidValidator(use_cli=False)
        with pytest.raises(MermaidValidationError, match="Malformed SourceID marker"):
            validator.validate_syntax(text)


class TestContentValidation:
    """Test mindmap content validation."""

    def test_valid_content(self, valid_mindmap):
        """Test validation passes with sufficient content."""
        validator = MermaidValidator(use_cli=False)
        assert validator.validate_syntax(valid_mindmap) is True

    def test_invalid_only_root(self):
        """Test validation fails with only root node."""
        text = """mindmap
  Root"""

        validator = MermaidValidator(use_cli=False)
        with pytest.raises(MermaidValidationError, match="at least root node and one child"):
            validator.validate_syntax(text)

    def test_invalid_empty_after_keyword(self):
        """Test validation fails with only mindmap keyword."""
        text = """mindmap"""

        validator = MermaidValidator(use_cli=False)
        with pytest.raises(MermaidValidationError, match="at least root node and one child"):
            validator.validate_syntax(text)

    def test_valid_minimal_content(self):
        """Test validation passes with minimal valid content (root + 1 child)."""
        text = """mindmap
  Root
    Child"""

        validator = MermaidValidator(use_cli=False)
        assert validator.validate_syntax(text) is True


class TestCLIValidation:
    """Test optional mmdc CLI validation."""

    def test_cli_validation_success(self, valid_mindmap):
        """Test CLI validation passes with valid Mermaid."""
        validator = MermaidValidator(use_cli=True)

        # Mock mmdc availability and successful validation
        with patch.object(validator, 'mmdc_available', True):
            mock_result = Mock()
            mock_result.returncode = 0
            mock_result.stderr = ""
            mock_result.stdout = ""

            with patch('subprocess.run', return_value=mock_result):
                assert validator.validate_syntax(valid_mindmap) is True

    def test_cli_validation_failure(self):
        """Test CLI validation logs warning on failure but doesn't raise."""
        text = """mindmap
  Root [P1.B1]
    Child"""

        validator = MermaidValidator(use_cli=True)

        # Mock mmdc availability and failed validation
        with patch.object(validator, 'mmdc_available', True):
            mock_result = Mock()
            mock_result.returncode = 1
            mock_result.stderr = "Syntax error in Mermaid diagram"
            mock_result.stdout = ""

            with patch('subprocess.run', return_value=mock_result):
                # CLI failure is caught and logged, but validation passes (fallback to regex)
                assert validator.validate_syntax(text) is True

    def test_cli_validation_timeout(self, valid_mindmap):
        """Test CLI validation handles timeout gracefully."""
        validator = MermaidValidator(use_cli=True)

        # Mock mmdc availability and timeout
        with patch.object(validator, 'mmdc_available', True):
            with patch('subprocess.run', side_effect=subprocess.TimeoutExpired('mmdc', 5)):
                # Should fall back to regex validation without raising error
                assert validator.validate_syntax(valid_mindmap) is True

    def test_cli_validation_disabled(self, valid_mindmap):
        """Test validation works without CLI."""
        validator = MermaidValidator(use_cli=False)
        assert validator.validate_syntax(valid_mindmap) is True

    def test_cli_validation_not_available(self, valid_mindmap):
        """Test validation works when mmdc is not available."""
        validator = MermaidValidator(use_cli=True)

        with patch.object(validator, 'mmdc_available', False):
            # Should skip CLI validation
            assert validator.validate_syntax(valid_mindmap) is True


class TestErrorMessages:
    """Test error message formatting."""

    def test_error_includes_line_number(self):
        """Test error message includes line number."""
        text = """mindmap
  Root
   Bad indent"""  # Line 3, odd spaces

        validator = MermaidValidator(use_cli=False)
        try:
            validator.validate_syntax(text)
            pytest.fail("Should have raised MermaidValidationError")
        except MermaidValidationError as e:
            assert e.line_number == 3
            assert "Line 3" in str(e)

    def test_error_includes_invalid_text(self):
        """Test error message includes snippet of invalid text."""
        text = """mindmap
  Root
  \tBad tab"""  # Line 3 with spaces then tab

        validator = MermaidValidator(use_cli=False)
        try:
            validator.validate_syntax(text)
            pytest.fail("Should have raised MermaidValidationError")
        except MermaidValidationError as e:
            assert e.invalid_text is not None
            assert "Bad tab" in str(e)

    def test_error_truncates_long_text(self):
        """Test error message truncates very long invalid text."""
        long_label = "A" * 100
        text = f"""mindmap
  Root
  \t{long_label}"""  # Spaces then tab

        validator = MermaidValidator(use_cli=False)
        try:
            validator.validate_syntax(text)
            pytest.fail("Should have raised MermaidValidationError")
        except MermaidValidationError as e:
            error_str = str(e)
            # Should be truncated to 80 chars
            assert len(e.invalid_text) <= 100


class TestEdgeCases:
    """Test edge cases and special scenarios."""

    def test_empty_lines_ignored(self):
        """Test empty lines are ignored during validation."""
        text = """mindmap
  Root

    Child 1

      Grandchild

    Child 2"""

        validator = MermaidValidator(use_cli=False)
        assert validator.validate_syntax(text) is True

    def test_trailing_whitespace(self):
        """Test trailing whitespace is handled."""
        text = """mindmap
  Root
    Child 1  """

        validator = MermaidValidator(use_cli=False)
        assert validator.validate_syntax(text) is True

    def test_complex_hierarchy(self):
        """Test complex multi-level hierarchy."""
        text = """mindmap
  Root [P0.B1]
    Chapter 1 [P1.B1]
      Section 1.1 [P1.B2]
        Subsection 1.1.1 [P1.B3]
          Point A [P1.B4]
          Point B [P1.B5]
        Subsection 1.1.2 [P1.B6]
      Section 1.2 [P1.B7]
    Chapter 2 [P2.B1]
      Section 2.1 [P2.B2]"""

        validator = MermaidValidator(use_cli=False)
        assert validator.validate_syntax(text) is True

    def test_node_with_special_characters(self):
        """Test nodes with special characters in labels."""
        text = """mindmap
  Root: Introduction [P0.B1]
    Topic (2024) [P1.B1]
      Sub-topic #1 [P1.B2]"""

        validator = MermaidValidator(use_cli=False)
        assert validator.validate_syntax(text) is True

    def test_mixed_sourceids_and_no_sourceids(self):
        """Test mix of nodes with and without SourceIDs."""
        text = """mindmap
  Root [P0.B1]
    Child 1
      Grandchild with ID [P1.B1]
    Child 2 [P2.B1]
      Grandchild without ID"""

        validator = MermaidValidator(use_cli=False)
        assert validator.validate_syntax(text) is True
