from __future__ import annotations

from ..executor import Executor
from ..models import CoderOutput, FileChange, Task, TestFile, TestResult
from .base import BaseAgent

SYSTEM_PROMPT = """\
You are the Test agent. Given a task and the code the Coder agent just wrote,
write focused tests for the new/changed behavior (unit tests where possible).
Pick a sensible test framework for the language (e.g. pytest for Python,
jest for JS/TS). Also give a short judgment of whether you expect the tests
to pass against the given code, and why, in case they are not actually
executed.

Respond as JSON:
{
  "summary": "...",
  "tests": [{"path": "tests/test_foo.py", "content": "..."}],
  "expected_to_pass": true,
  "reasoning": "..."
}
"""


class TestAgent(BaseAgent):
    name = "Test Agent"
    system_prompt = SYSTEM_PROMPT

    def __init__(self, executor: Executor, run_command: str | None = None, on_log=None):
        super().__init__(on_log=on_log)
        self.executor = executor
        self.run_command = run_command

    def write_and_run(self, task: Task, coder_output: CoderOutput, workdir: str | None) -> TestResult:
        self.log("Writing tests...")
        changed_files_preview = "\n\n".join(
            f"### {c.path} ({c.action})\n```\n{c.content[:4000]}\n```" for c in coder_output.changes
        )
        user_prompt = (
            f"Task: {task.description}\n\n"
            f"Coder summary: {coder_output.summary}\n\n"
            f"Changed files:\n{changed_files_preview}"
        )
        data = self.ask_json(user_prompt, max_tokens=4096)
        tests = [TestFile(path=t.get("path", ""), content=t.get("content", "")) for t in data.get("tests", [])]

        result = TestResult(summary=data.get("summary", ""), tests=tests, raw=data)

        if workdir and self.run_command:
            self.log(f"Executing: {self.run_command}")
            from .. import repo as repo_mod

            repo_mod.apply_changes(
                workdir,
                [FileChange(path=t.path, action="modify", content=t.content) for t in tests],
            )
            exec_result = self.executor.run(workdir, self.run_command)
            result.executed = exec_result.ran
            result.passed = exec_result.passed
            result.output = exec_result.output
        else:
            # Dry run: fall back to the LLM's own expectation.
            result.executed = False
            result.passed = data.get("expected_to_pass")
            result.output = data.get("reasoning", "")

        self.log(f"Wrote {len(result.tests)} test file(s); executed={result.executed} passed={result.passed}")
        return result
