"""
Unit tests for PR creation
"""
import pytest
from unittest.mock import Mock, MagicMock
from doc_sync.pr_creator import PRCreator, PRResult
from doc_sync.detector import ChangeSet
from doc_sync.synchronizer import SyncResult
from doc_sync.github_client import GitHubClient


@pytest.fixture
def mock_github_client():
    """Mock GitHub client"""
    client = Mock(spec=GitHubClient)
    return client


@pytest.fixture
def mock_repo():
    """Mock repository"""
    repo = MagicMock()
    repo.full_name = "owner/target-repo"
    return repo


@pytest.fixture
def sample_changes():
    """Sample ChangeSet"""
    return ChangeSet(
        added=["docs/new.md", "docs/guide.md"],
        modified=["README.md"],
        deleted=["docs/old.md"],
        unchanged=[]
    )


@pytest.fixture
def sample_sync_result():
    """Sample successful sync result"""
    return SyncResult(
        success=True,
        branch_name="doc-sync/auto-20261208-120000",
        files_synced=4,
        files_added=2,
        files_modified=1,
        files_deleted=1,
        conflicts_resolved=0
    )


def test_generate_pr_description(mock_github_client, sample_changes, sample_sync_result):
    """Test PR description generation"""
    pr_creator = PRCreator(mock_github_client)

    description = pr_creator.generate_pr_description(
        changes=sample_changes,
        source_repo="owner/source-repo",
        source_commit="abc123",
        sync_result=sample_sync_result
    )

    assert "owner/source-repo" in description
    assert "docs/new.md" in description
    assert "docs/guide.md" in description
    assert "README.md" in description
    assert "docs/old.md" in description
    assert "abc123" in description
    assert "**Files Synced**: 4" in description


def test_generate_pr_description_no_commit(mock_github_client, sample_changes, sample_sync_result):
    """Test PR description without source commit"""
    pr_creator = PRCreator(mock_github_client)

    description = pr_creator.generate_pr_description(
        changes=sample_changes,
        source_repo="owner/source-repo",
        source_commit=None,
        sync_result=sample_sync_result
    )

    assert "N/A" in description


def test_create_pr_success(mock_github_client, mock_repo, sample_changes, sample_sync_result):
    """Test successful PR creation"""
    pr_creator = PRCreator(mock_github_client)

    # Mock PR object
    mock_pr = MagicMock()
    mock_pr.html_url = "https://github.com/owner/repo/pull/42"
    mock_pr.number = 42
    mock_github_client.create_pull_request.return_value = mock_pr

    result = pr_creator.create_pr(
        target_repo=mock_repo,
        sync_result=sample_sync_result,
        changes=sample_changes,
        source_repo="owner/source-repo",
        source_commit="abc123",
        base_branch="main",
        labels=["documentation", "automated"]
    )

    assert result.success is True
    assert result.pr_url == "https://github.com/owner/repo/pull/42"
    assert result.pr_number == 42
    mock_github_client.create_pull_request.assert_called_once()
    mock_github_client.add_labels_to_pr.assert_called_once()


def test_create_pr_sync_failed(mock_github_client, mock_repo, sample_changes):
    """Test PR creation when sync failed"""
    pr_creator = PRCreator(mock_github_client)

    failed_sync = SyncResult(
        success=False,
        branch_name="",
        files_synced=0,
        files_added=0,
        files_modified=0,
        files_deleted=0,
        conflicts_resolved=0,
        error="Sync failed"
    )

    result = pr_creator.create_pr(
        target_repo=mock_repo,
        sync_result=failed_sync,
        changes=sample_changes,
        source_repo="owner/source-repo",
        source_commit="abc123",
        base_branch="main"
    )

    assert result.success is False
    assert "Sync failed" in result.error
    mock_github_client.create_pull_request.assert_not_called()


def test_create_pr_no_changes(mock_github_client, mock_repo, sample_sync_result):
    """Test PR creation with no changes"""
    pr_creator = PRCreator(mock_github_client)

    no_changes = ChangeSet(added=[], modified=[], deleted=[], unchanged=["README.md"])

    result = pr_creator.create_pr(
        target_repo=mock_repo,
        sync_result=sample_sync_result,
        changes=no_changes,
        source_repo="owner/source-repo",
        source_commit="abc123",
        base_branch="main"
    )

    assert result.success is False
    assert "No changes" in result.error


def test_create_pr_dry_run(mock_github_client, mock_repo, sample_changes, sample_sync_result):
    """Test PR creation in dry-run mode"""
    pr_creator = PRCreator(mock_github_client, dry_run=True)

    result = pr_creator.create_pr(
        target_repo=mock_repo,
        sync_result=sample_sync_result,
        changes=sample_changes,
        source_repo="owner/source-repo",
        source_commit="abc123",
        base_branch="main"
    )

    assert result.success is True
    assert "[DRY RUN" in result.pr_url
    mock_github_client.create_pull_request.assert_not_called()


def test_create_pr_github_error(mock_github_client, mock_repo, sample_changes, sample_sync_result):
    """Test PR creation with GitHub API error"""
    pr_creator = PRCreator(mock_github_client)

    from doc_sync.github_client import GitHubClientError
    mock_github_client.create_pull_request.side_effect = GitHubClientError("API error")

    result = pr_creator.create_pr(
        target_repo=mock_repo,
        sync_result=sample_sync_result,
        changes=sample_changes,
        source_repo="owner/source-repo",
        source_commit="abc123",
        base_branch="main"
    )

    assert result.success is False
    assert "API error" in result.error


def test_add_labels(mock_github_client):
    """Test adding labels to PR"""
    pr_creator = PRCreator(mock_github_client)
    mock_pr = MagicMock()

    mock_github_client.add_labels_to_pr.return_value = True

    result = pr_creator.add_labels(mock_pr, ["doc", "auto"])

    assert result is True
    mock_github_client.add_labels_to_pr.assert_called_once_with(mock_pr, ["doc", "auto"])
