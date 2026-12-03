"""Exceptions `EXC-n` (spec SP4b2 §5.6): asked by the agent, confirmed or rejected by a person, tied to the
content they are about."""

from __future__ import annotations

import json
from typing import Any, Dict

import pytest

from aw import commands, exceptions, pointers
from aw.checks import implement

from .flow_data import Flow
from .checks_data import CHANGE_ROWS
from .implement_data import PLAN, TOKEN, at_implement, built_flow, settle_later_codes  # noqa: F401

LEAK = 'TOKEN = "%s"\nOTHER = "%s"\n' % (TOKEN, TOKEN)
ITEM = "secret:src/app/leak.py#L1:github"


def write(flow: Flow, rel: str, text: str) -> None:
    path = flow.git.root.joinpath(*rel.split("/"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def scanned(flow: Flow) -> Flow:
    """Both tasks done (the first leaks a token) and the machine's last run made."""
    for rel, text in (("src/app/leak.py", LEAK), ("src/lib/b.py", "b = 1\n")):
        flow.ok("task", "start")
        write(flow, rel, text)
        flow.ok("task", "done")
    flow.next()
    return flow


def ctx_of(flow: Flow) -> Any:
    return commands.build(flow.work)


def security(flow: Flow) -> Dict[str, Any]:
    found: Dict[str, Any] = json.loads(flow.work.read("evidence/security.json") or "{}")
    return found


def test_add_only_blocking_item(at_implement: Flow) -> None:
    scanned(at_implement)
    code, out = at_implement.run("exception", "add", "secret:src/none.py#L1:github", "vì sao")
    assert code == 1 and "không phải mục đang chặn" in out
    said = at_implement.ok("exception", "add", "group:sast", "chưa có bộ quét, người biết")
    assert "EXC-1" in said
    saved = security(at_implement)["exceptions"]
    assert saved[0]["id"] == "EXC-1" and saved[0]["item"] == "group:sast" and saved[0]["reason"].startswith("chưa")
    code, out = at_implement.run("exception", "add", "group:sast", "lại")
    assert code == 1 and "đã có ngoại lệ" in out
    code, out = at_implement.run("exception", "add", "group:sca", TOKEN)
    assert code == 1 and TOKEN not in out


def test_confirm_then_line_change_loses_mark(at_implement: Flow) -> None:
    scanned(at_implement)
    at_implement.ok("exception", "add", ITEM, "token thử, đã thu hồi")
    ctx = ctx_of(at_implement)
    key = exceptions.blocking(ctx)[ITEM]
    assert exceptions.in_force(ctx, ITEM, key) is None and exceptions.pending(ctx) == ["EXC-1"]
    at_implement.ok("confirm", "EXC-1", answers=["yes"])
    ctx = ctx_of(at_implement)
    assert exceptions.in_force(ctx, ITEM, key) == "EXC-1" and exceptions.pending(ctx) == []
    assert exceptions.in_force(ctx, ITEM, key.replace("sha256:", "sha256:0")) is None  # the line is not the same line


def test_exception_not_for_group_of_items(at_implement: Flow) -> None:
    scanned(at_implement)
    at_implement.ok("exception", "add", ITEM, "chỉ dòng này")
    at_implement.ok("confirm", "EXC-1", answers=["yes"])
    ctx = ctx_of(at_implement)
    now = exceptions.blocking(ctx)
    second = "secret:src/app/leak.py#L2:github"
    assert second in now and not implement.excused(ctx, second, now[second])
    assert implement.excused(ctx, ITEM, now[ITEM])


def test_confirm_never_prints_secret(at_implement: Flow) -> None:
    scanned(at_implement)
    at_implement.ok("exception", "add", ITEM, "token thử")
    out = at_implement.ok("confirm", "EXC-1", answers=["yes"])
    assert TOKEN not in out and "(dòng có secret, không in)" in out and "token thử" in out


def test_confirm_needs_a_person(at_implement: Flow) -> None:
    scanned(at_implement)
    at_implement.ok("exception", "add", "group:sast", "chưa có")
    code, out = at_implement.run("confirm", "EXC-1", answers=["no"])
    assert code == 1 and exceptions.pending(ctx_of(at_implement)) == ["EXC-1"]
    assert at_implement.run("confirm", "EXC-9", answers=["yes"])[0] == 1


def test_reject_returns_fix_step(
    judged_template: Any, tmp_path: Any, monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    settle_later_codes(monkeypatch)
    flow = built_flow(judged_template, tmp_path, monkeypatch, capsys, PLAN, scans_off=True)
    for rel, text in (("src/app/leak.py", 'TOKEN = "%s"\n' % TOKEN), ("src/lib/b.py", "b = 1\n")):
        flow.ok("task", "start")
        write(flow, rel, text)
        flow.ok("task", "done")
    flow.next()
    flow.draft("change.md", CHANGE_ROWS(Tests=[["REQ-1", "test:status.txt::a"]]))
    flow.ok("save", "change.md")
    assert flow.next()["step"] == "fix"
    for item in (ITEM, "secret:src/app/leak.py#L1:assignment"):
        flow.ok("exception", "add", item, "thử")
    assert flow.next()["step"] == "human"
    flow.ok("reject", "EXC-1", "lý", "do", answers=["yes"])
    found = flow.next()
    assert found["step"] == "fix"  # the item is held against the change again, whatever else still waits and any("src/app/leak.py" in i for i in found["items"])
    assert "EXC-3" in flow.ok("exception", "add", ITEM, "lý do tốt hơn")
    assert flow.next()["step"] == "human"  # both items have an exception that waits for a person


def test_pointer_exc_resolves(at_implement: Flow) -> None:
    scanned(at_implement)
    assert "không có trong kết quả quét" in str(pointers.resolve("EXC-1", ctx_of(at_implement)))
    at_implement.ok("exception", "add", "group:sast", "chưa có")
    assert pointers.resolve("EXC-1", ctx_of(at_implement)) is None


def test_new_dependency_without_decision_waits_for_a_person(
    judged_template: Any, tmp_path: Any, monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    settle_later_codes(monkeypatch)
    flow = built_flow(judged_template, tmp_path, monkeypatch, capsys, PLAN, scans_off=True)
    for rel, text in (("src/app/a.py", "a = 1\n"), ("requirements.txt", "requests==2.0\n")):
        flow.ok("task", "start")
        write(flow, rel, text)
        if rel == "requirements.txt":
            flow.draft("change.md", CHANGE_ROWS(Outside_plan=[[rel, "TSK-2", "khai phụ thuộc"]]))
            flow.ok("save", "change.md")
        flow.ok("task", "done")
    flow.next()
    flow.draft("change.md", CHANGE_ROWS(Outside_plan=[["requirements.txt", "TSK-2", "khai phụ thuộc"]], New_dependencies=[["requests", "==2.0", "cần gọi HTTP"]], Tests=[["REQ-1", "test:status.txt::a"]]))
    flow.ok("save", "change.md")
    found = flow.next()
    assert found["step"] == "human" and "aw confirm dep:requests" in " ".join(found["items"])
    assert "dep:requests" in flow.ok("show")
    flow.ok("reject", "dep:requests", "không", "dùng", answers=["yes"])
    assert flow.next()["step"] == "fix"
    flow.draft("change.md", CHANGE_ROWS(Outside_plan=[["requirements.txt", "TSK-2", "khai phụ thuộc"]], New_dependencies=[["requests", "==2.0", "thay thế bằng lý do rõ hơn"]], Tests=[["REQ-1", "test:status.txt::a"]]))
    flow.ok("save", "change.md")
    assert flow.next()["step"] == "human"
    flow.ok("confirm", "dep:requests", answers=["yes"])
    assert flow.run("confirm", "dep:nope", answers=["yes"])[0] == 1
    final = flow.run("next")
    assert final[0] == 1 and "verify chưa làm, thuộc lát SP4c1" in final[1], final
