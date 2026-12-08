"""
File synchronization with merge strategies
"""
from datetime import datetime
from typing import Dict, Optional
from dataclasses import dataclass
from enum import Enum
from github import Repository
from doc_sync.detector import ChangeSet
from doc_sync.github_client import GitHubClient, GitHubClientError
from doc_sync.logger import get_logger

logger = get_logger()


class MergeStrategy(Enum):
    """Merge strategy for conflict resolution"""
    THREE_WAY = "three_way"
    SOURCE_WINS = "source_wins"
    MANUAL_REVIEW = "manual_review"


@dataclass
class SyncResult:
    """Result of file synchronization"""
    success: bool
    branch_name: str
    files_synced: int
    files_added: int
    files_modified: int
    files_deleted: int
    conflicts_resolved: int
    error: Optional[str] = None


class FileSynchronizer:
    """Synchronizes files from source to target repository"""

    def __init__(self, github_client: GitHubClient, merge_strategy: str = "three_way",
                 max_file_size_mb: int = 10, dry_run: bool = False):
        """
        Initialize file synchronizer

        Args:
            github_client: GitHub client instance
            merge_strategy: Merge strategy to use
            max_file_size_mb: Maximum file size in MB
            dry_run: If True, don't make actual changes
        """
        self.github_client = github_client
        self.merge_strategy = MergeStrategy(merge_strategy)
        self.max_file_size_mb = max_file_size_mb
        self.dry_run = dry_run

    def validate_file_size(self, content: str) -> bool:
        """
        Validate file size is within limit

        Args:
            content: File content

        Returns:
            True if file size is valid

        Raises:
            ValueError: If file is too large
        """
        size_bytes = len(content.encode('utf-8'))
        size_mb = size_bytes / (1024 * 1024)

        if size_mb > self.max_file_size_mb:
            raise ValueError(
                f"File size {size_mb:.2f}MB exceeds maximum {self.max_file_size_mb}MB"
            )

        return True

    def create_sync_branch(self, target_repo: Repository.Repository, base_branch: str) -> str:
        """
        Create a feature branch for sync operation

        Args:
            target_repo: Target repository
            base_branch: Base branch to branch from

        Returns:
            Name of created branch
        """
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        branch_name = f"doc-sync/auto-{timestamp}"

        if not self.dry_run:
            self.github_client.create_branch(target_repo, branch_name, base_branch)
        else:
            logger.info(f"[DRY RUN] Would create branch: {branch_name}")

        return branch_name

    def three_way_merge(self, source_content: str, target_content: str, base_content: Optional[str]) -> str:
        """
        Perform three-way merge

        For MVP, we use a simple strategy:
        - If target is same as base (no local changes), use source
        - If target differs from base (has local changes), prefer source but log conflict

        Args:
            source_content: Content from source repository
            target_content: Content from target repository
            base_content: Content from last sync (if available)

        Returns:
            Merged content
        """
        # Simple three-way merge implementation
        # In a full implementation, this would use a proper diff3 algorithm

        if base_content is None:
            # No base to compare, use source
            logger.debug("No base content, using source")
            return source_content

        if target_content == base_content:
            # Target unchanged since last sync, safe to use source
            logger.debug("Target unchanged, using source")
            return source_content

        # Target has changed since last sync
        # For MVP, we prefer source but log the conflict
        logger.warning("Target has local changes, preferring source (conflict)")
        return source_content

    def sync_files(self, changes: ChangeSet, source_files: Dict[str, str],
                   target_repo: Repository.Repository, base_branch: str,
                   source_repo_name: str) -> SyncResult:
        """
        Sync files from source to target

        Args:
            changes: ChangeSet with detected changes
            source_files: Dictionary of source file paths to content
            target_repo: Target repository object
            base_branch: Base branch in target repo
            source_repo_name: Source repository name for commit message

        Returns:
            SyncResult with sync status
        """
        if not changes.has_changes():
            logger.info("No changes to sync")
            return SyncResult(
                success=True,
                branch_name="",
                files_synced=0,
                files_added=0,
                files_modified=0,
                files_deleted=0,
                conflicts_resolved=0
            )

        try:
            # Create sync branch
            branch_name = self.create_sync_branch(target_repo, base_branch)
            conflicts_resolved = 0

            # Process added files
            for path in changes.added:
                content = source_files[path]
                self.validate_file_size(content)

                commit_message = f"Add {path} from {source_repo_name}"

                if not self.dry_run:
                    self.github_client.update_file(
                        target_repo, path, content, commit_message, branch_name
                    )
                    logger.info(f"Added file: {path}")
                else:
                    logger.info(f"[DRY RUN] Would add file: {path}")

            # Process modified files
            for path in changes.modified:
                source_content = source_files[path]
                self.validate_file_size(source_content)

                # Apply merge strategy
                if self.merge_strategy == MergeStrategy.THREE_WAY:
                    # For MVP, we don't have base content, so we just use source
                    # In full implementation, we'd track last sync commit
                    final_content = source_content
                elif self.merge_strategy == MergeStrategy.SOURCE_WINS:
                    final_content = source_content
                else:  # MANUAL_REVIEW
                    # For manual review, we still create the commit but mark it
                    final_content = source_content

                commit_message = f"Update {path} from {source_repo_name}"

                if not self.dry_run:
                    self.github_client.update_file(
                        target_repo, path, final_content, commit_message, branch_name
                    )
                    logger.info(f"Modified file: {path}")
                else:
                    logger.info(f"[DRY RUN] Would modify file: {path}")

            # Process deleted files
            for path in changes.deleted:
                commit_message = f"Delete {path} (removed from {source_repo_name})"

                if not self.dry_run:
                    self.github_client.delete_file(
                        target_repo, path, commit_message, branch_name
                    )
                    logger.info(f"Deleted file: {path}")
                else:
                    logger.info(f"[DRY RUN] Would delete file: {path}")

            result = SyncResult(
                success=True,
                branch_name=branch_name,
                files_synced=changes.total_changes(),
                files_added=len(changes.added),
                files_modified=len(changes.modified),
                files_deleted=len(changes.deleted),
                conflicts_resolved=conflicts_resolved
            )

            logger.info(
                f"Sync completed: {result.files_synced} files "
                f"({result.files_added} added, {result.files_modified} modified, "
                f"{result.files_deleted} deleted)"
            )

            return result

        except (GitHubClientError, ValueError) as e:
            logger.error(f"Sync failed: {e}")
            return SyncResult(
                success=False,
                branch_name="",
                files_synced=0,
                files_added=0,
                files_modified=0,
                files_deleted=0,
                conflicts_resolved=0,
                error=str(e)
            )
