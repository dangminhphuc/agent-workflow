"""The test that reproduces a bug (INV-008) and the parts a change touches (INV-018); spec SP4b2 §5.7."""

from __future__ import annotations

from typing import Any, List

import pytest

from aw import approvals, commands, evidence, runner
from aw.checks import implement
from aw.declaration import PATH
from aw.git import Git

import hashlib
import json

from .checks_data import CHANGE_ROWS, record
from .flow_data import Flow
from .conftest import declaration_text
from .implement_data import COMMANDS, CMD_PY, RUN_TESTS, at_implement, commit_tests, implement_context  # noqa: F401

POINTER = "test:tests/repro.status::test_bug"
STATUS = "tests.repro::test_bug fixable\n"


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch) -> List[Any]:
    """Every run of a command of the project (the real one still runs)."""
    seen: List[Any] = []
    real = runner.execute

    def counting(*args: Any, **kwargs: Any) -> Any:
        seen.append(args[2])
        return real(*args, **kwargs)

    monkeypatch.setattr(runner, "execute", counting)
    return seen


@pytest.fixture
def bugfix(at_implement: Flow, monkeypatch: pytest.MonkeyPatch) -> Flow:
    # the flow runs as a `feature` (the stages up to `implement` are the same work); only `aw repro` is told otherwise
    monkeypatch.setattr(evidence, "_job", lambda ctx: "bugfix")
    return at_implement


