from __future__ import annotations

from typing import Any

from .. import llm
from ..models import FileChange

MAX_TEST_OUTPUT_CHARS = 10_000


def format_changes(changes: list[FileChange]) -> str:
    """Render changed files in full for a prompt."""
    return "\n\n".join(
        f"### {c.path} (delete)" if c.action == "delete" else f"### {c.path} ({c.action})\n```\n{c.content}\n```"
        for c in changes
    )


def clip_test_output(output: str) -> str:
    """Keep the end of long test output, where failures are summarised."""
    if len(output) <= MAX_TEST_OUTPUT_CHARS:
        return output
    return f"[... first {len(output) - MAX_TEST_OUTPUT_CHARS} characters cut ...]\n{output[-MAX_TEST_OUTPUT_CHARS:]}"


class BaseAgent:
    """Common plumbing for all agents: a name, a system prompt, and a
    call_json helper that logs what happened for the console/report."""

    name: str = "Agent"
    system_prompt: str = "You are a helpful software engineering assistant."

    def __init__(self, on_log=None):
        self._on_log = on_log

    def log(self, message: str) -> None:
        if self._on_log:
            self._on_log(self.name, message)

    def ask_json(self, user_prompt: str, *, max_tokens: int | None = None) -> dict[str, Any]:
        return llm.call_json(self.system_prompt, user_prompt, max_tokens=max_tokens)
