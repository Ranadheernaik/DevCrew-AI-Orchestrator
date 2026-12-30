from __future__ import annotations

from ..models import CoderOutput, FileChange, ImplementationPlan, ReviewResult, Task
from .base import BaseAgent

SYSTEM_PROMPT = """\
You are the Coder agent. Given a task, an implementation plan, and (if
available) a snapshot of the existing repo, write the actual code changes.

Rules:
- Output COMPLETE file contents for every file you create or modify (not diffs/snippets) —
  the caller writes your "content" field directly to disk, overwriting the file.
- When modifying an existing file, base your new content on the version shown
  in the repo snapshot and preserve unrelated parts of it.
- Only touch files that are actually necessary for the task.
- Write clean, idiomatic code with brief comments where non-obvious.
- If you were given reviewer feedback from a previous round, address every
  point in it.

Respond as JSON:
{
  "summary": "...",
  "changes": [
    {"path": "src/foo.py", "action": "create|modify|delete", "content": "...", "explanation": "..."}
  ]
}
"""


class CoderAgent(BaseAgent):
    name = "Coder"
    system_prompt = SYSTEM_PROMPT

    def implement(
        self,
        task: Task,
        plan: ImplementationPlan,
        repo_snapshot_text: str | None,
        review_feedback: ReviewResult | None = None,
    ) -> CoderOutput:
        self.log("Writing code...")
        user_prompt = (
            f"Task: {task.description}\n\n"
            f"Implementation plan:\n{plan.summary}\n"
            + "\n".join(plan.steps)
            + f"\n\nFiles to touch: {plan.files_to_touch}\n"
        )
        if repo_snapshot_text:
            user_prompt += f"\nExisting repo snapshot:\n{repo_snapshot_text}"
        if review_feedback and not review_feedback.approved:
            user_prompt += (
                "\n\nA previous version of your changes was reviewed and NOT approved. "
                f"Reviewer summary: {review_feedback.summary}\n"
                f"Issues to fix: {review_feedback.issues}\n"
                f"Suggestions: {review_feedback.suggestions}\n"
                "Produce a corrected full version of every affected file."
            )

        data = self.ask_json(user_prompt, max_tokens=8192)
        changes = [
            FileChange(
                path=c.get("path", ""),
                action=c.get("action", "modify"),
                content=c.get("content", ""),
                explanation=c.get("explanation", ""),
            )
            for c in data.get("changes", [])
        ]
        result = CoderOutput(summary=data.get("summary", ""), changes=changes, raw=data)
        self.log(f"Produced {len(result.changes)} file change(s)")
        return result
