from __future__ import annotations

from ..models import CoderOutput, ReviewResult, Task, TestResult
from .base import BaseAgent, clip_test_output, format_changes

SYSTEM_PROMPT = """\
You are the Code Reviewer agent, the last gate before changes ship. Review
the Coder agent's changes and the Test agent's results critically:
correctness, edge cases, style/readability, and whether tests actually cover
the change. If tests failed or weren't run and you can't be confident the
code works, do not approve. Be specific and actionable in feedback — the
Coder agent will use it to fix things.

Respond as JSON:
{
  "approved": true/false,
  "summary": "...",
  "issues": ["...", ...],
  "suggestions": ["...", ...]
}
"""


class ReviewerAgent(BaseAgent):
    name = "Code Reviewer"
    system_prompt = SYSTEM_PROMPT

    def review(self, task: Task, coder_output: CoderOutput, test_result: TestResult) -> ReviewResult:
        self.log("Reviewing changes...")
        test_preview = "\n\n".join(f"### {t.path}\n```\n{t.content}\n```" for t in test_result.tests)
        user_prompt = (
            f"Task: {task.description}\n\n"
            f"Coder summary: {coder_output.summary}\n"
            f"Changed files:\n{format_changes(coder_output.changes)}\n\n"
            f"Test summary: {test_result.summary}\n"
            f"Tests:\n{test_preview}\n"
            f"Test execution: executed={test_result.executed}, passed={test_result.passed}\n"
            f"Test output/reasoning: {clip_test_output(test_result.output)}\n"
        )
        data = self.ask_json(user_prompt)
        result = ReviewResult(
            approved=data.get("approved") is True,
            summary=data.get("summary", ""),
            issues=data.get("issues", []),
            suggestions=data.get("suggestions", []),
            raw=data,
        )
        self.log(f"Verdict: {'APPROVED' if result.approved else 'CHANGES REQUESTED'}")
        return result
