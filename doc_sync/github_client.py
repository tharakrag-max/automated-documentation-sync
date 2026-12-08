"""
GitHub API client wrapper with rate limiting
"""
import time
from typing import Dict, Optional, List
from dataclasses import dataclass
from github import Github, GithubException, Repository, PullRequest
from doc_sync.logger import get_logger

logger = get_logger()


@dataclass
class RateLimitStatus:
    """GitHub API rate limit status"""
    remaining: int
    limit: int
    reset_time: int


class GitHubClientError(Exception):
    """GitHub client error"""
    pass


class RateLimitManager:
    """Manages GitHub API rate limiting"""

    def __init__(self, github: Github):
        self.github = github

    def check_rate_limit(self) -> RateLimitStatus:
        """
        Check current GitHub API rate limit

        Returns:
            RateLimitStatus with current limits
        """
        rate_limit = self.github.get_rate_limit()
        core = rate_limit.core

        status = RateLimitStatus(
            remaining=core.remaining,
            limit=core.limit,
            reset_time=int(core.reset.timestamp())
        )

        logger.debug(f"Rate limit: {status.remaining}/{status.limit} remaining")
        return status

    def estimate_api_calls(self, num_files: int, num_targets: int) -> int:
        """
        Estimate total API calls needed for sync operation

        Args:
            num_files: Number of files to sync
            num_targets: Number of target repositories

        Returns:
            Estimated number of API calls
        """
        # Rough estimation:
        # - Get file content: 1 call per file
        # - Create/update file: 2-3 calls per file
        # - Create PR: 1 call per target
        # - Misc operations: ~5 calls per target
        calls_per_target = (num_files * 4) + 6
        total = calls_per_target * num_targets

        logger.debug(f"Estimated API calls: {total} ({num_files} files, {num_targets} targets)")
        return total

    def pre_flight_check(self, estimated_calls: int) -> bool:
        """
        Check if rate limit is sufficient before starting sync

        Args:
            estimated_calls: Estimated number of API calls needed

        Returns:
            True if sufficient rate limit available

        Raises:
            GitHubClientError: If rate limit would be exceeded
        """
        status = self.check_rate_limit()

        if status.remaining < estimated_calls:
            reset_time = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(status.reset_time))
            raise GitHubClientError(
                f"Insufficient rate limit. Need {estimated_calls} calls but only "
                f"{status.remaining}/{status.limit} remaining. "
                f"Rate limit resets at {reset_time}"
            )

        logger.info(f"Rate limit check passed: {status.remaining} calls available, {estimated_calls} estimated")
        return True

    def wait_if_needed(self, calls_needed: int) -> Optional[int]:
        """
        Wait if rate limit would be exceeded

        Args:
            calls_needed: Number of API calls needed

        Returns:
            Wait time in seconds if waiting, None if no wait needed
        """
        status = self.check_rate_limit()

        if status.remaining < calls_needed:
            wait_time = status.reset_time - int(time.time())
            if wait_time > 0:
                logger.warning(f"Rate limit low, waiting {wait_time} seconds...")
                time.sleep(wait_time + 1)
                return wait_time

        return None


