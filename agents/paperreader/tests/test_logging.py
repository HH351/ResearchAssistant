"""Tests for logging configuration module."""
import logging

import pytest

from paperreader.utils.logging_config import setup_logging


class TestLoggingConfig:
    """Test cases for logging configuration."""

    def test_setup_logging_default_level(self):
        """Test logging setup with default INFO level."""
        setup_logging()
        root_logger = logging.getLogger()

        # Root logger should be set to INFO level
        assert root_logger.level == logging.INFO

    def test_setup_logging_debug_level(self):
        """Test logging setup with DEBUG level."""
        setup_logging("DEBUG")
        root_logger = logging.getLogger()

        # Root logger should be set to DEBUG level
        assert root_logger.level == logging.DEBUG

    def test_setup_logging_warning_level(self):
        """Test logging setup with WARNING level."""
        setup_logging("WARNING")
        root_logger = logging.getLogger()

        # Root logger should be set to WARNING level
        assert root_logger.level == logging.WARNING

    def test_setup_logging_error_level(self):
        """Test logging setup with ERROR level."""
        setup_logging("ERROR")
        root_logger = logging.getLogger()

        # Root logger should be set to ERROR level
        assert root_logger.level == logging.ERROR

    def test_setup_logging_critical_level(self):
        """Test logging setup with CRITICAL level."""
        setup_logging("CRITICAL")
        root_logger = logging.getLogger()

        # Root logger should be set to CRITICAL level
        assert root_logger.level == logging.CRITICAL

    def test_setup_logging_case_insensitive(self):
        """Test that log level is case-insensitive."""
        # Test lowercase
        setup_logging("debug")
        assert logging.getLogger().level == logging.DEBUG

        # Test uppercase
        setup_logging("DEBUG")
        assert logging.getLogger().level == logging.DEBUG

        # Test mixed case
        setup_logging("DeBuG")
        assert logging.getLogger().level == logging.DEBUG

    def test_setup_logging_invalid_level_defaults_to_info(self):
        """Test that invalid log level defaults to INFO."""
        setup_logging("INVALID_LEVEL")
        root_logger = logging.getLogger()

        # Should default to INFO level
        assert root_logger.level == logging.INFO

    def test_logging_format(self):
        """Test that logging format includes timestamp, level, and logger name."""
        setup_logging("INFO")
        root_logger = logging.getLogger()

        # Check that a handler exists
        assert len(root_logger.handlers) > 0

        # Check the format of the first handler
        handler = root_logger.handlers[0]
        assert handler.formatter is not None

        # Check format string contains expected components
        format_str = handler.formatter._fmt
        assert "%(asctime)s" in format_str
        assert "%(levelname)s" in format_str
        assert "%(name)s" in format_str
        assert "%(message)s" in format_str

    def test_logging_force_reconfiguration(self):
        """Test that setup_logging forces reconfiguration."""
        # Setup with INFO first
        setup_logging("INFO")
        assert logging.getLogger().level == logging.INFO

        # Reconfigure to DEBUG
        setup_logging("DEBUG")
        assert logging.getLogger().level == logging.DEBUG

        # Reconfigure back to INFO
        setup_logging("INFO")
        assert logging.getLogger().level == logging.INFO

    def test_logging_handler_configuration(self):
        """Test that handler is properly configured."""
        setup_logging("WARNING")
        root_logger = logging.getLogger()

        # Should have at least one handler
        assert len(root_logger.handlers) > 0

        # Handler should be a StreamHandler
        handler = root_logger.handlers[0]
        assert isinstance(handler, logging.StreamHandler)

    def test_level_propagates_to_child_loggers(self):
        """Test that log level affects child loggers."""
        setup_logging("WARNING")

        # Child logger should inherit level from root
        child_logger = logging.getLogger("paperreader.test")

        # Child logger's effective level should be WARNING
        assert child_logger.getEffectiveLevel() == logging.WARNING

        # Change to DEBUG
        setup_logging("DEBUG")
        assert child_logger.getEffectiveLevel() == logging.DEBUG
