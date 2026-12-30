from __future__ import annotations

import argparse
import os
import sys

from rich.console import Console
from rich.markup import escape
from rich.panel import Panel

from .config import settings
from .executor import DryRunExecutor, SubprocessExecutor
from .models import Task
from .orchestrator import Orchestrator
from .report import render_markdown

console = Console()

AGENT_COLORS = {
    "Orchestrator": "bright_black",
    "Project Manager": "cyan",
    "Code Analyst": "magenta",
    "Research": "yellow",
    "Planning": "blue",
    "Coder": "green",
    "Test Agent": "bright_green",
    "Code Reviewer": "red",
}


def make_logger():
    def log(agent: str, message: str) -> None:
        color = AGENT_COLORS.get(agent, "white")
        console.print(f"[{color}]\\[{agent}][/{color}] {message}")

    return log


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="devcrew",
        description="A team of AI agents that analyzes, plans, implements, tests, and reviews a coding task.",
    )
    parser.add_argument("task", help="Description of what you want done.")
    parser.add_argument("--repo", dest="repo_url", default=None, help="GitHub repo URL to clone and work in.")
    parser.add_argument(
        "--repo-path", dest="repo_path", default=None, help="Path to an already-local repo (alternative to --repo)."
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Actually run the test command (default: dry-run reasoning only). "
        "Only use this against code you trust — it runs a real subprocess.",
    )
    parser.add_argument(
        "--test-command",
        default="pytest -q",
        help="Command used to run tests when --execute is set (default: 'pytest -q').",
    )
    parser.add_argument(
        "--max-rounds", type=int, default=None, help=f"Max coder/review rounds (default: {settings.max_review_rounds})."
    )
    parser.add_argument(
        "--report", default="devcrew_report.md", help="Where to write the markdown report (default: ./devcrew_report.md)."
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    console.print(Panel.fit("🤖 devcrew — AI agent dev team", style="bold"))

    task = Task(description=args.task, repo_url=args.repo_url, repo_path=args.repo_path)

    executor = SubprocessExecutor() if args.execute else DryRunExecutor()
    run_command = args.test_command if args.execute else None

    orchestrator = Orchestrator(
        executor=executor,
        run_command=run_command,
        max_rounds=args.max_rounds,
        on_log=make_logger(),
    )

    try:
        report = orchestrator.run(task)
    except RuntimeError as e:
        console.print(f"[bold red]Error:[/bold red] {e}")
        return 1

    markdown = render_markdown(report)
    with open(args.report, "w", encoding="utf-8") as f:
        f.write(markdown)

    status = "[bold green]APPROVED[/bold green]" if report.approved else "[bold red]NOT APPROVED[/bold red]"
    console.print(Panel.fit(f"Final status: {status}\nFiles are in: {escape(report.output_dir or '')}\nReport written to: {os.path.abspath(args.report)}"))
    return 0 if report.approved else 2


if __name__ == "__main__":
    sys.exit(main())
