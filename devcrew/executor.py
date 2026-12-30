from __future__ import annotations

import subprocess
from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class ExecutionResult:
    ran: bool
    passed: bool | None
    output: str


class Executor(ABC):
    """Interface for actually running tests against a workspace.

    devcrew ships with a DryRunExecutor by default (no sandboxing risk, LLM
    reasons about likely outcomes instead). Swap in SubprocessExecutor (or
    write your own, e.g. a Docker-based one) when you're ready to actually
    execute code -- that's the extension point this project was designed for.
    """

    @abstractmethod
    def run(self, workdir: str, command: str) -> ExecutionResult: ...


class DryRunExecutor(Executor):
    """Doesn't actually execute anything. The TestAgent instead asks the LLM
    to reason about whether the tests would plausibly pass, given the code."""

    def run(self, workdir: str, command: str) -> ExecutionResult:
        return ExecutionResult(
            ran=False,
            passed=None,
            output="(dry run: no command executed; set --execute to run tests for real)",
        )


class SubprocessExecutor(Executor):
    """Actually runs a shell command (e.g. `pytest -q`) in the workspace directory.

    This is intentionally minimal (no container isolation). Only use it against
    code you trust, e.g. in a disposable environment/CI runner.
    """

    def __init__(self, timeout: int = 120):
        self.timeout = timeout

    def run(self, workdir: str, command: str) -> ExecutionResult:
        try:
            result = subprocess.run(
                command,
                shell=True,
                cwd=workdir,
                capture_output=True,
                text=True,
                timeout=self.timeout,
            )
            output = (result.stdout or "") + (result.stderr or "")
            return ExecutionResult(ran=True, passed=result.returncode == 0, output=output.strip())
        except subprocess.TimeoutExpired:
            return ExecutionResult(ran=True, passed=False, output=f"Command timed out after {self.timeout}s")
        except OSError as e:
            return ExecutionResult(ran=True, passed=False, output=f"Failed to run command: {e}")
