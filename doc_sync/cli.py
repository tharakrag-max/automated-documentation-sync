"""
Command-line interface for doc-sync tool
"""
import sys
import argparse
from pathlib import Path
from doc_sync import __version__
from doc_sync.logger import setup_logger, get_logger
from doc_sync.config import ConfigManager, ConfigError
from doc_sync.orchestrator import SyncOrchestrator
from doc_sync.reporter import Reporter


def create_parser() -> argparse.ArgumentParser:
    """Create command-line argument parser"""

    parser = argparse.ArgumentParser(
        prog="doc-sync",
        description="Automated documentation synchronization between GitHub repositories",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  doc-sync sync --config sync-config.yaml
  doc-sync sync --config sync-config.yaml --dry-run
  doc-sync validate --config sync-config.yaml
  doc-sync sync --config sync-config.yaml --verbose

For more information, visit: https://github.com/tharakrag-max/automated-documentation-sync
        """
    )

    parser.add_argument(
        '--version',
        action='version',
        version=f'%(prog)s {__version__}'
    )

    subparsers = parser.add_subparsers(dest='command', help='Available commands')

    # Sync command
    sync_parser = subparsers.add_parser(
        'sync',
        help='Synchronize documentation between repositories'
    )
    sync_parser.add_argument(
        '--config',
        type=str,
        required=True,
        help='Path to configuration file'
    )
    sync_parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Simulate sync without making changes'
    )
    sync_parser.add_argument(
        '--verbose',
        action='store_true',
        help='Enable verbose logging (DEBUG level)'
    )
    sync_parser.add_argument(
        '--quiet',
        action='store_true',
        help='Minimal output (ERROR level only)'
    )
    sync_parser.add_argument(
        '--json',
        type=str,
        metavar='FILE',
        help='Export report to JSON file'
    )

    # Validate command
    validate_parser = subparsers.add_parser(
        'validate',
        help='Validate configuration file'
    )
    validate_parser.add_argument(
        '--config',
        type=str,
        required=True,
        help='Path to configuration file'
    )

    # Status command (placeholder for future implementation)
    status_parser = subparsers.add_parser(
        'status',
        help='Check sync status between repositories'
    )
    status_parser.add_argument(
        '--config',
        type=str,
        required=True,
        help='Path to configuration file'
    )

    return parser


def cmd_sync(args) -> int:
    """
    Execute sync command

    Args:
        args: Parsed command-line arguments

    Returns:
        Exit code (0 for success, 1 for failure)
    """
    # Setup logging
    log_level = "DEBUG" if args.verbose else ("ERROR" if args.quiet else "INFO")
    logger = setup_logger(level=log_level)

    try:
        # Load configuration
        logger.info(f"Loading configuration from {args.config}")
        config = ConfigManager.load(args.config)

        # Create orchestrator
        orchestrator = SyncOrchestrator(config, dry_run=args.dry_run)

        # Execute sync
        if args.dry_run:
            logger.info("Running in DRY RUN mode - no changes will be made")

        report = orchestrator.sync()

        # Display report
        if args.quiet:
            Reporter.print_summary(report)
        else:
            Reporter.print_report(report)

        # Export JSON if requested
        if args.json:
            Reporter.export_json(report, args.json)

        # Return exit code based on success
        if report.failed_targets > 0:
            logger.warning(f"{report.failed_targets} target(s) failed")
            return 1

        return 0

    except ConfigError as e:
        logger.error(f"Configuration error: {e}")
        return 1
    except KeyboardInterrupt:
        logger.warning("Sync interrupted by user")
        return 130
    except Exception as e:
        logger.error(f"Sync failed: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        return 1


def cmd_validate(args) -> int:
    """
    Execute validate command

    Args:
        args: Parsed command-line arguments

    Returns:
        Exit code (0 for success, 1 for failure)
    """
    logger = setup_logger(level="INFO")

    try:
        logger.info(f"Validating configuration: {args.config}")
        ConfigManager.validate_file(args.config)
        logger.info("✓ Configuration is valid")
        return 0

    except ConfigError as e:
        logger.error(f"✗ Configuration validation failed: {e}")
        return 1
    except Exception as e:
        logger.error(f"Validation error: {e}")
        return 1


def cmd_status(args) -> int:
    """
    Execute status command (placeholder)

    Args:
        args: Parsed command-line arguments

    Returns:
        Exit code
    """
    logger = setup_logger(level="INFO")
    logger.info("Status command not yet implemented")
    return 1


def main() -> int:
    """
    Main entry point for CLI

    Returns:
        Exit code
    """
    parser = create_parser()
    args = parser.parse_args()

    # Show help if no command specified
    if not args.command:
        parser.print_help()
        return 0

    # Route to command handlers
    if args.command == 'sync':
        return cmd_sync(args)
    elif args.command == 'validate':
        return cmd_validate(args)
    elif args.command == 'status':
        return cmd_status(args)
    else:
        parser.print_help()
        return 1


if __name__ == '__main__':
    sys.exit(main())
