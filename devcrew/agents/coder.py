from __future__ import annotations

from ..models import CoderOutput, FileChange, ImplementationPlan, ReviewResult, Task, TestResult
from .base import BaseAgent, clip_test_output, format_changes

MAX_TOKENS = 64_000  # complete files, plus the model's own thinking, have to fit

SYSTEM_PROMPT = """\
You are the Coder agent. Given a task, an implementation plan, and (if
available) a snapshot of the existing repo, write the actual code changes.

Rules:
- Output COMPLETE file contents for every file you create or modify (not diffs/snippets) —
  the caller writes your "content" field directly to disk, overwriting the file.
- When modifying an existing file, base your new content on the version shown
  in the repo snapshot and preserve unrelated parts of it.
- Never modify a file marked TRUNCATED, INCOMPLETE or "NOT shown" unless its complete
  contents are given elsewhere in the prompt; such changes are refused.
- Use paths relative to the project root.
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
        previous_changes: list[FileChange] | None = None,
        previous_tests: TestResult | None = None,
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
        if previous_changes:
            user_prompt += (
                "\n\nFiles as you left them in the previous round (these replace the snapshot's versions):\n"
                + format_changes(previous_changes)
            )
        if previous_tests:
            tests = "\n\n".join(f"### {t.path}\n```\n{t.content}\n```" for t in previous_tests.tests)
            user_prompt += (
                f"\n\nTests from the previous round:\n{tests}\n"
                f"Test execution: executed={previous_tests.executed}, passed={previous_tests.passed}\n"
                f"Test output/reasoning:\n{clip_test_output(previous_tests.output)}"
            )
        if review_feedback and not review_feedback.approved:
            user_prompt += (
                "\n\nA previous version of your changes was reviewed and NOT approved. "
                f"Reviewer summary: {review_feedback.summary}\n"
                f"Issues to fix: {review_feedback.issues}\n"
                f"Suggestions: {review_feedback.suggestions}\n"
                "Produce a corrected full version of every file that needs to change. "
                "Files you leave out stay as they were in the previous round."
            )

        data = self.ask_json(user_prompt, max_tokens=MAX_TOKENS)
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
