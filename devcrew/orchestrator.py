from __future__ import annotations

import os
import time
from dataclasses import replace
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
from .models import CoderOutput, FileChange, ReviewResult, RunReport, Task, TestResult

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

    def prepare_workspace(self, task: Task) -> repo_mod.Workspace:
        """Set up the directory this run works in: a fresh clone, the given
        local repo, or a new empty directory for a task without a repo."""
        if task.repo_url:
            self.on_log("Orchestrator", f"Cloning {task.repo_url} ...")
            task.repo_path = repo_mod.clone_repo(task.repo_url, settings.workdir)
        if task.repo_path:
            return repo_mod.Workspace(task.repo_path, repo_mod.snapshot_repo(task.repo_path))
        return repo_mod.Workspace(repo_mod.new_run_dir(settings.workdir, "new-project"))

    def run(self, task: Task) -> RunReport:
        report = RunReport(task=task)

        workspace = self.prepare_workspace(task)
        report.output_dir = os.path.abspath(workspace.root)
        repo_snapshot_text = workspace.prompt_text

        # --- Fan-out stage: analyst, research, planning all inform the plan ---
        report.pm_plan = self.pm.plan(task, repo_snapshot_text)
        report.analysis = self.analyst.analyze(task, repo_snapshot_text)
        report.research = self.researcher.research(task)
        report.plan = self.planner.plan(task, report.analysis, report.research)
        workspace.show_in_full(report.plan.files_to_touch)

        # --- Coder -> Test -> Review loop ---
        review: ReviewResult | None = None
        test_result: TestResult | None = None
        current: dict[str, FileChange] = {}  # latest version of every file changed so far
        for round_num in range(1, self.max_rounds + 1):
            self.on_log("Orchestrator", f"--- Round {round_num}/{self.max_rounds} ---")
            coder_output = self.coder.implement(
                task,
                report.plan,
                workspace.prompt_text,
                review_feedback=review,
                previous_changes=list(current.values()),
                previous_tests=test_result,
            )

            applied, refused = workspace.apply(coder_output.changes)
            current.update((c.path, c) for c in applied)

            if refused:
                # Don't test or review a half-applied change; send it back. Show
                # the Coder the files it needs in full so the next round can work.
                workspace.show_in_full([c.path for c in coder_output.changes])
                test_result = TestResult(summary="Not tested: some changes were refused.")
                review = ReviewResult(
                    approved=False, summary="Some file changes were refused and not written.", issues=refused
                )
                for message in refused:
                    self.on_log("Orchestrator", message)
            else:
                # Test and review everything changed so far, not just this round's files.
                all_changes = CoderOutput(summary=coder_output.summary, changes=list(current.values()))
                test_result = self.tester.write_and_run(task, all_changes, workspace)
                review = self._gate(self.reviewer.review(task, all_changes, test_result), test_result)

            report.rounds.append(
                {
                    "round": round_num,
                    "coder_output": coder_output,
                    "test_result": test_result,
                    "review": review,
                    "timestamp": time.time(),
                }
            )
            if review.approved:
                break

        report.final_review = review
        report.approved = review is not None and review.approved
        return report

    def _gate(self, review: ReviewResult, test_result: TestResult) -> ReviewResult:
        """The reviewer can't approve a change whose executed tests failed."""
        if review.approved and test_result.executed and test_result.passed is not True:
            self.on_log("Orchestrator", "Tests failed, so the reviewer's approval does not count.")
            return replace(
                review, approved=False, issues=[*review.issues, "The tests were run and failed. Make them pass."]
            )
        return review