class GitHubClient:
    """
    Wrapper for GitHub API operations
    """

    def __init__(self, token: str):
        """
        Initialize GitHub client

        Args:
            token: GitHub Personal Access Token
        """
        self.token = token
        self.github = None
        self.rate_limit_manager = None

    def authenticate(self) -> bool:
        """
        Authenticate with GitHub

        Returns:
            True if authentication successful

        Raises:
            GitHubClientError: If authentication fails
        """
        try:
            self.github = Github(self.token)
            self.rate_limit_manager = RateLimitManager(self.github)

            # Test authentication by getting user
            user = self.github.get_user()
            logger.info(f"Authenticated as GitHub user: {user.login}")
            return True

        except GithubException as e:
            raise GitHubClientError(f"GitHub authentication failed: {e}")

    def get_repository(self, repo_name: str) -> Repository.Repository:
        """
        Get repository object

        Args:
            repo_name: Repository name in format "owner/repo"

        Returns:
            Repository object

        Raises:
            GitHubClientError: If repository not found or access denied
        """
        try:
            repo = self.github.get_repo(repo_name)
            logger.debug(f"Retrieved repository: {repo_name}")
            return repo
        except GithubException as e:
            if e.status == 404:
                raise GitHubClientError(f"Repository not found: {repo_name}")
            elif e.status == 403:
                raise GitHubClientError(f"Access denied to repository: {repo_name}")
            else:
                raise GitHubClientError(f"Error accessing repository {repo_name}: {e}")

    def get_file_content(self, repo: Repository.Repository, path: str, branch: str = None) -> Optional[str]:
        """
        Get file content from repository

        Args:
            repo: Repository object
            path: File path
            branch: Branch name (optional)

        Returns:
            File content as string, None if file doesn't exist
        """
        try:
            if branch:
                content_file = repo.get_contents(path, ref=branch)
            else:
                content_file = repo.get_contents(path)

            content = content_file.decoded_content.decode('utf-8')
            logger.debug(f"Retrieved file content: {path}")
            return content

        except GithubException as e:
            if e.status == 404:
                logger.debug(f"File not found: {path}")
                return None
            else:
                raise GitHubClientError(f"Error retrieving file {path}: {e}")

    def get_all_files(self, repo: Repository.Repository, paths: List[str], branch: str = "main") -> Dict[str, str]:
        """
        Get all markdown files from specified paths

        Args:
            repo: Repository object
            paths: List of paths to search
            branch: Branch name

        Returns:
            Dictionary mapping file paths to content
        """
        files = {}

        for path in paths:
            try:
                # Get contents of path
                contents = repo.get_contents(path, ref=branch)

                # Handle both files and directories
                if not isinstance(contents, list):
                    contents = [contents]

                for content in contents:
                    if content.type == "file" and content.path.endswith('.md'):
                        file_content = content.decoded_content.decode('utf-8')
                        files[content.path] = file_content
                        logger.debug(f"Retrieved file: {content.path}")
                    elif content.type == "dir":
                        # Recursively get files from subdirectory
                        sub_files = self.get_all_files(repo, [content.path], branch)
                        files.update(sub_files)

            except GithubException as e:
                if e.status == 404:
                    logger.warning(f"Path not found: {path}")
                else:
                    logger.error(f"Error accessing path {path}: {e}")

        return files

    def create_branch(self, repo: Repository.Repository, branch_name: str, source_branch: str = "main") -> bool:
        """
        Create a new branch

        Args:
            repo: Repository object
            branch_name: New branch name
            source_branch: Source branch to branch from

        Returns:
            True if branch created successfully
        """
        try:
            source = repo.get_branch(source_branch)
            repo.create_git_ref(f"refs/heads/{branch_name}", source.commit.sha)
            logger.info(f"Created branch: {branch_name}")
            return True
        except GithubException as e:
            if e.status == 422:
                logger.warning(f"Branch already exists: {branch_name}")
                return True
            else:
                raise GitHubClientError(f"Error creating branch {branch_name}: {e}")

    def update_file(self, repo: Repository.Repository, path: str, content: str,
                    message: str, branch: str) -> bool:
        """
        Create or update a file in repository

        Args:
            repo: Repository object
            path: File path
            content: File content
            message: Commit message
            branch: Target branch

        Returns:
            True if file updated successfully
        """
        try:
            # Try to get existing file
            try:
                existing_file = repo.get_contents(path, ref=branch)
                # Update existing file
                repo.update_file(
                    path=path,
                    message=message,
                    content=content,
                    sha=existing_file.sha,
                    branch=branch
                )
                logger.debug(f"Updated file: {path}")
            except GithubException as e:
                if e.status == 404:
                    # Create new file
                    repo.create_file(
                        path=path,
                        message=message,
                        content=content,
                        branch=branch
                    )
                    logger.debug(f"Created file: {path}")
                else:
                    raise

            return True

        except GithubException as e:
            raise GitHubClientError(f"Error updating file {path}: {e}")

    def delete_file(self, repo: Repository.Repository, path: str, message: str, branch: str) -> bool:
        """
        Delete a file from repository

        Args:
            repo: Repository object
            path: File path
            message: Commit message
            branch: Target branch

        Returns:
            True if file deleted successfully
        """
        try:
            file = repo.get_contents(path, ref=branch)
            repo.delete_file(
                path=path,
                message=message,
                sha=file.sha,
                branch=branch
            )
            logger.debug(f"Deleted file: {path}")
            return True
        except GithubException as e:
            if e.status == 404:
                logger.warning(f"File not found, cannot delete: {path}")
                return True
            else:
                raise GitHubClientError(f"Error deleting file {path}: {e}")

    def create_pull_request(self, repo: Repository.Repository, title: str, body: str,
                           head: str, base: str) -> PullRequest.PullRequest:
        """
        Create a pull request

        Args:
            repo: Repository object
            title: PR title
            body: PR description
            head: Head branch
            base: Base branch

        Returns:
            PullRequest object

        Raises:
            GitHubClientError: If PR creation fails
        """
        try:
            pr = repo.create_pull(
                title=title,
                body=body,
                head=head,
                base=base
            )
            logger.info(f"Created pull request: {pr.html_url}")
            return pr
        except GithubException as e:
            if e.status == 422:
                # PR might already exist
                logger.warning(f"Pull request may already exist: {e}")
                raise GitHubClientError(f"Pull request already exists or no changes to create PR")
            else:
                raise GitHubClientError(f"Error creating pull request: {e}")

    def add_labels_to_pr(self, pr: PullRequest.PullRequest, labels: List[str]) -> bool:
        """
        Add labels to pull request

        Args:
            pr: PullRequest object
            labels: List of label names

        Returns:
            True if labels added successfully
        """
        try:
            pr.add_to_labels(*labels)
            logger.debug(f"Added labels to PR: {', '.join(labels)}")
            return True
        except GithubException as e:
            logger.warning(f"Error adding labels: {e}")
            return False
