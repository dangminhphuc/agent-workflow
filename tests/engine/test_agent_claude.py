"""`aw agent claude` (spec SP5b, D-225), also run as `tools/agent/claude.py`: the three commands of a declaration that make Claude Code the judge and the
reviewer, run as the engine runs them, against a `claude` that answers as the test tells it to."""

from __future__ import annotations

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
from aw.adapters import claude_agent

from .test_build import pyz  # noqa: F401  (the built archive)

REPO = Path(__file__).resolve().parents[2]
WRAPPER = REPO / "tools" / "agent" / "claude.py"
CAPABILITY = "CAP-operate-02"
PACKAGE = "# Judge package\n- Format: 1\n- Stage: operate\n- Pass: stage\n\n## Result\n\n…\n"
GOOD: Dict[str, Any] = {"format": 1, "capabilities": [{"id": CAPABILITY, "verdict": "pass", "pointers": ["code:sample.py#L1-L2"], "note": "đúng"}], "findings": []}
REVIEW: Dict[str, Any] = {  # the parts of a review a `claude` of the tests gives by default (D-201)
    "format": 1, "merge": "do-not-merge", "capabilities": GOOD["capabilities"], "findings": [], "new_findings": [],
    "tables": {name: "" for name in ("Verdicts", "Security points", "Security catalogue", "Behaviour changes", "Not kept")},
    "prose": {"Performance impact": ""},
}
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
    return claude_agent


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
    fake.answer(1, _parts(PARTS))
    out, why = judge.execute([sys.executable, str(WRAPPER), "review"], tmp_path, FRAME_PACKAGE.encode("utf-8"), 90)
    assert out is not None, why
    found = reviewer._answer(out)
    assert found is not None and found["report"] == FILLED, out
    assert found["capabilities"] == PARTS["capabilities"] and found["findings"] == []


# a review package with its frame (D-201): the model gives the parts, the report is made here from the frame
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

## Security points

| Kind | Pointers | Kept from |
|---|---|---|

## Security catalogue

| Category | Result | Pointers or reason | Kept from |
|---|---|---|---|

## Behaviour changes

| Change | Pointers | Kept from |
|---|---|---|

## Not kept

| Conclusion | Round | Reason |
|---|---|---|

## Machine results

