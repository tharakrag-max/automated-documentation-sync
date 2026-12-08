"""
Sync orchestration - coordinates the entire sync workflow
"""
import os
import json
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Optional
from dataclasses import dataclass, asdict
from doc_sync.config import Config, TargetConfig
from doc_sync.github_client import GitHubClient, GitHubClientError
from doc_sync.detector import ChangeDetector, ChangeSet
from doc_sync.synchronizer import FileSynchronizer, SyncResult
from doc_sync.pr_creator import PRCreator, PRResult
from doc_sync.logger import get_logger

logger = get_logger()


@dataclass
class TargetSyncResult:
    """Result of syncing to one target repository"""
    target_repo: str
    success: bool
    changes: Optional[ChangeSet] = None
    sync_result: Optional[SyncResult] = None
    pr_result: Optional[PRResult] = None
    error: Optional[str] = None


@dataclass
class SyncReport:
    """Overall sync operation report"""
    sync_id: str
    source_repo: str
    source_commit: Optional[str]
    timestamp: str
    total_targets: int
    successful_targets: int
    failed_targets: int
    target_results: List[TargetSyncResult]
    duration_seconds: float
    api_calls_used: int


class SyncOrchestrator:
    """Orchestrates the entire documentation sync workflow"""

    LOCK_FILE = ".doc-sync.lock"

    def __init__(self, config: Config, dry_run: bool = False):
        """
        Initialize sync orchestrator

        Args:
            config: Configuration object
            dry_run: If True, simulate sync without making changes
        """
        self.config = config
        self.dry_run = dry_run
        self.github_client = None
        self.sync_id = f"sync-{datetime.now().strftime('%Y%m%d-%H%M%S')}"

    def check_lock_file(self) -> bool:
        """
        Check if another sync is running

        Returns:
            True if lock file exists and is fresh (another sync running)
        """
        lock_path = Path(self.LOCK_FILE)
        if lock_path.exists():
            try:
                with open(lock_path, 'r') as f:
                    lock_data = json.load(f)

                # Check if lock is stale (older than 1 hour)
                from dateutil import parser
                lock_time = parser.parse(lock_data.get('timestamp'))
                age_seconds = (datetime.now() - lock_time.replace(tzinfo=None)).total_seconds()

                if age_seconds > 3600:  # 1 hour
                    logger.warning(
                        f"Removing stale lock file (age: {age_seconds/60:.0f} minutes, "
                        f"PID: {lock_data.get('pid')})"
                    )
                    lock_path.unlink()
                    return False

                logger.warning(
                    f"Another sync is running (PID: {lock_data.get('pid')}, "
                    f"started: {lock_data.get('timestamp')})"
                )
                return True
            except Exception as e:
                # Lock file corrupted, remove it
                logger.warning(f"Corrupted lock file, removing: {e}")
                try:
                    lock_path.unlink()
                except Exception:
                    pass
                return False
        return False

    def create_lock_file(self) -> None:
        """Create lock file to prevent concurrent syncs"""
        if self.dry_run:
            logger.info("[DRY RUN] Would create lock file")
            return

        lock_data = {
            'pid': os.getpid(),
            'timestamp': datetime.now().isoformat(),
            'sync_id': self.sync_id
        }

        with open(self.LOCK_FILE, 'w') as f:
            json.dump(lock_data, f, indent=2)

        logger.debug("Created lock file")

    def remove_lock_file(self) -> None:
        """Remove lock file"""
        if self.dry_run:
            logger.info("[DRY RUN] Would remove lock file")
            return

        lock_path = Path(self.LOCK_FILE)
        if lock_path.exists():
            lock_path.unlink()
            logger.debug("Removed lock file")

    def pre_flight_check(self) -> bool:
        """
        Perform pre-flight checks before sync

        Returns:
            True if all checks pass

        Raises:
            Exception: If any check fails
        """
        logger.info("Running pre-flight checks...")

        # Check for existing lock
        if self.check_lock_file():
            raise RuntimeError("Another sync is already running. Use --force to override.")

        # Authenticate with GitHub
        self.github_client = GitHubClient(self.config.github_token)
        self.github_client.authenticate()

        # Check rate limit
        num_files_estimate = len(self.config.source.paths) * 10  # Rough estimate
        num_targets = len(self.config.targets)
        estimated_calls = self.github_client.rate_limit_manager.estimate_api_calls(
            num_files_estimate, num_targets
        )

        self.github_client.rate_limit_manager.pre_flight_check(estimated_calls)

        logger.info("Pre-flight checks passed ✓")
        return True

    def sync_target(self, target: TargetConfig, source_files: Dict[str, str],
                   source_repo_name: str) -> TargetSyncResult:
        """
        Sync documentation to a single target repository

        Args:
            target: Target configuration
            source_files: Dictionary of source file paths to content
            source_repo_name: Source repository name

        Returns:
            TargetSyncResult with sync status
        """
        logger.info(f"Syncing to target: {target.repository}")

        try:
            # Get target repository
            target_repo = self.github_client.get_repository(target.repository)

            # Get target files
            target_files = self.github_client.get_all_files(
                target_repo,
                self.config.source.paths,
                target.branch
            )

            # Detect changes
            detector = ChangeDetector()
            changes = detector.detect_changes(source_files, target_files)

            if not changes.has_changes():
                logger.info(f"No changes for {target.repository}")
                return TargetSyncResult(
                    target_repo=target.repository,
                    success=True,
                    changes=changes
                )

            # Sync files
            synchronizer = FileSynchronizer(
                self.github_client,
                merge_strategy=self.config.sync.merge_strategy,
                max_file_size_mb=self.config.sync.max_file_size_mb,
                dry_run=self.dry_run
            )

            sync_result = synchronizer.sync_files(
                changes=changes,
                source_files=source_files,
                target_repo=target_repo,
                base_branch=target.branch,
                source_repo_name=source_repo_name
            )

            if not sync_result.success:
                return TargetSyncResult(
                    target_repo=target.repository,
                    success=False,
                    changes=changes,
                    sync_result=sync_result,
                    error=sync_result.error
                )

            # Create PR if configured
            pr_result = None
            if self.config.sync.create_pr:
                pr_creator = PRCreator(self.github_client, dry_run=self.dry_run)
                pr_result = pr_creator.create_pr(
                    target_repo=target_repo,
                    sync_result=sync_result,
                    changes=changes,
                    source_repo=source_repo_name,
                    source_commit=None,  # We'll add commit tracking later
                    base_branch=target.branch,
                    labels=self.config.sync.pr_labels
                )

            return TargetSyncResult(
                target_repo=target.repository,
                success=True,
                changes=changes,
                sync_result=sync_result,
                pr_result=pr_result
            )

        except (GitHubClientError, Exception) as e:
            logger.error(f"Failed to sync {target.repository}: {e}")
            return TargetSyncResult(
                target_repo=target.repository,
                success=False,
                error=str(e)
            )

    def sync(self) -> SyncReport:
        """
        Execute complete sync workflow

        Returns:
            SyncReport with overall sync status
        """
        start_time = datetime.now()
        logger.info(f"Starting sync operation: {self.sync_id}")

        try:
            # Pre-flight checks
            self.pre_flight_check()

            # Create lock file
            self.create_lock_file()

            # Get source repository
            source_repo = self.github_client.get_repository(self.config.source.repository)

            # Get source files
            logger.info(f"Fetching documentation from {self.config.source.repository}")
            source_files = self.github_client.get_all_files(
                source_repo,
                self.config.source.paths,
                self.config.source.branch
            )

            if not source_files:
                logger.warning("No documentation files found in source repository")

            logger.info(f"Found {len(source_files)} documentation files in source")

            # Sync to each target
            target_results = []
            for target in self.config.targets:
                result = self.sync_target(target, source_files, self.config.source.repository)
                target_results.append(result)

            # Calculate statistics
            successful = sum(1 for r in target_results if r.success)
            failed = len(target_results) - successful

            # Get API calls used
            rate_status = self.github_client.rate_limit_manager.check_rate_limit()
            api_calls_used = rate_status.limit - rate_status.remaining

            # Generate report
            duration = (datetime.now() - start_time).total_seconds()
            report = SyncReport(
                sync_id=self.sync_id,
                source_repo=self.config.source.repository,
                source_commit=None,
                timestamp=start_time.isoformat(),
                total_targets=len(self.config.targets),
                successful_targets=successful,
                failed_targets=failed,
                target_results=target_results,
                duration_seconds=duration,
                api_calls_used=api_calls_used
            )

            logger.info(
                f"Sync completed: {successful}/{len(self.config.targets)} targets successful "
                f"in {duration:.1f}s"
            )

            return report

        except Exception as e:
            logger.error(f"Sync failed: {e}")
            raise

        finally:
            # Always remove lock file
            self.remove_lock_file()
