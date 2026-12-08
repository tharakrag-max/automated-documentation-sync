# Architecture Document: Automated Documentation Sync

## Overview

The Automated Documentation Sync tool is a CLI-based Python application that synchronizes Markdown documentation files from a source repository to one or more target repositories using the GitHub API.

## Architecture Style

**Modular Layered Architecture** with clear separation of concerns:
- **CLI Layer** - User interface and command handling
- **Core Sync Engine** - Business logic for synchronization
- **GitHub Integration Layer** - API interactions with GitHub
- **Configuration Layer** - Config file parsing and validation
- **Logging & Reporting Layer** - Audit trails and operation reports

## High-Level Architecture Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                      CLI Interface                          │
│  Commands: sync, validate, status, --dry-run                │
└─────────────────┬───────────────────────────────────────────┘
                  │
┌─────────────────┴───────────────────────────────────────────┐
│                 Configuration Manager                       │
│  - Parse YAML config                                        │
│  - Validate settings                                        │
│  - Load GitHub PAT from env/config                          │
└─────────────────┬───────────────────────────────────────────┘
                  │
┌─────────────────┴───────────────────────────────────────────┐
│                  Sync Orchestrator                          │
│  - Coordinate sync workflow                                 │
│  - Manage multiple target repos                             │
│  - Handle error recovery                                    │
└─────┬───────────────────────────────┬─────────────────────┬─┘
      │                               │                     │
┌─────┴──────────┐    ┌──────────────┴─────┐  ┌───────────┴────┐
│ Change Detector│    │  File Synchronizer  │  │  PR Creator    │
│ - Compare files│    │  - Copy/update docs │  │  - Create PRs  │
│ - Detect diffs │    │  - Auto-merge       │  │  - Add details │
│ - Track changes│    │  - Commit changes   │  │  - Link source │
└────────┬───────┘    └────────┬────────────┘  └───────┬────────┘
         │                     │                       │
         └─────────────────────┴───────────────────────┘
                               │
         ┌─────────────────────┴────────────────────────┐
         │          GitHub Integration Layer             │
         │  - PyGithub wrapper                           │
         │  - Repository operations (clone, commit, PR)  │
         │  - API rate limiting & retry logic            │
         └─────────────────────┬─────────────────────────┘
                               │
         ┌─────────────────────┴─────────────────────────┐
         │              Logging & Reporter               │
         │  - Operation logs (file-based)                │
         │  - Sync summary report                        │
         │  - Error tracking                             │
         └───────────────────────────────────────────────┘
```

## Component Descriptions

### 1. CLI Interface (`cli.py`)
**Responsibilities:**
- Parse command-line arguments using `argparse`
- Route commands to appropriate handlers
- Display user-friendly output and progress
- Handle keyboard interrupts gracefully

**Key Commands:**
- `sync` - Execute synchronization
- `validate` - Validate configuration file
- `status` - Show current sync status
- Global flags: `--config`, `--dry-run`, `--verbose`

### 2. Configuration Manager (`config.py`)
**Responsibilities:**
- Load and parse YAML configuration file
- Validate configuration schema
- Read GitHub PAT from environment variable (`GITHUB_TOKEN`)
- Provide configuration to other components

**Configuration Schema (Updated after Design Review):**
```yaml
source:
  repository: "owner/repo"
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
  merge_strategy: "three_way"  # three_way | source_wins | manual_review
  conflict_behavior: "create_pr"  # auto_merge | create_pr | fail
  create_pr: true
  pr_labels: ["documentation", "automated"]
  max_file_size_mb: 10  # Maximum file size limit
  
state:
  track_sync: true  # Enable sync state tracking for resume
  state_file: ".doc-sync-state.json"
