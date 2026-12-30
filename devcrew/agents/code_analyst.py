from __future__ import annotations

from ..models import CodeAnalysis, Task
from .base import BaseAgent

SYSTEM_PROMPT = """\
You are the Code Analyst agent. Given a repo snapshot (file tree + contents)
and a task, identify what's relevant: which files/modules matter for this
task, what languages/frameworks are in play, and any risks or gotchas
(fragile code, missing tests, unclear ownership, etc). Be specific about file
paths you actually see in the snapshot — don't invent files.

Respond as JSON:
{
  "summary": "...",
  "relevant_files": ["path/to/file.py", ...],
  "languages": ["python", ...],
  "risks": ["...", ...]
}
"""


class CodeAnalystAgent(BaseAgent):
    name = "Code Analyst"
    system_prompt = SYSTEM_PROMPT

    def analyze(self, task: Task, repo_snapshot_text: str | None) -> CodeAnalysis:
        self.log("Analyzing codebase...")
        if not repo_snapshot_text:
            return CodeAnalysis(
                summary="No existing repository was provided; this is a greenfield task.",
            )
        user_prompt = f"Task: {task.description}\n\nRepo snapshot:\n{repo_snapshot_text}"
        data = self.ask_json(user_prompt, max_tokens=2048)
        result = CodeAnalysis(
            summary=data.get("summary", ""),
            relevant_files=data.get("relevant_files", []),
            languages=data.get("languages", []),
            risks=data.get("risks", []),
            raw=data,
        )
        self.log(f"Found {len(result.relevant_files)} relevant files")
        return result
