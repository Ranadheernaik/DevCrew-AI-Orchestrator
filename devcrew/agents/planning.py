from __future__ import annotations

from ..models import CodeAnalysis, ImplementationPlan, ResearchNotes, Task
from .base import BaseAgent

SYSTEM_PROMPT = """\
You are the Planning agent. Given the task, the Code Analyst's findings, and
the Research agent's notes, produce a concrete, ordered implementation plan
that a Coder agent can follow directly. Be specific about which files to
create/modify. Keep it tight — a handful of clear steps, not a novel.

Respond as JSON:
{
  "summary": "...",
  "steps": ["1. ...", "2. ...", ...],
  "files_to_touch": ["path/to/file.py", ...]
}
"""


class PlanningAgent(BaseAgent):
    name = "Planning"
    system_prompt = SYSTEM_PROMPT

    def plan(
        self,
        task: Task,
        analysis: CodeAnalysis,
        research: ResearchNotes,
    ) -> ImplementationPlan:
        self.log("Drafting implementation plan...")
        user_prompt = (
            f"Task: {task.description}\n\n"
            f"Code Analyst summary: {analysis.summary}\n"
            f"Relevant files: {analysis.relevant_files}\n"
            f"Risks: {analysis.risks}\n\n"
            f"Research summary: {research.summary}\n"
            f"Findings: {research.findings}\n"
        )
        data = self.ask_json(user_prompt, max_tokens=2048)
        result = ImplementationPlan(
            summary=data.get("summary", ""),
            steps=data.get("steps", []),
            files_to_touch=data.get("files_to_touch", []),
            raw=data,
        )
        self.log(f"Plan has {len(result.steps)} steps touching {len(result.files_to_touch)} files")
        return result
