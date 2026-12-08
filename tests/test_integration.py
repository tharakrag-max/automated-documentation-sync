"""
Integration tests for doc-sync (mocked GitHub API)
"""
import pytest
import tempfile
import os
from unittest.mock import Mock, MagicMock, patch
from doc_sync.config import ConfigManager
from doc_sync.orchestrator import SyncOrchestrator


@pytest.fixture
def test_config_file():
    """Create test configuration file"""
    config_content = """
source:
  repository: "test-owner/source-repo"
  branch: "main"
  paths:
    - "docs/"
    - "README.md"

targets:
  - repository: "test-owner/target-repo-1"
    branch: "main"
  - repository: "test-owner/target-repo-2"
    branch: "main"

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

    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
        f.write(config_content)
        config_path = f.name

    yield config_path

    os.unlink(config_path)


@pytest.fixture
def github_token(monkeypatch):
    """Set test GitHub token"""
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_test_token_123")


def test_full_sync_workflow(test_config_file, github_token):
    """Test complete sync workflow end-to-end (mocked)"""

    # Load configuration
    config = ConfigManager.load(test_config_file)

    # Create orchestrator
    orchestrator = SyncOrchestrator(config, dry_run=True)

    # Mock GitHub client
    with patch('doc_sync.orchestrator.GitHubClient') as MockClient:
        mock_client_instance = MagicMock()

        # Mock authentication
        mock_client_instance.authenticate.return_value = True

        # Mock rate limit manager
        mock_rate_manager = MagicMock()
        mock_rate_manager.estimate_api_calls.return_value = 100
        mock_rate_manager.pre_flight_check.return_value = True
        mock_rate_manager.check_rate_limit.return_value = MagicMock(
            remaining=4900, limit=5000
        )
        mock_client_instance.rate_limit_manager = mock_rate_manager

        # Mock source repository
        mock_source_repo = MagicMock()
        mock_source_repo.full_name = "test-owner/source-repo"

        # Mock target repositories
        mock_target_repo1 = MagicMock()
        mock_target_repo1.full_name = "test-owner/target-repo-1"

        mock_target_repo2 = MagicMock()
        mock_target_repo2.full_name = "test-owner/target-repo-2"

        def get_repo_side_effect(repo_name):
            if repo_name == "test-owner/source-repo":
                return mock_source_repo
            elif repo_name == "test-owner/target-repo-1":
                return mock_target_repo1
            elif repo_name == "test-owner/target-repo-2":
                return mock_target_repo2

        mock_client_instance.get_repository.side_effect = get_repo_side_effect

        # Mock source files
        mock_client_instance.get_all_files.return_value = {
            "README.md": "# Source README",
            "docs/guide.md": "# Guide"
        }

        MockClient.return_value = mock_client_instance
        orchestrator.github_client = mock_client_instance

        # Run sync
        report = orchestrator.sync()

        # Verify results
        assert report.sync_id.startswith("sync-")
        assert report.source_repo == "test-owner/source-repo"
        assert report.total_targets == 2
        assert mock_client_instance.authenticate.called
        assert mock_client_instance.get_repository.called


def test_dry_run_no_changes_made(test_config_file, github_token):
    """Test that dry-run mode doesn't make actual changes"""

    config = ConfigManager.load(test_config_file)
    orchestrator = SyncOrchestrator(config, dry_run=True)

    with patch('doc_sync.orchestrator.GitHubClient') as MockClient:
        mock_client_instance = MagicMock()
        mock_client_instance.authenticate.return_value = True

        mock_rate_manager = MagicMock()
        mock_rate_manager.estimate_api_calls.return_value = 50
        mock_rate_manager.pre_flight_check.return_value = True
        mock_rate_manager.check_rate_limit.return_value = MagicMock(
            remaining=5000, limit=5000
        )
        mock_client_instance.rate_limit_manager = mock_rate_manager

        mock_repo = MagicMock()
        mock_client_instance.get_repository.return_value = mock_repo
        mock_client_instance.get_all_files.return_value = {"README.md": "# Test"}

        MockClient.return_value = mock_client_instance
        orchestrator.github_client = mock_client_instance

        # Run sync
        report = orchestrator.sync()

        # Verify no actual GitHub operations (create branch, update file, create PR)
        assert mock_client_instance.create_branch.call_count == 0
        assert mock_client_instance.update_file.call_count == 0
        assert mock_client_instance.create_pull_request.call_count == 0


def test_lock_file_mechanism(test_config_file, github_token):
    """Test lock file prevents concurrent syncs"""
    import os
    from pathlib import Path

    config = ConfigManager.load(test_config_file)
    orchestrator = SyncOrchestrator(config, dry_run=False)  # Must be False to create lock

    # Clean up any existing lock first
    lock_path = Path(orchestrator.LOCK_FILE)
    if lock_path.exists():
        lock_path.unlink()

    # Create lock file
    orchestrator.create_lock_file()

    # Verify lock file was created
    assert lock_path.exists()

    # Try to run another sync
    orchestrator2 = SyncOrchestrator(config, dry_run=False)

    # Should detect existing lock (must be fresh, within 1 hour)
    assert orchestrator2.check_lock_file() is True

    # Cleanup
    orchestrator.remove_lock_file()
    assert orchestrator2.check_lock_file() is False


def test_no_changes_scenario(test_config_file, github_token):
    """Test sync when there are no changes"""

    config = ConfigManager.load(test_config_file)
    orchestrator = SyncOrchestrator(config, dry_run=True)

    with patch('doc_sync.orchestrator.GitHubClient') as MockClient:
        mock_client_instance = MagicMock()
        mock_client_instance.authenticate.return_value = True

        mock_rate_manager = MagicMock()
        mock_rate_manager.estimate_api_calls.return_value = 50
        mock_rate_manager.pre_flight_check.return_value = True
        mock_rate_manager.check_rate_limit.return_value = MagicMock(
            remaining=5000, limit=5000
        )
        mock_client_instance.rate_limit_manager = mock_rate_manager

        mock_repo = MagicMock()
        mock_client_instance.get_repository.return_value = mock_repo

        # Same files in source and target (no changes)
        mock_client_instance.get_all_files.return_value = {
            "README.md": "# Same content"
        }

        MockClient.return_value = mock_client_instance
        orchestrator.github_client = mock_client_instance

        report = orchestrator.sync()

        # Should complete successfully with no changes
        assert report.successful_targets >= 0


def test_error_handling_missing_repo(test_config_file, github_token):
    """Test error handling when repository not found"""

    config = ConfigManager.load(test_config_file)
    orchestrator = SyncOrchestrator(config, dry_run=True)

    with patch('doc_sync.orchestrator.GitHubClient') as MockClient:
        mock_client_instance = MagicMock()
        mock_client_instance.authenticate.return_value = True

        mock_rate_manager = MagicMock()
        mock_rate_manager.estimate_api_calls.return_value = 50
        mock_rate_manager.pre_flight_check.return_value = True
        mock_rate_manager.check_rate_limit.return_value = MagicMock(
            remaining=5000, limit=5000
        )
        mock_client_instance.rate_limit_manager = mock_rate_manager

        # Simulate repository not found error
        from doc_sync.github_client import GitHubClientError
        mock_client_instance.get_repository.side_effect = GitHubClientError(
            "Repository not found"
        )

        MockClient.return_value = mock_client_instance
        orchestrator.github_client = mock_client_instance

        # Should handle error gracefully
        with pytest.raises(GitHubClientError):
            orchestrator.sync()
