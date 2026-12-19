"""The statement of the change checked by the machine (spec SP4b2 §5.7, §5.8): CAP-implement-04, 09–12 and
INV-006, 009, 010, 012."""

from __future__ import annotations

import json
from typing import Any, List, Optional

from aw import approvals, evidence
from aw.checks import Context, Finding, implement
from aw.git import Git

from .checks_data import BY, CHANGE_ROWS, DESIGN, REQUIREMENTS, TASK_PLAN
from .implement_data import commit_tests, implement_context

LOCK = "tests.test_login::test_lock"
FILE = "tests/test_login.py"
TESTS = "def test_lock():\n    assert True\n"


def said(findings: List[Finding]) -> str:
    return " | ".join(f.message for f in findings)


def ran(git: Git, base: Optional[str], **files: Any) -> Context:
    """A context after the machine ran the tests at the base and at the head."""
    ctx = implement_context(git, base, **files)
    assert evidence.ensure_base(ctx) is None
    evidence.run_final_tests(ctx)
    return implement_context(git, base, **files)


def preserve(text: str = REQUIREMENTS) -> str:
    return text.replace("- Durable: no\n", "- Kind: preserve\n- Durable: no\n", 1)


# --- CAP-implement-04 ------------------------------------------------------------------------------


def test_04_deleted_test_needs_row(repo: Git) -> None:
    base = commit_tests(repo, {LOCK: "passed", "t::b": "passed"}, {FILE: TESTS})
    commit_tests(repo, {"t::b": "passed"}, message="xoá")
    assert "test_lock" in said(implement.implement_04(ran(repo, base, change=CHANGE_ROWS())))
    row = [[LOCK, "deleted", "hàm đã bỏ"]]
    assert implement.implement_04(ran(repo, base, change=CHANGE_ROWS(Modified_tests=row))) == []
    wrong = [[LOCK, "modified", "sai"]]
    assert implement.implement_04(ran(repo, base, change=CHANGE_ROWS(Modified_tests=wrong))) != []


def test_04_edited_test_file_needs_row(repo: Git) -> None:
    base = commit_tests(repo, {LOCK: "passed"}, {FILE: TESTS})
    commit_tests(repo, {LOCK: "passed"}, {FILE: TESTS + "# thêm\n"}, message="sửa file test")
    assert FILE in said(implement.implement_04(ran(repo, base, change=CHANGE_ROWS())))
    row = [[FILE, "modified", "thêm chú thích"]]
    assert implement.implement_04(ran(repo, base, change=CHANGE_ROWS(Modified_tests=row))) == []


# --- CAP-implement-09, 10, 11 ----------------------------------------------------------------------


def dep_repo(repo: Git, line: str = "requests==2.0") -> str:
    base = commit_tests(repo, {"t::a": "passed"}, {"requirements.txt": "rich==1\n"})
    commit_tests(repo, {"t::a": "passed"}, {"requirements.txt": "rich==1\n%s\n" % line}, message="thêm thư viện")
    return base


def with_option(deps: str) -> str:
    return DESIGN.replace("Lưu trong bảng người dùng: thêm một cột.", "Lưu trong bảng người dùng.\n%s" % deps, 1)


def test_09_dec_names_dependency(repo: Git) -> None:
    base = dep_repo(repo)
    assert "requests" in said(implement.implement_09(implement_context(repo, base, change=CHANGE_ROWS())))
    row = [["requests", "==2.0", "DEC-1"]]
    plain = implement_context(repo, base, change=CHANGE_ROWS(New_dependencies=row), design=DESIGN)
    assert "không nêu" in said(implement.implement_09(plain))
    named = implement_context(repo, base, change=CHANGE_ROWS(New_dependencies=row), design=with_option("- Dependencies: Requests, rich"))
    assert implement.implement_09(named) == []
    assert implement.deps_needing_people(named) == {}


def test_09_no_dec_needs_reason_and_person(repo: Git) -> None:
    base = dep_repo(repo)
    empty = implement_context(repo, base, change=CHANGE_ROWS(New_dependencies=[["requests", "==2.0", " "]]))
    assert "không có quyết định" in said(implement.implement_09(empty))
    ctx = implement_context(repo, base, change=CHANGE_ROWS(New_dependencies=[["requests", "==2.0", "cần gọi HTTP"]]))
    assert implement.implement_09(ctx) == [] and implement.deps_waiting(ctx) == ["requests"]
    assert "dep:requests" in said(implement.implement_10(ctx))
    mark = approvals.record("confirm", "dep:requests", implement.dep_digest(ctx.work.name, "requests", "==2.0", "cần gọi HTTP"), BY)
    after = implement_context(repo, base, change=CHANGE_ROWS(New_dependencies=[["requests", "==2.0", "cần gọi HTTP"]]))
    after.records.append(mark)
    assert implement.deps_waiting(after) == [] and implement.implement_11(after) == []
    no = approvals.record("reject", "dep:requests", implement.dep_digest(ctx.work.name, "requests", "==2.0", "cần gọi HTTP"), BY)
    no.at = "2099-01-01T00:00:00Z"
    after.records.append(no)
    assert "từ chối" in said(implement.implement_11(after))


