"""The approval records that were committed must stay (spec SP4d2 §5.2)."""

from __future__ import annotations

import json

import pytest
from pathlib import Path
from typing import List, Optional

from aw import approvals, declaration, kept_records
from aw.declaration import APPROVALS_DIR
from aw.git import Git
from aw.state import dumps

WORK = "docs/aw/w1"
WORK_FILE = WORK + "/approvals.json"
BY = {"name": "Người Thử", "email": "thu@example.invalid"}
DIGEST = "sha256:" + "b" * 64


def rec(target: str, at: str, kind: str = "approve", digest: str = DIGEST, **extra: object) -> approvals.Record:
    found = approvals.record(kind, target, digest, BY, extra=extra)
    found.at = at
    return found


def at(n: int) -> str:
    return "2026-01-01T00:00:%02d.000000Z" % n


def write_work(git: Git, records: List[approvals.Record], rel: str = WORK_FILE) -> str:
    path = git.root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(dumps({"format": approvals.FORMAT, "work": "w1", "records": [r.to_dict() for r in records]}), encoding="utf-8")
    return rel


def write_decl(git: Git, found: approvals.Record) -> str:
    content = approvals.text_of(found)
    rel = APPROVALS_DIR + "/" + declaration._record_name(content)
    (git.root / rel).parent.mkdir(parents=True, exist_ok=True)
    (git.root / rel).write_bytes(content.encode("utf-8"))
    return rel


def missing(git: Git) -> List[kept_records.Missing]:
    return kept_records.check(git, WORK)[0]


def test_nothing_missing_in_a_clean_history(repo: Git) -> None:
    git = repo
    git.commit([write_work(git, [rec("requirements", at(1))])], "a")
    git.commit([write_decl(git, rec("declaration:Limits", at(2)))], "b")
    found, head = kept_records.check(git, WORK)
    assert found == [] and head == git.head("HEAD")


def test_deleting_the_newest_declaration_record_file_is_found(repo: Git) -> None:
    git = repo
    git.commit([write_decl(git, rec("declaration:Limits", at(1)))], "old")
    newest = write_decl(git, rec("declaration:Limits", at(2), kind="reject"))
    git.commit([newest], "new")
    (git.root / newest).unlink()
    deleted = git.commit([newest], "delete")
    found = missing(git)
    assert [(m.target, m.kind, m.at) for m in found] == [("declaration:Limits", "reject", at(2))]
    assert found[0].file == newest.rsplit("/", 1)[1]
    git.run("revert", "--no-edit", deleted)
    assert missing(git) == []


def test_deleting_a_line_of_approvals_json_is_found_even_uncommitted(repo: Git) -> None:
    git = repo
    two = [rec("requirements", at(1)), rec("design", at(2))]
    git.commit([write_work(git, two)], "a")
    write_work(git, two[:1])
    assert [m.target for m in missing(git)] == ["design"]
    write_work(git, two)
    assert missing(git) == []


def test_deleting_the_whole_approvals_file_is_found(repo: Git) -> None:
    git = repo
    git.commit([write_work(git, [rec("requirements", at(1))])], "a")
    (git.root / WORK_FILE).unlink()
    assert [m.target for m in missing(git)] == ["requirements"]
    git.commit([WORK_FILE], "gone")
    assert [m.target for m in missing(git)] == ["requirements"]


def test_editing_a_record_is_a_loss_of_the_old_one(repo: Git) -> None:
    git = repo
    git.commit([write_work(git, [rec("requirements", at(1))])], "a")
    git.commit([write_work(git, [rec("requirements", at(1), digest="sha256:" + "c" * 64)])], "edit")
    assert [(m.target, m.at) for m in missing(git)] == [("requirements", at(1))]


def test_adding_records_is_never_a_loss(repo: Git) -> None:
    git = repo
    one = rec("requirements", at(1))
    git.commit([write_work(git, [one])], "a")
    git.commit([write_work(git, [one, rec("design", at(2))])], "b")
    git.commit([write_decl(git, rec("declaration:Limits", at(3)))], "c")
    assert missing(git) == []


def test_a_broken_record_file_in_old_history_is_ignored(repo: Git) -> None:
    git = repo
    (git.root / WORK_FILE).parent.mkdir(parents=True)
    (git.root / WORK_FILE).write_text('{"format": 1, "records": [', encoding="utf-8")
    git.commit([WORK_FILE], "broken")
    (git.root / APPROVALS_DIR).mkdir(parents=True)
    (git.root / APPROVALS_DIR / "junk.json").write_text("not json", encoding="utf-8")
    git.commit([APPROVALS_DIR + "/junk.json"], "junk")
    git.commit([write_work(git, [rec("requirements", at(1))])], "fixed")
    assert missing(git) == []