| Kind | Result | Detail |
|---|---|---|
| e2e-1 | passed | 12 test |
```
END frame sha256:0
"""
FRAME = FRAME_PACKAGE.split("```\n", 1)[1].split("\n```\nEND frame", 1)[0] + "\n"
PARTS: Dict[str, Any] = {
    "format": 1,
    "merge": "merge",
    "capabilities": GOOD["capabilities"],
    "findings": [],
    "new_findings": [
        {"title": "của agent rà", "level": "should-fix", "location": "a.py", "requirement": "REQ-1", "items": "none", "text": "Nên sửa."}
    ],
    "tables": {
        "Verdicts": "| REQ-1 | met | test:tests/x.py::test_a, code:a.py#L1-L1 | none | none |",
        "Security points": "| điểm vào | code:a.py#L1-L1 | none |",
        "Security catalogue": "none",
        "Behaviour changes": "none",
        "Not kept": "none",
    },
    "prose": {"Performance impact": "none — chỉ thêm hằng số. code:a.py#L1-L1"},
}
FILLED = """# Review 1

- Change version: sha256:1
- Base: 2
- Merge verdict: merge

## FIND-1 — có sẵn
- Level: should-fix
- Location: a.py
- Requirement: none
- By: machine
- Items: none
- Choice: none

Phát hiện quét có sẵn.

## FIND-2 — của agent rà
- Level: should-fix
- Location: a.py
- Requirement: REQ-1
- By: agent
- Items: none
- Choice: none

Nên sửa.

## Verdicts

| Requirement | Verdict | Pointers | Questions | Kept from |
|---|---|---|---|---|
| REQ-1 | met | test:tests/x.py::test_a, code:a.py#L1-L1 | none | none |

## Security points

| Kind | Pointers | Kept from |
|---|---|---|
| điểm vào | code:a.py#L1-L1 | none |

## Security catalogue

| Category | Result | Pointers or reason | Kept from |
|---|---|---|---|

## Behaviour changes

| Change | Pointers | Kept from |
|---|---|---|

## Not kept

| Conclusion | Round | Reason |
|---|---|---|

## Machine results

| Kind | Result | Detail |
|---|---|---|
| e2e-1 | passed | 12 test |

## Performance impact

none — chỉ thêm hằng số. code:a.py#L1-L1
"""


def _review(fake: Fake, tmp_path: Path, *answers: str) -> "subprocess.CompletedProcess[bytes]":
    for call, answer in enumerate(answers, 1):
        fake.answer(call, answer)
    return subprocess.run(
        [sys.executable, str(WRAPPER), "review"], input=FRAME_PACKAGE.encode("utf-8"), capture_output=True, cwd=str(tmp_path), timeout=90
    )


def _parts(parts: Dict[str, Any]) -> str:
    return envelope(parts)


def test_a_review_that_gives_the_parts_is_taken_at_once(fake: Fake, tmp_path: Path) -> None:
    """D-201: the model is not asked for the report, which it wrote in shapes of its own (D-198, D-199), but for the
    parts it fills in; the machine's parts of the frame are never retyped."""
    out = _review(fake, tmp_path, _parts(PARTS))
    assert out.returncode == 0, out.stderr.decode("utf-8")
    found = reviewer._answer(out.stdout)
    assert found is not None and found["report"] == FILLED
    assert len(fake.calls()) == 1
    asked = fake.calls()[0]
    assert "Bạn KHÔNG viết lại báo cáo" in asked["stdin"] and "findings_new" in asked["stdin"]
    given = json.loads(_value(asked["argv"], "--json-schema"))
    assert set(given["properties"]) == {"format", "merge", "capabilities", "findings", "new_findings", "tables", "prose"}
    assert "report" not in given["properties"]  # nothing in the shape lets the model write the report itself


def test_the_machine_parts_stay_and_a_new_finding_comes_before_the_verdicts(fake: Fake, tmp_path: Path) -> None:
    out = _review(fake, tmp_path, _parts(PARTS))
    found = reviewer._answer(out.stdout)
    assert found is not None
    report = found["report"]
    assert "## FIND-1 — có sẵn\n- Level: should-fix\n- Location: a.py\n- Requirement: none\n- By: machine\n- Items: none\n- Choice: none\n" in report
    assert "| e2e-1 | passed | 12 test |" in report and "| REQ-1 | pending |" not in report
    assert report.index("## FIND-2 — của agent rà") < report.index("## Verdicts") and "- By: agent" in report
    assert report.rstrip("\n").endswith("## Performance impact\n\nnone — chỉ thêm hằng số. code:a.py#L1-L1")


def test_parts_that_do_not_fit_are_asked_for_again_with_the_reason(fake: Fake, tmp_path: Path) -> None:
    short = {**PARTS, "tables": {**PARTS["tables"], "Verdicts": "| REQ-1 | met | code:a.py#L1-L1 |"}}
    out = _review(fake, tmp_path, _parts(short), _parts(PARTS))
    assert out.returncode == 0, out.stderr.decode("utf-8")
    calls = fake.calls()
    assert len(calls) == 2 and "LẦN TRƯỚC RA KẾT QUẢ KHÔNG DÙNG ĐƯỢC" in calls[1]["stdin"]
    assert "bảng `Verdicts`: dòng `| REQ-1 | met | code:a.py#L1-L1 |` có 3 cột, tiêu đề có 5" in calls[1]["stdin"]
    assert reviewer._answer(out.stdout) is not None
    assert "lần 1 không dùng được: bảng `Verdicts`" in out.stderr.decode("utf-8")  # a round that took two asks can be told


