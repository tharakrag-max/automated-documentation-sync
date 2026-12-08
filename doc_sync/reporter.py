"""
Report generation for sync operations
"""
import json
from colorama import Fore, Style
from doc_sync.orchestrator import SyncReport, TargetSyncResult
from doc_sync.logger import get_logger

logger = get_logger()


class Reporter:
    """Generates sync operation reports"""

    @staticmethod
    def print_report(report: SyncReport) -> None:
        """
        Print formatted sync report to console

        Args:
            report: SyncReport to display
        """
        print("\n" + "=" * 60)
        print(f"{Fore.CYAN}{'Documentation Sync Report':^60}{Style.RESET_ALL}")
        print("=" * 60 + "\n")

        # Header information
        print(f"{Fore.GREEN}Sync ID:{Style.RESET_ALL} {report.sync_id}")
        print(f"{Fore.GREEN}Source:{Style.RESET_ALL} {report.source_repo}")
        print(f"{Fore.GREEN}Timestamp:{Style.RESET_ALL} {report.timestamp}")
        print(f"{Fore.GREEN}Duration:{Style.RESET_ALL} {report.duration_seconds:.1f}s")
        print()

        # Summary statistics
        success_rate = (report.successful_targets / report.total_targets * 100) if report.total_targets > 0 else 0
        print(f"{Fore.YELLOW}Targets:{Style.RESET_ALL} {report.successful_targets}/{report.total_targets} successful ({success_rate:.0f}%)")
        print(f"{Fore.YELLOW}API Calls:{Style.RESET_ALL} {report.api_calls_used} used")
        print()

        # Target results
        print(f"{Fore.CYAN}Target Results:{Style.RESET_ALL}")
        print("-" * 60)

        for result in report.target_results:
            Reporter._print_target_result(result)

        print("=" * 60 + "\n")

    @staticmethod
    def _print_target_result(result: TargetSyncResult) -> None:
        """Print result for a single target"""

        if result.success:
            status_icon = f"{Fore.GREEN}✓{Style.RESET_ALL}"
        else:
            status_icon = f"{Fore.RED}✗{Style.RESET_ALL}"

        print(f"\n{status_icon} {Fore.CYAN}{result.target_repo}{Style.RESET_ALL}")

        if result.error:
            print(f"  {Fore.RED}Error:{Style.RESET_ALL} {result.error}")
            return

        if result.changes:
            if not result.changes.has_changes():
                print(f"  {Fore.YELLOW}No changes{Style.RESET_ALL}")
                return

            print(f"  Files changed:")
            if result.changes.added:
                print(f"    {Fore.GREEN}✓{Style.RESET_ALL} Added: {len(result.changes.added)}")
                for path in result.changes.added:
                    print(f"      - {path}")

            if result.changes.modified:
                print(f"    {Fore.YELLOW}✓{Style.RESET_ALL} Modified: {len(result.changes.modified)}")
                for path in result.changes.modified:
                    print(f"      - {path}")

            if result.changes.deleted:
                print(f"    {Fore.RED}✓{Style.RESET_ALL} Deleted: {len(result.changes.deleted)}")
                for path in result.changes.deleted:
                    print(f"      - {path}")

        if result.pr_result and result.pr_result.success:
            print(f"  {Fore.GREEN}PR:{Style.RESET_ALL} {result.pr_result.pr_url}")
        elif result.pr_result and not result.pr_result.success:
            print(f"  {Fore.RED}PR Failed:{Style.RESET_ALL} {result.pr_result.error}")

    @staticmethod
    def export_json(report: SyncReport, output_path: str) -> None:
        """
        Export report to JSON file

        Args:
            report: SyncReport to export
            output_path: Path to output JSON file
        """
        # Convert dataclasses to dict
        report_dict = {
            'sync_id': report.sync_id,
            'source_repo': report.source_repo,
            'source_commit': report.source_commit,
            'timestamp': report.timestamp,
            'total_targets': report.total_targets,
            'successful_targets': report.successful_targets,
            'failed_targets': report.failed_targets,
            'duration_seconds': report.duration_seconds,
            'api_calls_used': report.api_calls_used,
            'target_results': []
        }

        for result in report.target_results:
            target_dict = {
                'target_repo': result.target_repo,
                'success': result.success,
                'error': result.error
            }

            if result.changes:
                target_dict['changes'] = {
                    'added': result.changes.added,
                    'modified': result.changes.modified,
                    'deleted': result.changes.deleted,
                    'total': result.changes.total_changes()
                }

            if result.pr_result:
                target_dict['pr'] = {
                    'success': result.pr_result.success,
                    'url': result.pr_result.pr_url,
                    'number': result.pr_result.pr_number,
                    'error': result.pr_result.error
                }

            report_dict['target_results'].append(target_dict)

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(report_dict, f, indent=2)

        logger.info(f"Report exported to {output_path}")

    @staticmethod
    def print_summary(report: SyncReport) -> None:
        """
        Print brief summary (for quiet mode)

        Args:
            report: SyncReport to summarize
        """
        if report.successful_targets == report.total_targets:
            print(f"{Fore.GREEN}✓{Style.RESET_ALL} All {report.total_targets} targets synced successfully")
        else:
            print(
                f"{Fore.YELLOW}⚠{Style.RESET_ALL} {report.successful_targets}/{report.total_targets} "
                f"targets synced ({report.failed_targets} failed)"
            )