def test_other_works_records_do_not_count(repo: Git) -> None:
    git = repo
    other = write_work(git, [rec("requirements", at(1))], rel="docs/aw/w2/approvals.json")
    git.commit([other], "w2")
    (git.root / other).unlink()
    git.commit([other], "w2 gone")
    assert missing(git) == []


def test_records_only_on_another_branch_do_not_count(repo: Git) -> None:
    git = repo
    git.run("checkout", "-q", "-b", "side")
    git.commit([write_decl(git, rec("declaration:Limits", at(1)))], "side")
    git.run("checkout", "-q", "main")
    assert missing(git) == []


def test_squash_and_rebase_keep_records(repo: Git) -> None:
    git = repo
    git.run("checkout", "-q", "-b", "aw/w1")
    git.commit([write_work(git, [rec("requirements", at(1))])], "work 1")
    git.commit([write_work(git, [rec("requirements", at(1)), rec("design", at(2))])], "work 2")
    git.run("checkout", "-q", "main")
    (git.root / "README.md").write_bytes(b"moved on\n")
    git.commit(["README.md"], "main moves")
    git.run("checkout", "-q", "aw/w1")
    git.run("rebase", "-q", "main")
    assert missing(git) == []
    git.run("checkout", "-q", "main")
    git.run("merge", "--squash", "aw/w1")
    git.run("commit", "-q", "-m", "squash")
    assert missing(git) == []


def test_merging_two_branches_that_each_added_records_keeps_both(repo: Git) -> None:
    git = repo
    git.run("checkout", "-q", "-b", "side")
    git.commit([write_decl(git, rec("declaration:Limits", at(1)))], "side")
    git.run("checkout", "-q", "main")
    git.commit([write_decl(git, rec("declaration:Commands", at(2)))], "main")
    git.run("merge", "-q", "--no-edit", "side")
    assert missing(git) == []


def test_a_merge_that_drops_a_side_branch_record_is_found(repo: Git) -> None:
    git = repo
    git.run("checkout", "-q", "-b", "side")
    gone = write_decl(git, rec("declaration:Limits", at(1)))
    git.commit([gone], "side")
    git.run("checkout", "-q", "main")
    git.commit([write_decl(git, rec("declaration:Commands", at(2)))], "main")
    git.run("merge", "-q", "--no-ff", "--no-commit", "side")
    (git.root / gone).unlink()
    git.run("add", "-A")
    git.run("commit", "-q", "-m", "merge")
    assert [m.target for m in missing(git)] == ["declaration:Limits"]


def test_shallow_history_does_not_invent_losses(repo: Git, tmp_path: Path) -> None:
    git = repo
    old = write_decl(git, rec("declaration:Limits", at(1)))
    git.commit([old], "old")
    (git.root / old).unlink()
    git.commit([old], "gone, deeper than the clone sees")
    (git.root / "README.md").write_bytes(b"later\n")
    git.commit(["README.md"], "later")
    clone = tmp_path / "clone"
    git.run("clone", "-q", "--depth", "1", "file://" + git.root.as_posix(), str(clone))
    assert kept_records.check(Git(clone), WORK)[0] == []


def test_a_loss_names_no_person_data(repo: Git) -> None:
    git = repo
    secret_note = "dò-ghi-chú"
    found = approvals.record("reject", "requirements", DIGEST, {"name": "Tên-dò", "email": "dò@example.invalid"}, note=secret_note)
    found.at = at(1)
    git.commit([write_work(git, [found])], "a")
    (git.root / WORK_FILE).unlink()
    (loss,) = missing(git)
    text = json.dumps([loss.label(), loss.target, loss.kind, loss.at, loss.file], ensure_ascii=False)
    assert "dò" not in text and "Tên" not in text
    assert set(loss.__dataclass_fields__) == {"target", "kind", "at", "file"}
    assert loss.label() == "requirements@" + at(1)


# --- remembering the last clean check ---------------------------------------------------------------


def test_a_clean_check_is_remembered(repo: Git) -> None:
    git = repo
    git.commit([write_work(git, [rec("requirements", at(1))])], "a")
    assert kept_records.checked(git) is None
    assert kept_records.verify(git, WORK) == []
    assert kept_records.checked(git) == git.head("HEAD")


def test_a_loss_is_not_remembered(repo: Git) -> None:
    git = repo
    git.commit([write_work(git, [rec("requirements", at(1))])], "a")
    assert kept_records.verify(git, WORK) == []
    before = kept_records.checked(git)
    (git.root / WORK_FILE).unlink()
    git.commit([WORK_FILE], "gone")
    assert [m.target for m in kept_records.verify(git, WORK)] == ["requirements"]
    assert kept_records.checked(git) == before