def test_parts_that_do_not_fit_twice_leave_nothing_on_stdout(fake: Fake, tmp_path: Path) -> None:
    wrong = {**PARTS, "tables": {**PARTS["tables"], "Verdicts": "| REQ-1 | pass | code:a.py#L1-L1 | none | none |"}}
    out = _review(fake, tmp_path, _parts(wrong), _parts(wrong))
    assert out.returncode == 1 and out.stdout == b""
    assert "phán của `REQ-1` phải là một trong" in out.stderr.decode("utf-8")


def test_a_package_without_a_frame_cannot_be_reviewed(fake: Fake, tmp_path: Path) -> None:
    fake.answer(1, _parts(PARTS))
    out = run("review", tmp_path, PACKAGE.encode("utf-8"))
    assert out.returncode == 1 and out.stdout == b""
    assert "không có khung" in out.stderr.decode("utf-8")


def _with(**change: Any) -> Dict[str, Any]:
    parts = {**PARTS, **change}
    if isinstance(change.get("tables"), dict):
        parts["tables"] = {**PARTS["tables"], **change["tables"]}
    return parts


@pytest.mark.parametrize(
    ("change", "said"),
    [
        ({"tables": {"Verdicts": "| REQ-1 | met | a | none | none | thừa |"}}, "có 6 cột, tiêu đề có 5"),
        ({"tables": {"Verdicts": "REQ-1 met"}}, "chỉ các dòng bắt đầu bằng `|`"),
        ({"tables": {"Verdicts": ""}}, "`REQ-1` cần đúng một dòng"),
        ({"tables": {"Verdicts": "| REQ-1 | met | a | none | none |\n| REQ-1 | met | a | none | none |"}}, "`REQ-1` cần đúng một dòng"),
        ({"tables": {"Verdicts": "| REQ-1 | done | a | none | none |"}}, "phán của `REQ-1`"),
        ({"tables": {"Verdicts": "| REQ-1 | partial | code:a.py#L1-L1 | none | none |"}}, "chưa `met`"),
        ({"new_findings": [{"title": "nghiêm trọng", "level": "block", "location": "a.py", "requirement": "none", "items": "none", "text": "Phải sửa."}]}, "mức `block`"),
        ({"prose": {"Performance impact": "  "}}, "`prose.Performance impact` rỗng"),
    ],
)
def test_what_keeps_the_parts_from_becoming_a_report(change: Dict[str, Any], said: str) -> None:
    report, problem = _module().fill(FRAME, _with(**change))
    assert report == "" and problem is not None and said in problem, problem


@pytest.mark.parametrize(
    ("change", "said"),
    [
        ({"merge": "yes"}, "`merge` phải là"),
        ({"new_findings": [{"title": "thiếu", "level": "should-fix", "location": "a.py", "requirement": "none", "items": "none"}]}, "đúng các khóa title"),
        ({"new_findings": [{"title": "sai mức", "level": "note", "location": "a.py", "requirement": "none", "items": "none", "text": "…"}]}, "`level` của một phát hiện"),
        ({"new_findings": [{"title": " ", "level": "should-fix", "location": "a.py", "requirement": "none", "items": "none", "text": "…"}]}, "không được rỗng"),
        ({"tables": None}, "một chuỗi cho mỗi bảng"),
        ({"prose": {}}, "một chuỗi ở `Performance impact`"),
        ({"capabilities": GOOD["capabilities"], "report": "báo cáo tự viết"}, "cần đúng các khóa"),
    ],
)
def test_the_parts_the_engine_does_not_read(change: Dict[str, Any], said: str) -> None:
    assert said in str(_module().check(_with(**change), True)), change


