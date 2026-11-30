"""`aw/repo.md`: format, approval by part, loading (spec SP3c §5.2-§5.5)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import List

import pytest

from aw import approvals, declaration
from aw.cli import main
from aw.console import Refused
from aw.declaration import APPROVALS_DIR, Command, Declaration, approve, load_at, parse_declaration
from aw.formats.declaration import DECLARATION, DEFAULTS, INLINE_SUPPRESSIONS, SECTIONS
from aw.formats.read import parse
from aw.git import Git, GitError

from .conftest import FakeConsole, declaration_text, write_declaration

ALL = ["head", *SECTIONS]


def fake_secret() -> str:
    return "gh" + "p_" + "aB3dE6gH9jK2mN5pQ8sT1vW4yZ7bC0eF3hJ6"


def good(text: str) -> Declaration:
    found, problems = parse_declaration(text)
    assert found is not None, [str(p) for p in problems]
    return found


def bad(text: str) -> List[str]:
    found, problems = parse_declaration(text)
    assert found is None and problems
    return [str(p) for p in problems]


def limits(value: str) -> str:
    return declaration_text().replace("Max files per task: default (30)", "Max files per task: " + value)


def stamps(git: Git) -> List[str]:
    directory = git.root / APPROVALS_DIR
    return sorted(p.name for p in directory.glob("*")) if directory.is_dir() else []


def log(git: Git) -> List[str]:
    return git.run("log", "--format=%s").splitlines()


def commit_declaration(git: Git, text: str, message: str = "sửa lời khai") -> None:
    write_declaration(git, text)
    git.commit(["aw/repo.md"], message)


def shown_parts(console: FakeConsole) -> List[str]:
    return [line.split("`")[1] for line in console.output if line.startswith("\n===== phần")]


# --- format ----------------------------------------------------------------------------------------


def test_every_interface_item_has_a_section() -> None:
    # the table of spec SP3c §5.2
    assert SECTIONS == (
        "Production code", "Sensitive code", "Fence files", "Commands", "Agent commands", "Limits",
        "Inline suppressions", "PII masking", "Security scans", "Security catalogue", "Repository rules",
        "Conventions", "Stage documents", "Knowledge documents", "Extra sources", "Runbook", "Signature",
    )  # fmt: skip


def test_defaults_hold_every_value_of_the_spec() -> None:
    assert DEFAULTS["Max files per task"] == "30"
    assert DEFAULTS["Over-declare ratio"] == "10"
    assert DEFAULTS["Blocking severity"] == "high"
    assert DEFAULTS["Failure limit"] == "3"
    assert len(INLINE_SUPPRESSIONS) == 25
    assert len(DEFAULTS["Security catalogue"]) == 7  # type: ignore[arg-type]


def test_accessors() -> None:
    found = good(declaration_text())
    assert found.commands("implement") == [
        Command("implement", "test", "python -m pytest --junitxml=.aw/junit.xml", ".aw/junit.xml")
    ]
    assert found.commands("verify") == [Command("verify", "e2e", "make e2e *", None)]
    assert found.commands("deploy") == []
    assert (found.judge, found.judge_isolated, found.review) == ("judge --json", None, None)
    assert found.limit("Max files per task") == "30" and found.limit("Blocking severity") == "high"
    assert found.masking() == (True, ["default"])
    assert found.sensitive() == [] and found.production() == ["src/**"]
    assert found.fence_files() == [".github/workflows/**"]
    assert found.inline_suppressions() == list(INLINE_SUPPRESSIONS)
    assert found.engine.endswith("sha256:" + "0" * 64)
    assert found.job.head["Format"] == "1"


def test_declared_values_replace_defaults() -> None:
    found = good(
        declaration_text(
            Sensitive_code="- `src/auth/**`",
            Limits="- Max files per task: 5\n- Over-declare ratio: 2.5\n- Blocking severity: low\n- Failure limit: 9",
            PII_masking="- Masking: off — dữ liệu giả\n- default\n- `KH-[0-9]+`",
            Inline_suppressions="- default\n- `<custom-off>`",
            Agent_commands="none",
            Security_scans="- Dependency reputation: off — repo không có phụ thuộc\n\n### Disabled groups\n"
            "| Group | Reason |\n|---|---|\n| container | không có |\n\n### Added groups\n"
            "| Name | Command | Report |\n|---|---|---|\n| license | `lic scan` | `.aw/lic.sarif` |",
            Security_catalogue="| Category | Question |\n|---|---|\n| Crypto | đúng không |",
            Repository_rules="| Name | Rule | Command |\n|---|---|---|\n| layers | không gọi ngược | `check-layers` |",
            Conventions="### Tên\n\nDùng `List<str>`.",
            Stage_documents="| Stage | Path |\n|---|---|\n| design | `docs/design.md` |",
            Knowledge_documents="- `docs/**/*.md`",
            Extra_sources="| Where | Purpose |\n|---|---|\n| wiki | tra cứu |",
            Runbook="| Action | When | Command | Target |\n|---|---|---|---|\n| rollback | lỗi | `x` | prod |",
        )
    )
    assert found.limit("Max files per task") == "5" and found.limit("Over-declare ratio") == "2.5"
    assert found.masking() == (False, ["default", "KH-[0-9]+"])
    assert found.inline_suppressions() == [*INLINE_SUPPRESSIONS, "<custom-off>"]
    assert found.judge is None and found.sensitive() == ["src/auth/**"]


@pytest.mark.parametrize("name", SECTIONS)
def test_every_section_required(name: str) -> None:
    text = declaration_text()
    start = text.index("## %s\n" % name)
    end = text.find("\n## ", start)
    without = text[:start] + (text[end + 1 :] if end >= 0 else "")
    assert any("thiếu phần `## %s`" % name in p for p in bad(without))


def test_sections_in_order_and_none_unknown() -> None:
    text = declaration_text()
    swapped = text.replace("## Sensitive code", "## X").replace("## Fence files", "## Sensitive code")
    swapped = swapped.replace("## X", "## Fence files")
    assert any("thứ tự" in p for p in bad(swapped))
    assert any("phần lạ" in p for p in bad(text + "\n## Extra\nnone\n"))
    assert any("trùng" in p for p in bad(text + "\n## Runbook\nnone\n"))


def test_default_value_must_match_engine() -> None:
    problems = bad(limits("default (31)"))
    assert len(problems) == 1 and "30" in problems[0]
    line = limits("default (31)").split("\n").index("- Max files per task: default (31)") + 1
    assert problems[0].startswith("aw/repo.md:%d:" % line)


@pytest.mark.parametrize(
    "section, body",
    [
        ("Production_code", "default"),
        ("Production_code", "mọi thứ trong src"),
        ("Production_code", "- `/etc/**`"),
        ("Sensitive_code", "- `../x`"),
        ("Commands", "none"),
        ("Commands", "| Stage | Kind | Command | Report |\n|---|---|---|---|\n| implement | test | `t` | `r.xml` |"),
        ("Commands", "| Stage | Kind | Command | Report |\n|---|---|---|---|\n| verify | e2e | `t` | none |"),
        ("Agent_commands", "- Judge: none"),
        ("Agent_commands", "- Judge: `a 'b`\n- Judge isolated: none\n- Review: none"),
        ("Limits", "default"),
        ("Inline_suppressions", "none"),
        ("Inline_suppressions", "- `(`"),
        ("PII_masking", "- Masking: on"),
        ("PII_masking", "- Masking: off\n- default"),
        ("PII_masking", "- default"),
        ("Security_scans", "none"),
        ("Security_scans", "- Dependency reputation: on\n\n### Disabled groups\nnone"),
        ("Security_catalogue", "none"),
        ("Repository_rules", "không có"),
        ("Stage_documents", "| Stage | Path |\n|---|---|\n| coding | `a.md` |"),
        ("Runbook", "| Action | When |\n|---|---|\n| a | b |"),
        ("Signature", "- Required: maybe"),
    ],
)
def test_wrong_content_is_a_problem(section: str, body: str) -> None:
    bad(declaration_text(**{section: body}))


@pytest.mark.parametrize(
    "row",
    [
        "| deploy | test | `t` | `r.xml` |",
        "| implement | lint | `t` | none |",
        "| implement | test | `t` | none |",
        "| implement | test | `t` | `**` |",
        "| implement | other | `t` |  |",
    ],
)
def test_wrong_command_row(row: str) -> None:
    table = "| Stage | Kind | Command | Report |\n|---|---|---|---|\n| implement | test | `t` | `r.xml` |\n"
    bad(declaration_text(Commands=table + "| verify | e2e | `t` | none |\n" + row))


def test_other_engine_version_is_refused() -> None:
    with pytest.raises(Refused, match="phiên bản"):
        parse_declaration(declaration_text().replace("Engine: ", "Engine: 9."))


def test_required_signature_is_refused() -> None:
    with pytest.raises(Refused, match="chữ ký chưa làm, thuộc lát SP4d"):
        parse_declaration(declaration_text(Signature="- Required: yes"))


@pytest.mark.parametrize("char", ["\x1b[8m", "\u202e", "\u200b", "\x00", "\u2028", "\x9b"])
def test_characters_a_terminal_hides_are_refused(char: str) -> None:
    text = declaration_text(Sensitive_code="- `src/%sx/**`" % char)
    assert any("U+" in p for p in bad(text))


def test_secret_is_reported_without_its_value() -> None:
    text = declaration_text(Conventions="dùng %s\n\n## %s" % (fake_secret(), fake_secret()))
    problems = bad(text)
    assert all(fake_secret() not in p for p in problems) and "secret" in problems[0]


# --- approving -------------------------------------------------------------------------------------


def test_first_approval_shows_and_stamps_every_part(repo: Git) -> None:
    text = declaration_text()
    write_declaration(repo, text)
    console = FakeConsole(["yes"])
    approve(console, repo)
    assert shown_parts(console) == ALL
    shown = "\n".join(console.output)
    assert "make e2e *" in shown and "Max files per task: 30" in shown and "nosemgrep" in shown
    assert console.output.count("Gõ yes để ghi dấu: ") == 1
    assert len(stamps(repo)) == len(ALL) and repo.dirty() == [] and log(repo)[0] == "aw: duyệt lời khai"
    loaded = load_at(repo, "main", [])
    assert loaded.unapproved_parts == [] and loaded.at_base
    for name in stamps(repo):
        data = json.loads((repo.root / APPROVALS_DIR / name).read_text(encoding="utf-8"))
        assert data["kind"] == "approve" and data["target"].startswith("declaration:")
        assert data["digest"] == loaded.declaration.job.parts[data["target"][len("declaration:") :]]
        assert name == declaration._record_name((repo.root / APPROVALS_DIR / name).read_text(encoding="utf-8"))


def test_approval_on_a_repo_without_commits(tmp_path: Path) -> None:
    from .conftest import init_repo

    git = init_repo(tmp_path / "new")
    write_declaration(git, declaration_text())
    approve(FakeConsole(["yes"]), git)
    assert load_at(git, "HEAD", []).unapproved_parts == []


@pytest.mark.parametrize("console", [FakeConsole(["no"]), FakeConsole(["yes"], interactive=False)])
def test_approval_refused_writes_nothing(repo: Git, console: FakeConsole) -> None:
    write_declaration(repo, declaration_text())
    with pytest.raises(Refused):
        approve(console, repo)
    assert stamps(repo) == [] and log(repo) == ["init"] and not (repo.root / "docs").exists()


def test_approval_without_user_writes_nothing(repo: Git) -> None:
    write_declaration(repo, declaration_text())
    repo.run("config", "--unset", "user.name")
    console = FakeConsole(["yes"])
    with pytest.raises(Refused, match="git config user.name"):
        approve(console, repo)
    assert console.output == [] and stamps(repo) == []


def test_invalid_or_secret_declaration_is_not_shown(repo: Git) -> None:
    for text in (declaration_text(Conventions=fake_secret()), declaration_text(Production_code="TODO")):
        write_declaration(repo, text)
        console = FakeConsole(["yes"])
        with pytest.raises(Refused) as refused:
            approve(console, repo)
        assert fake_secret() not in str(refused.value) and console.output == [] and stamps(repo) == []


def test_only_changed_part_is_shown_again(declared_repo: Git) -> None:
    write_declaration(declared_repo, limits("5"))
    console = FakeConsole(["yes"])
    approve(console, declared_repo)
    assert shown_parts(console) == ["Limits"]
    assert load_at(declared_repo, "HEAD", []).unapproved_parts == []


def test_nothing_to_approve(declared_repo: Git) -> None:
    console = FakeConsole([])
    assert "không có gì" in approve(console, declared_repo)
    assert console.output == []


def test_return_to_an_earlier_approved_text_is_shown_again(declared_repo: Git) -> None:
    commit_declaration(declared_repo, limits("5"))
    approve(FakeConsole(["yes"]), declared_repo)
    write_declaration(declared_repo, declaration_text())  # the old text still has its stamp
    console = FakeConsole(["no"])
    with pytest.raises(Refused):
        approve(console, declared_repo)
    assert shown_parts(console) == ["Limits"]


def test_uncommitted_record_does_not_hide_a_part_from_the_person(declared_repo: Git) -> None:
    commit_declaration(declared_repo, limits("999"))  # then a record is planted, never committed
    digest = good(limits("999")).job.parts["Limits"]
    forged = approvals.text_of(
        approvals.record("approve", "declaration:Limits", digest, {"name": "x", "email": "x@example.invalid"})
    )
    (declared_repo.root / APPROVALS_DIR / declaration._record_name(forged)).write_bytes(forged.encode("utf-8"))
    console = FakeConsole(["yes"])
    approve(console, declared_repo)
    assert shown_parts(console) == ["Limits"]


class Editing(FakeConsole):
    """Someone edits the file while the person reads."""

    def __init__(self, git: Git) -> None:
        super().__init__(["yes"])
        self.git = git

    def ask(self, prompt: str) -> str:
        write_declaration(self.git, limits("999"))
        return super().ask(prompt)


def test_file_changed_while_reading_writes_nothing(repo: Git) -> None:
    write_declaration(repo, declaration_text())
    with pytest.raises(Refused, match="đổi trong lúc"):
        approve(Editing(repo), repo)
    assert stamps(repo) == [] and log(repo) == ["init"]


def test_commit_failure_leaves_no_record(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    write_declaration(repo, declaration_text())

    def broken(self: Git, paths: object, message: str) -> str:
        raise GitError("git commit lỗi (mã 1): hết chỗ")

    with monkeypatch.context() as m:
        m.setattr(Git, "commit", broken)
        with pytest.raises(Refused, match="giữ như cũ"):
            approve(FakeConsole(["yes"]), repo)
    assert not (repo.root / "docs").exists()
    approve(FakeConsole(["yes"]), repo)
    assert len(stamps(repo)) == len(ALL)


@pytest.mark.parametrize("link", ["aw/repo.md", "docs"])
def test_symlinks_are_refused(repo: Git, tmp_path: Path, link: str) -> None:
    write_declaration(repo, declaration_text())
    outside = tmp_path / "outside"
    try:
        if link == "docs":
            outside.mkdir()
            (repo.root / link).symlink_to(outside, target_is_directory=True)
        else:
            (repo.root / link).rename(outside)
            (repo.root / link).symlink_to(outside)
    except OSError:
        pytest.skip("không tạo được symlink")
    with pytest.raises(Refused, match="symlink"):
        approve(FakeConsole(["yes"]), repo)
    assert log(repo) == ["init"]


# --- loading ---------------------------------------------------------------------------------------


def test_base_declaration_with_unapproved_part(declared_repo: Git) -> None:
    commit_declaration(declared_repo, limits("5"))
    loaded = load_at(declared_repo, "HEAD", [])
    assert loaded.unapproved_parts == ["Limits"] and loaded.at_base
    assert loaded.declaration.limit("Max files per task") == "5"


def test_worktree_edit_does_not_change_what_base_says(declared_repo: Git) -> None:
    write_declaration(declared_repo, limits("999"))
    loaded = load_at(declared_repo, "main", ["main"])
    assert loaded.declaration.limit("Max files per task") == "30" and loaded.unapproved_parts == []


def test_crlf_at_base_keeps_the_approval(declared_repo: Git) -> None:
    path = declared_repo.root / "aw" / "repo.md"
    path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
    declared_repo.commit(["aw/repo.md"], "crlf")
    assert load_at(declared_repo, "HEAD", []).unapproved_parts == []


def test_record_of_another_part_or_a_renamed_file_does_not_count(declared_repo: Git) -> None:
    commit_declaration(declared_repo, limits("5"))
    digest = good(limits("5")).job.parts["Limits"]
    by = {"name": "x", "email": "x@example.invalid"}
    directory = declared_repo.root / APPROVALS_DIR
    wrong_part = approvals.text_of(approvals.record("approve", "declaration:Commands", digest, by))
    (directory / declaration._record_name(wrong_part)).write_bytes(wrong_part.encode("utf-8"))
    misnamed = approvals.text_of(approvals.record("approve", "declaration:Limits", digest, by))
    (directory / ("0" * 64 + ".json")).write_bytes(misnamed.encode("utf-8"))
    (directory / "rác.json").write_bytes(b"{")
    assert load_at(declared_repo, "HEAD", []).unapproved_parts == ["Limits"]


def test_two_branches_approving_different_parts_merge_approved(declared_repo: Git) -> None:
    git = declared_repo
    git.run("checkout", "-q", "-b", "a")
    write_declaration(git, limits("5"))
    approve(FakeConsole(["yes"]), git)
    git.run("checkout", "-q", "-b", "b", "main")
    write_declaration(git, declaration_text(Sensitive_code="- `src/auth/**`"))
    approve(FakeConsole(["yes"]), git)
    git.run("merge", "-q", "--no-edit", "a")
    loaded = load_at(git, "HEAD", [])
    assert loaded.unapproved_parts == []
    assert loaded.declaration.limit("Max files per task") == "5" and loaded.declaration.sensitive() == ["src/auth/**"]
    # a base without the file: the merged version is the newest approved one of the history
    older = load_at(git, git.run("rev-list", "--max-parents=0", "HEAD").strip(), ["b"])
    assert older.declaration.sensitive() == ["src/auth/**"] and older.declaration.limit("Max files per task") == "5"


def test_records_from_a_ref_count_for_the_base(declared_repo: Git) -> None:
    git = declared_repo
    commit_declaration(git, limits("5"))
    git.run("checkout", "-q", "-b", "other")
    approve_text = limits("5")
    by = {"name": "x", "email": "x@example.invalid"}
    content = approvals.text_of(
        approvals.record("approve", "declaration:Limits", good(approve_text).job.parts["Limits"], by)
    )
    rel = APPROVALS_DIR + "/" + declaration._record_name(content)
    (git.root / rel).write_bytes(content.encode("utf-8"))
    git.commit([rel], "dấu")
    git.run("checkout", "-q", "main")
    assert load_at(git, "main", []).unapproved_parts == ["Limits"]
    assert load_at(git, "main", ["other", "không-có"]).unapproved_parts == []


def test_no_declaration_at_base_uses_latest_approved(repo: Git) -> None:
    base = repo.run("rev-parse", "HEAD").strip()
    write_declaration(repo, declaration_text())
    approve(FakeConsole(["yes"]), repo)
    write_declaration(repo, limits("5"))
    approve(FakeConsole(["yes"]), repo)
    commit_declaration(repo, limits("999"))  # newer, not approved
    (repo.root / "aw" / "repo.md").unlink()
    repo.commit(["aw/repo.md"], "xoá")
    for start in (base, None):
        loaded = load_at(repo, start, ["main"])
        assert not loaded.at_base and loaded.unapproved_parts == []
        assert loaded.declaration.limit("Max files per task") == "5"


def test_newest_approved_version_unusable_is_not_replaced_by_an_older_one(repo: Git) -> None:
    base = repo.run("rev-parse", "HEAD").strip()
    write_declaration(repo, declaration_text())
    approve(FakeConsole(["yes"]), repo)
    other = declaration_text().replace("Engine: ", "Engine: 9.")
    commit_declaration(repo, other)
    doc = parse(DECLARATION, other, "aw/repo.md")[0]
    by = {"name": "x", "email": "x@example.invalid"}
    content = approvals.text_of(approvals.record("approve", "declaration:head", doc.parts["head"], by))
    (repo.root / APPROVALS_DIR / declaration._record_name(content)).write_bytes(content.encode("utf-8"))
    with pytest.raises(Refused, match="phiên bản"):
        load_at(repo, base, ["main"])


def test_no_approved_declaration_anywhere_is_refused(repo: Git) -> None:
    with pytest.raises(Refused, match="aw init"):
        load_at(repo, "main", ["main"])
    commit_declaration(repo, declaration_text())
    with pytest.raises(Refused):
        load_at(repo, repo.run("rev-list", "--max-parents=0", "HEAD").strip(), ["main"])


def test_unknown_base_is_refused(declared_repo: Git) -> None:
    with pytest.raises(Refused):
        load_at(declared_repo, "không-có", ["main"])


def test_declared_repo_fixture(declared_repo: Git) -> None:
    assert load_at(declared_repo, "main", []).unapproved_parts == [] and declared_repo.dirty() == []


# --- commands ---------------------------------------------------------------------------------------

REPORT = "<testsuites><testsuite><testcase classname='a' name='b'/></testsuite></testsuites>"


def runnable(e2e_exit: int = 0) -> str:
    python = Path(sys.executable).as_posix()
    return declaration_text(
        Commands="| Stage | Kind | Command | Report |\n|---|---|---|---|\n"
        '| implement | test | `"%s" mk.py` | `r.xml` |\n| verify | e2e | `"%s" -c "raise SystemExit(%d)" *` | none |'
        % (python, python, e2e_exit)
    )


def script(git: Git, write: bool = True) -> None:
    body = "open('r.xml', 'w').write(%r)\n" % REPORT if write else "pass\n"
    (git.root / "mk.py").write_text(body, encoding="utf-8")


def test_check_without_run_runs_nothing(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    write_declaration(repo, runnable())
    script(repo)
    monkeypatch.chdir(repo.root)
    console = FakeConsole([], interactive=False)
    assert main(["declaration", "check"], console) == 0
    assert not (repo.root / "r.xml").exists()


def test_check_reports_problems_by_line(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    write_declaration(repo, limits("default (31)"))
    monkeypatch.chdir(repo.root / "aw")  # from a subdirectory
    console = FakeConsole([])
    assert main(["declaration", "check", "--run"], console) == 1
    assert console.output[0].startswith("aw/repo.md:")


@pytest.mark.parametrize("console", [FakeConsole([], interactive=False), FakeConsole(["no"])])
def test_run_needs_the_person(repo: Git, monkeypatch: pytest.MonkeyPatch, console: FakeConsole) -> None:
    write_declaration(repo, runnable())
    script(repo)
    (repo.root / "r.xml").write_text("cũ", encoding="utf-8")
    monkeypatch.chdir(repo.root)
    assert main(["declaration", "check", "--run"], console) == 1
    assert (repo.root / "r.xml").read_text(encoding="utf-8") == "cũ"


@pytest.mark.parametrize("e2e_exit, write, code", [(0, True, 0), (1, True, 1), (0, False, 1)])
def test_run(repo: Git, monkeypatch: pytest.MonkeyPatch, e2e_exit: int, write: bool, code: int) -> None:
    write_declaration(repo, runnable(e2e_exit))
    script(repo, write)
    (repo.root / "r.xml").write_text(REPORT, encoding="utf-8")  # an old report does not count
    monkeypatch.chdir(repo.root)
    console = FakeConsole(["yes"])
    assert main(["declaration", "check", "--run"], console) == code, console.output
    assert "Gõ yes để chạy các lệnh trên: " in console.output


def test_run_never_deletes_a_tracked_file(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    write_declaration(repo, runnable())
    script(repo)
    (repo.root / "r.xml").write_text(REPORT, encoding="utf-8")
    repo.commit(["r.xml"], "báo cáo")
    monkeypatch.chdir(repo.root)
    console = FakeConsole(["yes"])
    assert main(["declaration", "check", "--run"], console) == 1
    assert (repo.root / "r.xml").exists() and any("theo dõi" in line for line in console.output)


def test_cli_approve_declaration(repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    write_declaration(repo, declaration_text())
    monkeypatch.chdir(repo.root)
    assert main(["approve", "declaration"], FakeConsole([], interactive=False)) == 1
    assert "terminal" in capsys.readouterr().err
    assert main(["approve", "declaration"], FakeConsole(["yes"])) == 0
    assert len(stamps(repo)) == len(ALL)


def test_cli_outside_a_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    assert main(["declaration", "check"], FakeConsole([])) == 1
    assert capsys.readouterr().err.startswith("aw: ")


@pytest.mark.parametrize("argv", [["declaration"], ["approve"], ["approve", "everything"], ["init", "--force"]])
def test_cli_wrong_usage(argv: List[str]) -> None:
    assert main(argv, FakeConsole([])) == 2
