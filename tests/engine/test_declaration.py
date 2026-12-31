"""`aw/repo.md`: format, approval by part, loading (spec SP3c §5.2-§5.5)."""

from __future__ import annotations

import codecs
import json
import os
import re
import sys
import unicodedata
from pathlib import Path
from typing import List, Optional

import pytest

from aw import approvals, declaration
from aw.cli import main
from aw.console import Refused
from aw.declaration import APPROVALS_DIR, Command, Declaration, approve, load_at, parse_declaration, part_digests
from aw.formats import declaration as fmt
from aw.formats.declaration import DECLARATION, DEFAULTS, INLINE_SUPPRESSIONS, SECTIONS
from aw.formats.read import parse
from aw.git import Git, GitError
from aw.text import digest, normalise_str

from .conftest import FakeConsole, declaration_text, init_repo, write_declaration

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
        "Production code", "Sensitive code", "Fence files", "Commands", "Worktree setup", "Agent commands", "Pull request", "Agent tools",
        "Limits", "Inline suppressions", "PII masking", "Security scans", "Security catalogue", "Repository rules",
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


@pytest.mark.parametrize("name", [n for n in SECTIONS if n not in fmt.OPTIONAL_SECTIONS])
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


def test_other_engine_version_is_read_when_the_engine_is_not_checked() -> None:
    """D-185: the one way that reads the declaration of a work whose change is already on the target."""
    other = declaration_text().replace("Engine: ", "Engine: 9.")
    found, problems = parse_declaration(other, check_engine=False)
    assert found is not None and problems == []
    assert found.job.head["Engine"].startswith("9.")  # read as written: only the engine is not compared


