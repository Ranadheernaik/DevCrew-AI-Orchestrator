from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass, field, replace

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
MAX_READ_BYTES = 1_000_000  # bigger files are listed but never read into the snapshot
MAX_FULL_FILE_CHARS = 200_000  # cap for a file shown in full because it will be edited


class UnsafeChangeError(RuntimeError):
    """A file change was refused because applying it could do damage."""


def new_run_dir(workdir: str, label: str) -> str:
    """Create a fresh, uniquely named directory for one run under workdir."""
    os.makedirs(workdir, exist_ok=True)
    safe_label = re.sub(r"[^A-Za-z0-9_-]+", "-", label).strip("-") or "run"
    return tempfile.mkdtemp(prefix=f"{safe_label}-{time.strftime('%Y%m%d-%H%M%S')}-", dir=workdir)


def clone_repo(repo_url: str, workdir: str) -> str:
    """Shallow-clone a repo into a new directory under workdir. Returns the local path.

    Every run gets its own clone, so it can't pick up a different repo or the
    leftover edits of an earlier run.
    """
    name = re.split(r"[/:\\]", repo_url.rstrip("/"))[-1]
    dest_dir = new_run_dir(workdir, name[:-4] if name.endswith(".git") else name)
    try:
        result = subprocess.run(
            ["git", "clone", "--depth", "1", "--", repo_url, dest_dir],
            capture_output=True,
            text=True,
            timeout=120,
        )
    except BaseException:
        shutil.rmtree(dest_dir, ignore_errors=True)
        raise
    if result.returncode != 0:
        shutil.rmtree(dest_dir, ignore_errors=True)
        raise RuntimeError(f"git clone failed: {result.stderr.strip()}")
    return dest_dir


@dataclass
class RepoSnapshot:
    root: str
    file_list: list[str]
    text: str  # concatenated, size-capped view of the repo for prompting
    complete_files: set[str] = field(default_factory=set)  # files whose whole content is in text


def _read_text(path: str) -> tuple[str, bool]:
    """Read a file as text. The flag is False if some bytes weren't valid UTF-8."""
    with open(path, "rb") as f:
        data = f.read()
    try:
        return data.decode("utf-8"), True
    except UnicodeDecodeError:
        return data.decode("utf-8", errors="ignore"), False


def snapshot_repo(root: str) -> RepoSnapshot:
    """Walk a repo and build a bounded text snapshot: a file tree plus the
    contents of (small/text) files, capped so it's safe to paste into a prompt.
    Anything cut or left out is labelled, so the model knows it isn't seeing it.
    """
    file_list: list[str] = []
    chunks: list[str] = []
    omitted: list[str] = []
    complete: set[str] = set()
    total = 0

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        for name in sorted(filenames):
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, root)
            file_list.append(rel)

            _, ext = os.path.splitext(name)
            if ext.lower() in SKIP_EXTS:
                continue
            try:
                if total >= MAX_TOTAL_CHARS or os.path.getsize(full) > MAX_READ_BYTES:
                    omitted.append(rel)
                    continue
                content, is_utf8 = _read_text(full)
            except OSError:
                continue
            note = ""
            if len(content) > MAX_FILE_CHARS:
                note = f" [TRUNCATED: first {MAX_FILE_CHARS} of {len(content)} characters]"
                content = content[:MAX_FILE_CHARS]
            elif not is_utf8:
                note = " [INCOMPLETE: contains bytes that are not UTF-8 text]"
            else:
                complete.add(rel)
            chunk = f"### {rel}{note}\n```\n{content}\n```\n"
            chunks.append(chunk)
            total += len(chunk)

    header = f"Repo root: {root}\nTotal files: {len(file_list)}\n\nFile tree:\n" + "\n".join(file_list[:500])
    if omitted:
        header += "\n\nContents NOT shown (snapshot size limit):\n" + "\n".join(omitted[:500])
    return RepoSnapshot(
        root=root, file_list=file_list, text=header + "\n\n" + "\n".join(chunks), complete_files=complete
    )