def write(flow: Flow, rel: str, text: str) -> None:
    path = flow.git.root.joinpath(*rel.split("/"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def with_new_test(flow: Flow, status: str = STATUS) -> None:
    """TSK-1 adds the test that reproduces the bug and the fix (`src/fixed.txt`), so that its proof passes."""
    rows = [["tests/repro.status", "TSK-1", "test tái hiện"], ["src/fixed.txt", "TSK-1", "sửa lỗi"]]
    flow.draft("change.md", CHANGE_ROWS(Outside_plan=rows))
    flow.ok("save", "change.md")
    flow.ok("task", "start")
    write(flow, "tests/repro.status", status)
    write(flow, "src/fixed.txt", "x\n")
    write(flow, "src/app/a.py", "a = 1\n")
    flow.ok("task", "done")


def ctx_of(flow: Flow) -> Any:
    return commands.build(flow.work)


def test_repro_red_on_base(bugfix: Flow) -> None:
    flow = bugfix
    flow.next()
    with_new_test(flow)
    said = flow.ok("repro", POINTER)
    assert "hỏng ở điểm xuất phát" in said
    saved = evidence.load(ctx_of(flow), "reproduction")
    assert saved is not None and saved["base"]["status"] == "failure"
    flow.ok("task", "start")
    write(flow, "src/lib/b.py", "b = 1\n")
    flow.ok("task", "done")
    flow.next()  # the last run on the change
    after = evidence.load(ctx_of(flow), "reproduction")
    assert after is not None and after["change"]["status"] == "passed"
    assert implement.inv_008(ctx_of(flow)) == []


def test_repro_error_not_accepted(bugfix: Flow) -> None:
    bugfix.next()
    with_new_test(bugfix, "tests.repro::test_bug brokenbase\n")
    code, out = bugfix.run("repro", POINTER)
    assert code == 1 and "`error`" in out and evidence.load(ctx_of(bugfix), "reproduction") is None


def test_repro_file_must_be_new(bugfix: Flow) -> None:
    bugfix.next()
    with_new_test(bugfix)
    code, out = bugfix.run("repro", "test:status.txt::a")
    assert code == 1 and "file mới" in out
    assert bugfix.run("repro", "test:tests/repro.status::test_missing")[0] == 1


def test_repro_only_for_bugfix(at_implement: Flow) -> None:
    at_implement.next()
    with_new_test(at_implement)
    code, out = at_implement.run("repro", POINTER)
    assert code == 1 and "bugfix" in out


def test_inv_008_needs_green_on_change(bugfix: Flow) -> None:
    flow = bugfix
    flow.next()
    assert "chưa khai test tái hiện" in implement.inv_008(ctx_of(flow))[0].message
    with_new_test(flow)
    flow.ok("repro", POINTER)
    assert "chưa có kết quả" in implement.inv_008(ctx_of(flow))[0].message
    ctx = ctx_of(flow)
    saved = evidence.load(ctx, "reproduction")
    assert saved is not None
    now = evidence.current_version(ctx)
    evidence.save(ctx, "reproduction", {**saved, "change": {"status": "failure", "change_version": now}}, "thử")
    assert "chưa `passed`" in implement.inv_008(ctx_of(flow))[0].message
    evidence.save(ctx, "reproduction", {**saved, "change": {"status": "passed", "change_version": "sha256:cũ"}}, "thử")
    assert "chưa có kết quả" in implement.inv_008(ctx_of(flow))[0].message
    evidence.save(ctx, "reproduction", {**saved, "base": {"status": "error"}, "change": None}, "thử")
    assert "không hỏng" in implement.inv_008(ctx_of(flow))[0].message


def edit_declaration(flow: Flow) -> None:
    text = (flow.git.root / PATH).read_text(encoding="utf-8")
    assert "Failure limit: default (3)" in text or "Failure limit: 3" in text
    write(flow, PATH, text.replace("Failure limit: default (3)", "Failure limit: 4").replace("Failure limit: 3", "Failure limit: 4"))
    flow.git.commit([PATH], "sửa lời khai")


def test_inv_018_warns_on_declaration_edit(at_implement: Flow) -> None:
    flow = at_implement
    flow.next()
    assert implement.inv_018_warn(ctx_of(flow)) == []
    edit_declaration(flow)
    found = implement.inv_018_warn(ctx_of(flow))
    assert found and all(f.code == "INV-018" for f in found)
    assert any("declaration:" in f.message for f in found)


def test_approve_touched_one_mark_per_part(at_implement: Flow) -> None:
    flow = at_implement
    flow.next()
    assert "không có phần nào" in flow.ok("approve", "touched")
    edit_declaration(flow)
    before = implement.unmarked(ctx_of(flow))
    assert before and all(t.startswith("declaration:") for t in before)
    assert flow.run("approve", "touched", answers=["no"])[0] == 1
    flow.ok("approve", "touched", answers=["yes"] * len(before))
    records = [r for r in approvals.load(flow.work.path / "approvals.json") if r.target in before]
    assert sorted(r.target for r in records) == sorted(before) and all(r.kind == "confirm" for r in records)
    assert implement.unmarked(ctx_of(flow)) == []


def _add_head_test_command(repo: Git, command: str, report: str) -> None:
    """One more `implement` test command in the declaration at HEAD (the base keeps the old one)."""
    path = repo.root.joinpath(*PATH.split("/"))
    text = path.read_text(encoding="utf-8")
    row = "| implement | test | `%s *` | `%s` |\n" % (command, report)
    assert "| implement | other |" in text
    path.write_text(text.replace("| implement | other |", row + "| implement | other |"), encoding="utf-8")
    repo.commit([PATH], "thêm lệnh test ở HEAD")


def _approve_head_declaration(repo: Git) -> None:
    """Dấu duyệt từng phần của `aw/repo.md` ở HEAD — như `aw approve declaration` ghi."""
    from aw.declaration import part_digests
    from aw.formats.declaration import DECLARATION
    from aw.formats.read import parse

    text = (repo.root / PATH).read_text(encoding="utf-8")
    doc, problems = parse(DECLARATION, text, PATH)
    assert doc is not None and not problems, problems
    for part, dg in part_digests(doc).items():
        rec = record("approve", "declaration:" + part, dg)
        raw = json.dumps(rec.to_dict(), ensure_ascii=False, sort_keys=True) + "\n"
        name = hashlib.sha256(raw.encode("utf-8")).hexdigest() + ".json"
        rel = "docs/aw/repo/approvals/" + name
        path = repo.root.joinpath(*rel.split("/"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(raw, encoding="utf-8")
        repo.commit([rel], "duyet phan " + part)


def test_base_run_ignores_an_unapproved_head_declaration(repo: Git, calls: List[Any]) -> None:
    """TSK-8 (FIND-13): bản `aw/repo.md` ở HEAD chưa có dấu duyệt → lượt base không chạy lệnh của nó."""
    base = commit_tests(repo, {"t::a": "passed"}, files={"run_tests2.py": RUN_TESTS, PATH: declaration_text(Commands=COMMANDS)}, message="điểm xuất phát")
    commit_tests(repo, {"t::a": "passed", "t::b": "failure"}, message="thay đổi")
    _add_head_test_command(repo, "%s run_tests2.py .aw/junit-b.xml" % CMD_PY, ".aw/junit-b.xml")
    ctx = implement_context(repo, base)
    assert evidence.ensure_base(ctx) is None
    assert len(calls) == 1 and not any("run_tests2.py" in " ".join(argv) for argv in calls)


def test_base_run_uses_the_head_declaration_commands(repo: Git, calls: List[Any]) -> None:
    """TSK-2 (D-166 phương án A): lượt chạy trong cây base dùng lệnh `test` của lời khai ở HEAD."""
    base_decl = declaration_text(Commands=COMMANDS)
    base = commit_tests(repo, {"t::a": "passed"}, files={"run_tests2.py": RUN_TESTS, PATH: base_decl}, message="điểm xuất phát")
    commit_tests(repo, {"t::a": "passed", "t::b": "failure"}, message="thay đổi")
    _add_head_test_command(repo, "%s run_tests2.py .aw/junit-b.xml" % CMD_PY, ".aw/junit-b.xml")
    _approve_head_declaration(repo)
    ctx = implement_context(repo, base)
    assert evidence.ensure_base(ctx) is None
    assert len(calls) == 2 and any("run_tests2.py" in " ".join(argv) for argv in calls)
    found = evidence.load(ctx, "test")
    assert found is not None
    assert found["base"]["tests"] == {"t::a": "passed"} and found["base"]["broken"] is False


def test_base_run_is_redone_when_the_head_declaration_changes(repo: Git, calls: List[Any]) -> None:
    """TSK-2: khóa lượt base gồm cả lời khai ở HEAD — đổi nó thì lượt chạy lại."""
    base = commit_tests(repo, {"t::a": "passed"}, files={"run_tests2.py": RUN_TESTS, PATH: declaration_text(Commands=COMMANDS)}, message="điểm xuất phát")
    commit_tests(repo, {"t::a": "passed", "t::b": "failure"}, message="thay đổi")
    assert evidence.ensure_base(implement_context(repo, base)) is None
    assert len(calls) == 1
    path = repo.root.joinpath(*PATH.split("/"))
    text = path.read_text(encoding="utf-8")
    assert "Failure limit: default (3)" in text
    path.write_text(text.replace("Failure limit: default (3)", "Failure limit: 4"), encoding="utf-8")
    repo.commit([PATH], "sửa lời khai ở HEAD")
    _approve_head_declaration(repo)
    assert evidence.ensure_base(implement_context(repo, base)) is None
    assert len(calls) == 2


def test_repro_says_the_base_run_takes_long(bugfix: Flow) -> None:
    """TSK-2 (D-151 phát hiện 9): `aw repro` báo trước lượt base chạy cả bộ lệnh test đã khai."""
    flow = bugfix
    flow.next()
    with_new_test(flow)
    said = flow.ok("repro", POINTER)
    assert "hàng chục phút" in said
