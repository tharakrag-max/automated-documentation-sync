"""
Unit tests for configuration management
"""
import pytest
import tempfile
import os
from pathlib import Path
from doc_sync.config import ConfigManager, ConfigError


@pytest.fixture
def valid_config_yaml():
    """Valid configuration YAML"""
    return """
source:
  repository: "owner/source-repo"
  branch: "main"
  paths:
    - "docs/"
    - "README.md"

targets:
  - repository: "owner/target-repo-1"
    branch: "main"
  - repository: "owner/target-repo-2"
    branch: "develop"

sync:
  merge_strategy: "three_way"
  conflict_behavior: "create_pr"
  create_pr: true
  pr_labels: ["documentation", "automated"]
  max_file_size_mb: 10

state:
  track_sync: true
  state_file: ".doc-sync-state.json"
"""


@pytest.fixture
def github_token(monkeypatch):
    """Set GITHUB_TOKEN environment variable"""
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_test_token_123")


def test_load_valid_config(valid_config_yaml, github_token):
    """Test loading a valid configuration file"""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
        f.write(valid_config_yaml)
        config_path = f.name

    try:
        config = ConfigManager.load(config_path)

        assert config.source.repository == "owner/source-repo"
        assert config.source.branch == "main"
        assert len(config.source.paths) == 2
        assert len(config.targets) == 2
        assert config.targets[0].repository == "owner/target-repo-1"
        assert config.sync.merge_strategy == "three_way"
        assert config.github_token == "ghp_test_token_123"

    finally:
        os.unlink(config_path)


def test_missing_config_file():
    """Test loading non-existent configuration file"""
    with pytest.raises(ConfigError, match="Configuration file not found"):
        ConfigManager.load("nonexistent.yaml")


def test_invalid_yaml():
    """Test loading invalid YAML"""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
        f.write("invalid: yaml: content: [")
        config_path = f.name

    try:
        with pytest.raises(ConfigError, match="Invalid YAML format"):
            ConfigManager.load(config_path)
    finally:
        os.unlink(config_path)


def test_missing_github_token(valid_config_yaml, monkeypatch):
    """Test loading config without GITHUB_TOKEN"""
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)

    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
        f.write(valid_config_yaml)
        config_path = f.name

    try:
        with pytest.raises(ConfigError, match="GITHUB_TOKEN environment variable not set"):
            ConfigManager.load(config_path)
    finally:
        os.unlink(config_path)


def test_invalid_repository_format(github_token):
    """Test configuration with invalid repository format"""
    invalid_config = """
source:
  repository: "invalid-format"
  branch: "main"
  paths: ["docs/"]

targets:
  - repository: "owner/repo"
    branch: "main"
"""

    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
        f.write(invalid_config)
        config_path = f.name

    try:
        with pytest.raises(ConfigError, match="Invalid source repository format"):
            ConfigManager.load(config_path)
    finally:
        os.unlink(config_path)


def test_missing_required_fields(github_token):
    """Test configuration with missing required fields"""
    invalid_config = """
source:
  repository: "owner/repo"
  branch: "main"
  paths: []

targets: []
"""

    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
        f.write(invalid_config)
        config_path = f.name

    try:
        with pytest.raises(ConfigError):
            ConfigManager.load(config_path)
    finally:
        os.unlink(config_path)


def test_validate_file(valid_config_yaml, github_token):
    """Test configuration file validation"""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
        f.write(valid_config_yaml)
        config_path = f.name

    try:
        result = ConfigManager.validate_file(config_path)
        assert result is True
    finally:
        os.unlink(config_path)