def resolve_in_root(root: str, path: str) -> tuple[str, str]:
    """Turn a model-supplied path into (absolute path, path relative to root).

    Raises UnsafeChangeError unless it names a file inside root and outside
    .git, after following symlinks.
    """
    if not isinstance(path, str) or not path.strip() or "\0" in path:
        raise UnsafeChangeError(f"Refused {path!r}: not a valid file path.")
    real_root = os.path.realpath(root)
    full = os.path.realpath(os.path.join(real_root, path))
    try:
        inside = os.path.commonpath([real_root, full]) == real_root and full != real_root
    except ValueError:  # different drives on Windows
        inside = False
    if os.path.isabs(path) or not inside:
        raise UnsafeChangeError(f"Refused {path!r}: use a relative path inside the project.")
    rel = os.path.relpath(full, real_root)
    if ".git" in (part.lower() for part in rel.split(os.sep)):
        raise UnsafeChangeError(f"Refused {path!r}: files under .git can't be changed.")
    if os.path.isdir(full):
        raise UnsafeChangeError(f"Refused {path!r}: it is a directory.")
    return full, rel


def apply_changes(root: str, changes: list[FileChange]) -> list[str]:
    """Write FileChange objects to disk under root. Returns list of touched paths.

    Every path is checked first; if any is unsafe, nothing is written.
    """
    resolved = [(change, resolve_in_root(root, change.path)[0]) for change in changes]
    touched = []
    for change, full in resolved:
        if change.action == "delete":
            if os.path.exists(full):
                os.remove(full)
        else:
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "w", encoding="utf-8") as f:
                f.write(change.content)
        touched.append(change.path)
    return touched


class Workspace:
    """The directory a run works in, plus which files the agents have seen whole.

    Agents return complete files that overwrite what's on disk, so a file an
    agent has only partly seen (or not seen at all) must not be overwritten.
    """

    def __init__(self, root: str, snapshot: RepoSnapshot | None = None):
        self.root = root
        self.snapshot = snapshot
        self.seen: set[str] = set(snapshot.complete_files) if snapshot else set()
        self.written: set[str] = set()  # files created or changed during this run
        self._full_files: list[str] = []

    @property
    def prompt_text(self) -> str | None:
        """The snapshot, plus any files since added in full."""
        if self.snapshot is None:
            return None
        if not self._full_files:
            return self.snapshot.text
        return (
            self.snapshot.text
            + "\n\nComplete contents of files cut or left out above:\n"
            + "\n".join(self._full_files)
        )

    def show_in_full(self, paths: list[str]) -> None:
        """Add the complete contents of existing files the snapshot cut or left out."""
        for path in paths:
            try:
                full, rel = resolve_in_root(self.root, path)
                if rel in self.seen or not os.path.isfile(full):
                    continue
                content, is_utf8 = _read_text(full)
            except (UnsafeChangeError, OSError):
                continue
            if is_utf8 and len(content) <= MAX_FULL_FILE_CHARS:
                self._full_files.append(f"### {rel}\n```\n{content}\n```\n")
                self.seen.add(rel)

    def apply(self, changes: list[FileChange], seen: set[str] | None = None) -> tuple[list[FileChange], list[str]]:
        """Apply the changes that are safe. Returns (applied changes, refusal messages).

        `seen` is the set of existing files the author may overwrite; it
        defaults to every file shown in full or written during this run.
        """
        allowed = self.seen | self.written if seen is None else set(seen)
        applied: list[FileChange] = []
        refused: list[str] = []
        for change in changes:
            try:
                full, rel = resolve_in_root(self.root, change.path)
                if change.action != "delete" and os.path.exists(full) and rel not in allowed:
                    raise UnsafeChangeError(
                        f"Refused to overwrite {change.path!r}: its complete contents were not shown, "
                        "so the parts not shown would be lost."
                    )
                apply_changes(self.root, [change])
            except (UnsafeChangeError, OSError) as e:
                refused.append(str(e))
                continue
            allowed.add(rel)
            self.written.add(rel)
            applied.append(replace(change, path=rel))
        return applied, refused
