from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass

from .models import FileChange

# Directories/extensions we skip when building a text snapshot of a repo, to
# keep prompts small and avoid binary noise.
SKIP_DIRS = {
    ".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build",
    ".mypy_cache", ".pytest_cache", ".idea", ".vscode",
}
SKIP_EXTS = {
    ".png", ".jpg", ".jpeg", ".gif", ".ico", ".pdf", ".zip", ".gz", ".lock",
    ".woff", ".woff2", ".ttf", ".mp4", ".mp3", ".bin", ".exe", ".so", ".dll",
}
MAX_FILE_CHARS = 20_000  # per-file cap when snapshotting, to protect context size
MAX_TOTAL_CHARS = 120_000  # overall snapshot cap


def clone_repo(repo_url: str, dest_dir: str) -> str:
    """Shallow-clone a repo into dest_dir. Returns the local path."""
    os.makedirs(os.path.dirname(dest_dir) or ".", exist_ok=True)
    if os.path.exists(dest_dir):
        return dest_dir
    result = subprocess.run(
        ["git", "clone", "--depth", "1", repo_url, dest_dir],
        capture_output=True,
        text=True,
        timeout=120,
    )
    if result.returncode != 0:
        raise RuntimeError(f"git clone failed: {result.stderr.strip()}")
    return dest_dir


@dataclass
class RepoSnapshot:
    root: str
    file_list: list[str]
    text: str  # concatenated, size-capped view of the repo for prompting


def snapshot_repo(root: str) -> RepoSnapshot:
    """Walk a repo and build a bounded text snapshot: a file tree plus the
    contents of (small/text) files, capped so it's safe to paste into a prompt.
    """
    file_list: list[str] = []
    chunks: list[str] = []
    total = 0

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        for name in sorted(filenames):
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, root)
            file_list.append(rel)

            if total >= MAX_TOTAL_CHARS:
                continue
            _, ext = os.path.splitext(name)
            if ext.lower() in SKIP_EXTS:
                continue
            try:
                with open(full, "r", encoding="utf-8", errors="ignore") as f:
                    content = f.read(MAX_FILE_CHARS)
            except OSError:
                continue
            chunk = f"### {rel}\n```\n{content}\n```\n"
            chunks.append(chunk)
            total += len(chunk)

    header = f"Repo root: {root}\nTotal files: {len(file_list)}\n\nFile tree:\n" + "\n".join(file_list[:500])
    return RepoSnapshot(root=root, file_list=file_list, text=header + "\n\n" + "\n".join(chunks))


def apply_changes(root: str, changes: list[FileChange]) -> list[str]:
    """Write FileChange objects to disk under root. Returns list of touched paths."""
    touched = []
    for change in changes:
        full = os.path.join(root, change.path)
        if change.action == "delete":
            if os.path.exists(full):
                os.remove(full)
            touched.append(change.path)
            continue
        os.makedirs(os.path.dirname(full) or root, exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(change.content)
        touched.append(change.path)
    return touched