def test_a_deletion_after_the_remembered_commit_is_found_without_rereading_old_history(
    repo: Git, monkeypatch: pytest.MonkeyPatch
) -> None:
    git = repo
    records = [rec("t%d" % n, at(n)) for n in range(1, 31)]
    for n in range(1, 31):
        git.commit([write_work(git, records[:n])], "add %d" % n)
    assert kept_records.verify(git, WORK) == []
    git.commit([write_work(git, records[:29])], "drop the last")
    shows = []
    real = Git.show

    def counting(self: Git, ref: str, path: str) -> Optional[bytes]:
        shows.append(path)
        return real(self, ref, path)

    monkeypatch.setattr(Git, "show", counting)
    kept_records._BLOBS.clear()
    assert [m.target for m in kept_records.verify(git, WORK)] == ["t30"]
    incremental = len(shows)
    shows.clear()
    kept_records._BLOBS.clear()
    assert [m.target for m in kept_records.check(git, WORK)[0]] == ["t30"]
    assert incremental < len(shows) / 3


def test_a_remembered_commit_that_is_no_longer_an_ancestor_means_a_full_check(repo: Git) -> None:
    git = repo
    git.run("checkout", "-q", "-b", "aw/w1")
    git.commit([write_work(git, [rec("requirements", at(1))])], "a")
    git.commit([write_work(git, [rec("requirements", at(1)), rec("design", at(2))])], "b")
    assert kept_records.verify(git, WORK) == []
    git.run("reset", "-q", "--hard", "HEAD~1")  # the remembered commit is gone
    (git.root / "README.md").write_bytes(b"other\n")
    git.commit(["README.md"], "other")
    assert kept_records.verify(git, WORK) == []
    (git.root / WORK_FILE).unlink()
    assert [m.target for m in kept_records.verify(git, WORK)] == ["requirements"]


def test_a_forged_cache_can_hide_a_loss_but_forget_shows_it(repo: Git) -> None:
    git = repo
    git.commit([write_work(git, [rec("requirements", at(1))])], "a")
    git.commit([write_work(git, [rec("requirements", at(1)), rec("design", at(2))])], "b")
    (git.root / WORK_FILE).unlink()
    git.commit([WORK_FILE], "gone")
    kept_records.remember(git, str(git.head("HEAD")))
    assert kept_records.verify(git, WORK) == []  # a forged cache hides it: it is for speed, not trust
    kept_records.forget(git)
    assert {m.target for m in kept_records.verify(git, WORK)} == {"requirements", "design"}


def test_a_damaged_cache_file_means_no_cache(repo: Git) -> None:
    git = repo
    (git.root / ".aw").mkdir()
    (git.root / kept_records.CHECKED_FILE).write_text("{", encoding="utf-8")
    assert kept_records.checked(git) is None
    (git.root / kept_records.CHECKED_FILE).write_text('{"commit": "nope"}', encoding="utf-8")
    assert kept_records.checked(git) is None
    assert kept_records.verify(git, WORK) == []


def test_the_cache_file_is_ignored_by_git(repo: Git) -> None:
    git = repo
    git.exclude(".aw/")
    kept_records.remember(git, str(git.head("HEAD")))
    assert (git.root / kept_records.CHECKED_FILE).is_file()
    assert git.dirty() == []


def test_only_the_known_modules_touch_the_approval_places() -> None:
    """Records are only ever added (spec SP4d2 §5.2): a module that starts to name the places holding
    them has to be looked at, for a way to delete or rewrite a record."""
    root = Path(__file__).resolve().parents[2] / "src" / "aw"
    names = ("APPROVALS_FILE", "APPROVALS_DIR", "approvals.json", "repo/approvals")
    found = {
        p.relative_to(root).as_posix()
        for p in root.rglob("*.py")
        if any(n in p.read_text(encoding="utf-8") for n in names)
    }
    assert found == {
        "approvals.py",  # `append` adds one record at the end; its docstrings name the file
        "checks/__init__.py",  # reads
        "declaration.py",  # `approve` adds record files (and removes only those it just wrote if the commit fails)
        "kept_records.py",  # reads
        "person.py",  # reads: the marks a command wrote, to say which when it fails half way
        "loop.py",  # names the places in a message
        "ruled.py",  # its docstring names the file; what a rule decided is added by `store.py`
        "stats.py",  # reads, out of a commit (`git show`): counts the marks
        "store.py",  # `approvals.appended`: adds one record at the end
    }
    store = (root / "store.py").read_text(encoding="utf-8")
    assert "APPROVALS_FILE).unlink" not in store and "APPROVALS_FILE).write" not in store