def test_what_the_model_puts_round_a_pointer_is_taken_off_and_free_words_do_not_stay() -> None:
    """D-198, D-201: the model writes a pointer between backticks, a space after the `#` of a `doc:` anchor, and free
    words in `requirement`; the engine resolves none of them. The pointer is kept, the rest is not."""
    api = _module()
    finding = {"title": "của agent rà", "level": "should-fix", "location": "a.py", "requirement": "REQ-1 và REQ-2 (chính)", "items": "none", "text": "Nên sửa."}
    tables = {**PARTS["tables"], "Verdicts": "| REQ-1 | met | `test:tests/x.py::test_a`, `code:a.py#L1-L1`, `doc:docs/x.md# 5. Engine` | none | none |"}
    report, problem = api.fill(FRAME, {**PARTS, "new_findings": [finding], "tables": tables})
    assert problem is None
    assert "- Requirement: REQ-1, REQ-2" in report and "| REQ-1 | met | test:tests/x.py::test_a, code:a.py#L1-L1, doc:docs/x.md#5. Engine | none | none |" in report
    assert api._tidy("`REQ-1`") == "REQ-1" and api._tidy("`doc:a.md#D-196 — Người uỷ quyền`") == "doc:a.md#D-196 — Người uỷ quyền"
    assert api._tidy("chỉ là lời, không con trỏ") == "chỉ là lời, không con trỏ"


def test_a_do_not_merge_needs_no_impact_and_keeps_every_block_of_the_frame() -> None:
    api = _module()
    report, problem = api.fill(FRAME, _with(merge="do-not-merge", prose={"Performance impact": ""}, new_findings=[]))
    assert problem is None
    assert "- Merge verdict: do-not-merge" in report and "Performance impact" not in report and "FIND-2" not in report
    assert api.frame_problem(FRAME_PACKAGE, report) is None  # what was made is still the frame, kept
    assert api.frame_problem(FRAME_PACKAGE, FILLED) is None
    assert api.check(GOOD, False) is None and api.check(PARTS, True) is None
    assert "đúng hình" in str(api.check(PARTS, False)) and "đúng hình" in str(api.check(GOOD, True))  # a judge and a review are not read alike


def test_the_flags_keep_the_model_to_reading(fake: Fake, tmp_path: Path) -> None:
    api = _module()
    fake.answer(3, _parts(PARTS))  # the review: a frame to fill (FRAME_PACKAGE below), parts as answer
    for mode in ("judge", "judge-isolated", "review"):
        found = run(mode, tmp_path, (FRAME_PACKAGE if mode == "review" else PACKAGE).encode("utf-8"))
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
    assert "merge" in json.loads(_value(review, "--json-schema"))["required"]  # the parts, not the report (D-201)
    assert "report" not in json.loads(_value(review, "--json-schema"))["properties"]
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
    assert found.returncode == (75 if answers[1] == _ERROR else 1) and found.stdout == b""  # 75: the engine tries again (SP13 §3)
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


def test_the_engine_itself_is_the_command(tmp_path: Path, fake: Fake, pyz: Path) -> None:  # noqa: F811
    """`Judge: python3 aw/aw.py agent claude judge`: nothing to copy into a repo that uses `aw` (D-225)."""
    argv = [sys.executable, "-I", "-S", str(pyz), "agent", "claude", "judge"]
    out, why = judge.execute(argv, tmp_path, PACKAGE.encode("utf-8"), 90)
    assert why == "" and out is not None and b"CAP-operate-02" in out, why
    assert out == run("judge", tmp_path).stdout


def test_the_lines_for_a_declaration_are_only_offered_where_claude_is(tmp_path: Path, fake: Fake, monkeypatch: pytest.MonkeyPatch) -> None:
    assert claude_agent.declared() == {
        "Judge": "python3 aw/aw.py agent claude judge",
        "Judge isolated": "python3 aw/aw.py agent claude judge-isolated",
        "Review": "python3 aw/aw.py agent claude review",
    }
    monkeypatch.delenv("AW_CLAUDE")
    monkeypatch.setenv("PATH", str(tmp_path / "không có gì"))
    assert claude_agent.declared() == {}


def test_a_mode_that_does_not_exist_is_refused_before_anything_runs() -> None:
    for argv in ([], ["chấm"], ["judge", "review"]):
        proc = subprocess.run([sys.executable, str(WRAPPER), *argv], input=b"x", capture_output=True, timeout=30)
        assert proc.returncode == 2 and b"judge | judge-isolated | review" in proc.stderr