def test_11_version_change_loses_mark(repo: Git) -> None:
    base = dep_repo(repo)
    row = [["requests", "==2.0", "cần gọi HTTP"]]
    ctx = implement_context(repo, base, change=CHANGE_ROWS(New_dependencies=row))
    ctx.records.append(approvals.record("confirm", "dep:requests", implement.dep_digest(ctx.work.name, "requests", "==2.0", "cần gọi HTTP"), BY))
    assert implement.deps_waiting(ctx) == []
    commit_tests(repo, {"t::a": "passed"}, {"requirements.txt": "rich==1\nrequests==3.0\n"}, message="đổi phiên bản")
    again = implement_context(repo, base, change=CHANGE_ROWS(New_dependencies=row))
    again.records.extend(ctx.records)
    assert implement.deps_waiting(again) == ["requests"]
    changed_reason = implement_context(repo, base, change=CHANGE_ROWS(New_dependencies=[["requests", "==3.0", "lý do khác"]]))
    changed_reason.records.extend(ctx.records)
    assert implement.deps_waiting(changed_reason) == ["requests"]


def test_09_a_dependency_by_url_is_a_new_dependency_like_another(repo: Git) -> None:
    base = dep_repo(repo, "git+https://example.com/x.git")
    assert "git+https" in said(implement.implement_09(implement_context(repo, base, change=CHANGE_ROWS())))


# --- CAP-implement-12 ------------------------------------------------------------------------------

KNOWLEDGE = "# Khoá tài khoản\n- Kind: business-rule\n- Covers: `src/**`\n- From: REQ-1\n\nSau 5 lần sai thì khoá.\n"
DURABLE = REQUIREMENTS.replace("- Durable: no", "- Durable: yes", 1)


def test_12_durable_needs_doc_in_change(repo: Git) -> None:
    base = commit_tests(repo, {"t::a": "passed"})
    row = [["REQ-1", "doc:aw/knowledge/lock.md"]]
    ctx = implement_context(repo, base, requirements=DURABLE, change=CHANGE_ROWS(Knowledge=row))
    assert "không thêm hay sửa" in said(implement.implement_12(ctx))
    commit_tests(repo, {"t::a": "passed"}, {"aw/knowledge/lock.md": KNOWLEDGE}, message="tri thức")
    assert implement.implement_12(implement_context(repo, base, requirements=DURABLE, change=CHANGE_ROWS(Knowledge=row))) == []
    assert "cần lưu bền" in said(implement.implement_12(implement_context(repo, base, requirements=DURABLE, change=CHANGE_ROWS())))
    commit_tests(repo, {"t::a": "passed"}, {"aw/knowledge/lock.md": "không có đầu file\n"}, message="hỏng")
    assert "khuôn" in said(implement.implement_12(implement_context(repo, base, requirements=DURABLE, change=CHANGE_ROWS(Knowledge=row))))


def test_12_nothing_marked_nothing_needed(repo: Git) -> None:
    base = commit_tests(repo, {"t::a": "passed"})
    assert implement.implement_12(implement_context(repo, base, change=CHANGE_ROWS())) == []


# --- INV-006 ---------------------------------------------------------------------------------------


def test_inv_006_test_must_be_in_report(repo: Git) -> None:
    base = commit_tests(repo, {"t::a": "passed"})
    commit_tests(repo, {"t::a": "passed", LOCK: "passed"}, {FILE: TESTS}, message="test mới")
    row = [["REQ-1", "test:%s::test_lock" % FILE]]
    assert implement.inv_006(ran(repo, base, change=CHANGE_ROWS(Tests=row))) == []
    assert "REQ-1" in said(implement.inv_006(ran(repo, base, change=CHANGE_ROWS())))
    ghost = [["REQ-1", "test:%s::test_ghost" % FILE]]
    assert implement.inv_006(ran(repo, base, change=CHANGE_ROWS(Tests=ghost))) != []
    commit_tests(repo, {"t::a": "passed", LOCK: "failure"}, message="test hỏng")
    assert implement.inv_006(ran(repo, base, change=CHANGE_ROWS(Tests=row))) != []


def test_inv_006_manual_task_counts(repo: Git) -> None:
    base = commit_tests(repo, {"t::a": "passed"})
    plan = TASK_PLAN.replace("Proof: python -m pytest --junitxml=.aw/junit.xml", "Proof: manual")
    ctx = ran(repo, base, task_plan=plan)
    assert "REQ-1" in said(implement.inv_006(ctx))
    ctx.state.other["tasks"] = {"TSK-1": {"status": "done"}}
    manual = {"by": BY, "checked": "mở trang", "saw": "thấy khoá", "why_no_test": "giao diện"}
    path = ctx.work.path / "evidence" / "task.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"format": 1, "work": ctx.work.name, "tasks": {"TSK-1": {"manual": manual}}}))
    assert implement.inv_006(ctx) == []