```

### 3. Sync Orchestrator (`orchestrator.py`)
**Responsibilities:**
- Coordinate the entire sync workflow
- Manage sync operations for multiple targets
- Handle errors and retries
- Generate final sync report
- Track sync state for resume capability
- Manage lock file to prevent concurrent syncs

**Workflow (Updated after Design Review):**
1. Check for existing lock file (`.doc-sync.lock`)
2. Load configuration
3. Validate GitHub credentials
4. **Pre-flight check:** Estimate API calls and check rate limit
5. Load sync state if resuming (`--resume` flag)
6. Fetch source repository content
7. For each target repository:
   - Detect changes
   - Sync files to feature branch
   - Create PR if changes exist
   - Update sync state
8. Generate and display report
9. Clean up lock file

**Sync State Tracking (Added after Design Review):**
```python
# .doc-sync-state.json
{
  "sync_id": "sync-20261208-194500",
  "source_commit": "abc123def456",
  "source_repo": "owner/source-repo",
  "timestamp": "2026-12-08T19:45:00Z",
  "completed_targets": ["owner/repo1", "owner/repo2"],
  "failed_targets": ["owner/repo3"],
  "pending_targets": ["owner/repo4", "owner/repo5"],
  "last_sync_commits": {
    "owner/repo1": "xyz789",
    "owner/repo2": "abc321"
  }
}
```

### 4. Change Detector (`detector.py`)
**Responsibilities:**
- Compare source and target documentation files
- Identify new, modified, and deleted files
- Compute file checksums (SHA256) for comparison
- Return structured change list

**Output:**
```python
{
  'added': ['docs/new-guide.md'],
  'modified': ['README.md'],
  'deleted': ['docs/old-guide.md']
}
```

### 5. File Synchronizer (`synchronizer.py`)
**Responsibilities:**
- Copy files from source to target
- Handle merge conflicts with configurable strategy
- Create git commits to feature branches
- Support dry-run mode

**Conflict Resolution (Updated after Design Review):**
- **Three-way merge strategy** (default): Intelligently merge source and target changes
- **Source wins strategy**: Override with source content (requires explicit flag)
- **Manual review**: Create PR for human review when conflicts detected
- Track last sync commit SHA to detect target modifications
- Log all conflict resolutions in commit message

**Merge Strategy Enum:**
```python
class MergeStrategy(Enum):
    THREE_WAY = "three_way"           # Intelligent merge (default)
    SOURCE_WINS = "source_wins"       # Force overwrite
    MANUAL_REVIEW = "manual_review"   # Always create PR
```

### 6. PR Creator (`pr_creator.py`)
**Responsibilities:**
- Create feature branches for sync operations
- Push commits to feature branches (not directly to main)
- Create pull requests from feature branches
- Generate comprehensive PR description
- Add labels and metadata
- Link back to source commits

**Branch Strategy (Updated after Design Review):**
- Create temporary sync branch: `doc-sync/auto-{timestamp}`
- Push all changes to feature branch
- Create PR from feature branch to target branch
- If PR creation fails, branch remains for manual PR creation

**PR Description Template:**
```markdown
# 📚 Documentation Sync from [source-repo]

## Summary
Automated documentation synchronization from [source-repo]@[commit-sha]

## Files Changed
- ✅ Added: docs/new-guide.md
- 📝 Modified: README.md
- ❌ Deleted: docs/old-guide.md

## Source
- Repository: https://github.com/owner/source-repo
- Commit: [commit-sha]
- Timestamp: 2026-12-08T19:45:00Z

## Conflicts Resolved
- Auto-merged: 0 files

---
🤖 Generated by Automated Documentation Sync
```

### 7. GitHub Integration Layer (`github_client.py`)
**Responsibilities:**
- Wrap PyGithub API calls
- Implement retry logic with exponential backoff
- Handle API rate limiting proactively
- Manage authentication and token validation
- Estimate and track API call usage

**Key Operations:**
- Clone/fetch repository
- Create branches
- Commit changes
- Create pull requests
- Get file contents
- Check rate limit status
- Estimate API calls needed

**Rate Limit Management (Added after Design Review):**
```python
class RateLimitManager:
    def check_rate_limit(self) -> RateLimitStatus:
        """Check current GitHub API rate limit"""
        
    def estimate_api_calls(self, num_files: int, num_targets: int) -> int:
        """Estimate total API calls needed for sync operation"""
        
    def pre_flight_check(self, estimated_calls: int) -> bool:
        """Check if rate limit sufficient before starting sync"""
        
    def wait_if_needed(self, calls_needed: int) -> Optional[int]:
        """Wait if rate limit would be exceeded, return wait time"""
```

### 8. Logging & Reporter (`logger.py`, `reporter.py`)
**Responsibilities:**
- Configure structured logging
- Write operation logs to file
- Generate sync summary report
- Track errors and warnings

**Log Levels:**
- DEBUG: Detailed operation traces
- INFO: Normal operation milestones
- WARNING: Non-critical issues
- ERROR: Critical failures

## Technology Stack

### Core Technologies
- **Language:** Python 3.8+
- **GitHub API:** PyGithub 1.59+
- **CLI Framework:** argparse (stdlib)
- **Config Format:** YAML (PyYAML)
- **Version Control:** GitPython 3.1+

### Additional Libraries
- **requests** - HTTP client for API calls
- **pyyaml** - YAML configuration parsing
- **gitpython** - Git operations
- **pygithub** - GitHub API wrapper
- **colorama** - Cross-platform colored terminal output

### Development Tools
- **pytest** - Testing framework
- **pytest-cov** - Code coverage
- **black** - Code formatting
- **pylint** - Code linting
- **mypy** - Type checking

## Data Flow

```
1. User runs: doc-sync sync --config sync-config.yaml

