from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Task:
    """The unit of work handed in by the user."""

    description: str
    repo_url: str | None = None
    repo_path: str | None = None  # local path once cloned/prepared


@dataclass
class Subtask:
    id: str
    title: str
    owner: str  # which agent should handle it
    details: str


@dataclass
class PMPlan:
    summary: str
    subtasks: list[Subtask] = field(default_factory=list)


@dataclass
class CodeAnalysis:
    summary: str
    relevant_files: list[str] = field(default_factory=list)
    languages: list[str] = field(default_factory=list)
    risks: list[str] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class ResearchNotes:
    summary: str
    findings: list[str] = field(default_factory=list)
    references: list[str] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class ImplementationPlan:
    summary: str
    steps: list[str] = field(default_factory=list)
    files_to_touch: list[str] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class FileChange:
    path: str
    action: str  # "create" | "modify" | "delete"
    content: str = ""  # full new file content for create/modify
    explanation: str = ""


@dataclass
class CoderOutput:
    summary: str
    changes: list[FileChange] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class TestFile:
    path: str
    content: str


@dataclass
class TestResult:
    summary: str
    tests: list[TestFile] = field(default_factory=list)
    executed: bool = False
    passed: bool | None = None  # None = not executed
    output: str = ""
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class ReviewResult:
    approved: bool
    summary: str
    issues: list[str] = field(default_factory=list)
    suggestions: list[str] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class RunReport:
    task: Task
    pm_plan: PMPlan | None = None
    analysis: CodeAnalysis | None = None
    research: ResearchNotes | None = None
    plan: ImplementationPlan | None = None
    rounds: list[dict[str, Any]] = field(default_factory=list)
    final_review: ReviewResult | None = None
    approved: bool = False
    output_dir: str | None = None  # where the changed files were written
