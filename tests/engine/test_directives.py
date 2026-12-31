"""`DIR-n`: what the person says about a work once its scope is approved (SP10b Task 1, spec SP10 §5.4)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, List, Sequence

import pytest

from aw import approvals, commands, directives
from aw.checks import Context
from aw.checks.require import require_01
from aw.console import Refused
from aw.formats.read import Item
from aw.pointers import resolve
from aw.store import save_record, save_state

from .checks_data import BY, DESIGN, REQUIREMENTS, TASK_PLAN, context
from .flow_data import Flow
from .implement_data import at_implement  # noqa: F401

SAID = "bỏ khoá theo IP, chỉ khoá theo tài khoản"
TOKEN = "ghp_" + "a1B2c3D4e5" * 4


def item(flow: Flow, ident: str = "DIR-1") -> Item:
    found = next((i for i in directives.items(commands.build(flow.work)) if i.id == ident), None)
    assert found is not None
    return found


def status(flow: Flow, ident: str = "DIR-1") -> str:
    ctx = commands.build(flow.work)
    return directives.status(ctx, next(i for i in directives.items(ctx) if i.id == ident))


def finish(flow: Flow, *tids: str) -> None:
    def change(state: Any) -> None:
        for tid in tids:
            state.other.setdefault("tasks", {})[tid] = {"status": "done"}

    assert save_state(flow.work, change, "test: task xong").ok


def word(flow: Flow, kind: str, ident: str = "DIR-1") -> None:
    """The person agrees to (`confirm`), or refuses (`reject`), what `ident` would do."""
    doc = commands.build(flow.work).parsed(directives.FILE).doc
    assert doc is not None
    assert save_record(flow.work, approvals.record(kind, ident, doc.parts[ident], BY), "test: lời người").ok


def test_the_words_are_kept_letter_for_letter(at_implement: Flow) -> None:
    said = "bỏ khoá theo IP,\n\n- chỉ khoá theo *tài khoản*\n> như bản cũ"
    assert directives.add(at_implement.work, said) == 1
    assert directives.words(item(at_implement)) == said
    fields = item(at_implement).fields
    assert (fields["Meaning"], fields["On"], fields["Against"], fields["From"]) == ("unknown", "none", "none", "none")
    assert approvals.moment(fields["At"]) is not None
    assert directives.add(at_implement.work, "thêm một câu") == 2
    assert [i.id for i in directives.items(commands.build(at_implement.work))] == ["DIR-1", "DIR-2"]
    assert at_implement.git.run("status", "--porcelain", "-uno") == ""  # committed, in one go


def test_personal_data_in_the_words_is_masked(at_implement: Flow) -> None:
    directives.add(at_implement.work, "báo cho {{pii: Nguyễn Văn A}} khi bị khoá")
    assert "Nguyễn" not in directives.words(item(at_implement)) and "[redacted: pii]" in directives.words(item(at_implement))


def test_words_that_look_like_a_secret_are_not_kept(at_implement: Flow) -> None:
    before = at_implement.git.head("HEAD")
    with pytest.raises(Refused) as caught:
        directives.add(at_implement.work, "dùng khoá này\n%s" % TOKEN)
    assert TOKEN not in str(caught.value) and "secret" in str(caught.value)
    assert at_implement.git.head("HEAD") == before and at_implement.work.read(directives.FILE) is None


@pytest.mark.parametrize("said", ["", " \n\t\n"])
def test_empty_words_are_refused(at_implement: Flow, said: str) -> None:
    with pytest.raises(Refused, match="rỗng"):
        directives.add(at_implement.work, said)


def test_the_agent_cannot_save_the_file(at_implement: Flow) -> None:
    directives.add(at_implement.work, SAID)
    directives.classify(at_implement.work, "DIR-1", "question", [], "")  # unread words would stop every save
    saved = at_implement.work.read(directives.FILE) or ""
    for text in (saved.replace("chỉ khoá", "không khoá"), saved.replace("Meaning: question", "Meaning: source"), "# Directives\n"):
        at_implement.draft(directives.FILE, text)
        code, out = at_implement.run("save", directives.FILE)
        assert code == 1 and "`aw directive`" in out
    assert at_implement.work.read(directives.FILE) == saved


def test_the_file_is_not_offered_among_those_that_can_be_saved(at_implement: Flow) -> None:
    at_implement.draft("la.md", "x\n")
    assert directives.FILE not in at_implement.run("save", "la.md")[1]


def test_words_changed_by_hand_no_longer_resolve(at_implement: Flow) -> None:
    directives.add(at_implement.work, SAID)
    assert resolve("DIR-1", commands.build(at_implement.work)) is None
    path = at_implement.work.path / directives.FILE
    path.write_text(path.read_text(encoding="utf-8").replace("chỉ khoá", "không khoá"), encoding="utf-8")
    assert "đã bị sửa" in (resolve("DIR-1", commands.build(at_implement.work)) or "")
    for change in (lambda: directives.add(at_implement.work, "thêm một câu"), lambda: directives.classify(at_implement.work, "DIR-1", "question", [], "")):
        with pytest.raises(Refused, match="git checkout HEAD"):
            change()
    assert "không có mục `DIR-2`" in (resolve("DIR-2", commands.build(at_implement.work)) or "")


@pytest.mark.parametrize("old, new", [("On: REQ-1", "On: FOO-1"), ("On: REQ-1", "On: REQ-1, FOO"), ("Against: requirements@", "Against: foo@")])
def test_an_item_changed_by_hand_never_breaks_the_loop(at_implement: Flow, old: str, new: str) -> None:
    directives.add(at_implement.work, SAID)
    directives.classify(at_implement.work, "DIR-1", "change", ["REQ-1"], "")
    finish(at_implement, "TSK-1")
    path = at_implement.work.path / directives.FILE
    path.write_text(path.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")
    assert new in path.read_text(encoding="utf-8")
    code, out = at_implement.run("next")
    assert code == 0, out
    at_implement.git.run("commit", "-qam", "sửa tay")
    code, out = at_implement.run("next")
    assert code == 0, out


def test_changed_by_hand_it_says_how_to_put_it_back(at_implement: Flow) -> None:
    directives.add(at_implement.work, SAID)
    directives.classify(at_implement.work, "DIR-1", "question", [], "")
    path = at_implement.work.path / directives.FILE
    path.write_text(path.read_text(encoding="utf-8").replace("IP", "ip"), encoding="utf-8")
    out = at_implement.ok("next")
    assert "git checkout HEAD -- " in out and "lưu nó bằng `aw save`" not in out, out


def test_a_requirement_may_point_at_a_directive(at_implement: Flow) -> None:
    directives.add(at_implement.work, SAID)
    path = at_implement.work.path / "requirements.md"
    for sources, wanted in (("src:1.1, DIR-1", []), ("DIR-1", []), ("DIR-2", ["không giải được"])):
        path.write_text(REQUIREMENTS.replace("Sources: src:1.1, Q-1", "Sources: " + sources), encoding="utf-8")
        found = [str(f) for f in require_01(commands.build(at_implement.work))]
        assert len(found) == len(wanted) and all(w in f for w, f in zip(wanted, found)), found


# two needs, a decision for each, and tasks that reach them each in a way of its own
TWO = REQUIREMENTS.replace("## Out of scope", "## REQ-2 — Mở khoá\n- Sources: src:1.1\n- Durable: no\n\nTự mở.\n\n### Criteria\n- mở sau 15 phút\n\n## Out of scope")
SECOND = DESIGN.split("## DEC-1", 1)[1].split("## DES-1", 1)[0].replace("Serves: REQ-1", "Serves: REQ-2")
DECIDED = DESIGN.replace("## DES-1", "## DEC-2" + SECOND + "## DES-2 — Mở khoá\n- Serves: REQ-2\n\nTự mở.\n\n## DES-1")


def plan(*links: str) -> str:
    body = TASK_PLAN.split("## TSK-1", 1)[1]
    parts = [body.replace("- Serves: REQ-1\n- Based on: DEC-1", link) for link in links]
    return "# Task plan\n" + "".join("\n## TSK-%d%s" % (n, part) for n, part in enumerate(parts, start=1))


def costed(tmp_path: Path, done: Sequence[str]) -> Context:
    files = {"requirements.md": TWO, "design.md": DECIDED, "task-plan.md": plan("- Serves: REQ-1", "- Based on: DEC-1", "- Based on: DEC-2", "- Serves: REQ-2")}
    ctx = context(tmp_path, dict(files))
    ctx.state.other["tasks"] = {t: {"status": "done"} for t in done}
    ctx.records = [approvals.record("approve", a, ctx.work.version(a) or "", BY) for a in ("work-item", "requirements", "design")]
    return ctx


ALL = ("TSK-1", "TSK-2", "TSK-3", "TSK-4")


@pytest.mark.parametrize(
    "on, done, tasks",
    [
        (["REQ-1"], ALL, ["TSK-1", "TSK-2"]),  # `Serves`, and `Based on` a decision for it
        (["REQ-2"], ALL, ["TSK-3", "TSK-4"]),
        (["REQ-1"], ("TSK-2",), ["TSK-2"]),
        (["REQ-1"], ("TSK-3", "TSK-4"), []),
        (["DEC-2"], ALL, ["TSK-3"]),
        (["DES-2"], ALL, ["TSK-4"]),  # a part of the design is built by the tasks of the need it serves
        (["TSK-1"], ALL, ["TSK-1"]),
        (["requirements"], ALL, list(ALL)),
        (["task-plan"], ("TSK-4",), ["TSK-4"]),
    ],
)
def test_the_cost_names_finished_tasks_only(tmp_path: Path, on: List[str], done: Sequence[str], tasks: List[str]) -> None:
    assert directives.cost(costed(tmp_path, done), on).tasks == tasks


@pytest.mark.parametrize(
    "on, marks",
    [(["work-item"], ["work-item", "requirements", "design"]), (["REQ-1", "TSK-1"], ["requirements", "design"]), (["DEC-1"], ["design"]), (["TSK-1"], [])],
)
def test_the_cost_names_the_approvals_from_the_first_stage_on(tmp_path: Path, on: List[str], marks: List[str]) -> None:
    ctx = costed(tmp_path, ())
    assert directives.cost(ctx, on).marks == marks
    ctx.records = ctx.records[:2]  # the design is not approved: nothing to lose there
    assert directives.cost(ctx, on).marks == [m for m in marks if m != "design"]


def edit(flow: Flow, old: str, new: str) -> None:
    flow.draft("requirements.md", (flow.work.read("requirements.md") or "").replace(old, new))
    flow.ok("save", "requirements.md")


def test_status_is_worked_out_again(at_implement: Flow) -> None:
    work = at_implement.work
    directives.add(work, SAID)
    assert status(at_implement) == "new"
    directives.classify(work, "DIR-1", "change", ["REQ-1"], "")
    assert status(at_implement) == "doing"
    fields = item(at_implement).fields
    assert fields["On"] == "REQ-1" and fields["Against"] == "requirements@%s" % work.version("requirements")
    assert at_implement.git.head(fields["From"]) == fields["From"]
    before = work.read(directives.FILE)
    finish(at_implement, "TSK-1")
    assert status(at_implement) == "ask"
    word(at_implement, "confirm")
    assert status(at_implement) == "doing"
    word(at_implement, "reject")
    assert status(at_implement) == "done"
    word(at_implement, "confirm")
    edit(at_implement, "liên tiếp", "liền nhau")
    assert status(at_implement) == "done"
    assert work.read(directives.FILE) == before  # nothing of this was written anywhere
    assert directives.opened(commands.build(work)) is None


def test_a_change_on_two_artifacts_waits_for_both(at_implement: Flow) -> None:
    directives.add(at_implement.work, SAID)
    directives.classify(at_implement.work, "DIR-1", "change", ["REQ-1", "DEC-1", "REQ-1"], "")
    assert item(at_implement).fields["On"] == "REQ-1, DEC-1"
    edit(at_implement, "liên tiếp", "liền nhau")
    assert status(at_implement) == "doing"
    ctx = commands.build(at_implement.work)
    assert [directives.left(ctx, item(at_implement), a) for a in ("requirements", "design")] == [False, True]


@pytest.mark.parametrize("meaning, wanted", [("question", "done"), ("source", "done"), ("pause", "done"), ("new-work", "done"), ("cancel", "ask")])
def test_the_other_meanings(at_implement: Flow, meaning: str, wanted: str) -> None:
    directives.add(at_implement.work, SAID)
    directives.classify(at_implement.work, "DIR-1", meaning, [], "")
    assert status(at_implement) == wanted
    if meaning == "cancel":
        word(at_implement, "confirm")
        assert status(at_implement) == "done"


def test_the_oldest_comes_first(at_implement: Flow) -> None:
    for said in (SAID, "thôi giữ lại khoá theo IP"):
        directives.add(at_implement.work, said)
    opened = directives.opened(commands.build(at_implement.work))
    assert opened is not None and opened.id == "DIR-1"
    directives.classify(at_implement.work, "DIR-1", "question", [], "")
    opened = directives.opened(commands.build(at_implement.work))
    assert opened is not None and opened.id == "DIR-2"


@pytest.mark.parametrize(
    "meaning, on, but, why",
    [
        ("change", ["REQ-9"], "", "không có mục `REQ-9`"),
        ("change", ["FIND-1"], "", "REQ-n"),
        ("change", ["Q-1"], "", "REQ-n"),
        ("change", ["delivery"], "", "REQ-n"),
        ("change", [], "", "--on"),
        ("change", ["none"], "", "REQ-n"),
        ("question", ["REQ-1"], "", "--on"),
        ("unknown", [], "", "loại"),
        ("đổi", [], "", "loại"),
        ("change", ["REQ-1"], "x" * 201, "200"),
        ("change", ["REQ-1"], "một\nhai", "một dòng"),
        ("change", ["REQ-1"], TOKEN, "secret"),
        ("question", [], "tôi nghĩ khác", "--but"),
    ],
)
def test_an_item_that_is_not_there_is_refused(at_implement: Flow, meaning: str, on: List[str], but: str, why: str) -> None:
    directives.add(at_implement.work, SAID)
    before = at_implement.work.read(directives.FILE)
    with pytest.raises(Refused) as caught:
        directives.classify(at_implement.work, "DIR-1", meaning, on, but)
    assert why in str(caught.value) and TOKEN not in str(caught.value)
    assert at_implement.work.read(directives.FILE) == before


def test_what_was_said_once_is_not_read_twice_by_the_agent(at_implement: Flow) -> None:
    directives.add(at_implement.work, SAID)
    with pytest.raises(Refused, match="không có `DIR-7`"):
        directives.classify(at_implement.work, "DIR-7", "question", [], "")
    directives.classify(at_implement.work, "DIR-1", "question", [], "")
    with pytest.raises(Refused, match="đã xếp loại"):
        directives.classify(at_implement.work, "DIR-1", "change", ["REQ-1"], "")


def test_without_the_file_nothing_is_open(tmp_path: Path) -> None:
    ctx = context(tmp_path)
    assert directives.items(ctx) == [] and directives.opened(ctx) is None