2. CLI parses command → ConfigManager loads config

3. Orchestrator starts:
   - Authenticate with GitHub (PAT)
   - Fetch source repo content
   
4. For each target repo:
   a. ChangeDetector compares files
   b. If changes exist:
      - FileSynchronizer copies files
      - Commits changes to target branch
      - PRCreator creates pull request
   
5. Reporter generates summary:
   - Total repos synced
   - Files changed
   - PRs created
   - Errors encountered

6. Display report to user
```

## Security Considerations

### Authentication
- GitHub PAT stored in environment variable `GITHUB_TOKEN`
- Never log or display full token
- Use minimal required permissions (repo read/write)

### Input Validation
- Validate all configuration inputs
- Sanitize repository names and paths
- Prevent path traversal attacks

### API Security
- Always use HTTPS for GitHub API
- Implement rate limiting respect
- Handle 401/403 errors gracefully

## Error Handling Strategy

### Network Errors
- Retry with exponential backoff (3 attempts)
- Timeout after 30 seconds per operation
- Log detailed error information

### API Rate Limiting
- Detect rate limit errors (403 with rate limit header)
- Wait until rate limit reset time
- Notify user of waiting period

### Authentication Failures
- Clear error message if token is missing
- Validate token before starting sync
- Suggest token permission requirements

### Repository Errors
- Handle non-existent repositories
- Handle branch not found
- Handle permission denied

## Performance Considerations

### Optimization Strategies
- Use shallow clones (depth=1) for large repos
- Fetch only specified paths when possible
- Parallel processing for multiple targets (future)
- Incremental sync (only changed files)

### Caching
- Cache source repository content during single sync run
- Avoid redundant API calls
- Use conditional requests (ETag, If-Modified-Since)

## Testing Strategy

### Unit Tests
- Test each component in isolation
- Mock GitHub API calls
- Test error handling paths
- Achieve >80% code coverage

### Integration Tests
- Test end-to-end sync workflow
- Use test repositories on GitHub
- Verify PR creation
- Test conflict resolution

### Test Cases
1. Successful sync with file additions
2. Successful sync with file modifications
3. Successful sync with file deletions
4. Auto-merge conflict resolution
5. Network failure and retry
6. Invalid configuration handling
7. Missing GitHub token
8. Rate limit handling
9. Dry-run mode (no actual changes)
10. Multiple target repositories

## Deployment

### Installation
```bash
pip install doc-sync
# or
pip install -e .  # Development mode
```

### Configuration
1. Set environment variable: `export GITHUB_TOKEN=ghp_xxxx`
2. Create config file: `sync-config.yaml`
3. Run: `doc-sync sync --config sync-config.yaml`

### GitHub Actions (Optional Future Enhancement)
```yaml
name: Documentation Sync
on:
  push:
    paths:
      - 'docs/**'
      - 'README.md'
jobs:
  sync:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - name: Sync Documentation
        env:
          GITHUB_TOKEN: ${{ secrets.DOC_SYNC_TOKEN }}
        run: doc-sync sync --config .github/sync-config.yaml
```

## Scalability

### Current Scope (MVP)
- Single source repository
- Up to 10 target repositories
- Synchronous processing

### Future Enhancements
- Multiple source repositories
- Asynchronous parallel processing for targets
- Webhook-based real-time sync
- Database for sync history
- Web dashboard for monitoring

## Risks and Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| API rate limiting | Sync failures | Implement retry with backoff, respect rate limits |
| Large documentation sets | Performance degradation | Use shallow clones, incremental sync |
| Conflicting changes in targets | Auto-merge overwrites | Log all conflicts, offer manual review mode |
| Token expiration | Authentication failure | Clear error messages, token validation |
| Network instability | Incomplete syncs | Retry logic, transaction-like commits |

## Open Questions

1. Should we support syncing to private repositories? **Yes - PAT supports this**
2. What happens if target repo has local uncommitted changes? **Fail with clear error**
3. Should sync be atomic (all-or-nothing)? **No - best effort per target**
4. Should we support custom commit message templates? **Future enhancement**

---

**Document Version:** 1.0  
**Created:** 2026-12-08  
**Status:** Ready for Design Review
