from __future__ import annotations

from typing import Any

from .. import llm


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
