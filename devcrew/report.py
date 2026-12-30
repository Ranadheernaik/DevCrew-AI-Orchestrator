from __future__ import annotations

from .models import RunReport


def render_markdown(report: RunReport) -> str:
    t = report.task
    lines: list[str] = []
    lines.append("# devcrew Run Report\n")
    lines.append(f"**Task:** {t.description}\n")
    if t.repo_url:
        lines.append(f"**Repo:** {t.repo_url}\n")

    if report.output_dir:
        lines.append(f"**Files are in:** `{report.output_dir}`\n")

    lines.append(f"\n**Final status:** {'✅ APPROVED' if report.approved else '❌ NOT APPROVED (max rounds reached)'}\n")

    if report.pm_plan:
        lines.append("\n## Project Manager Plan\n")
        lines.append(report.pm_plan.summary + "\n")
        for st in report.pm_plan.subtasks:
            lines.append(f"- **[{st.owner}] {st.title}** — {st.details}")

    if report.analysis:
        lines.append("\n## Code Analysis\n")
        lines.append(report.analysis.summary + "\n")
        if report.analysis.relevant_files:
            lines.append("Relevant files: " + ", ".join(f"`{f}`" for f in report.analysis.relevant_files))
        if report.analysis.risks:
            lines.append("\nRisks:")
            for r in report.analysis.risks:
                lines.append(f"- {r}")

    if report.research:
        lines.append("\n## Research Notes\n")
        lines.append(report.research.summary + "\n")
        for f in report.research.findings:
            lines.append(f"- {f}")

    if report.plan:
        lines.append("\n## Implementation Plan\n")
        lines.append(report.plan.summary + "\n")
        for s in report.plan.steps:
            lines.append(f"- {s}")

    for entry in report.rounds:
        rn = entry["round"]
        coder_output = entry["coder_output"]
        test_result = entry["test_result"]
        review = entry["review"]

        lines.append(f"\n## Round {rn}\n")
        lines.append(f"**Coder:** {coder_output.summary}\n")
        for c in coder_output.changes:
            lines.append(f"- `{c.path}` ({c.action}) — {c.explanation}")

        lines.append(f"\n**Tests:** {test_result.summary}")
        lines.append(f"- executed: {test_result.executed}, passed: {test_result.passed}")
        if test_result.output:
            lines.append(f"- notes: {test_result.output[:800]}")
        for tf in test_result.tests:
            lines.append(f"- wrote `{tf.path}`")

        lines.append(f"\n**Review verdict:** {'APPROVED' if review.approved else 'CHANGES REQUESTED'}")
        lines.append(review.summary)
        if review.issues:
            lines.append("\nIssues:")
            for i in review.issues:
                lines.append(f"- {i}")
        if review.suggestions:
            lines.append("\nSuggestions:")
            for s in review.suggestions:
                lines.append(f"- {s}")

    return "\n".join(lines) + "\n"