# --- INV-009, 010 ----------------------------------------------------------------------------------


def test_inv_009_needs_base_test(repo: Git) -> None:
    base = commit_tests(repo, {LOCK: "passed"}, {FILE: TESTS})
    commit_tests(repo, {LOCK: "passed", "tests.test_new::test_new": "passed"}, {"tests/test_new.py": "def test_new(): pass\n"}, message="mới")
    old = [["REQ-1", "test:%s::test_lock" % FILE]]
    new = [["REQ-1", "test:tests/test_new.py::test_new"]]
    assert implement.inv_009(ran(repo, base, requirements=preserve(), change=CHANGE_ROWS(Tests=old))) == []
    assert "REQ-1" in said(implement.inv_009(ran(repo, base, requirements=preserve(), change=CHANGE_ROWS(Tests=new))))
    assert implement.inv_009(ran(repo, base, change=CHANGE_ROWS())) == []  # a requirement of another kind has nothing to keep


def test_inv_010_rename_allowed_delete_not(repo: Git) -> None:
    base = commit_tests(repo, {LOCK: "passed"}, {FILE: TESTS})
    commit_tests(repo, {"tests.test_login::test_locks": "passed"}, {FILE: "def test_locks():\n    assert True\n"}, message="đổi tên")
    assert "test_lock" in said(implement.inv_010(ran(repo, base, change=CHANGE_ROWS())))
    deleted = [[LOCK, "deleted", "bỏ"]]
    assert implement.inv_010(ran(repo, base, change=CHANGE_ROWS(Modified_tests=deleted))) != []
    renamed = [[LOCK, "renamed test_locks", "đổi tên hàm"]]
    assert implement.inv_010(ran(repo, base, change=CHANGE_ROWS(Modified_tests=renamed))) == []
    ghost = [[LOCK, "renamed test_other", "không có"]]
    assert implement.inv_010(ran(repo, base, change=CHANGE_ROWS(Modified_tests=ghost))) != []


# --- INV-012 ---------------------------------------------------------------------------------------


def test_inv_012_chore_touching_src(repo: Git) -> None:
    base = commit_tests(repo, {"t::a": "passed"}, {"requirements.txt": "requests==1.0\n"})
    commit_tests(repo, {"t::a": "passed"}, {"docs/note.md": "ghi chú\n"}, message="tài liệu")
    assert implement.inv_012(implement_context(repo, base, change=CHANGE_ROWS())) == []
    commit_tests(repo, {"t::a": "passed"}, {"src/pay.py": "x = 1\n"}, message="đụng mã")
    assert "src/pay.py" in said(implement.inv_012(implement_context(repo, base, change=CHANGE_ROWS())))


def test_inv_012_library_version_needs_row(repo: Git) -> None:
    base = commit_tests(repo, {"t::a": "passed"}, {"requirements.txt": "requests==1.0\n"})
    commit_tests(repo, {"t::a": "passed"}, {"requirements.txt": "requests==2.0\n"}, message="nâng")
    assert "requests" in said(implement.inv_012(implement_context(repo, base, change=CHANGE_ROWS())))
    row = [["requests", "==1.0", "==2.0"]]
    assert implement.inv_012(implement_context(repo, base, change=CHANGE_ROWS(Library_versions=row))) == []
    wrong = [["requests", "==1.0", "==9.9"]]
    assert implement.inv_012(implement_context(repo, base, change=CHANGE_ROWS(Library_versions=wrong))) != []


def test_04_edited_file_message_suggests_declaring_by_file(repo: Git) -> None:
    """TSK-4 (D-151 phát hiện 2): thông báo gợi ý khai theo file thay vì đòi từng test."""
    base = commit_tests(repo, {LOCK: "passed"}, {FILE: TESTS})
    commit_tests(repo, {LOCK: "passed"}, {FILE: TESTS + "# thêm\n"}, message="sửa file test")
    said_ = said(implement.implement_04(ran(repo, base, change=CHANGE_ROWS())))
    assert "theo file" in said_


def test_inv_006_message_shows_an_example_from_the_last_report(repo: Git) -> None:
    """TSK-4 (D-151 phát hiện 3): thông báo in ví dụ con trỏ đúng lấy từ báo cáo cuối."""
    base = commit_tests(repo, {"t::a": "passed", LOCK: "failure"})
    commit_tests(repo, {"t::a": "passed", LOCK: "passed"}, {FILE: TESTS}, message="test mới")
    said_ = said(implement.inv_006(ran(repo, base, change=CHANGE_ROWS())))
    assert "REQ-1" in said_
    # ví dụ dựng từ một test `passed` của báo cáo cuối (tên dotted đổi thành đường dẫn)
    candidates = ("test:t.py::a", "test:tests/test_login.py::test_lock")
    assert any(c in said_ for c in candidates)