def test_engine_not_checked_leaves_the_pin_alone_too(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("aw.enginepin.running_sha256", lambda archive=None: "1" * 64)
    found, problems = parse_declaration(declaration_text(), check_engine=False)
    assert found is not None and problems == []


def test_engine_not_checked_keeps_every_other_check_on() -> None:
    other = declaration_text().replace("Engine: ", "Engine: 9.")
    found, problems = parse_declaration(declaration_text(Production_code="TODO").replace("Engine: ", "Engine: 9."), check_engine=False)
    assert found is None and problems, problems
    found, problems = parse_declaration(declaration_text(Conventions=fake_secret()).replace("Engine: ", "Engine: 9."), check_engine=False)
    assert found is None and problems
    assert all(fake_secret() not in str(p) for p in problems) and "secret" in str(problems[0])


def test_parse_refuses_a_pin_with_other_sha_when_run_from_archive(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("aw.enginepin.running_sha256", lambda archive=None: "1" * 64)
    with pytest.raises(Refused, match="chạy đúng bản đã khai"):
        parse_declaration(declaration_text())


def test_parse_accepts_the_pinned_sha_when_run_from_archive(monkeypatch: pytest.MonkeyPatch) -> None:
    text = declaration_text()
    sha = re.search(r"sha256:([0-9a-f]{64})", text)
    assert sha is not None
    monkeypatch.setattr("aw.enginepin.running_sha256", lambda archive=None: sha.group(1))
    doc, problems = parse_declaration(text)
    assert doc is not None and not problems


def test_parse_keeps_accepting_any_sha_from_source() -> None:
    doc, problems = parse_declaration(declaration_text())
    assert doc is not None and not problems


def test_required_signature_is_refused() -> None:
    with pytest.raises(Refused, match="chữ ký chưa làm, thuộc lát SP4d"):
        parse_declaration(declaration_text(Signature="- Required: yes"))


@pytest.mark.parametrize("char", ["\x1b[8m", "\u202e", "\u200b", "\x00", "\u2028", "\x9b"])
def test_characters_a_terminal_hides_are_refused(char: str) -> None:
    text = declaration_text(Sensitive_code="- `src/%sx/**`" % char)
    assert any("U+" in p for p in bad(text))


UNSEEN = ["u034f", "u3164", "ufe0f", "u0336", "u2800", "u00a0", "u05d0", "u0627", "u2003", "u115f", "U000e0041"]


@pytest.mark.parametrize("char", [codecs.decode("\\" + c, "unicode_escape") for c in UNSEEN])
@pytest.mark.parametrize(
    "section, body",
    [
        ("Conventions", "Đặt tên{c}rõ ràng"),
        ("Sensitive_code", "- `src/a{c}b/**`"),
        ("Extra_sources", "| Where | Purpose |\n|---|---|\n| wiki | tra{c}cứu |"),
    ],
)
def test_unseen_characters_are_refused_with_their_line(char: str, section: str, body: str) -> None:
    text = declaration_text(**{section: body.replace("{c}", char)})
    line = next(n for n, row in enumerate(text.split("\n"), start=1) if char in row)
    assert any(p.startswith("aw/repo.md:%d:" % line) and "U+%04X" % ord(char) in p for p in bad(text))


def test_vietnamese_prose_passes() -> None:
    prose = "Đặt tên rõ ràng — ưu tiên “dễ đọc” hơn ngắn; ≠, ≥, …\n\n" + unicodedata.normalize("NFD", "Quỹ dự phòng ở đây")
    assert good(declaration_text(Conventions=prose, PII_masking="- Masking: off — dữ liệu giả, không có người thật"))


@pytest.mark.parametrize(
    "section, body",
    [
        ("Production_code", "- `src/mã/**`"),
        ("Fence_files", "- cấu-hình.ini"),
        ("Commands", "| Stage | Kind | Command | Report |\n|---|---|---|---|\n| implement | test | `chạy` | `r.xml` |\n| verify | e2e | `e` | none |"),
        ("Commands", "| Stage | Kind | Command | Report |\n|---|---|---|---|\n| implement | test | `t` | `báo.xml` |\n| verify | e2e | `e` | none |"),
        ("Commands", "| Stage | Kind | Command | Report |\n|---|---|---|---|\n| implement | test | `t\tx` | `r.xml` |\n| verify | e2e | `e` | none |"),
        ("Agent_commands", "- Judge: `chấm`\n- Judge isolated: none\n- Review: none"),
        ("Inline_suppressions", "- `bỏ qua`"),
        ("PII_masking", "- Masking: on\n- `số [0-9]+`"),
        ("Security_scans", "- Dependency reputation: on\n\n### Disabled groups\nnone\n\n### Added groups\n| Name | Command | Report |\n|---|---|---|\n| giấy | `l` | `l.sarif` |"),
        ("Repository_rules", "| Name | Rule | Command |\n|---|---|---|\n| layers | không | `kiểm` |"),
        ("Stage_documents", "| Stage | Path |\n|---|---|\n| design | `tài-liệu.md` |"),
        ("Runbook", "| Action | When | Command | Target |\n|---|---|---|---|\n| lùi | lỗi | `lùi` | máy |"),
    ],
)
def test_machine_read_values_are_printable_ascii(section: str, body: str) -> None:
    problems = bad(declaration_text(**{section: body}))
    assert any("ASCII" in p and re.match(r"aw/repo\.md:[1-9][0-9]*:", p) for p in problems), problems


@pytest.mark.parametrize("pattern", ["src/[ab].py", "src/a?.py", "src/{a,b}/**", "a]", ".git/**", "x/.GIT/config"])
def test_unsupported_patterns_are_refused(pattern: str) -> None:
    bad(declaration_text(Sensitive_code="- `%s`" % pattern))


@pytest.mark.parametrize(
    "section, body",
    [
        ("Agent_commands", "- Judge: `a` `b`\n- Judge isolated: none\n- Review: none"),
        ("Agent_commands", "- Judge: run `b`\n- Judge isolated: none\n- Review: none"),
        ("Repository_rules", "| Name | Rule | Command |\n|---|---|---|\n| x | y | `a` && `b` |"),
        ("Sensitive_code", "- `a/**` `b/**`"),
        ("Inline_suppressions", "- `a` `b`"),
    ],
)
def test_one_value_per_code_span(section: str, body: str) -> None:
    bad(declaration_text(**{section: body}))


def test_double_backticks_hold_one_value() -> None:
    assert good(declaration_text(Inline_suppressions="- ``a`b``")).inline_suppressions() == ["a`b"]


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
        assert data["digest"] == part_digests(loaded.declaration.job)[data["target"][len("declaration:") :]]
        assert name == declaration._record_name((repo.root / APPROVALS_DIR / name).read_text(encoding="utf-8"))


def test_approval_on_a_repo_without_commits(tmp_path: Path) -> None:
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


def test_on_a_work_branch_with_an_unapproved_base_it_says_so(declared_repo: Git) -> None:
    """D-172 finding 2: when every part is approved at HEAD but the work's base holds a changed text
    with stale stamps (the trial-3 pin mistake), the command names the base gate and the way out,
    instead of saying there is nothing to approve."""
    commit_declaration(declared_repo, limits("7"))  # the text moves at the target, records stay stale
    base = declared_repo.head("HEAD")
    declared_repo.run("checkout", "-b", "aw/2026-12-15-x")
    folder = declared_repo.root / "docs" / "aw" / "2026-12-15-x"
    folder.mkdir(parents=True)
    (folder / "state.json").write_text(json.dumps({"proposed_base": base}), encoding="utf-8")
    declared_repo.commit(["docs/aw/2026-12-15-x/state.json"], "việc bắt đầu")
    approve(FakeConsole(["yes"]), declared_repo)  # every part stamped on the work branch
    said = approve(FakeConsole([]), declared_repo)
    assert "điểm xuất phát" in said and "nhánh đích" in said
    assert "không có gì" not in said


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
    plant(declared_repo, "Limits", digest_of(limits("999"), "Limits"))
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


BY = {"name": "x", "email": "x@example.invalid"}


def plant(git: Git, part: str, digest: str, at: str = "", kind: str = "approve") -> str:
    """Write a record file by hand, as anyone working in the repo can; its path."""
    record = approvals.record(kind, "declaration:" + part, digest, BY)
    if at:
        record.at = at
    content = approvals.text_of(record)
    rel = APPROVALS_DIR + "/" + declaration._record_name(content)
    (git.root / rel).parent.mkdir(parents=True, exist_ok=True)
    (git.root / rel).write_bytes(content.encode("utf-8"))
    return rel


def digest_of(text: str, part: str) -> str:
    return part_digests(parse(DECLARATION, text, "aw/repo.md")[0])[part]


def test_record_of_another_part_or_a_renamed_file_does_not_count(declared_repo: Git) -> None:
    commit_declaration(declared_repo, limits("5"))
    digest = digest_of(limits("5"), "Limits")
    wrong_part = plant(declared_repo, "Commands", digest)
    directory = declared_repo.root / APPROVALS_DIR
    misnamed = approvals.text_of(approvals.record("approve", "declaration:Limits", digest, BY))
    (directory / ("0" * 64 + ".json")).write_bytes(misnamed.encode("utf-8"))
    (directory / "rác.json").write_bytes(b"{")
    declared_repo.commit([wrong_part, APPROVALS_DIR + "/" + "0" * 64 + ".json", APPROVALS_DIR + "/rác.json"], "dấu")
    assert load_at(declared_repo, "HEAD", []).unapproved_parts == ["Commands", "Limits"]


@pytest.mark.parametrize("staged", [False, True])
def test_uncommitted_record_does_not_count(declared_repo: Git, staged: bool) -> None:
    commit_declaration(declared_repo, limits("5"))
    rel = plant(declared_repo, "Limits", digest_of(limits("5"), "Limits"))
    if staged:
        declared_repo.run("add", "--", rel)
    assert load_at(declared_repo, "HEAD", ["main"]).unapproved_parts == ["Limits"]
    declared_repo.commit([rel], "dấu")
    assert load_at(declared_repo, "HEAD", ["main"]).unapproved_parts == []


def test_uncommitted_record_does_not_approve_a_history_version(repo: Git) -> None:
    commit_declaration(repo, declaration_text())
    for part in ALL:
        plant(repo, part, digest_of(declaration_text(), part))
    with pytest.raises(Refused):
        load_at(repo, "HEAD~1", ["main"])


def test_committed_revert_to_approved_text_is_unapproved_and_offered_again(declared_repo: Git) -> None:
    write_declaration(declared_repo, limits("5"))
    approve(FakeConsole(["yes"]), declared_repo)
    commit_declaration(declared_repo, declaration_text(), "lùi về bản cũ")
    assert load_at(declared_repo, "HEAD", ["main"]).unapproved_parts == ["Limits"]
    console = FakeConsole(["yes"])
    approve(console, declared_repo)
    assert shown_parts(console) == ["Limits"]
    assert load_at(declared_repo, "HEAD", ["main"]).unapproved_parts == []


def test_history_search_skips_a_committed_revert(repo: Git) -> None:
    base = repo.run("rev-parse", "HEAD").strip()
    write_declaration(repo, declaration_text())
    approve(FakeConsole(["yes"]), repo)
    write_declaration(repo, limits("5"))
    approve(FakeConsole(["yes"]), repo)
    commit_declaration(repo, declaration_text(), "lùi")
    assert load_at(repo, base, ["main"]).declaration.limit("Max files per task") == "5"


def test_history_version_approved_by_a_later_commit(repo: Git) -> None:
    base = repo.run("rev-parse", "HEAD").strip()
    commit_declaration(repo, declaration_text())
    repo.commit([plant(repo, part, digest_of(declaration_text(), part)) for part in ALL], "dấu")
    assert load_at(repo, base, ["main"]).declaration.limit("Max files per task") == "30"


@pytest.mark.parametrize(
    "at, kind",
    [("2999-01-01T00:00:00Z", "approve"), ("2999-01-01T00:00:00Z", "reject")],
)
def test_only_the_newest_record_of_a_part_counts(declared_repo: Git, at: str, kind: str) -> None:
    digest = digest_of(declaration_text(), "Limits") if kind == "reject" else "sha256:" + "1" * 64
    declared_repo.commit([plant(declared_repo, "Limits", digest, at, kind)], "dấu mới hơn")
    assert load_at(declared_repo, "HEAD", []).unapproved_parts == ["Limits"]
    # the person's new word supersedes it, whatever time it claims
    console = FakeConsole(["yes"])
    approve(console, declared_repo)
    assert shown_parts(console) == ["Limits"]
    assert load_at(declared_repo, "HEAD", []).unapproved_parts == []


def test_two_newest_records_that_disagree_approve_nothing(declared_repo: Git) -> None:
    at = "2999-01-01T00:00:00Z"
    paths = [
        plant(declared_repo, "Limits", digest_of(declaration_text(), "Limits"), at),
        plant(declared_repo, "Limits", "sha256:" + "1" * 64, at),
    ]
    declared_repo.commit(paths, "dấu")
    assert load_at(declared_repo, "HEAD", []).unapproved_parts == ["Limits"]


def test_record_with_a_time_that_cannot_be_read_does_not_count(repo: Git) -> None:
    commit_declaration(repo, declaration_text())
    paths = [plant(repo, p, digest_of(declaration_text(), p), "9999 mai sau") for p in ALL]
    repo.commit(paths, "dấu")
    assert load_at(repo, "HEAD", []).unapproved_parts == ALL


def test_records_from_a_ref_count_only_where_the_tree_has_none(repo: Git) -> None:
    commit_declaration(repo, declaration_text())
    repo.run("checkout", "-q", "-b", "other")
    repo.commit([plant(repo, p, digest_of(declaration_text(), p)) for p in ALL], "dấu")
    repo.run("checkout", "-q", "main")
    assert load_at(repo, "main", []).unapproved_parts == ALL
    assert load_at(repo, "main", ["other", "không-có"]).unapproved_parts == []
    # main now has a record of its own for Limits, about other content: that of `other` no longer counts
    repo.commit([plant(repo, "Limits", "sha256:" + "1" * 64, "2000-01-01T00:00:00Z")], "dấu cũ")
    assert load_at(repo, "main", ["other"]).unapproved_parts == ["Limits"]


@pytest.mark.parametrize(
    "part, name, changed",
    [
        ("Inline suppressions", "INLINE_SUPPRESSIONS", ("nosec",)),
        ("PII masking", "PII_PATTERNS", ("khác",)),
        ("Security catalogue", "SECURITY_CATALOGUE", (("Crypto", "khác"),)),
        ("Security scans", "SCAN_GROUPS", ("secret",)),
    ],
)
def test_changed_engine_default_invalidates_the_record(
    declared_repo: Git, monkeypatch: pytest.MonkeyPatch, part: str, name: str, changed: object
) -> None:
    assert load_at(declared_repo, "HEAD", []).unapproved_parts == []
    monkeypatch.setattr(fmt, name, changed)
    assert load_at(declared_repo, "HEAD", []).unapproved_parts == [part]
    console = FakeConsole(["yes"])
    approve(console, declared_repo)
    assert shown_parts(console) == [part]
    assert load_at(declared_repo, "HEAD", []).unapproved_parts == []


def test_changed_built_in_pii_expression_invalidates_the_record(
    declared_repo: Git, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(declaration, "PII_EXPRESSIONS", ())
    assert load_at(declared_repo, "HEAD", []).unapproved_parts == ["PII masking"]


@pytest.mark.parametrize(
    "section, body",
    [
        ("Inline_suppressions", "- default\n- `x`"),
        ("PII_masking", "- Masking: on\n- `default`"),
    ],
)
def test_default_among_other_lines_is_part_of_the_digest(
    monkeypatch: pytest.MonkeyPatch, section: str, body: str
) -> None:
    text = declaration_text(**{section: body})
    part = section.replace("_", " ")
    before = digest_of(text, part)
    monkeypatch.setattr(fmt, "INLINE_SUPPRESSIONS", ("khác",))
    monkeypatch.setattr(fmt, "PII_PATTERNS", ("khác",))
    assert digest_of(text, part) != before


def test_part_without_default_has_the_digest_of_its_text() -> None:
    doc = good(declaration_text()).job
    found = part_digests(doc)
    assert found["Commands"] == digest(normalise_str(doc.text("Commands")))
    assert found["Inline suppressions"] != digest(normalise_str(doc.text("Inline suppressions")))


def test_shown_text_is_what_the_record_binds_to(repo: Git) -> None:
    write_declaration(repo, declaration_text(Conventions="Viết tiếng Việt.  \r\n").replace("\n", "\r\n"))
    console = FakeConsole(["yes"])
    approve(console, repo)
    shown = {}
    for k, line in enumerate(console.output):
        if line.startswith("\n===== phần"):
            shown[line.split("`")[1]] = console.output[k + 1]
    records = {}
    for name in stamps(repo):
        data = json.loads((repo.root / APPROVALS_DIR / name).read_text(encoding="utf-8"))
        records[data["target"][len("declaration:") :]] = data["digest"]
    assert sorted(shown) == sorted(records) == sorted(ALL)
    plain = [p for p in ALL if digest(normalise_str(shown[p])) == records[p]]
    defaulted = ["Limits", "Inline suppressions", "PII masking", "Security scans", "Security catalogue"]
    assert plain == [p for p in ALL if p not in defaulted]
    joined = "\n\n".join(shown[p] for p in ALL) + "\n"
    assert {p: digest_of(joined, p) for p in ALL} == records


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
    repo.commit([plant(repo, "head", digest_of(other, "head"))], "dấu")
    with pytest.raises(Refused, match="phiên bản"):
        load_at(repo, base, ["main"])


def test_engine_not_checked_still_lists_the_parts_not_approved(repo: Git) -> None:
    write_declaration(repo, limits("5"))
    approve(FakeConsole(["yes"]), repo)
    commit_declaration(repo, limits("7").replace("Engine: ", "Engine: 9."))  # the head and `Limits` moved on
    with pytest.raises(Refused, match="phiên bản"):
        load_at(repo, "HEAD", ["main"])
    loaded = load_at(repo, "HEAD", ["main"], check_engine=False)
    assert loaded.declaration.limit("Max files per task") == "7"
    assert set(loaded.unapproved_parts) == {"head", "Limits"}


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


def test_run_lists_commands_and_files_before_asking(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    write_declaration(repo, runnable())
    script(repo)
    (repo.root / "r.xml").write_text("cũ", encoding="utf-8")
    monkeypatch.chdir(repo.root)
    console = FakeConsole(["no"])
    assert main(["declaration", "check", "--run"], console) == 1
    before = "\n".join(console.output[: console.output.index("Gõ yes để chạy các lệnh trên: ")])
    assert "mk.py" in before and "SystemExit(0)" in before and "xoá: r.xml" in before


def test_run_stays_out_of_nested_repos_and_submodules(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    table = (
        "| Stage | Kind | Command | Report |\n|---|---|---|---|\n"
        '| implement | test | `"%s" mk.py` | `**/*.xml` |\n| verify | e2e | `"%s" -c pass` | none |'
    )
    python = Path(sys.executable).as_posix()
    write_declaration(repo, declaration_text(Commands=table % (python, python)))
    script(repo)
    inner = init_repo(repo.root / "sub")
    (inner.root / "kept.xml").write_text("x", encoding="utf-8")
    inner.commit(["kept.xml"], "i")
    repo.run("-c", "advice.addEmbeddedRepo=false", "add", "sub")  # a gitlink, as a submodule is
    linked = repo.root / "linked"  # a worktree or submodule checkout: `.git` is a file
    linked.mkdir()
    (linked / ".git").write_text("gitdir: nowhere\n", encoding="utf-8")
    (linked / "kept.xml").write_text("x", encoding="utf-8")
    (repo.root / "old.xml").write_text("x", encoding="utf-8")
    monkeypatch.chdir(repo.root)
    console = FakeConsole(["yes"])
    assert main(["declaration", "check", "--run"], console) == 0, console.output
    assert [line for line in console.output if "xoá: " in line] == ["  xoá: old.xml"]
    assert (inner.root / "kept.xml").exists() and (linked / "kept.xml").exists()
    assert not (repo.root / "old.xml").exists()


def test_files_of_a_gitlink_count_as_tracked(repo: Git) -> None:
    inner = init_repo(repo.root / "sub")
    (inner.root / "kept.xml").write_text("x", encoding="utf-8")
    inner.commit(["kept.xml"], "i")
    repo.run("-c", "advice.addEmbeddedRepo=false", "add", "sub")
    (inner.root / ".git").rename(repo.root.parent / "moved.git")  # no `.git` left to stop the walk
    assert declaration.is_tracked(repo)("sub/kept.xml")
    assert not declaration.is_tracked(repo)("subway.xml")


def test_run_deletes_only_what_it_listed(repo: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    write_declaration(repo, runnable())
    script(repo)
    monkeypatch.chdir(repo.root)

    class Late(FakeConsole):
        def ask(self, prompt: str) -> str:
            (repo.root / "r.xml").write_text("tạo sau danh sách", encoding="utf-8")
            return super().ask(prompt)

    (repo.root / "mk.py").write_text("pass\n", encoding="utf-8")
    assert main(["declaration", "check", "--run"], Late(["yes"])) == 1  # the file is no report of this run
    assert (repo.root / "r.xml").exists()


def test_find_program_ignores_the_current_directory_and_relative_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    name = "aw-fake-tool" + (".exe" if os.name == "nt" else "")
    root, here, good_dir = tmp_path / "root", tmp_path / "here", tmp_path / "bin"
    for directory in (root, here, here / "rel", good_dir):
        directory.mkdir(parents=True, exist_ok=True)
    for directory in (root, here, here / "rel"):
        (directory / name).write_text("#!/bin/sh\n", encoding="utf-8")
        (directory / name).chmod(0o755)
    monkeypatch.chdir(here)
    monkeypatch.setenv("PATH", os.pathsep.join(["", ".", "rel"]))
    assert declaration.find_program(root, name) is None
    (good_dir / name).write_text("#!/bin/sh\n", encoding="utf-8")
    (good_dir / name).chmod(0o755)
    monkeypatch.setenv("PATH", os.pathsep.join([".", "rel", str(good_dir)]))
    assert declaration.find_program(root, name) == str(good_dir / name)
    assert declaration.find_program(root, "./" + name) == os.path.join(str(root), "./" + name)


def test_scan_and_rule_accessors_of_spec_sp4b2() -> None:
    plain = good(declaration_text())
    assert plain.disabled_groups() == {} and plain.added_groups() == [] and plain.reputation() is True
    assert plain.rules() == []
    found = good(
        declaration_text(
            Security_scans="- Dependency reputation: off — repo không có phụ thuộc\n\n### Disabled groups\n"
            "| Group | Reason |\n|---|---|\n| sast | chưa có công cụ |\n| `container` | không có |\n\n### Added groups\n"
            "| Name | Command | Report |\n|---|---|---|\n| license | `lic scan` | `.aw/lic.sarif` |",
            Repository_rules="| Name | Rule | Command |\n|---|---|---|\n| layers | không gọi ngược | `check-layers` |",
        )
    )
    assert found.disabled_groups() == {"sast": "chưa có công cụ", "container": "không có"}
    assert found.added_groups() == [("license", "lic scan", ".aw/lic.sarif")]
    assert found.reputation() is False
    assert found.rules() == [("layers", "không gọi ngược", "check-layers")]


# --- SP4d1 Task 1: lệnh của nhóm quét và lệnh phụ thuộc -------------------------------------------

_GROUPS = (
    "- Dependency reputation: on\n\n### Disabled groups\nnone\n\n### Added groups\nnone\n\n"
    "### Group commands\n| Group | Command | Report |\n|---|---|---|\n"
    "| sast | `scan-code --sarif out.sarif` | `out.sarif` |\n| sca | `scan-deps` | `deps.json` |\n\n"
    "### Dependency commands\n| Role | Command | Report |\n|---|---|---|\n"
    "| list | `deps-list` | `list.json` |\n| check | `deps-check` | `check.json` |"
)


def test_group_and_dependency_commands_are_read() -> None:
    found = good(declaration_text(Security_scans=_GROUPS))
    groups = found.group_commands()
    assert sorted(groups) == ["sast", "sca"]
    assert groups["sast"] == Command("implement", "scan", "scan-code --sarif out.sarif", "out.sarif")
    assert groups["sca"].report == "deps.json"
    deps = found.dependency_commands()
    assert sorted(deps) == ["check", "list"]
    assert deps["list"] == Command("implement", "deps", "deps-list", "list.json")


def test_old_declaration_without_the_new_tables_still_reads() -> None:
    found = good(declaration_text(Security_scans="- Dependency reputation: on\n\n### Disabled groups\nnone\n\n### Added groups\nnone"))
    assert found.group_commands() == {} and found.dependency_commands() == {}
    assert good(declaration_text()).group_commands() == {}


def test_none_is_allowed_in_the_new_tables() -> None:
    text = "- Dependency reputation: on\n\n### Disabled groups\nnone\n\n### Added groups\nnone\n\n### Group commands\nnone\n\n### Dependency commands\nnone"
    assert good(declaration_text(Security_scans=text)).dependency_commands() == {}


@pytest.mark.parametrize(
    "table, row, expected",
    [
        ("Group commands", "| dast | `x` | `o.sarif` |", "sast"),
        ("Group commands", "| secret | `x` | `o.sarif` |", "sast"),
        ("Group commands", "| sast | `x` | `o.xml` |", ".sarif"),
        ("Group commands", "| sast | `x` | none |", "Report"),
        ("Group commands", "| sast | `chạy` | `o.sarif` |", "ASCII"),
        ("Dependency commands", "| scan | `x` | `o.json` |", "list"),
        ("Dependency commands", "| list | `x` | `o.sarif` |", ".json"),
        ("Dependency commands", "| list | `x` | none |", "Report"),
    ],
)
def test_bad_rows_of_the_new_tables_are_refused(table: str, row: str, expected: str) -> None:
    columns = "Group" if table == "Group commands" else "Role"
    body = "| %s | Command | Report |\n|---|---|---|\n%s" % (columns, row)
    text = "- Dependency reputation: on\n\n### Disabled groups\nnone\n\n### Added groups\nnone\n\n### %s\n%s" % (table, body)
    problems = bad(declaration_text(Security_scans=text))
    assert any(expected in p for p in problems), problems


def test_one_row_per_group_and_per_role() -> None:
    body = "| Group | Command | Report |\n|---|---|---|\n| sast | `a` | `a.sarif` |\n| sast | `b` | `b.sarif` |"
    text = "- Dependency reputation: on\n\n### Disabled groups\nnone\n\n### Added groups\nnone\n\n### Group commands\n" + body
    assert any("sast" in p and "lặp" in p for p in bad(declaration_text(Security_scans=text)))


def test_age_limits_default_and_are_checked() -> None:
    found = good(declaration_text())
    assert found.limit("Minimum package age") == "14"
    assert found.limit("Minimum version age") == "7"
    assert good(declaration_text().replace("Minimum package age: default (14)", "Minimum package age: 30")).limit("Minimum package age") == "30"
    for wrong in ("0", "1.5", "mot"):
        text = declaration_text().replace("Minimum version age: default (7)", "Minimum version age: " + wrong)
        assert any("Minimum version age" in p for p in bad(text)), wrong


def test_a_limits_section_without_the_age_limits_still_reads() -> None:
    four = "- Max files per task: 5\n- Over-declare ratio: 2\n- Blocking severity: low\n- Failure limit: 9"
    found = good(declaration_text(Limits=four))
    assert found.limit("Minimum package age") == "14"


def _with_signals(row: str) -> str:
    table = "| Stage | Kind | Command | Report |\n|---|---|---|---|\n"
    base = "| implement | test | `python -m pytest --junitxml=.aw/junit.xml` | `.aw/junit.xml` |\n| verify | e2e | `make e2e *` | none |\n"
    return declaration_text(Commands=(table + base + row).rstrip("\n"))


def test_declares_a_signals_command_for_operate() -> None:
    found = good(_with_signals("| operate | signals | `./signals.sh` | `.aw/signals.json` |"))
    assert found.signals_command() == Command("operate", "signals", "./signals.sh", ".aw/signals.json")


def test_a_declaration_without_signals_still_reads() -> None:
    assert good(declaration_text()).signals_command() is None


def test_signals_for_another_stage_is_refused() -> None:
    assert any("operate" in p for p in bad(_with_signals("| verify | signals | `./s.sh` | `.aw/s.json` |")))


def test_signals_needs_a_json_report() -> None:
    bad(_with_signals("| operate | signals | `./s.sh` | none |"))
    bad(_with_signals("| operate | signals | `./s.sh` | `.aw/s.xml` |"))


def test_declares_a_release_command_for_deploy() -> None:
    found = good(_with_signals("| deploy | release | `./release.sh *` | `.aw/release.json` |"))
    assert found.release_command() == Command("deploy", "release", "./release.sh *", ".aw/release.json")
    assert good(declaration_text()).release_command() is None


def test_release_needs_a_json_report() -> None:
    bad(_with_signals("| deploy | release | `./r.sh` | none |"))


def test_only_one_release_command() -> None:
    rows = "| deploy | release | `./a.sh` | `.aw/a.json` |\n| deploy | release | `./b.sh` | `.aw/b.json` |"
    assert any("tối đa một" in p for p in bad(_with_signals(rows)))


# --- SP25: who opens the pull request --------------------------------------------------------------


def test_the_pull_request_section_may_be_missing() -> None:
    text = declaration_text()
    assert "## Pull request\nnone\n\n" in text
    assert good(text).pull_request() is None
    assert good(text.replace("## Pull request\nnone\n\n", "")).pull_request() is None
    assert good(declaration_text(Pull_request="- Open: none")).pull_request() is None
    assert good(declaration_text(Pull_request="- Open: `tool open --to main`")).pull_request() == "tool open --to main"


@pytest.mark.parametrize(
    "body, said",
    [
        ("- Open: `a`\n- Close: `b`", "trường lạ"),
        ("- Open: `a`\n- Merge: git then `b`", "mỗi ô một lệnh"),
        ("- Merge: git", "thiếu trường `Open`"),
        ("- Open: `a` then `b`", "mỗi ô một lệnh"),
        ('- Open: `tool "x`', "ngoặc không đóng"),
        ("- Open: `TODO`", "TODO"),
        ("tool open", "thiếu trường `Open`"),
        ("- Open: `a`\n\nThêm.", "nội dung lạ"),
    ],
)
def test_a_pull_request_section_that_cannot_be_used(body: str, said: str) -> None:
    text = declaration_text(Pull_request=body)
    found = bad(text)
    assert any(said in p for p in found), found
    first = text.split("\n").index("## Pull request") + 1
    assert all(first <= int(p.split(":")[1]) <= first + 4 for p in found), found


@pytest.mark.parametrize(
    "said, wanted", [("git", "git"), ("`git`", "git"), ("`tool merge --now`", "tool merge --now"), ("none", None), ("`git push`", "git push")]
)
def test_how_the_engine_merges(said: str, wanted: Optional[str]) -> None:
    found = good(declaration_text(Pull_request="- Open: none\n- Merge: %s" % said))
    assert (found.pull_request(), found.merge()) == (None, wanted)
    assert good(declaration_text(Pull_request="- Open: `a`")).merge() is None  # of before SP10d: the person merges


def test_a_declaration_made_before_this_section_still_holds(repo: Git) -> None:
    old = declaration_text().replace("## Pull request\nnone\n\n", "")
    write_declaration(repo, old)
    approve(FakeConsole(["yes"]), repo)
    assert load_at(repo, "HEAD", ["HEAD"]).unapproved_parts == []
    # adding it leaves only that part for the person
    commit_declaration(repo, declaration_text(Pull_request="- Open: `tool open`"))
    assert load_at(repo, "HEAD", ["HEAD"]).unapproved_parts == ["Pull request"]
