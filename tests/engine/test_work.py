"""`aw start`, `aw source add`, `aw status` (spec SP3b §5.1, §5.2; SP4a §5.2, §5.6)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import List

import pytest

from aw import work
from aw.cli import main
from aw.console import Refused
from aw.declaration import approve
from aw.formats import WORK_ITEM
from aw.formats.read import parse
from aw.git import Git
from aw.store import WorkDir, save_files, save_sources, tampered

from .conftest import FakeConsole, declaration_text, init_repo, write_declaration

NAME = "2026-11-30-khoa-tai-khoan"
PHONE = "0912345678"


def declare(git: Git, **sections: str) -> None:
    write_declaration(git, declaration_text(**sections))
    approve(FakeConsole(["yes"]), git)


def started(git: Git, name: str = NAME) -> WorkDir:
    return work.current(Git(work.start(git, name, "main")))


def person(*lines: str) -> FakeConsole:
    return FakeConsole([*lines, "."])


def valid_item(target: str = "main") -> str:
    return (
        "# Work item\n- Job type: feature\n- Base: none\n- Target: %s\n\n## Sources\n\n"
        "| Source | Kind | Ref | Trust | Replaces |\n|---|---|---|---|---|\n| 1 | ticket | PROJ-1 | untrusted | none |\n" % target
    )


def rows(text: str) -> List[List[str]]:
    doc = parse(WORK_ITEM, text, "work-item.md")[0]
    return [list(r.values()) for r in doc.tables["Sources"]]


def branches(git: Git) -> List[str]:
    return git.branches("aw/*")


# --- start -----------------------------------------------------------------------------------------


def test_start_in_repo_path_with_spaces_and_vietnamese(tmp_path: Path) -> None:
    git = init_repo(tmp_path / "dự án mẫu")
    (git.root / "mã.py").write_bytes(b"x = 1\n")
    base = git.commit(["mã.py"], "đầu")
    tree = work.start(git, NAME, "main")
    assert tree == (tmp_path / "dự án mẫu.aw" / NAME).resolve()
    inside = Git(tree)
    assert inside.run("symbolic-ref", "--short", "HEAD").strip() == "aw/" + NAME
    assert inside.head("HEAD~1") == base and git.head("main") == base
    assert inside.dirty() == []
    assert inside.ls("HEAD", "docs/aw") == ["docs/aw/%s/state.json" % NAME]
    item = WorkDir(inside, NAME)
    state = json.loads((item.path / "state.json").read_text(encoding="utf-8"))
    assert state["proposed_base"] == base and state["target"] == "main"
    draft = (item.draft / "work-item.md").read_text(encoding="utf-8")
    assert "- Base: %s\n" % base in draft and "- Target: main\n" in draft and "- Job type: TODO" in draft
    assert git.dirty() == [] and tampered(item) == []


def test_repo_without_commit_proposes_none(tmp_path: Path) -> None:
    git = init_repo(tmp_path / "repo")
    with pytest.raises(Refused, match="chưa có commit"):
        work.start(git, NAME, "main")
    assert branches(git) == []
    declare(git)  # the target holds only aw/ and docs/aw/
    assert started(git).state().proposed_base == "none"


def test_a_target_with_code_proposes_its_head(repo: Git) -> None:
    assert started(repo).state().proposed_base == repo.head("main")


@pytest.mark.parametrize(
    "name",
    [
        "khoa",
        "2026-11-30",
        "2026-11-30-",
        "2026-11-30-Khoa",
        "2026-11-30-khoá",
        "2026-11-30-a/b",
        "2026-11-30-a\\b",
        "../2026-11-30-a",
        "2026-11-30-a\n",
        "-2026-11-30-a",
        "２０２６-11-30-a",
        "2026-11-30-" + "a" * 200,
        "setup",
        "repo",
        "",
    ],
)
def test_start_rejects_bad_name(repo: Git, name: str) -> None:
    with pytest.raises(Refused, match="tên việc"):
        work.start(repo, name, "main")
    assert branches(repo) == [] and not (repo.root.parent / "repo.aw").exists()


@pytest.mark.parametrize(
    "target",
    ["", "-f", "--force", "main~1", "main^", "HEAD", "refs/heads/main", "nope", "aw/setup", "ma*", "../main", "@{-1}"],
)
def test_start_rejects_a_target_that_is_not_a_branch(repo: Git, target: str) -> None:
    repo.run("branch", "aw/setup")
    with pytest.raises(Refused, match="nhánh đích"):
        work.start(repo, NAME, target)
    assert branches(repo) == ["aw/setup"]


def test_start_rejects_taken_name_on_target(repo: Git) -> None:
    path = repo.root / "docs" / "aw" / NAME / "state.json"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"{}\n")
    repo.commit(["docs/aw/%s/state.json" % NAME], "đã xong")
    with pytest.raises(Refused, match="đã có"):
        work.start(repo, NAME, "main")
    assert branches(repo) == []


@pytest.mark.parametrize("ref", ["refs/heads/aw/" + NAME, "refs/remotes/origin/aw/" + NAME])
def test_start_rejects_taken_branch(repo: Git, ref: str) -> None:
    repo.run("update-ref", ref, "HEAD")
    with pytest.raises(Refused, match="đã có"):
        work.start(repo, NAME, "main")
    assert repo.head(ref) == repo.head("main")
    assert not (repo.root.parent / "repo.aw").exists()


def test_start_leaves_an_existing_directory_alone(repo: Git) -> None:
    there = repo.root.parent / "repo.aw" / NAME
    there.mkdir(parents=True)
    with pytest.raises(Refused, match="đã có"):
        work.start(repo, NAME, "main")
    assert there.is_dir() and branches(repo) == []


def test_start_that_cannot_commit_leaves_nothing(repo: Git) -> None:
    repo.run("config", "commit.gpgsign", "true")
    repo.run("config", "gpg.program", "false")
    with pytest.raises(Refused, match="commit"):
        work.start(repo, NAME, "main")
    assert branches(repo) == [] and not (repo.root.parent / "repo.aw" / NAME).exists()
    repo.run("config", "commit.gpgsign", "false")
    work.start(repo, NAME, "main")


@pytest.mark.skipif(sys.platform == "win32", reason="cần quyền tạo symlink")
@pytest.mark.parametrize("link", ["docs/aw", ".aw"])
def test_start_refuses_a_symlinked_directory_in_the_target(repo: Git, tmp_path: Path, link: str) -> None:
    outside = tmp_path / "ngoài"
    outside.mkdir()
    path = repo.root / link
    path.parent.mkdir(parents=True, exist_ok=True)
    path.symlink_to(outside, target_is_directory=True)
    repo.commit([link], "bẫy")
    with pytest.raises(Refused, match="symlink"):
        work.start(repo, NAME, "main")
    assert list(outside.iterdir()) == [] and branches(repo) == []


def test_start_from_another_work_does_not_nest(repo: Git) -> None:
    first = work.start(repo, NAME, "main")
    second = work.start(Git(first), "2026-12-01-hai", "main")
    assert second.parent == first.parent


def test_start_takes_the_remote_branch_when_there_is_no_local_one(repo: Git) -> None:
    repo.run("update-ref", "refs/remotes/origin/release", "HEAD")
    assert started_on(repo, "release").state().proposed_base == repo.head("HEAD")


def started_on(git: Git, target: str) -> WorkDir:
    return work.current(Git(work.start(git, NAME, target)))


def test_target_notes_say_when_nothing_was_fetched_and_when(repo: Git) -> None:
    assert any("chưa fetch" in n for n in work.target_notes(repo, "main"))
    head = repo.root / ".git" / "FETCH_HEAD"
    head.write_bytes(b"")
    os.utime(head, (0, 86400))
    assert any("1970-01-02" in n for n in work.target_notes(repo, "main"))


def test_target_notes_say_when_origin_differs(repo: Git) -> None:
    repo.run("update-ref", "refs/remotes/origin/main", "HEAD")
    (repo.root / "b").write_bytes(b"b\n")
    repo.commit(["b"], "b")
    assert any("origin/main" in n for n in work.target_notes(repo, "main"))


# --- current ---------------------------------------------------------------------------------------


def test_command_outside_worktree_refused_with_path(repo: Git, capsys: pytest.CaptureFixture[str]) -> None:
    tree = work.start(repo, NAME, "main")
    with pytest.raises(Refused) as e:
        work.current(repo)
    assert str(tree) in str(e.value) and "worktree" in str(e.value)
    repo.run("checkout", "-q", "-b", "aw/setup")
    with pytest.raises(Refused, match="worktree"):
        work.current(repo)
    repo.run("checkout", "-q", "--detach")
    with pytest.raises(Refused, match="worktree"):
        work.current(repo)


def test_current_refuses_a_branch_that_start_did_not_make(repo: Git) -> None:
    repo.run("checkout", "-q", "-b", "aw/" + NAME)
    with pytest.raises(Refused, match="aw start"):
        work.current(repo)


@pytest.mark.skipif(sys.platform == "win32", reason="cần quyền tạo symlink")
def test_current_refuses_symlinks_in_the_work(repo: Git, tmp_path: Path) -> None:
    item = started(repo)
    outside = tmp_path / "ngoài"
    outside.mkdir()
    (item.draft / "sources").symlink_to(outside, target_is_directory=True)
    with pytest.raises(Refused, match="symlink"):
        work.current(item.git)


# --- source add ------------------------------------------------------------------------------------


def test_source_add_needs_terminal(declared_repo: Git) -> None:
    item = started(declared_repo)
    head = item.git.head("HEAD")
    console = FakeConsole(["lời", "."], interactive=False)
    with pytest.raises(Refused, match="terminal tương tác"):
        work.add_person_source(item, console)
    assert console.answers == ["lời", "."] and item.git.head("HEAD") == head
    assert not (item.path / "sources").exists()


def test_source_add_masks_phone(declared_repo: Git) -> None:
    item = started(declared_repo)
    number = work.add_person_source(item, person("Khách gọi %s để báo." % PHONE, "", "Sửa đi."))
    assert number == 1
    saved = item.read("sources/1.md")
    assert saved is not None and PHONE not in saved
    assert "> Khách gọi [redacted: pii] để báo." in saved and "> Sửa đi." in saved
    assert item.git.show("HEAD", item.rel + "/sources/1.md") == saved.encode("utf-8")
    assert tampered(item) == [] and item.git.dirty() == []
    draft = (item.draft / "work-item.md").read_text(encoding="utf-8")
    assert ["1", "person", "none", "trusted", "none"] in rows(draft)
    assert not any("TODO" in r[0] for r in rows(draft))
    assert item.read("work-item.md") is None  # the draft stays a draft


def test_the_draft_with_the_person_source_saves(declared_repo: Git) -> None:
    item = started(declared_repo)
    work.add_person_source(item, person("lời tôi"))
    before = item.read("sources/1.md")
    draft = (item.draft / "work-item.md").read_text(encoding="utf-8").replace("Job type: TODO", "Job type: feature")
    (item.draft / "work-item.md").write_bytes(draft.encode("utf-8"))
    assert save_sources(item, {}, (True, ["default"])).ok
    assert item.read("sources/1.md") == before and item.version("work-item") is not None
    assert tampered(item) == []


def test_source_add_numbers_follow_each_other(declared_repo: Git) -> None:
    item = started(declared_repo)
    (item.draft / "sources").mkdir(parents=True)
    (item.draft / "sources" / "2.md").write_bytes(b"ticket\n")
    assert work.add_person_source(item, person("một")) == 3
    assert work.add_person_source(item, person("hai")) == 4
    assert (item.draft / "sources" / "2.md").read_bytes() == b"ticket\n"
    draft = (item.draft / "work-item.md").read_text(encoding="utf-8")
    assert [r[0] for r in rows(draft)] == ["3", "4"]


def test_source_add_keeps_the_rest_of_the_draft(declared_repo: Git) -> None:
    item = started(declared_repo)
    draft = valid_item().replace("## Sources\n", "## Sources\nghi chú của agent\n")
    (item.draft / "work-item.md").write_bytes(draft.encode("utf-8"))
    assert work.add_person_source(item, person("lời")) == 2
    after = (item.draft / "work-item.md").read_text(encoding="utf-8")
    assert after == draft + "| 2 | person | none | trusted | none |\n"


def test_source_add_to_a_saved_work_item(declared_repo: Git) -> None:
    item = started(declared_repo)
    (item.draft / "work-item.md").write_bytes(valid_item().encode("utf-8"))
    assert save_sources(item, {1: "ticket"}, (True, ["default"])).ok
    # a newer draft of the agent is not saved by the person's command, only given the row
    newer = valid_item().replace("feature", "bugfix")
    item.draft.mkdir(parents=True, exist_ok=True)
    (item.draft / "work-item.md").write_bytes(newer.encode("utf-8"))
    assert work.add_person_source(item, person("lời tôi")) == 2
    saved = item.read("work-item.md")
    assert saved is not None and "Job type: feature" in saved
    assert ["2", "person", "none", "trusted", "none"] in rows(saved)
    after = (item.draft / "work-item.md").read_text(encoding="utf-8")
    assert "Job type: bugfix" in after and ["2", "person", "none", "trusted", "none"] in rows(after)
    assert tampered(item) == [] and item.git.dirty() == []


def test_source_add_with_secret_in_a_saved_work_item_gets_a_notice(declared_repo: Git) -> None:
    item = started(declared_repo)
    (item.draft / "work-item.md").write_bytes(valid_item().encode("utf-8"))
    assert save_sources(item, {1: "ticket"}, (True, ["default"])).ok
    (item.draft / "work-item.md").write_bytes(valid_item().encode("utf-8"))
    secret = "AKIA" + "Q7RT2MXWPLK3VN8D"
    console = person("khoá %s nhé" % secret)
    assert work.add_person_source(item, console) == 2
    saved = item.read("sources/2.md")
    assert saved is not None and secret not in saved and "[redacted: secret]" in saved
    assert "NOTICE-1" in (item.read("work-item.md") or "")
    assert any("secret" in line for line in console.output)
    # the agent's draft got the notice too, so that saving it still works
    draft = (item.draft / "work-item.md").read_text(encoding="utf-8")
    assert save_files(item, {"work-item.md": draft}, "aw: lưu").ok


def test_source_add_with_secret_before_any_saved_work_item_writes_nothing(declared_repo: Git) -> None:
    item = started(declared_repo)
    head = item.git.head("HEAD")
    draft = (item.draft / "work-item.md").read_bytes()
    secret = "AKIA" + "Q7RT2MXWPLK3VN8D"
    with pytest.raises(Refused, match="secret") as e:
        work.add_person_source(item, person("khoá %s nhé" % secret))
    assert secret not in str(e.value)
    assert item.git.head("HEAD") == head and (item.draft / "work-item.md").read_bytes() == draft
    assert not (item.path / "sources").exists()


@pytest.mark.parametrize("answers", [["."], ["  ", "", " . "]])
def test_source_add_empty_is_refused(declared_repo: Git, answers: List[str]) -> None:
    item = started(declared_repo)
    with pytest.raises(Refused, match="rỗng"):
        work.add_person_source(item, FakeConsole(answers))


def test_source_add_refuses_text_that_is_not_unicode(declared_repo: Git) -> None:
    item = started(declared_repo)
    with pytest.raises(Refused, match="UTF-8"):
        work.add_person_source(item, person("a\udcff"))


def test_source_add_refuses_a_hand_edited_work_item(declared_repo: Git) -> None:
    item = started(declared_repo)
    (item.draft / "work-item.md").write_bytes(valid_item().encode("utf-8"))
    assert save_sources(item, {1: "ticket"}, (True, ["default"])).ok
    (item.path / "work-item.md").write_bytes(valid_item().replace("feature", "bugfix").encode("utf-8"))
    with pytest.raises(Refused, match="ngoài"):
        work.add_person_source(item, FakeConsole([]))


def test_source_add_follows_masking_off(repo: Git) -> None:
    declare(repo, PII_masking="- Masking: off — dữ liệu giả")
    item = started(repo)
    work.add_person_source(item, person("số %s" % PHONE))
    assert PHONE in (item.read("sources/1.md") or "")


def test_source_add_reads_the_declaration_of_the_base(declared_repo: Git) -> None:
    item = started(declared_repo)
    # what lies in the worktree counts for nothing
    write_declaration(item.git, declaration_text(PII_masking="- Masking: off — tắt"))
    work.add_person_source(item, person("số %s" % PHONE))
    assert PHONE not in (item.read("sources/1.md") or "")


def test_source_add_refuses_an_unapproved_declaration(declared_repo: Git) -> None:
    write_declaration(declared_repo, declaration_text(PII_masking="- Masking: off — tắt"))
    declared_repo.commit(["aw/repo.md"], "tắt che, chưa duyệt")
    item = started(declared_repo)
    console = FakeConsole([])
    with pytest.raises(Refused, match="chưa duyệt.*PII masking"):
        work.add_person_source(item, console)
    assert console.output == []


def test_source_add_without_declaration_is_refused(repo: Git) -> None:
    with pytest.raises(Refused, match="lời khai"):
        work.add_person_source(started(repo), FakeConsole([]))


# --- status ----------------------------------------------------------------------------------------


def test_status_lists_work_branches_and_the_target(declared_repo: Git) -> None:
    assert work.status(declared_repo) == []
    declared_repo.run("branch", "aw/setup")
    declared_repo.run("branch", "aw/thử")
    done = declared_repo.root / "docs" / "aw" / "2026-01-01-xong" / "state.json"
    done.parent.mkdir(parents=True)
    done.write_bytes(b"{}\n")
    declared_repo.commit(["docs/aw/2026-01-01-xong/state.json"], "xong")
    tree = work.start(declared_repo, NAME, "main")
    expected = [work.Status("2026-01-01-xong"), work.Status(NAME)]
    assert work.status(declared_repo) == expected
    # from a work's worktree the target is still read
    assert work.status(Git(tree)) == expected


def test_status_survives_a_broken_state(repo: Git) -> None:
    item = started(repo)
    (item.path / "state.json").write_bytes(b"[[[\n")
    item.git.commit([item.rel + "/state.json"], "hỏng")
    assert work.status(repo) == [work.Status(NAME)]


# --- the command line ------------------------------------------------------------------------------


def test_cli_start_source_add_status(
    declared_repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(declared_repo.root)
    console = FakeConsole([])
    assert main(["start", NAME, "--target", "main"], console) == 0
    tree = declared_repo.root.parent / "repo.aw" / NAME
    said = "\n".join(console.output)
    assert str(tree.resolve()) in said and "fetch" in said and "aw/" + NAME in said

    assert main(["source", "add", NAME], FakeConsole([])) == 1
    assert str(tree.resolve()) in capsys.readouterr().err

    monkeypatch.chdir(tree)
    assert main(["source", "add", "2026-12-01-khac"], FakeConsole([])) == 1
    assert main(["source", "add", NAME], FakeConsole([], interactive=False)) == 1
    assert "terminal" in capsys.readouterr().err
    console = person("lời tôi")
    assert main(["source", "add", NAME], console) == 0
    assert "sources/1.md" in console.output[-1]

    console = FakeConsole([])
    assert main(["status"], console) == 0
    assert console.output == ["step: -\nwork: %s\nstage: -\nwaiting: -" % NAME]


def test_cli_status_without_work_and_wrong_usage(
    repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(repo.root)
    console = FakeConsole([])
    assert main(["status"], console) == 0
    assert console.output == ["không có việc nào"]
    for argv in (["start", NAME], ["start", "--target", "main"], ["source"], ["source", "add"]):
        assert main(argv, FakeConsole([])) == 2
    assert main(["start", NAME, "--target=--force"], FakeConsole([])) == 1


def test_cli_corrupt_state_is_a_refusal(
    declared_repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    item = started(declared_repo)
    (item.path / "state.json").write_bytes(b"[[[\n")
    monkeypatch.chdir(item.git.root)
    assert main(["source", "add", NAME], FakeConsole([])) == 1
    assert "state.json" in capsys.readouterr().err


def test_source_add_from_a_pipe_writes_nothing(declared_repo: Git) -> None:
    """A real process: a pipe is refused, whatever the environment says."""
    item = started(declared_repo)
    head = item.git.head("HEAD")
    proc = subprocess.run(
        [sys.executable, "-m", "aw", "source", "add", NAME],
        cwd=str(item.git.root),
        input=b"loi\n.\n",
        capture_output=True,
        env={**os.environ, "PYTHONPATH": str(Path(work.__file__).parent.parent)},
    )
    assert proc.returncode == 1 and item.git.head("HEAD") == head
    assert not (item.path / "sources").exists()
