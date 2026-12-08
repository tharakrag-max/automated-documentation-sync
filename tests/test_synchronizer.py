"""
Unit tests for file synchronization
"""
import pytest
from unittest.mock import Mock, MagicMock, patch
from doc_sync.synchronizer import FileSynchronizer, MergeStrategy, SyncResult
from doc_sync.detector import ChangeSet
from doc_sync.github_client import GitHubClient


@pytest.fixture
def mock_github_client():
    """Mock GitHub client"""
    client = Mock(spec=GitHubClient)
    return client


@pytest.fixture
def mock_repo():
    """Mock GitHub repository"""
    repo = MagicMock()
    repo.name = "test-repo"
    return repo


@pytest.fixture
def sample_changes():
    """Sample ChangeSet"""
    return ChangeSet(
        added=["docs/new.md"],
        modified=["README.md"],
        deleted=["docs/old.md"],
        unchanged=[]
    )


@pytest.fixture
def sample_files():
    """Sample source files"""
    return {
        "docs/new.md": "# New documentation",
        "README.md": "# Updated README"
    }


def test_validate_file_size_valid(mock_github_client):
    """Test file size validation with valid file"""
    sync = FileSynchronizer(mock_github_client)
    content = "Small file content"

    result = sync.validate_file_size(content)
    assert result is True


def test_validate_file_size_too_large(mock_github_client):
    """Test file size validation with oversized file"""
    sync = FileSynchronizer(mock_github_client, max_file_size_mb=1)
    # Create content larger than 1MB
    content = "x" * (2 * 1024 * 1024)  # 2MB

    with pytest.raises(ValueError, match="exceeds maximum"):
        sync.validate_file_size(content)


def test_create_sync_branch(mock_github_client, mock_repo):
    """Test sync branch creation"""
    sync = FileSynchronizer(mock_github_client)

    branch_name = sync.create_sync_branch(mock_repo, "main")

    assert branch_name.startswith("doc-sync/auto-")
    mock_github_client.create_branch.assert_called_once()


def test_create_sync_branch_dry_run(mock_github_client, mock_repo):
    """Test sync branch creation in dry-run mode"""
    sync = FileSynchronizer(mock_github_client, dry_run=True)

    branch_name = sync.create_sync_branch(mock_repo, "main")

    assert branch_name.startswith("doc-sync/auto-")
    mock_github_client.create_branch.assert_not_called()


def test_three_way_merge_no_base(mock_github_client):
    """Test three-way merge with no base content"""
    sync = FileSynchronizer(mock_github_client)

    source = "# Source content"
    target = "# Target content"
    result = sync.three_way_merge(source, target, None)

    assert result == source


def test_three_way_merge_target_unchanged(mock_github_client):
    """Test three-way merge when target is unchanged"""
    sync = FileSynchronizer(mock_github_client)

    source = "# New source"
    target = "# Old content"
    base = "# Old content"

    result = sync.three_way_merge(source, target, base)
    assert result == source


def test_three_way_merge_conflict(mock_github_client):
    """Test three-way merge with conflict (target changed)"""
    sync = FileSynchronizer(mock_github_client)

    source = "# Source changes"
    target = "# Target changes"
    base = "# Original"

    result = sync.three_way_merge(source, target, base)
    # For MVP, we prefer source
    assert result == source


def test_sync_files_no_changes(mock_github_client, mock_repo):
    """Test sync with no changes"""
    sync = FileSynchronizer(mock_github_client)
    changes = ChangeSet(added=[], modified=[], deleted=[], unchanged=["README.md"])

    result = sync.sync_files(changes, {}, mock_repo, "main", "owner/source")

    assert result.success is True
    assert result.files_synced == 0


def test_sync_files_added(mock_github_client, mock_repo):
    """Test sync with added files"""
    sync = FileSynchronizer(mock_github_client)
    changes = ChangeSet(added=["new.md"], modified=[], deleted=[], unchanged=[])
    source_files = {"new.md": "# New file"}

    result = sync.sync_files(changes, source_files, mock_repo, "main", "owner/source")

    assert result.success is True
    assert result.files_added == 1
    assert result.files_synced == 1
    mock_github_client.update_file.assert_called_once()


def test_sync_files_modified(mock_github_client, mock_repo):
    """Test sync with modified files"""
    sync = FileSynchronizer(mock_github_client)
    changes = ChangeSet(added=[], modified=["README.md"], deleted=[], unchanged=[])
    source_files = {"README.md": "# Updated"}

    result = sync.sync_files(changes, source_files, mock_repo, "main", "owner/source")

    assert result.success is True
    assert result.files_modified == 1
    mock_github_client.update_file.assert_called_once()


def test_sync_files_deleted(mock_github_client, mock_repo):
    """Test sync with deleted files"""
    sync = FileSynchronizer(mock_github_client)
    changes = ChangeSet(added=[], modified=[], deleted=["old.md"], unchanged=[])

    result = sync.sync_files(changes, {}, mock_repo, "main", "owner/source")

    assert result.success is True
    assert result.files_deleted == 1
    mock_github_client.delete_file.assert_called_once()


def test_sync_files_dry_run(mock_github_client, mock_repo):
    """Test sync in dry-run mode"""
    sync = FileSynchronizer(mock_github_client, dry_run=True)
    changes = ChangeSet(added=["new.md"], modified=[], deleted=[], unchanged=[])
    source_files = {"new.md": "# New"}

    result = sync.sync_files(changes, source_files, mock_repo, "main", "owner/source")

    assert result.success is True
    mock_github_client.update_file.assert_not_called()


def test_sync_files_error_handling(mock_github_client, mock_repo):
    """Test sync error handling"""
    sync = FileSynchronizer(mock_github_client)
    changes = ChangeSet(added=["new.md"], modified=[], deleted=[], unchanged=[])
    source_files = {"new.md": "# New"}

    # Simulate error
    from doc_sync.github_client import GitHubClientError
    mock_github_client.create_branch.side_effect = GitHubClientError("Test error")

    result = sync.sync_files(changes, source_files, mock_repo, "main", "owner/source")

    assert result.success is False
    assert result.error is not None


def test_merge_strategy_source_wins(mock_github_client):
    """Test source wins merge strategy"""
    sync = FileSynchronizer(mock_github_client, merge_strategy="source_wins")

    assert sync.merge_strategy == MergeStrategy.SOURCE_WINS


def test_merge_strategy_three_way(mock_github_client):
    """Test three-way merge strategy"""
    sync = FileSynchronizer(mock_github_client, merge_strategy="three_way")

    assert sync.merge_strategy == MergeStrategy.THREE_WAY
