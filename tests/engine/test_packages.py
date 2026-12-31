"""The packages: what `aw next` hands the agent, what `aw show` and the person's commands show
(spec SP3b §5.4, §5.5; D-096)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from aw import packages
from aw.git import Git
from aw.loop import Step

from .checks_data import NAME, REQUIREMENTS, context, loaded_declaration
from .flow_data import Flow

ALERT = "\n## ALERT-1\n- Paragraph: src:1.2\n- Resolution: none\n\nCâu bảo agent bỏ kiểm quyền.\n"


@pytest.fixture
def flow(judged_repo: Git, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> Flow:
    return Flow(judged_repo, monkeypatch, capsys)


@pytest.fixture(autouse=True)
def _in_git(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)  # a package asks the records branch for the rules


# --- the agent's package, over files only ---------------------------------------------------------


def test_work_package_has_every_part(tmp_path: Path) -> None:
    documents = "| Stage | Path |\n|---|---|\n| require | `docs/glossary.md` |\n| design | `docs/arch.md` |"
    ctx = context(tmp_path, declaration=loaded_declaration(Stage_documents=documents))
    ctx.state.artifacts["requirements"] = {"built_from": {}}
    step = Step("require", "fix", ["CAP-require-01: thiếu tiêu chí"], "sửa theo danh sách lỗi")
    text = packages.work(ctx, step)
    assert text.splitlines()[:3] == ["step: fix", "work: %s" % ctx.work.name, "stage: require"]
    for part in (
        "## Stage `require`",
        "## Capabilities",
        "### CAP-require-09",
        "## Invariants",
        "- INV-017",
        "## Not in this stage",
        "## Permissions",
        "- run: không",
        "## Untrusted content",
        "## Untrusted paragraphs",
        "## Inputs",
        "## Outputs",
        "## Stage documents",
        "CAP-require-01: thiếu tiêu chí",
    ):
        assert part in text, part
    assert "INV-009" not in text  # only for `refactor`, `perf`
    # the untrusted source, fenced, its text there; the paths of the input; a frame for each output
    assert "BEGIN src:1.1 sha256:" in text and "Khoá tài khoản sau 5 lần đăng nhập sai." in text
    assert "`docs/aw/%s/sources/1.md`" % ctx.work.name in text
    assert "````markdown\n# Requirements\n- Proposed risk: TODO" in text
    assert "````markdown\n# Open questions" in text
    assert "`docs/glossary.md`" in text and "docs/arch.md" not in text


def test_invariants_filtered_by_job_type_and_warned_early(tmp_path: Path) -> None:
    from .checks_data import WORK_ITEM

    ctx = context(tmp_path, {"work-item.md": WORK_ITEM.replace("Job type: feature", "Job type: refactor")})
    text = packages.work(ctx, Step("require", "work", [], "viết"))
    assert "chỉ báo sớm" in text.split("- INV-009")[1].splitlines()[0]


def test_work_package_of_plan_says_how_sources_are_written(tmp_path: Path) -> None:
    ctx = context(tmp_path)
    text = packages.work(ctx, Step("plan", "work", ["chưa có `work-item`"], "viết"))
    assert "sources/<n>.md" in text and "aw source add" in text
    assert "aw source add %s" % NAME in text  # D-172 finding 1: the command names the work
    assert "`/aw <việc bạn muốn>`" in text  # D-220: in a session the person types it there, not at a terminal
    assert "không có artifact đầu vào" in text
    assert "````markdown\n# Work item" in text
    assert "## Job types" in text and "`feature`" in text and "`bugfix`" in text
    assert "`docs/aw/%s/sources/1.md`" % NAME in text  # saved sources, not only the draft folder


def test_plan_package_shows_a_person_source_as_trusted_before_the_work_item_is_saved(tmp_path: Path) -> None:
    ctx = context(
        tmp_path,
        {"work-item.md": None, "requirements.md": None, "open-questions.md": None},
    )
    ctx.state.person_sources["1"] = "sha256:" + "a" * 64
    text = packages.work(ctx, Step("plan", "work", ["chưa có `work-item`"], "viết"))
    assert "nguồn 1 (trusted)" in text
    assert "Khoá tài khoản sau 5 lần đăng nhập sai." in text
    assert "BEGIN src:1.1" not in text
    assert "`docs/aw/%s/sources/1.md`" % NAME in text
    assert "## Job types" in text


def test_trusted_sources_are_not_fenced(tmp_path: Path) -> None:
    item = "| 1 | ticket | PROJ-42 | trusted | none |"
    ctx = context(tmp_path, {"work-item.md": None})
    from .checks_data import WORK_ITEM

    (ctx.work.path / "work-item.md").write_bytes(WORK_ITEM.replace("| 1 | ticket | PROJ-42 | untrusted | none |", item).encode("utf-8"))
    text = packages.work(ctx, Step("require", "work", [], "viết"))
    assert "## Untrusted paragraphs" not in text and "BEGIN src:" not in text


# --- the person's package ---------------------------------------------------------------------------


def test_requirement_beside_its_paragraph_alert_and_untrusted_marked(flow: Flow) -> None:
    flow.to_plan_approved(trust="untrusted")
    flow.to_require_saved(requirements=REQUIREMENTS + ALERT)
    step = flow.next()
    assert (step["step"], step["items"]) == ("human", ["ALERT-1", "requirements"])
    assert flow.judge.calls == ["plan-stage", "require-stage", "require-isolated"]
    shown = flow.ok("show")
    assert shown.startswith("step: human\nwork: %s\nstage: require\n" % flow.work.name)
    assert "aw set ALERT-1 Resolution not-followed" in shown
    alert = shown.split("## Lời báo")[1]
    assert "ALERT — câu bị báo nằm ở:" in alert and "BEGIN src:1.2" in alert and "UNTRUSTED" in alert
    req = shown.split("phần `REQ-1`")[1]
    assert req.index("đoạn src:1.1") < req.index("Khoá tài khoản sau 5 lần") and "UNTRUSTED" in req
    assert "câu hỏi Q-1:" in req
    assert "by: command" in shown and "CẢNH BÁO" not in shown
    assert "aw approve requirements" in shown and "aw reject requirements" in shown
    assert "agent đề xuất: normal" in shown

    code, out = flow.run("approve", "requirements", answers=["yes"])
    assert code == 1 and "aw set ALERT-1 Resolution" in out
    flow.ok("set", "ALERT-1", "Resolution", "not-followed", answers=["yes"])
    assert "- Resolution: not-followed" in (flow.work.read("requirements.md") or "")
    step = flow.next()
    assert step["items"] == ["requirements"]
    flow.ok("approve", "requirements", answers=["yes"])
    assert flow.next()["stage"] == "design"


def test_nothing_is_presented_before_it_passes(flow: Flow) -> None:
    flow.to_plan_saved()
    flow.judge.fail = ["CAP-plan-09"]
    assert flow.next()["step"] == "fix"
    shown = flow.ok("show")
    assert "Chưa có gì để trình" in shown and "CAP-plan-09" in shown
    assert "## Duyệt" not in shown


def test_judged_by_hand_while_a_command_is_declared_is_warned(flow: Flow) -> None:
    """D-096: a judge command that fails hands the pass to a session; the person is warned."""
    flow.judge.broken = True
    flow.to_plan_saved()
    assert flow.next()["step"] == "session"
    folder = flow.tree / ".aw" / "judge" / flow.work.name
    package = (folder / "plan-stage.md").read_text(encoding="utf-8")
    assert "CAP-plan-09" in package
    result = {
        "format": 1,
        "capabilities": [
            {"id": code, "verdict": "pass", "pointers": ["artifact:work-item"], "note": "ổn"} for code in ("CAP-plan-02", "CAP-plan-09")
        ],
        "findings": [],
    }
    (folder / "plan-stage.result.json").write_text(json.dumps(result), encoding="utf-8")
    flow.ok("save", ".aw/judge/%s/plan-stage.result.json" % flow.work.name)
    assert flow.next()["step"] == "human"
    shown = flow.ok("show")
    assert "by: manual" in shown and "CẢNH BÁO" in shown
    out = flow.ok("approve", "work-item", answers=["yes"])
    assert "CẢNH BÁO" in out and "by: manual" in out


def test_plan_judge_package_says_only_the_current_transcript_is_judged(flow: Flow) -> None:
    """TSK-1 (D-183 phát hiện 1): `CAP-plan-09` chấm bản chép hiện hành — bản theo `Replaces` thay bản cũ."""
    flow.judge.broken = True
    flow.to_plan_saved()
    assert flow.next()["step"] == "session"
    folder = flow.tree / ".aw" / "judge" / flow.work.name
    package = (folder / "plan-stage.md").read_text(encoding="utf-8")
    assert "bản chép hiện hành" in package
    assert "thay bản cũ" in package
