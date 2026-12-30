import os

from devcrew.models import FileChange
from devcrew.repo import apply_changes, snapshot_repo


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