# a round after one whose conclusions still hold: the frame carries them with the round that made them (`CAP-verify-18`)
KEPT_FRAME = FRAME.replace("| REQ-1 | pending | none | none | none |", "| REQ-1 | met | test:tests/x.py::test_a, code:a.py#L1-L1 | none | 4 |")
KEPT_ROW = "| REQ-1 | met | test:tests/x.py::test_a, code:a.py#L1-L1 | none | 4 |"


def test_a_kept_row_is_left_as_it_is_or_dropped_with_a_reason() -> None:
    api = _module()
    report, problem = api.fill(KEPT_FRAME, _with(tables={**PARTS["tables"], "Verdicts": KEPT_ROW}))
    assert problem is None and KEPT_ROW in report
    again = {**PARTS["tables"], "Verdicts": "| REQ-1 | met | test:tests/x.py::test_a, code:a.py#L2-L2 | none | none |", "Not kept": "| Verdicts: REQ-1 | 4 | mã đã đổi |"}
    report, problem = api.fill(KEPT_FRAME, _with(tables=again))
    assert problem is None and "code:a.py#L2-L2 | none | none |" in report and "| Verdicts: REQ-1 | 4 | mã đã đổi |" in report
    noise = {**again, "Not kept": again["Not kept"] + "\n| Acceptance: Lan | 2 | không cần nữa |"}
    report, problem = api.fill(KEPT_FRAME, _with(tables=noise))
    assert problem is None and "Acceptance" not in report  # a row of the machine's tables is not the model's to drop


@pytest.mark.parametrize(
    ("tables", "said"),
    [
        ({**PARTS["tables"], "Verdicts": "| REQ-1 | met | test:tests/x.py::test_a, code:a.py#L1-L1 | none | none |"}, "dòng được giữ `Verdicts: REQ-1` (lượt 4) phải còn nguyên"),
        ({**PARTS["tables"], "Verdicts": "| REQ-1 | met | test:tests/x.py::test_a | none | none |", "Not kept": "| Verdicts: REQ-1 | 4 | none |"}, "phải còn nguyên"),  # no reason: not dropped
        ({**PARTS["tables"], "Verdicts": "| REQ-1 | met | test:tests/x.py::test_a | none | none |", "Not kept": "| Verdicts: REQ-9 | 4 | lý do |"}, "phải còn nguyên"),
        ({**PARTS["tables"], "Verdicts": "| REQ-1 | met | test:tests/x.py::test_a, code:a.py#L1-L1 | none | 4 |", "Security points": "| điểm vào | code:a.py#L1-L1 | 3 |"}, "ghi `Kept from` mà không có trong danh sách được giữ"),
    ],
)
def test_what_the_engine_refuses_about_kept_rows(tables: Dict[str, str], said: str) -> None:
    report, problem = _module().fill(KEPT_FRAME, _with(tables=tables))
    assert report == "" and problem is not None and said in problem, problem


@pytest.mark.parametrize(
    ("tables", "said"),
    [
        ({"Verdicts": "| REQ-1 | met | code:a.py#L1-L1 | none | none |"}, "phán `met` cần ít nhất một con trỏ `test:"),
        ({"Verdicts": "| REQ-1 | pending | none | none | không có mã câu hỏi |"}, "`REQ-1` phán `pending` phải nêu mã câu hỏi"),
        ({"Verdicts": "| REQ-1 | pending | none | none | none |"}, "phán `pending` phải nêu mã câu hỏi"),
        ({"Behaviour changes": "| đổi cách chọn commit | none | none |"}, "mỗi dòng cần con trỏ"),
        ({"Behaviour changes": "| đổi cách chọn commit |  | none |"}, "mỗi dòng cần con trỏ"),
    ],
)
def test_what_the_engine_refuses_in_a_verdict_or_a_change_row(tables: Dict[str, str], said: str) -> None:
    """CAP-verify-01 and CAP-verify-11, said by the wrapper first: in the real run of D-203 three asks were spent on
    a `pending` without a question and a `met` without a test."""
    parts = {**PARTS, "merge": "do-not-merge", "new_findings": [], "prose": {"Performance impact": ""}, "tables": {**PARTS["tables"], **tables}}
    report, problem = _module().fill(FRAME, parts)
    assert report == "" and problem is not None and said in problem, problem


