from __future__ import annotations

import os
import time
from typing import Callable

from . import repo as repo_mod
from .agents import (
    CodeAnalystAgent,
    CoderAgent,
    PlanningAgent,
    ProjectManagerAgent,
    ResearchAgent,
    ReviewerAgent,
    TestAgent,
)
from .config import settings
from .executor import DryRunExecutor, Executor
from .models import RunReport, Task

LogCallback = Callable[[str, str], None]


class Orchestrator:
    """Runs the full pipeline:

    PM -> {Code Analyst, Research, Planning} -> Coder -> Test -> Reviewer
      -> (loop back to Coder up to max_rounds if not approved) -> report
    """

    def __init__(
        self,
        executor: Executor | None = None,
        run_command: str | None = None,
        max_rounds: int | None = None,
        on_log: LogCallback | None = None,
    ):
        self.executor = executor or DryRunExecutor()
        self.run_command = run_command
        self.max_rounds = max_rounds or settings.max_review_rounds
        self.on_log = on_log or (lambda agent, msg: print(f"[{agent}] {msg}"))

        self.pm = ProjectManagerAgent(on_log=self.on_log)
        self.analyst = CodeAnalystAgent(on_log=self.on_log)
        self.researcher = ResearchAgent(on_log=self.on_log)
        self.planner = PlanningAgent(on_log=self.on_log)
        self.coder = CoderAgent(on_log=self.on_log)
        self.tester = TestAgent(self.executor, run_command=self.run_command, on_log=self.on_log)
        self.reviewer = ReviewerAgent(on_log=self.on_log)

    def prepare_repo(self, task: Task) -> str | None:
        """Clone the repo if a URL was given. Returns the local snapshot text, or None."""
        if task.repo_url:
            dest = os.path.join(settings.workdir, "repo")
            self.on_log("Orchestrator", f"Cloning {task.repo_url} ...")
            path = repo_mod.clone_repo(task.repo_url, dest)
            task.repo_path = path
        if task.repo_path:
            snapshot = repo_mod.snapshot_repo(task.repo_path)
            return snapshot.text
        return None

    def run(self, task: Task) -> RunReport:
        os.makedirs(settings.workdir, exist_ok=True)
        report = RunReport(task=task)

        repo_snapshot_text = self.prepare_repo(task)

        # --- Fan-out stage: analyst, research, planning all inform the plan ---
        report.pm_plan = self.pm.plan(task, repo_snapshot_text)
        report.analysis = self.analyst.analyze(task, repo_snapshot_text)
        report.research = self.researcher.research(task)
        report.plan = self.planner.plan(task, report.analysis, report.research)

        # --- Coder -> Test -> Review loop ---
        review_feedback = None
        for round_num in range(1, self.max_rounds + 1):
            self.on_log("Orchestrator", f"--- Round {round_num}/{self.max_rounds} ---")
            coder_output = self.coder.implement(
                task, report.plan, repo_snapshot_text, review_feedback=review_feedback
            )

            if task.repo_path:
                repo_mod.apply_changes(task.repo_path, coder_output.changes)

            test_result = self.tester.write_and_run(task, coder_output, task.repo_path)
            review = self.reviewer.review(task, coder_output, test_result)

            report.rounds.append(
                {
                    "round": round_num,
                    "coder_output": coder_output,
                    "test_result": test_result,
                    "review": review,
                    "timestamp": time.time(),
                }
            )
            review_feedback = review

            if review.approved:
                report.approved = True
                report.final_review = review
                break
        else:
            report.approved = False
            report.final_review = review_feedback

        return report
