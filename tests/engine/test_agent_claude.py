"""`tools/agent/claude.py` (spec SP5b): the three commands of a declaration that make Claude Code the judge and the
reviewer, run as the engine runs them, against a `claude` that answers as the test tells it to."""

from __future__ import annotations

import importlib.util
import json
import re
import stat
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

import pytest

from aw import judge, reviewer

REPO = Path(__file__).resolve().parents[2]
WRAPPER = REPO / "tools" / "agent" / "claude.py"
CAPABILITY = "CAP-operate-02"
PACKAGE = "# Judge package\n- Format: 1\n- Stage: operate\n- Pass: stage\n\n## Result\n\n…\n"
GOOD: Dict[str, Any] = {"format": 1, "capabilities": [{"id": CAPABILITY, "verdict": "pass", "pointers": ["code:sample.py#L1-L2"], "note": "đúng"}], "findings": []}
REVIEW: Dict[str, Any] = {**GOOD, "report": "# Review 1\n\n- Merge verdict: merge\n"}
_ERROR = json.dumps({"type": "result", "subtype": "success", "is_error": True, "result": "hết giờ ở phía Claude Code"})

# stands in for `claude`: keeps what it was asked (argv, stdin, the CLAUDE* variables it sees) in `calls.log`, and
# answers as `answer-<n>.json` of its folder says (`n` the call; a file that is missing reads as `good`): `hang`,
# `exit`, `good`, or anything else, which it prints as it is
FAKE = """#!%(python)s
import json, os, sys, time
folder = os.environ["FAKE_CLAUDE_HOME"]
log = os.path.join(folder, "calls.log")
n = sum(1 for _ in open(log, encoding="utf-8")) + 1 if os.path.exists(log) else 1
data = sys.stdin.read()
seen = {k: v for k, v in os.environ.items() if k.startswith("CLAUDE")}
with open(log, "a", encoding="utf-8") as f:
    f.write(json.dumps({"argv": sys.argv[1:], "stdin": data, "env": seen}) + "\\n")
path = os.path.join(folder, "answer-%%d.json" %% n)
if not os.path.exists(path):
    path = os.path.join(folder, "answer.json")
mode = open(path, encoding="utf-8").read() if os.path.exists(path) else "good"
if mode == "hang":
    time.sleep(30)
elif mode == "exit":
    sys.stderr.write("claude gia vo")
    sys.exit(3)
elif mode == "good":
    good = %(good)r if "l\u1ec7nh `Judge isolated`" in data else %(read)r
    if "l\u1ec7nh `Review`" in data:
        good = %(review)r
    sys.stdout.write(json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": json.dumps(good)}))
else:
    sys.stdout.write(mode)
"""


class Fake:
    def __init__(self, home: Path) -> None:
        self.home = home

    def answer(self, call: int, text: str) -> None:
        (self.home / ("answer-%d.json" % call)).write_text(text, encoding="utf-8")

    def calls(self) -> List[Dict[str, Any]]:
        log = self.home / "calls.log"
        return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()] if log.exists() else []

    def argvs(self) -> List[List[str]]:
        return [call["argv"] for call in self.calls()]


def envelope(result: Any, is_error: bool = False) -> str:
    return json.dumps({"type": "result", "subtype": "success", "is_error": is_error, "result": json.dumps(result)})


def run(mode: str, cwd: Path, package: bytes = PACKAGE.encode("utf-8")) -> "subprocess.CompletedProcess[bytes]":
    return subprocess.run([sys.executable, str(WRAPPER), mode], input=package, capture_output=True, cwd=str(cwd), timeout=90)


def _value(argv: List[str], flag: str) -> str:
    return argv[argv.index(flag) + 1]


def _values(argv: List[str], flag: str) -> List[str]:
    found: List[str] = []
    for got in argv[argv.index(flag) + 1 :]:
        if got.startswith("--"):
            break
        found.append(got)
    return found


