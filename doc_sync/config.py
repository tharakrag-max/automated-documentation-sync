"""
Configuration management for doc-sync tool
"""
import os
import re
from pathlib import Path
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
import yaml
from doc_sync.logger import get_logger

logger = get_logger()


class ConfigError(Exception):
    """Configuration validation error"""
    pass


@dataclass
class SourceConfig:
    """Source repository configuration"""
    repository: str
    branch: str
    paths: List[str]


@dataclass
class TargetConfig:
    """Target repository configuration"""
    repository: str
    branch: str


@dataclass
class SyncConfig:
    """Sync behavior configuration"""
    merge_strategy: str = "three_way"
    conflict_behavior: str = "create_pr"
    create_pr: bool = True
    pr_labels: List[str] = None
    max_file_size_mb: int = 10

    def __post_init__(self):
        if self.pr_labels is None:
            self.pr_labels = ["documentation", "automated"]


@dataclass
class StateConfig:
    """State tracking configuration"""
    track_sync: bool = True
    state_file: str = ".doc-sync-state.json"


@dataclass
class Config:
    """Main configuration"""
    source: SourceConfig
    targets: List[TargetConfig]
    sync: SyncConfig
    state: StateConfig
    github_token: str


class ConfigManager:
    """Manages configuration loading and validation"""

    REPO_PATTERN = re.compile(r'^[\w\-\.]+/[\w\-\.]+$')
    VALID_MERGE_STRATEGIES = ["three_way", "source_wins", "manual_review"]
    VALID_CONFLICT_BEHAVIORS = ["auto_merge", "create_pr", "fail"]

    @classmethod
    def load(cls, config_path: str) -> Config:
        """
        Load and validate configuration from YAML file

        Args:
            config_path: Path to configuration file

        Returns:
            Validated Config object

        Raises:
            ConfigError: If configuration is invalid
        """
        logger.info(f"Loading configuration from {config_path}")

        # Check file exists
        if not Path(config_path).exists():
            raise ConfigError(f"Configuration file not found: {config_path}")

        # Load YAML
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                data = yaml.safe_load(f)
        except yaml.YAMLError as e:
            raise ConfigError(f"Invalid YAML format: {e}")

        # Validate and parse
        try:
            config = cls._parse_config(data)
            cls._validate_config(config)
            return config
        except KeyError as e:
            raise ConfigError(f"Missing required configuration field: {e}")
        except Exception as e:
            raise ConfigError(f"Configuration validation failed: {e}")

    @classmethod
    def _parse_config(cls, data: Dict[str, Any]) -> Config:
        """Parse configuration dictionary into Config object"""

        # Parse source
        source_data = data.get('source', {})
        source = SourceConfig(
            repository=source_data.get('repository'),
            branch=source_data.get('branch', 'main'),
            paths=source_data.get('paths', [])
        )

        # Parse targets
        targets_data = data.get('targets', [])
        targets = [
            TargetConfig(
                repository=t.get('repository'),
                branch=t.get('branch', 'main')
            )
            for t in targets_data
        ]

        # Parse sync config
        sync_data = data.get('sync', {})
        sync = SyncConfig(
            merge_strategy=sync_data.get('merge_strategy', 'three_way'),
            conflict_behavior=sync_data.get('conflict_behavior', 'create_pr'),
            create_pr=sync_data.get('create_pr', True),
            pr_labels=sync_data.get('pr_labels', ["documentation", "automated"]),
            max_file_size_mb=sync_data.get('max_file_size_mb', 10)
        )

        # Parse state config
        state_data = data.get('state', {})
        state = StateConfig(
            track_sync=state_data.get('track_sync', True),
            state_file=state_data.get('state_file', '.doc-sync-state.json')
        )

        # Get GitHub token from environment
        github_token = os.environ.get('GITHUB_TOKEN')
        if not github_token:
            raise ConfigError(
                "GITHUB_TOKEN environment variable not set. "
                "Please set it with: export GITHUB_TOKEN=ghp_xxxx"
            )

        return Config(
            source=source,
            targets=targets,
            sync=sync,
            state=state,
            github_token=github_token
        )

    @classmethod
    def _validate_config(cls, config: Config) -> None:
        """
        Validate configuration values

        Args:
            config: Config object to validate

        Raises:
            ConfigError: If validation fails
        """
        # Validate source repository
        if not config.source.repository:
            raise ConfigError("Source repository is required")
        if not cls.REPO_PATTERN.match(config.source.repository):
            raise ConfigError(
                f"Invalid source repository format: {config.source.repository}. "
                "Expected format: owner/repo"
            )

        # Validate source branch
        if not config.source.branch:
            raise ConfigError("Source branch is required")

        # Validate source paths
        if not config.source.paths:
            raise ConfigError("At least one source path is required")

        # Validate targets
        if not config.targets:
            raise ConfigError("At least one target repository is required")

        for target in config.targets:
            if not target.repository:
                raise ConfigError("Target repository is required")
            if not cls.REPO_PATTERN.match(target.repository):
                raise ConfigError(
                    f"Invalid target repository format: {target.repository}. "
                    "Expected format: owner/repo"
                )
            if not target.branch:
                raise ConfigError(f"Target branch is required for {target.repository}")

        # Validate merge strategy
        if config.sync.merge_strategy not in cls.VALID_MERGE_STRATEGIES:
            raise ConfigError(
                f"Invalid merge strategy: {config.sync.merge_strategy}. "
                f"Valid options: {', '.join(cls.VALID_MERGE_STRATEGIES)}"
            )

        # Validate conflict behavior
        if config.sync.conflict_behavior not in cls.VALID_CONFLICT_BEHAVIORS:
            raise ConfigError(
                f"Invalid conflict behavior: {config.sync.conflict_behavior}. "
                f"Valid options: {', '.join(cls.VALID_CONFLICT_BEHAVIORS)}"
            )

        # Validate max file size
        if config.sync.max_file_size_mb <= 0:
            raise ConfigError("max_file_size_mb must be greater than 0")

        logger.info("Configuration validated successfully")

    @classmethod
    def validate_file(cls, config_path: str) -> bool:
        """
        Validate configuration file without loading

        Args:
            config_path: Path to configuration file

        Returns:
            True if valid, raises ConfigError if invalid
        """
        try:
            cls.load(config_path)
            return True
        except ConfigError as e:
            logger.error(f"Configuration validation failed: {e}")
            raise
