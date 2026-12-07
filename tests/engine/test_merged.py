"""Recognising the merge of a reviewed change (SP4c2 Task 6)."""

from __future__ import annotations

from typing import Optional, Tuple

import pytest

from aw import merged
from aw.git import Git

from .test_git import commit_files

DOCS = {"docs/aw/2026-12-07-x/state.json": b"{}\n"}


def work(repo: Git, files: Optional[dict[str, bytes]] = None) -> Tuple[Optional[str], str, str]:
    """A branch `work` with one commit of change: `(base, reviewed commit, its version)`; `main` is checked out again."""
    base = repo.head("HEAD")
    repo.run("checkout", "-q", "-b", "work")
    reviewed = commit_files(repo, files or {"src/a.py": b"a\n", "src/b.py": b"b\n"}, "thay đổi")
    repo.run("checkout", "-q", "main")
    return base, reviewed, repo.change_version(reviewed)


def tip(repo: Git) -> str:
    found = repo.head("main")
    assert found is not None
    return found


def test_fast_forward(repo: Git) -> None:
    base, reviewed, version = work(repo)
    repo.run("merge", "-q", "--ff-only", "work")
    found = merged.find(repo, tip(repo), base, reviewed, version, repo.head("work"))
    assert found is not None and (found.detected, found.commit, found.merged_version, found.mismatch) == ("fast-forward", reviewed, version, None)
    assert found.author == ("Người Thử", "thu@example.invalid")


def test_fast_forward_with_docs_aw_commits_after_review(repo: Git) -> None:
    base, reviewed, version = work(repo)
    repo.run("checkout", "-q", "work")
    after = commit_files(repo, DOCS, "ghi chép")
    repo.run("checkout", "-q", "main")
    repo.run("merge", "-q", "--ff-only", "work")
    found = merged.find(repo, tip(repo), base, reviewed, version, after)
    assert found is not None and found.detected == "fast-forward" and found.commit == after and found.mismatch is None


def test_merged_with_extra_commit_after_review_is_mismatch(repo: Git) -> None:
    base, reviewed, version = work(repo)
    repo.run("checkout", "-q", "work")
    extra = commit_files(repo, {"src/a.py": "đổi sau khi rà\n".encode()}, "sửa thêm")
    repo.run("checkout", "-q", "main")
    repo.run("merge", "-q", "--ff-only", "work")
    found = merged.find(repo, tip(repo), base, reviewed, version, extra)
    assert found is not None and found.mismatch is not None and found.merged_version != version


def test_no_ff_merge(repo: Git) -> None:
    base, reviewed, version = work(repo)
    commit_files(repo, {"khác.txt": b"x\n"}, "nhánh đích đi tiếp")
    repo.run("merge", "-q", "--no-ff", "-m", "gộp", "work")
    found = merged.find(repo, tip(repo), base, reviewed, version, repo.head("work"))
    assert found is not None and found.detected == "merge-commit" and found.commit == tip(repo) and found.mismatch is None


def test_merge_commit_whose_parent_is_after_review_with_docs_aw_only(repo: Git) -> None:
    base, reviewed, version = work(repo)
    repo.run("checkout", "-q", "work")
    after = commit_files(repo, DOCS, "ghi chép")
    repo.run("checkout", "-q", "main")
    commit_files(repo, {"khác.txt": b"x\n"}, "nhánh đích đi tiếp")
    repo.run("merge", "-q", "--no-ff", "-m", "gộp", "work")
    found = merged.find(repo, tip(repo), base, reviewed, version, after)
    assert found is not None and found.detected == "merge-commit" and found.mismatch is None


def test_merge_commit_of_branch_that_went_on_is_mismatch(repo: Git) -> None:
    base, reviewed, version = work(repo)
    repo.run("checkout", "-q", "work")
    commit_files(repo, {"src/a.py": "đổi sau khi rà\n".encode()}, "sửa thêm")
    repo.run("checkout", "-q", "main")
    commit_files(repo, {"khác.txt": b"x\n"}, "nhánh đích đi tiếp")
    repo.run("merge", "-q", "--no-ff", "-m", "gộp", "work")
    found = merged.find(repo, tip(repo), base, reviewed, version, repo.head("work"))
    assert found is not None and found.detected == "merge-commit" and found.mismatch is not None


def test_squash(repo: Git) -> None:
    base, reviewed, version = work(repo)
    repo.run("merge", "-q", "--squash", "work")
    repo.run("commit", "-q", "-m", "squash")
    squashed = tip(repo)
    found = merged.find(repo, tip(repo), base, reviewed, version, repo.head("work"))
    assert found is not None and (found.detected, found.commit, found.merged_version, found.mismatch) == ("content", squashed, version, None)


def test_rebase_by_cherry_pick(repo: Git) -> None:
    base, reviewed, version = work(repo)
    commit_files(repo, {"khác.txt": b"x\n"}, "nhánh đích đi tiếp")
    repo.run("cherry-pick", reviewed)
    found = merged.find(repo, tip(repo), base, reviewed, version, repo.head("work"))
    assert found is not None and found.detected == "content" and found.commit == tip(repo)


def test_squash_then_same_file_edited_later(repo: Git) -> None:
    base, reviewed, version = work(repo)
    repo.run("merge", "-q", "--squash", "work")
    repo.run("commit", "-q", "-m", "squash")
    squashed = tip(repo)
    commit_files(repo, {"src/a.py": "người khác sửa tiếp\n".encode()}, "sửa tiếp")
    found = merged.find(repo, tip(repo), base, reviewed, version, repo.head("work"))
    assert found is not None and found.detected == "content" and found.commit == squashed


def test_deleted_file_must_be_absent(repo: Git) -> None:
    base = repo.head("HEAD")
    repo.run("checkout", "-q", "-b", "work")
    (repo.root / "README.md").unlink()
    reviewed = repo.commit(["README.md"], "xoá")
    version = repo.change_version(reviewed)
    repo.run("checkout", "-q", "main")
    assert merged.find(repo, tip(repo), base, reviewed, version) is None
    assert merged.differing(repo, tip(repo), base, reviewed) == ["README.md"]
    repo.run("merge", "-q", "--squash", "work")
    repo.run("commit", "-q", "-m", "squash")
    found = merged.find(repo, tip(repo), base, reviewed, version)
    assert found is not None and found.detected == "content"


def test_not_merged_lists_differing_files(repo: Git) -> None:
    base, reviewed, version = work(repo)
    commit_files(repo, {"src/a.py": b"a\n", "khác.txt": b"x\n"}, "một phần")
    assert merged.find(repo, tip(repo), base, reviewed, version, repo.head("work")) is None
    assert merged.differing(repo, tip(repo), base, reviewed) == ["src/b.py"]


def test_change_without_files_is_never_content_merged(repo: Git) -> None:
    base = repo.head("HEAD")
    repo.run("checkout", "-q", "-b", "work")
    reviewed = commit_files(repo, DOCS, "chỉ ghi chép")
    repo.run("checkout", "-q", "main")
    commit_files(repo, {"khác.txt": b"x\n"}, "nhánh đích đi tiếp")
    assert merged.find(repo, tip(repo), base, reviewed, repo.change_version(reviewed)) is None


@pytest.mark.parametrize("name", ["with space.py", "ủa.py"])
def test_odd_file_names(repo: Git, name: str) -> None:
    base, reviewed, version = work(repo, {"src/" + name: b"a\n"})
    repo.run("merge", "-q", "--squash", "work")
    repo.run("commit", "-q", "-m", "squash")
    found = merged.find(repo, tip(repo), base, reviewed, version)
    assert found is not None and found.detected == "content"
