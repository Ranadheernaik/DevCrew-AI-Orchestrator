import os
import subprocess

import pytest

from devcrew.models import FileChange
from devcrew.repo import (
    MAX_FILE_CHARS,
    UnsafeChangeError,
    Workspace,
    apply_changes,
    clone_repo,
    snapshot_repo,
)


def test_snapshot_repo_lists_and_reads_files(tmp_path):
    (tmp_path / "a.py").write_text("print('hi')")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "b.py").write_text("x = 1")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "junk.js").write_text("should be skipped")

    snap = snapshot_repo(str(tmp_path))

    assert "a.py" in snap.file_list
    assert os.path.join("sub", "b.py") in snap.file_list
    assert not any("node_modules" in f for f in snap.file_list)
    assert "print('hi')" in snap.text
    assert "should be skipped" not in snap.text


def test_apply_changes_create_modify_delete(tmp_path):
    existing = tmp_path / "keep.txt"
    existing.write_text("old")

    changes = [
        FileChange(path="new.py", action="create", content="print(1)"),
        FileChange(path="keep.txt", action="modify", content="new"),
        FileChange(path="nested/dir/file.txt", action="create", content="deep"),
    ]
    touched = apply_changes(str(tmp_path), changes)

    assert set(touched) == {"new.py", "keep.txt", "nested/dir/file.txt"}
    assert (tmp_path / "new.py").read_text() == "print(1)"
    assert (tmp_path / "keep.txt").read_text() == "new"
    assert (tmp_path / "nested" / "dir" / "file.txt").read_text() == "deep"

    delete_change = [FileChange(path="new.py", action="delete")]
    apply_changes(str(tmp_path), delete_change)
    assert not (tmp_path / "new.py").exists()


@pytest.mark.parametrize("path", ["../evil.txt", "a/../../evil.txt", "/tmp/devcrew-evil.txt", "", ".", ".git/hooks/pre-commit"])
@pytest.mark.parametrize("action", ["create", "delete"])
def test_unsafe_paths_are_refused_and_nothing_is_written(tmp_path, path, action):
    root = tmp_path / "repo"
    root.mkdir()
    (tmp_path / "evil.txt").write_text("precious")

    with pytest.raises(UnsafeChangeError):
        apply_changes(str(root), [FileChange("ok.txt", "create", "x"), FileChange(path, action, "x")])

    assert (tmp_path / "evil.txt").read_text() == "precious"
    assert list(root.iterdir()) == []


def test_symlink_out_of_the_repo_is_refused(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (root / "link").symlink_to(outside)

    with pytest.raises(UnsafeChangeError):
        apply_changes(str(root), [FileChange("link/new.txt", "create", "x")])
    assert list(outside.iterdir()) == []


def test_partly_shown_file_is_not_overwritten_until_shown_in_full(tmp_path):
    original = "x" * MAX_FILE_CHARS + "THE END"
    (tmp_path / "big.py").write_text(original)
    ws = Workspace(str(tmp_path), snapshot_repo(str(tmp_path)))
    assert "TRUNCATED" in ws.prompt_text and "THE END" not in ws.prompt_text

    applied, refused = ws.apply([FileChange("big.py", "modify", "short")])
    assert not applied and "big.py" in refused[0]
    assert (tmp_path / "big.py").read_text() == original

    ws.show_in_full(["big.py"])
    assert "THE END" in ws.prompt_text
    applied, refused = ws.apply([FileChange("big.py", "modify", "short")])
    assert applied and not refused


def test_files_left_out_of_the_snapshot_are_listed_and_protected(tmp_path, monkeypatch):
    monkeypatch.setattr("devcrew.repo.MAX_TOTAL_CHARS", 10)
    (tmp_path / "a.py").write_text("a" * 50)
    (tmp_path / "b.py").write_text("b" * 50)
    ws = Workspace(str(tmp_path), snapshot_repo(str(tmp_path)))

    assert "NOT shown" in ws.prompt_text
    _, refused = ws.apply([FileChange("a.py", "modify", "new"), FileChange("b.py", "modify", "new")])
    assert len(refused) == 1 and "b.py" in refused[0]


def test_each_clone_is_fresh_and_of_the_requested_repo(tmp_path):
    for name in ("one", "two"):
        src = tmp_path / name
        src.mkdir()
        (src / "who.txt").write_text(name)
        for cmd in (["init", "-q"], ["add", "."], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
            subprocess.run(["git", *cmd], cwd=src, check=True)
    workdir = str(tmp_path / "ws")

    first = clone_repo(str(tmp_path / "one"), workdir)
    with open(os.path.join(first, "who.txt"), "w") as f:
        f.write("leftover edit")
    second = clone_repo(str(tmp_path / "two"), workdir)
    again = clone_repo(str(tmp_path / "one"), workdir)

    assert open(os.path.join(second, "who.txt")).read() == "two"
    assert open(os.path.join(again, "who.txt")).read() == "one"


def test_failed_clone_leaves_nothing_behind(tmp_path):
    with pytest.raises(RuntimeError, match="git clone failed"):
        clone_repo(str(tmp_path / "missing"), str(tmp_path / "ws"))
    assert list((tmp_path / "ws").iterdir()) == []
