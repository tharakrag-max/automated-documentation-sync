# 📚 Automated Documentation Sync

> **Capstone 2: Automated Documentation Sync using Claude Code**

A CLI tool that automatically synchronizes documentation files between GitHub repositories using an agentic SDLC approach.

## 🎯 Overview

This tool helps teams maintain consistent documentation across multiple repositories by automatically detecting changes in a source repository and syncing them to target repositories via pull requests.

### Key Features

- ✅ **Automatic Change Detection** - Detects added, modified, and deleted documentation files
- ✅ **Multi-Repository Sync** - Sync to multiple target repositories simultaneously
- ✅ **Smart Merge Strategies** - Three-way merge, source wins, or manual review
- ✅ **Pull Request Automation** - Automatically creates PRs with detailed descriptions
- ✅ **Rate Limit Management** - Proactive GitHub API rate limit checking
- ✅ **Dry Run Mode** - Preview changes without making actual modifications
- ✅ **Comprehensive Reporting** - Detailed sync reports with statistics

## 📋 Requirements

- Python 3.8 or higher
- GitHub Personal Access Token with repo permissions
- Git

## 🚀 Installation

### From Source

```bash
# Clone the repository
git clone https://github.com/tharakrag-max/automated-documentation-sync.git
cd automated-documentation-sync

# Install dependencies
pip install -r requirements.txt

# Install the tool
pip install -e .
```

### Verify Installation

```bash
doc-sync --version
```

## ⚙️ Configuration

### 1. Set GitHub Token

```bash
# Linux/Mac
export GITHUB_TOKEN=ghp_your_token_here

# Windows (PowerShell)
$env:GITHUB_TOKEN="ghp_your_token_here"
```

### 2. Create Configuration File

Copy `examples/sync-config.yaml` and customize:

```yaml
source:
  repository: "owner/source-repo"
  branch: "main"
  paths:
    - "README.md"
    - "docs/"

targets:
  - repository: "owner/target-repo-1"
    branch: "main"
  - repository: "owner/target-repo-2"
    branch: "main"

sync:
  merge_strategy: "three_way"
  conflict_behavior: "create_pr"
  create_pr: true
  pr_labels: ["documentation", "automated"]
  max_file_size_mb: 10
```

## 📖 Usage

### Sync Documentation

```bash
doc-sync sync --config sync-config.yaml
```

### Dry Run (Preview Changes)

```bash
doc-sync sync --config sync-config.yaml --dry-run
```

### Validate Configuration

```bash
doc-sync validate --config sync-config.yaml
```

### Verbose Output

```bash
doc-sync sync --config sync-config.yaml --verbose
```

### Export Report to JSON

```bash
doc-sync sync --config sync-config.yaml --json report.json
```

## 🧪 Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=doc_sync --cov-report=html

# Run specific test file
pytest tests/test_config.py -v
```

## 📊 Architecture

The tool follows a modular layered architecture:

- **CLI Layer** - Command-line interface (`cli.py`)
- **Orchestration Layer** - Workflow coordination (`orchestrator.py`)
- **Core Logic** - Change detection, synchronization (`detector.py`, `synchronizer.py`)
- **GitHub Integration** - API wrapper with rate limiting (`github_client.py`)
- **Reporting** - Report generation (`reporter.py`)

For detailed architecture, see [architecture.md](architecture.md).

## 🔄 Workflow

1. **Pre-flight Check** - Validates config, authenticates, checks rate limits
2. **Fetch Source** - Retrieves documentation from source repository
3. **Detect Changes** - Compares source with each target repository
4. **Sync Files** - Creates feature branch and commits changes
5. **Create PR** - Generates pull request with detailed description
6. **Report** - Displays sync results and statistics

## 📚 Documentation

- [Requirements](requirements.md) - Detailed requirements and acceptance criteria
- [Architecture](architecture.md) - System architecture and design
- [Design Review](design-review.md) - Design review findings and decisions
- [Implementation Plan](impl-plan.md) - Task breakdown and execution plan

## 🤝 Contributing

This project was developed as part of Capstone 2: Automated Documentation Sync using Claude Code.

## 📄 License

MIT License - see LICENSE file for details

## 🙏 Acknowledgments

- Built with Claude Code as the AI pair programmer
- Part of the AI-Assisted SDLC Capstone Project
- Uses PyGithub for GitHub API integration

---

**Status**: ✅ Implementation Complete (Steps 1-5)  
**Next**: Code Review (Step 6) → Testing (Step 7) → PR Creation (Step 8)
