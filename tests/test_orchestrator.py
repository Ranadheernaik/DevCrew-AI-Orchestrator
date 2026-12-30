from unittest.mock import patch

import pytest

from devcrew.config import Settings
from devcrew.executor import DryRunExecutor
from devcrew.models import (
    CoderOutput,
    ImplementationPlan,
    PMPlan,
    ResearchNotes,
    ReviewResult,
    Task,
    TestResult,
    CodeAnalysis,
)
from devcrew.orchestrator import Orchestrator


@pytest.fixture(autouse=True)
def _temporary_workdir(tmp_path, monkeypatch):
    monkeypatch.setattr("devcrew.orchestrator.settings", Settings(workdir=str(tmp_path / "ws")))


def _make_orchestrator(max_rounds=3):
    return Orchestrator(executor=DryRunExecutor(), max_rounds=max_rounds, on_log=lambda a, m: None)


@patch("devcrew.agents.reviewer.ReviewerAgent.review")
@patch("devcrew.agents.tester.TestAgent.write_and_run")
@patch("devcrew.agents.coder.CoderAgent.implement")
@patch("devcrew.agents.planning.PlanningAgent.plan")
@patch("devcrew.agents.research.ResearchAgent.research")
@patch("devcrew.agents.code_analyst.CodeAnalystAgent.analyze")
@patch("devcrew.agents.project_manager.ProjectManagerAgent.plan")
def test_stops_early_on_first_approval(
    pm_plan, analyze, research, plan, implement, write_and_run, review
):
    pm_plan.return_value = PMPlan(summary="s", subtasks=[])
    analyze.return_value = CodeAnalysis(summary="s")
    research.return_value = ResearchNotes(summary="s")
    plan.return_value = ImplementationPlan(summary="s")
    implement.return_value = CoderOutput(summary="s", changes=[])
    write_and_run.return_value = TestResult(summary="s")
    review.return_value = ReviewResult(approved=True, summary="looks good")

    orch = _make_orchestrator(max_rounds=5)
    report = orch.run(Task(description="do a thing"))

    assert report.approved is True
    assert len(report.rounds) == 1  # should not keep looping once approved
    assert review.call_count == 1


@patch("devcrew.agents.reviewer.ReviewerAgent.review")
@patch("devcrew.agents.tester.TestAgent.write_and_run")
@patch("devcrew.agents.coder.CoderAgent.implement")
@patch("devcrew.agents.planning.PlanningAgent.plan")
@patch("devcrew.agents.research.ResearchAgent.research")
@patch("devcrew.agents.code_analyst.CodeAnalystAgent.analyze")
@patch("devcrew.agents.project_manager.ProjectManagerAgent.plan")
def test_gives_up_after_max_rounds(
    pm_plan, analyze, research, plan, implement, write_and_run, review
):
    pm_plan.return_value = PMPlan(summary="s", subtasks=[])
    analyze.return_value = CodeAnalysis(summary="s")
    research.return_value = ResearchNotes(summary="s")
    plan.return_value = ImplementationPlan(summary="s")
    implement.return_value = CoderOutput(summary="s", changes=[])
    write_and_run.return_value = TestResult(summary="s")
    review.return_value = ReviewResult(approved=False, summary="nope", issues=["bug"])

    orch = _make_orchestrator(max_rounds=2)
    report = orch.run(Task(description="do a thing"))

    assert report.approved is False
    assert len(report.rounds) == 2
    assert review.call_count == 2
    # Coder should have been re-invoked with the prior review's feedback on round 2
    second_call_kwargs = implement.call_args_list[1].kwargs
    assert second_call_kwargs["review_feedback"].approved is False