def test_a_pending_with_a_question_and_a_semicolon_between_pointers_are_understood() -> None:
    api = _module()
    tables = {**PARTS["tables"], "Verdicts": "| REQ-1 | pending | none | Q-1 | none |"}
    report, problem = api.fill(FRAME, {**PARTS, "merge": "do-not-merge", "prose": {"Performance impact": ""}, "tables": tables})
    assert problem is None and "| REQ-1 | pending | none | Q-1 | none |" in report
    tables = {**PARTS["tables"], "Verdicts": "| REQ-1 | met | test:tests/x.py::test_a; code:a.py#L1-L1 | none | none |"}
    report, problem = api.fill(FRAME, {**PARTS, "tables": tables})
    assert problem is None and "| REQ-1 | met | test:tests/x.py::test_a, code:a.py#L1-L1 | none | none |" in report  # `;` was the model's
    tables = {**PARTS["tables"], "Verdicts": "| REQ-1 | met | test:t.js::mở; rồi đóng, cả hai; code:a.py#L1-L1 | none | none |"}
    report, problem = api.fill(FRAME, {**PARTS, "tables": tables})
    assert problem is None and "| REQ-1 | met | test:t.js::mở; rồi đóng, cả hai, code:a.py#L1-L1 | none | none |" in report  # but not in a name


# --- what an ask cost (D-227) -----------------------------------------------------------------------


def priced(result: Any, usd: Any, usage: Any) -> str:
    return json.dumps({"type": "result", "is_error": False, "result": json.dumps(result), "total_cost_usd": usd, "usage": usage})


USED = {"input_tokens": 10, "output_tokens": 20, "cache_read_input_tokens": 300, "cache_creation_input_tokens": 5}


def told(done: "subprocess.CompletedProcess[bytes]") -> Dict[str, Any]:
    found = [line for line in done.stderr.decode("utf-8").splitlines() if line.startswith("aw-usage: ")]
    assert len(found) == 1, done.stderr
    return dict(json.loads(found[0][len("aw-usage: ") :]))


def test_what_the_asks_cost_is_added_up_and_said_on_stderr(fake: Fake, tmp_path: Path) -> None:
    fake.answer(1, priced({"format": 1}, 0.01, USED))  # out of shape: asked again
    fake.answer(2, priced(GOOD, 0.02, USED))
    done = run("judge", tmp_path)
    assert done.returncode == 0
    assert told(done) == {"asks": 2, "usd": 0.03, "input": 30, "output": 40, "cached": 600}


def test_a_failed_judge_still_says_what_it_cost(fake: Fake, tmp_path: Path) -> None:
    fake.answer(1, priced({"format": 1}, 0.01, USED))
    fake.answer(2, "exit")
    done = run("judge", tmp_path)
    assert done.returncode == 75 and told(done)["usd"] == 0.01 and told(done)["asks"] == 2


@pytest.mark.parametrize("usd, usage", [(None, None), ("1", "x"), (True, {"input_tokens": "3"}), (float("nan"), {"output_tokens": -1})])
def test_a_claude_that_tells_no_cost_gives_only_the_asks(fake: Fake, tmp_path: Path, usd: Any, usage: Any) -> None:
    fake.answer(1, priced(GOOD, usd, usage))
    assert told(run("judge", tmp_path)) == {"asks": 1}


@pytest.mark.parametrize("text, code", [
    ("exit", 75), (_ERROR, 75), ('{"is_error": true, "subtype": "error_max_turns"}', 1), ("không phải JSON", 1), ("hang", 1),
])
def test_only_a_failure_of_claude_itself_asks_the_engine_to_try_again(
    fake: Fake, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, text: str, code: int
) -> None:
    monkeypatch.setenv("AW_CLAUDE_BUDGET", "22")
    fake.answer(1, text)
    fake.answer(2, text)
    assert run("judge", tmp_path).returncode == code
