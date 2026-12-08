"""
Change detection for documentation files
"""
import hashlib
from typing import Dict, List
from dataclasses import dataclass
from doc_sync.logger import get_logger

logger = get_logger()


@dataclass
class ChangeSet:
    """Set of changes detected between source and target"""
    added: List[str]
    modified: List[str]
    deleted: List[str]
    unchanged: List[str]

    def has_changes(self) -> bool:
        """Check if there are any changes"""
        return len(self.added) > 0 or len(self.modified) > 0 or len(self.deleted) > 0

    def total_changes(self) -> int:
        """Get total number of changes"""
        return len(self.added) + len(self.modified) + len(self.deleted)


class ChangeDetector:
    """Detects changes between source and target documentation"""

    @staticmethod
    def calculate_checksum(content: str) -> str:
        """
        Calculate SHA256 checksum of content

        Args:
            content: File content

        Returns:
            Hexadecimal checksum string
        """
        return hashlib.sha256(content.encode('utf-8')).hexdigest()

    @classmethod
    def detect_changes(cls, source_files: Dict[str, str], target_files: Dict[str, str]) -> ChangeSet:
        """
        Detect changes between source and target files

        Args:
            source_files: Dictionary of source file paths to content
            target_files: Dictionary of target file paths to content

        Returns:
            ChangeSet with categorized changes
        """
        added = []
        modified = []
        deleted = []
        unchanged = []

        # Find added and modified files
        for path, source_content in source_files.items():
            if path not in target_files:
                # File exists in source but not in target - it's added
                added.append(path)
                logger.debug(f"Added: {path}")
            else:
                # File exists in both - check if modified
                target_content = target_files[path]
                source_checksum = cls.calculate_checksum(source_content)
                target_checksum = cls.calculate_checksum(target_content)

                if source_checksum != target_checksum:
                    modified.append(path)
                    logger.debug(f"Modified: {path}")
                else:
                    unchanged.append(path)

        # Find deleted files (exist in target but not in source)
        for path in target_files.keys():
            if path not in source_files:
                deleted.append(path)
                logger.debug(f"Deleted: {path}")

        changeset = ChangeSet(
            added=sorted(added),
            modified=sorted(modified),
            deleted=sorted(deleted),
            unchanged=sorted(unchanged)
        )

        logger.info(
            f"Changes detected: {len(added)} added, {len(modified)} modified, "
            f"{len(deleted)} deleted, {len(unchanged)} unchanged"
        )

        return changeset

    @classmethod
    def get_file_diff_summary(cls, source_content: str, target_content: str) -> Dict[str, int]:
        """
        Get a summary of differences between two file contents

        Args:
            source_content: Source file content
            target_content: Target file content

        Returns:
            Dictionary with diff statistics
        """
        source_lines = source_content.splitlines()
        target_lines = target_content.splitlines()

        # Simple line-based diff
        added_lines = len(source_lines) - len(target_lines)

        return {
            'source_lines': len(source_lines),
            'target_lines': len(target_lines),
            'line_difference': added_lines
        }
