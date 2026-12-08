"""
Unit tests for change detection
"""
import pytest
from doc_sync.detector import ChangeDetector, ChangeSet


def test_detect_added_files():
    """Test detection of newly added files"""
    source = {
        "docs/guide.md": "# Guide content",
        "README.md": "# README"
    }
    target = {}

    detector = ChangeDetector()
    changes = detector.detect_changes(source, target)

    assert len(changes.added) == 2
    assert "docs/guide.md" in changes.added
    assert "README.md" in changes.added
    assert len(changes.modified) == 0
    assert len(changes.deleted) == 0
    assert changes.has_changes() is True


def test_detect_modified_files():
    """Test detection of modified files"""
    source = {
        "README.md": "# New content",
        "docs/guide.md": "# Guide"
    }
    target = {
        "README.md": "# Old content",
        "docs/guide.md": "# Guide"
    }

    detector = ChangeDetector()
    changes = detector.detect_changes(source, target)

    assert len(changes.modified) == 1
    assert "README.md" in changes.modified
    assert len(changes.added) == 0
    assert len(changes.deleted) == 0
    assert len(changes.unchanged) == 1
    assert "docs/guide.md" in changes.unchanged


def test_detect_deleted_files():
    """Test detection of deleted files"""
    source = {
        "README.md": "# README"
    }
    target = {
        "README.md": "# README",
        "docs/old.md": "# Old doc"
    }

    detector = ChangeDetector()
    changes = detector.detect_changes(source, target)

    assert len(changes.deleted) == 1
    assert "docs/old.md" in changes.deleted
    assert len(changes.added) == 0
    assert len(changes.modified) == 0


def test_no_changes():
    """Test when files are identical"""
    files = {
        "README.md": "# README",
        "docs/guide.md": "# Guide"
    }

    detector = ChangeDetector()
    changes = detector.detect_changes(files, files)

    assert len(changes.added) == 0
    assert len(changes.modified) == 0
    assert len(changes.deleted) == 0
    assert len(changes.unchanged) == 2
    assert changes.has_changes() is False


def test_mixed_changes():
    """Test detection of mixed changes (added, modified, deleted)"""
    source = {
        "README.md": "# New README",
        "docs/new.md": "# New doc",
        "docs/guide.md": "# Guide"
    }
    target = {
        "README.md": "# Old README",
        "docs/old.md": "# Old doc",
        "docs/guide.md": "# Guide"
    }

    detector = ChangeDetector()
    changes = detector.detect_changes(source, target)

    assert len(changes.added) == 1
    assert "docs/new.md" in changes.added
    assert len(changes.modified) == 1
    assert "README.md" in changes.modified
    assert len(changes.deleted) == 1
    assert "docs/old.md" in changes.deleted
    assert len(changes.unchanged) == 1
    assert "docs/guide.md" in changes.unchanged
    assert changes.total_changes() == 3


def test_calculate_checksum():
    """Test checksum calculation"""
    detector = ChangeDetector()

    checksum1 = detector.calculate_checksum("test content")
    checksum2 = detector.calculate_checksum("test content")
    checksum3 = detector.calculate_checksum("different content")

    # Same content should produce same checksum
    assert checksum1 == checksum2

    # Different content should produce different checksum
    assert checksum1 != checksum3


def test_empty_repositories():
    """Test with empty source and target"""
    detector = ChangeDetector()
    changes = detector.detect_changes({}, {})

    assert changes.has_changes() is False
    assert changes.total_changes() == 0


def test_changeset_total_changes():
    """Test ChangeSet total_changes calculation"""
    changeset = ChangeSet(
        added=["file1.md", "file2.md"],
        modified=["file3.md"],
        deleted=["file4.md"],
        unchanged=[]
    )

    assert changeset.total_changes() == 4
    assert changeset.has_changes() is True
