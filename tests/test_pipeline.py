"""End-to-end runs of the real agents and orchestrator, with only the model faked."""

from pathlib import Path
from unittest.mock import patch

import pytest

from devcrew.config import Settings
from devcrew.executor import SubprocessExecutor
from devcrew.models import Task
from devcrew.orchestrator import Orchestrator
from devcrew.repo import MAX_FILE_CHARS
from devcrew.report import render_markdown

AGENTS = ("Project Manager", "Code Analyst", "Research", "Planning", "Coder", "Test", "Code Reviewer")


class FakeModel:
    """Answers each agent; `coder` is a list with one {path: content} dict per round."""

    def __init__(self, coder, approved=True, tests=None, files_to_touch=()):
        self.coder = list(coder)
        self.approved = approved
        self.tests = tests or {}
        self.files_to_touch = list(files_to_touch)
        self.prompts = {name: [] for name in AGENTS}

    def __call__(self, system, user, **kwargs):
        agent = next(name for name in AGENTS if system.startswith(f"You are the {name} agent"))
        self.prompts[agent].append(user)
        if agent == "Coder":
            files = self.coder[len(self.prompts["Coder"]) - 1]
            return {"summary": "s", "changes": [{"path": p, "action": "modify", "content": c} for p, c in files.items()]}
        if agent == "Test":
            return {
                "summary": "s",
                "tests": [{"path": p, "content": c} for p, c in self.tests.items()],
                "expected_to_pass": True,
            }
        if agent == "Code Reviewer":
            return {"approved": self.approved, "summary": "s", "issues": []}
        return {"summary": "s", "files_to_touch": self.files_to_touch}


@pytest.fixture
def run(tmp_path, monkeypatch):
    monkeypatch.setattr("devcrew.orchestrator.settings", Settings(workdir=str(tmp_path / "ws")))

    def _run(model, repo=None, command=None, rounds=1):
        orch = Orchestrator(
            executor=SubprocessExecutor() if command else None,
            run_command=command,
            max_rounds=rounds,
            on_log=lambda agent, message: None,
        )
        with patch("devcrew.llm.call_json", model):
            return orch.run(Task("do it", repo_path=str(repo) if repo else None))

    return _run


@pytest.fixture
def repo(tmp_path):
    path = tmp_path / "repo"
    path.mkdir()
    (path / "app.py").write_text("ORIGINAL")
    return path


def test_task_without_a_repo_saves_code_and_tests(run):
    report = run(FakeModel([{"palindrome.py": "code"}], tests={"test_palindrome.py": "test"}))
    out = Path(report.output_dir)
    assert report.approved
    assert (out / "palindrome.py").read_text() == "code"
    assert (out / "test_palindrome.py").read_text() == "test"
    assert str(out) in render_markdown(report)


def test_execute_runs_the_command_for_a_task_without_a_repo(run):
    report = run(FakeModel([{"a.txt": "hello"}]), command="cat a.txt")
    result = report.rounds[0]["test_result"]
    assert (result.executed, result.passed, result.output) == (True, True, "hello")
    assert report.approved


def test_failed_tests_override_the_reviewers_approval(run, repo):
    report = run(FakeModel([{"app.py": "new"}], approved=True), repo, command="exit 1")
    assert not report.approved
    assert report.final_review.issues


@pytest.mark.parametrize("value", ["false", "true", 1, None])
def test_only_a_real_true_counts_as_approval(run, repo, value):
    assert not run(FakeModel([{"app.py": "new"}], approved=value), repo).approved


def test_next_round_sees_previous_code_tests_and_output(run, repo):
    model = FakeModel([{"app.py": "ROUND_1", "b.py": "B_CODE"}, {"app.py": "ROUND_2"}], tests={"test_a.py": "A_TEST"})
    run(model, repo, command="echo BOOM; exit 1", rounds=2)

    second = model.prompts["Coder"][1]
    for expected in ("ROUND_1", "B_CODE", "A_TEST", "BOOM", "passed=False"):
        assert expected in second
    # Files changed only in round 1 are still tested and reviewed in round 2.
    for agent in ("Test", "Code Reviewer"):
        assert "ROUND_2" in model.prompts[agent][1] and "B_CODE" in model.prompts[agent][1]
        assert "ROUND_1" not in model.prompts[agent][1]


def test_reviewer_and_tester_see_long_files_in_full(run, repo):
    model = FakeModel([{"app.py": "x" * 9000 + "THE END"}])
    run(model, repo)
    assert "THE END" in model.prompts["Test"][0]
    assert "THE END" in model.prompts["Code Reviewer"][0]


def test_refused_change_goes_back_to_the_coder_with_the_full_file(run, repo):
    original = "x" * MAX_FILE_CHARS + "THE END"
    (repo / "big.py").write_text(original)
    model = FakeModel([{"big.py": "lossy"}, {"big.py": "good"}])
    report = run(model, repo, rounds=2)

    assert len(model.prompts["Code Reviewer"]) == 1  # the refused round wasn't reviewed
    assert not report.rounds[0]["review"].approved
    assert "THE END" in model.prompts["Coder"][1] and "Refused" in model.prompts["Coder"][1]
    assert report.approved and (repo / "big.py").read_text() == "good"


def test_planned_large_file_is_shown_in_full_from_the_start(run, repo):
    (repo / "big.py").write_text("x" * MAX_FILE_CHARS + "THE END")
    model = FakeModel([{"big.py": "good"}], files_to_touch=["big.py"])
    assert run(model, repo).approved
    assert "THE END" in model.prompts["Coder"][0]


def test_escaping_path_is_never_written_or_approved(run, repo):
    report = run(FakeModel([{"../evil.txt": "x"}]), repo)
    assert not report.approved
    assert not (repo.parent / "evil.txt").exists()


def test_tester_cannot_overwrite_an_existing_test_file(run, repo):
    (repo / "test_old.py").write_text("OLD TESTS")
    report = run(FakeModel([{"app.py": "new"}], tests={"test_old.py": "x"}), repo)
    assert (repo / "test_old.py").read_text() == "OLD TESTS"
    assert report.rounds[0]["test_result"].passed is False
