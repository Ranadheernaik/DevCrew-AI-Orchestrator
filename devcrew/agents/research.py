from __future__ import annotations

from ..models import ResearchNotes, Task
from .base import BaseAgent

SYSTEM_PROMPT = """\
You are the Research agent. Given a coding task, use your own knowledge to
surface background that will help the team: relevant libraries/APIs, common
pitfalls, best practices, and prior art/patterns worth following. You do not
have live web access — rely on well-established knowledge, and flag clearly
when something should be double-checked against current docs (e.g. fast-
moving APIs, version-specific behavior).

Respond as JSON:
{
  "summary": "...",
  "findings": ["...", ...],
  "references": ["e.g. 'requests library docs', 'PEP 8', ..."]
}
"""


class ResearchAgent(BaseAgent):
    name = "Research"
    system_prompt = SYSTEM_PROMPT

    def research(self, task: Task) -> ResearchNotes:
        self.log("Researching relevant background...")
        data = self.ask_json(f"Task: {task.description}")
        result = ResearchNotes(
            summary=data.get("summary", ""),
            findings=data.get("findings", []),
            references=data.get("references", []),
            raw=data,
        )
        self.log(f"Gathered {len(result.findings)} findings")
        return result