def _module() -> Any:
    spec = importlib.util.spec_from_file_location("aw_tools_agent_claude", WRAPPER)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # `dataclass` looks the class up here to read its annotations
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def fake(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Fake:
    home = tmp_path / "fake"
    home.mkdir()
    program = tmp_path / "claude"
    plain = {**GOOD, "capabilities": [{**cap, "pointers": ["src:1.1"]} for cap in GOOD["capabilities"]]}  # isolated: a paragraph of the package
    text = FAKE % {"python": sys.executable, "good": plain, "read": GOOD, "review": REVIEW}
    program.write_text(text, encoding="utf-8")
    program.chmod(program.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("AW_CLAUDE", str(program))
    monkeypatch.setenv("FAKE_CLAUDE_HOME", str(home))
    return Fake(home)


def test_the_judge_command_gives_the_engine_the_one_block_it_reads(fake: Fake, tmp_path: Path) -> None:
    out, why = judge.execute([sys.executable, str(WRAPPER), "judge"], tmp_path, PACKAGE.encode("utf-8"), 90)
    assert out is not None, why
    found = judge.parse_result(out, judge.Pass("operate", judge.STAGE, (CAPABILITY,), ()))
    assert found is not None and found["capabilities"][0]["pointers"] == ["code:sample.py#L1-L2"], out


def test_the_review_command_gives_the_engine_the_object_with_the_report(fake: Fake, tmp_path: Path) -> None:
    out, why = judge.execute([sys.executable, str(WRAPPER), "review"], tmp_path, PACKAGE.encode("utf-8"), 90)
    assert out is not None, why
    found = reviewer._answer(out)
    assert found is not None and found["report"] == REVIEW["report"], out


# a review package with its frame (D-199): what the engine refuses in a report is said by the wrapper first
FRAME_PACKAGE = """# Review package
- Work: x

## Frame

Điền vào khung này; phần `By: machine` và bảng chỉ máy ghi giữ nguyên.

BEGIN frame sha256:0
```
# Review 1

- Change version: sha256:1
- Base: 2
- Merge verdict: do-not-merge
## FIND-1 — có sẵn
- Level: should-fix
- Location: a.py
- Requirement: none
- By: machine
- Items: none
- Choice: none

Phát hiện quét có sẵn.

## Verdicts

| Requirement | Verdict | Pointers | Questions | Kept from |
|---|---|---|---|---|
| REQ-1 | pending | none | none | none |

## Machine results

| Kind | Result | Detail |
|---|---|---|
| e2e-1 | passed | 12 test |
```
END frame sha256:0
"""
FRAME = FRAME_PACKAGE.split("```\n", 1)[1].split("\n```\nEND frame", 1)[0] + "\n"
KEPT = (
    FRAME.replace("Merge verdict: do-not-merge", "Merge verdict: merge")
    .replace("| REQ-1 | pending | none | none | none |", "| REQ-1 | met | code:a.py#L1-L1 | none | none |")
    .replace(
        "## Verdicts",
        "## FIND-2 — của agent rà\n- Level: should-fix\n- Location: a.py\n- Requirement: REQ-1\n- By: agent\n"
        "- Items: none\n- Choice: none\n\nNên sửa.\n\n## Verdicts",
    )
)


def _review(fake: Fake, tmp_path: Path, *answers: str) -> "subprocess.CompletedProcess[bytes]":
    for call, answer in enumerate(answers, 1):
        fake.answer(call, answer)
    return subprocess.run(
        [sys.executable, str(WRAPPER), "review"], input=FRAME_PACKAGE.encode("utf-8"), capture_output=True, cwd=str(tmp_path), timeout=90
    )


def _kept(report: str) -> str:
    return envelope({**GOOD, "report": report})


def test_a_review_that_keeps_the_frame_is_taken_at_once(fake: Fake, tmp_path: Path) -> None:
    out = _review(fake, tmp_path, _kept(KEPT))
    assert out.returncode == 0, out.stderr.decode("utf-8")
    found = reviewer._answer(out.stdout)
    assert found is not None and found["report"] == KEPT
    assert len(fake.calls()) == 1
    assert "chính khung ở `## Frame`" in fake.calls()[0]["stdin"]  # the note tells the model what `report` is


def test_a_review_in_a_shape_of_its_own_is_asked_for_again_with_the_reason(fake: Fake, tmp_path: Path) -> None:
    out = _review(fake, tmp_path, _kept(REVIEW["report"]), _kept(KEPT))
    assert out.returncode == 0, out.stderr.decode("utf-8")
    calls = fake.calls()
    assert len(calls) == 2 and "LẦN TRƯỚC RA KẾT QUẢ KHÔNG DÙNG ĐƯỢC" in calls[1]["stdin"]
    assert "các dòng ở đầu báo cáo phải đúng các dòng của khung" in calls[1]["stdin"]
    assert "`- Change version:`" in calls[1]["stdin"] and "`- Base:`" in calls[1]["stdin"]


def test_a_review_that_adds_a_part_twice_is_refused(fake: Fake, tmp_path: Path) -> None:
    stray = KEPT + "\n## Ghi chú rà\n\nghi chú của mô hình\n"
    out = _review(fake, tmp_path, _kept(stray), _kept(stray))
    assert out.returncode == 1 and out.stdout == b""
    assert "phần lạ `## Ghi chú rà`" in out.stderr.decode("utf-8")


@pytest.mark.parametrize(
    ("report", "said"),
    [
        ("# Báo cáo rà\n\n" + KEPT, "tiêu đề của khung"),
        (FRAME.replace("- Base: 2\n", "") + "", "`- Base:`"),
        (FRAME.replace("- Base: 2", "- Base: 2\nghích chú ở đầu", 1), "dòng lạ"),
        (KEPT.replace("Phát hiện quét có sẵn.", "Phát hiện khác."), "do máy ghi"),
        (KEPT.replace("| e2e-1 | passed | 12 test |\n", ""), "dòng bảng do máy ghi"),
        (KEPT.replace("## Machine results\n\n| Kind | Result | Detail |\n|---|---|---|\n", ""), "thiếu phần `## Machine results`"),
        (KEPT + "\n## Kết luận\n\nnên merge\n", "phần lạ `## Kết luận`"),
    ],
)
def test_what_keeps_a_report_from_being_the_frame(report: str, said: str) -> None:
    problem = _module().frame_problem(FRAME_PACKAGE, report)
    assert problem is not None and said in problem, problem


def test_a_report_may_fill_the_frame_change_the_verdict_and_add_findings() -> None:
    api = _module()
    assert api.frame_problem(FRAME_PACKAGE, KEPT) is None
    kept_spaces = KEPT.replace("## Verdicts\n", "## Verdicts\n\n\n").replace("| REQ-1 | met |", "|  REQ-1  |  met  |")
    assert api.frame_problem(FRAME_PACKAGE, kept_spaces) is None  # whitespace is not what keeps a frame
    impact = KEPT + "\n## Performance impact\n\nnone — chỉ đổi cách chọn commit. code:a.py#L1-L1\n"
    assert api.frame_problem(FRAME_PACKAGE, impact) is None  # D-200: the prose part of the format, though the frame has none
    assert "Performance impact" in api.REVIEW_NOTE
    assert api.frame_problem(PACKAGE, REVIEW["report"]) is None  # a package without a frame: nothing to keep
    assert "chính khung" in api.REVIEW_NOTE


def test_the_flags_keep_the_model_to_reading(fake: Fake, tmp_path: Path) -> None:
    api = _module()
    for mode in ("judge", "judge-isolated", "review"):
        found = run(mode, tmp_path)
        assert found.returncode == 0, found.stderr
    with_tools, isolated, review = fake.argvs()
    for argv in (with_tools, isolated, review):
        assert argv[:2] == ["-p", "--output-format"] and _value(argv, "--output-format") == "json"
        assert "--strict-mcp-config" in argv and "--no-session-persistence" in argv
        # nothing here widens what the model may do, and the model stays the one Claude Code is set to use
        assert not {"--model", "--bare", "--permission-mode", "--dangerously-skip-permissions", "--add-dir"} & set(argv)
    assert _value(with_tools, "--tools") == api.READ == _value(review, "--tools")
    assert _value(isolated, "--tools") == "" and "--allowedTools" not in isolated
    assert _values(with_tools, "--allowedTools") == list(api.GIT_READ) == _values(review, "--allowedTools")
    assert all(p.startswith("Bash(git ") for p in api.GIT_READ)
    asked = json.loads(_value(with_tools, "--json-schema"))
    assert asked["required"] == ["format", "capabilities", "findings"] and asked["additionalProperties"] is False
    assert "report" in json.loads(_value(review, "--json-schema"))["required"]
    assert "report" not in json.loads(_value(isolated, "--json-schema"))["properties"]


def test_the_package_goes_in_with_the_note_that_cancels_the_hand_opened_way(fake: Fake, tmp_path: Path) -> None:
    run("judge", tmp_path)
    run("judge-isolated", tmp_path)
    first, second = (call["stdin"] for call in fake.calls())
    assert first.startswith(PACKAGE.rstrip("\n"))  # the package as the engine wrote it, in front
    assert "KHÔNG ghi file, KHÔNG chạy `aw`" in first and "git show <commit>:<đường dẫn>" in first
    assert "KHÔNG ghi file, KHÔNG chạy `aw`" in second and "Bạn không có công cụ nào" in second


def test_an_answer_of_the_wrong_shape_is_asked_for_again_once(fake: Fake, tmp_path: Path) -> None:
    extra = {"format": 1, "capabilities": [{"id": CAPABILITY, "verdict": "pass", "pointers": [], "note": "x", "extra": 1}], "findings": []}
    fake.answer(1, envelope(extra))
    found = run("judge", tmp_path)
    assert found.returncode == 0 and judge._block(found.stdout.decode("utf-8")) is not None, found.stderr
    calls = fake.calls()
    assert len(calls) == 2 and "LẦN TRƯỚC RA KẾT QUẢ KHÔNG DÙNG ĐƯỢC" in calls[1]["stdin"]
    assert "mỗi capability cần đúng các khóa" in calls[1]["stdin"]


@pytest.mark.parametrize(
    "answers, said",
    [
        (("không phải JSON", "cũng không phải"), "claude không in JSON"),
        ((_ERROR, _ERROR), "claude báo lỗi"),
        (("exit", "good"), ""),
    ],
)
def test_when_claude_does_not_answer_the_command_says_why_and_prints_nothing(
    fake: Fake, tmp_path: Path, answers: "tuple[str, str]", said: str
) -> None:
    for call, text in enumerate(answers, 1):
        fake.answer(call, text)
    found = run("judge", tmp_path)
    if answers == ("exit", "good"):  # the second answer is good: the first crash is not held against it
        assert found.returncode == 0 and judge._block(found.stdout.decode("utf-8")) is not None, found.stderr
        return
    assert found.returncode == 1 and found.stdout == b""
    assert found.stderr.decode("utf-8").startswith("claude.py (judge): không có kết quả dùng được: " + said), found.stderr


def test_a_claude_past_the_deadline_is_stopped_and_nothing_is_invented(fake: Fake, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AW_CLAUDE_BUDGET", "25")
    fake.answer(1, "hang")
    fake.answer(2, "hang")
    started = time.monotonic()
    found = run("judge", tmp_path)
    assert found.returncode == 1 and found.stdout == b"" and time.monotonic() - started < 40
    assert re.search(r"quá \d+ giây", found.stderr.decode("utf-8")), found.stderr


def test_the_guard_of_the_work_is_loaded_when_it_has_one(fake: Fake, tmp_path: Path) -> None:
    api = _module()
    run("judge", tmp_path)
    assert "--settings" not in fake.argvs()[0]
    hooks = tmp_path / api.SETTINGS
    hooks.parent.mkdir()
    hooks.write_text("{}\n", encoding="utf-8")
    run("judge", tmp_path)
    assert _values(fake.argvs()[1], "--settings") == [str(hooks)]


def test_the_judge_does_not_inherit_the_session_of_the_agent_that_called_it(fake: Fake, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CLAUDECODE", "1")
    monkeypatch.setenv("CLAUDE_CODE_PLUGIN_DIRS", "/plugins/of/the/other/session")
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "giữ-lại")
    run("judge", tmp_path)
    seen = fake.calls()[0]["env"]
    assert "CLAUDECODE" not in seen and "CLAUDE_CODE_PLUGIN_DIRS" not in seen
    assert seen["CLAUDE_CODE_OAUTH_TOKEN"] == "giữ-lại"  # how this machine signs in to Claude Code is kept


def test_without_a_package_or_without_claude_it_says_so(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AW_CLAUDE", str(tmp_path / "không-có"))
    assert run("judge", tmp_path, b"").returncode == 2
    monkeypatch.setenv("AW_CLAUDE_BUDGET", "không-phải-số")
    assert run("judge", tmp_path).returncode == 2
    monkeypatch.delenv("AW_CLAUDE_BUDGET")
    monkeypatch.delenv("AW_CLAUDE")
    monkeypatch.setenv("PATH", str(tmp_path))
    assert run("judge", tmp_path).returncode == 2


@pytest.mark.parametrize(
    "pointers, said",
    [
        (["src:1.P2"], "con trỏ `src:1.P2` của `CAP-operate-02` phải là `src:<nguồn>.<số đoạn>`"),
        ([], "phán `pass` mà không có con trỏ"),
        (["doc:docs/decisions.md#D-196"], "tiêu đề của file: `D-196 — Người uỷ quyền`"),
    ],
)
def test_a_pass_with_a_pointer_the_engine_cannot_follow_is_asked_for_again(
    fake: Fake, tmp_path: Path, pointers: List[str], said: str
) -> None:
    """The first real run of a declared command wrote `src:1.P2` for `src:1.2` and `doc:<file>#D-196` for the heading
    `D-196 — …`: the engine could follow neither, and the pass was stuck (D-197)."""
    page = tmp_path / "docs" / "decisions.md"
    page.parent.mkdir()
    page.write_text("### D-191 — Việc cũ\n\n- chữ\n\n### D-196 — Người uỷ quyền\n\n- chữ\n", encoding="utf-8")
    wrong = {**GOOD, "capabilities": [{**GOOD["capabilities"][0], "pointers": pointers}]}
    fake.answer(1, envelope(wrong))
    found = run("judge", tmp_path)
    assert found.returncode == 0 and judge._block(found.stdout.decode("utf-8")) is not None, found.stderr
    first, second = (call["stdin"] for call in fake.calls())
    assert "LẦN TRƯỚC RA KẾT QUẢ KHÔNG DÙNG ĐƯỢC" not in first and said in second, second[-400:]


def test_the_forms_of_pointers_the_engine_resolves(tmp_path: Path) -> None:
    api = _module()
    good = [
        "REQ-1", "TSK-12", "NOTICE-3", "src:1.3", "sig:2.run-50847681386", "code:src/a.py#L10", "code:src/a.py#L10-L20",
        "test:tests/x.py::test_a", "doc:docs/x.md#5. Engine tự kiểm sha256", "artifact:design",
    ]
    for pointer in good:
        assert api.pointer_problem(pointer, tmp_path) is None, pointer
    bad = {
        "src:1.P2": "không phải `P3`",
        "src:1.": "phải là",
        "REQ-": "không thuộc dạng nào",
        "CAP-plan-02": "không thuộc dạng nào",
        "code:src/a.py": "phải là",
        "doc:docs/x.md": "phải là",
        "foo:bar": "dạng không biết",
    }
    for pointer, said in bad.items():
        assert said in str(api.pointer_problem(pointer, tmp_path)), pointer
    page = tmp_path / "docs" / "x.md"
    page.parent.mkdir()
    page.write_text("# Tài liệu\n\n## 5. Engine tự kiểm sha256\n\n```md\n## trong hàng rào\n```\n", encoding="utf-8")
    assert api.pointer_problem("doc:docs/x.md#5. Engine tự kiểm sha256", tmp_path) is None
    assert "nguyên văn một dòng tiêu đề" in str(api.pointer_problem("doc:docs/x.md#D-196", tmp_path))
    assert "nguyên văn một dòng tiêu đề" in str(api.pointer_problem("doc:docs/x.md#trong hàng rào", tmp_path))
    assert api.pointer_problem("doc:docs/chưa-có.md#gì đó", tmp_path) is None  # the engine reads the file at the base
    # D-199: the anchor GitHub gives a heading resolves in the engine too, and what is listed to copy is the headings
    assert api.pointer_problem("doc:docs/x.md#5-engine-tự-kiểm-sha256", tmp_path) is None
    assert api._slug("D-196 — Người uỷ quyền") == "d-196--người-uỷ-quyền"  # as `pointers.slug` of the engine
    said = str(api.pointer_problem("doc:docs/x.md# SP4c2 — Engine", tmp_path))
    assert "`Tài liệu` | `5. Engine tự kiểm sha256`" in said and "neo GitHub" in said, said


def test_a_mode_that_does_not_exist_is_refused_before_anything_runs() -> None:
    for argv in ([], ["chấm"], ["judge", "review"]):
        proc = subprocess.run([sys.executable, str(WRAPPER), *argv], input=b"x", capture_output=True, timeout=30)
        assert proc.returncode == 2 and b"judge | judge-isolated | review" in proc.stderr


def test_the_shape_the_engine_reads_is_the_only_one_taken() -> None:
    api = _module()
    assert api.check(GOOD, False) is None and api.check(REVIEW, True) is None
    assert "report" in str(api.check(GOOD, True))  # a review without its report
    assert "đúng hình" in str(api.check(REVIEW, False))  # a judge that tells a report
    assert "verdict" in str(api.check({**GOOD, "capabilities": [{**GOOD["capabilities"][0], "verdict": "maybe"}]}, False))
    assert "findings" in str(api.check({**GOOD, "findings": [{"id": "F-1"}]}, False))
    assert "đúng hình" in str(api.check(json.dumps(GOOD), False))  # JSON text, not the object
