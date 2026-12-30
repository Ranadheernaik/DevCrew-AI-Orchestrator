from __future__ import annotations

from ..models import PMPlan, Subtask, Task
from .base import BaseAgent

SYSTEM_PROMPT = """\
You are the Project Manager agent leading a small AI engineering team.
Given a coding task (and optionally a repo overview), break it into a short,
concrete plan: a one-paragraph summary, and 2-5 subtasks assigned to your
team: code_analyst, research, planning. Keep subtasks concrete and scoped —
this plan sets up what the team investigates before anyone writes code.

Respond as JSON:
{
  "summary": "...",
  "subtasks": [
    {"id": "1", "title": "...", "owner": "code_analyst|research|planning", "details": "..."}
  ]
}
"""


class ProjectManagerAgent(BaseAgent):
    name = "Project Manager"
    system_prompt = SYSTEM_PROMPT

    def plan(self, task: Task, repo_overview: str | None) -> PMPlan:
        self.log("Breaking down the task...")
        user_prompt = f"Task: {task.description}\n"
        if repo_overview:
            user_prompt += f"\nRepo overview:\n{repo_overview}"
        else:
            user_prompt += "\n(No existing repo provided — this is a greenfield task.)"

        data = self.ask_json(user_prompt)
        subtasks = [
            Subtask(
                id=str(st.get("id", i)),
                title=st.get("title", ""),
                owner=st.get("owner", "planning"),
                details=st.get("details", ""),
            )
            for i, st in enumerate(data.get("subtasks", []), start=1)
        ]
        plan = PMPlan(summary=data.get("summary", ""), subtasks=subtasks)
        self.log(f"Plan ready: {len(plan.subtasks)} subtasks")
        return plan
