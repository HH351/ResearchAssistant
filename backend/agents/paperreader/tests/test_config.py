"""Tests for configuration module."""
import os
from pathlib import Path
from unittest.mock import patch

import pytest

from paperreader.config import Settings


class TestSettings:
    """Test cases for Settings configuration."""

    def test_default_values(self):
        """Test default configuration values."""
        with patch.dict(os.environ, {}, clear=True):
            settings = Settings()
            assert settings.llm_base_url == "https://openrouter.ai/api/v1"
            assert settings.llm_model == "gpt-4o-mini"
            assert settings.request_timeout == 30
            assert settings.poll_max_retry == 40
            assert settings.download_dir == "data/downloads"
            assert settings.upload_temp_dir == "data/uploads"
            assert settings.log_level == "INFO"

    def test_environment_variable_loading(self):
        """Test loading configuration from environment variables."""
        env_vars = {
            "MINERU_TOKEN": "test-mineru-token",
            "LLM_API_KEY": "test-llm-key",
            "LLM_BASE_URL": "https://custom-llm.com/api",
            "LLM_MODEL": "gpt-4",
            "REQUEST_TIMEOUT": "60",
            "POLL_MAX_RETRY": "20",
            "DOWNLOAD_DIR": "custom/downloads",
            "UPLOAD_TEMP_DIR": "custom/uploads",
            "LOG_LEVEL": "DEBUG",
        }
        with patch.dict(os.environ, env_vars, clear=True):
            settings = Settings()
            assert settings.mineru_token == "test-mineru-token"
            assert settings.llm_api_key == "test-llm-key"
            assert settings.llm_base_url == "https://custom-llm.com/api"
            assert settings.llm_model == "gpt-4"
            assert settings.request_timeout == 60
            assert settings.poll_max_retry == 20
            assert settings.download_dir == "custom/downloads"
            assert settings.upload_temp_dir == "custom/uploads"
            assert settings.log_level == "DEBUG"

    def test_case_insensitive_env_vars(self):
        """Test that environment variables are case-insensitive."""
        env_vars = {
            "mineru_token": "test-token-lowercase",
            "llm_api_key": "test-key-lowercase",
        }
        with patch.dict(os.environ, env_vars, clear=True):
            settings = Settings()
            assert settings.mineru_token == "test-token-lowercase"
            assert settings.llm_api_key == "test-key-lowercase"

    def test_ensure_directories(self, tmp_path):
        """Test directory creation."""
        download_dir = tmp_path / "downloads"
        upload_dir = tmp_path / "uploads"

        env_vars = {
            "DOWNLOAD_DIR": str(download_dir),
            "UPLOAD_TEMP_DIR": str(upload_dir),
        }

        with patch.dict(os.environ, env_vars, clear=True):
            settings = Settings()

            # Directories should not exist yet
            assert not download_dir.exists()
            assert not upload_dir.exists()

            # Call ensure_directories
            settings.ensure_directories()

            # Directories should now exist
            assert download_dir.exists()
            assert download_dir.is_dir()
            assert upload_dir.exists()
            assert upload_dir.is_dir()

    def test_ensure_directories_idempotent(self, tmp_path):
        """Test that ensure_directories can be called multiple times safely."""
        download_dir = tmp_path / "downloads"
        upload_dir = tmp_path / "uploads"

        env_vars = {
            "DOWNLOAD_DIR": str(download_dir),
            "UPLOAD_TEMP_DIR": str(upload_dir),
        }

        with patch.dict(os.environ, env_vars, clear=True):
            settings = Settings()

            # Call ensure_directories multiple times
            settings.ensure_directories()
            settings.ensure_directories()
            settings.ensure_directories()

            # Directories should still exist
            assert download_dir.exists()
            assert upload_dir.exists()

    def test_ensure_directories_creates_nested_paths(self, tmp_path):
        """Test that ensure_directories creates nested directory structures."""
        nested_dir = tmp_path / "level1" / "level2" / "level3"

        env_vars = {
            "DOWNLOAD_DIR": str(nested_dir),
            "UPLOAD_TEMP_DIR": str(tmp_path / "simple"),
        }

        with patch.dict(os.environ, env_vars, clear=True):
            settings = Settings()
            settings.ensure_directories()

            assert nested_dir.exists()
            assert nested_dir.is_dir()

    def test_empty_credentials(self, tmp_path, monkeypatch):
        """Test that credentials default to empty strings when not provided."""
        # Change to a temporary directory without .env file
        monkeypatch.chdir(tmp_path)
        with patch.dict(os.environ, {}, clear=True):
            settings = Settings()
            assert settings.mineru_token == ""
            assert settings.llm_api_key == ""
