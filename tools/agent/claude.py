"""Claude Code as the judge and the reviewer of `aw` (spec SP5b): the commands `Judge`, `Judge isolated` and `Review`
of a declaration, which the engine runs itself (spec SP3b §5.6, SP4c1 §5.4).

    python3 tools/agent/claude.py judge            < package.md  > answer.md
    python3 tools/agent/claude.py judge-isolated   < package.md  > answer.md
    python3 tools/agent/claude.py review           < package.md  > answer.md

Only the standard library, like the samples of `tools/signals/`: a repo that uses `aw` copies this file and names
it in `## Agent commands`. The engine gives the package on stdin, in the root of the work; the answer is the one
```json block it reads: the result of the pass (`judge`, `judge-isolated`) or the object with the report (`review`).

What the model can do is narrow, by the flags given to `claude` and, in a work that has the `aw guard` hook, by
that hook too: files are read with `Read`, `Grep`, `Glob`; the shell is allowed here for `git status`, `git diff`,
`git log` and `git show` only. Claude Code also runs, without asking, a command it knows to be read-only (`git
cat-file`, `git rev-parse`, …), and asks before anything else: in `-p` mode nobody approves, so nothing that changes
runs (`git commit`, `rm`: blocked, measured). `judge-isolated` has no tool at all (spec SP3b §5.6: the pass
`CAP-require-09` reads its package, which already holds the untrusted text). Nothing here can write.

Claude Code is asked twice at most: a second time when the first answer is not of the shape the engine reads, or
has a `pass` with no pointer, or with a pointer of a form the engine does not resolve (`src:1.P2` for `src:1.2`, an
anchor of `doc:` that is not a heading of the file). A wrong answer twice, a crash, or the deadline passed: nothing
on stdout, the cause on stderr, exit 1. The engine then asks for a session opened by hand, as it does when no
command is declared.

The model is the one Claude Code is set to use; `AW_CLAUDE` names another `claude` program.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

MODES = ("judge", "judge-isolated", "review")
# what the worktree's hook is, when `aw start` wrote one (spec SP5a §5.2)
SETTINGS = ".claude/settings.local.json"
# the engine waits 600 seconds for a judge and 3600 for a review (SP4a §5.5, SP4c1 §5.4): a minute is left for it
READ = "Read,Grep,Glob,Bash"
GIT_READ = ("Bash(git status)", "Bash(git status *)", "Bash(git diff *)", "Bash(git log *)", "Bash(git show *)")
# of a session of Claude Code that may be around this one (the agent that called `aw next`): not the judge's
_NOT_MINE = ("CLAUDECODE", "CLAUDE_CODE_PLUGIN_DIRS", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_SSE_PORT")


@dataclass(frozen=True)
class Mode:
    tools: str  # `--tools`: "" for none
    budget: float  # seconds this command may take in all

    @property
    def report(self) -> bool:
        return self.name == "review"

    name: str = "judge"


JUDGE = Mode(READ, 540, "judge")
ISOLATED = Mode("", 540, "judge-isolated")
REVIEW = Mode(READ, 3300, "review")
BY_NAME = {"judge": JUDGE, "judge-isolated": ISOLATED, "review": REVIEW}

_GONE = "KHÔNG ghi file, KHÔNG chạy `aw`."
NOTE = (
    "GHI CHÚ KHI CHẠY QUA LỆNH: bạn chạy bằng lệnh `%s` của lời khai, không phải trong một phiên mở tay. Bỏ mọi câu ở"
    " trên bảo ghi file hay chạy `aw save`: %s Chỉ in kết quả: đúng MỘT khối json (mở bằng dòng ```json, đóng bằng dòng"
    " ```) theo hình ở `## Result`, không chữ nào khác ngoài khối." % ("%s", _GONE)
)
WITH_TOOLS = (
    " Bạn có công cụ đọc file và bốn lệnh git đọc (`git status`, `git diff`, `git log`, `git show`); để đọc mã ở điểm xuất phát dùng"
    " `git show <commit>:<đường dẫn>`. Dạng con trỏ: mã mục (`REQ-1`, `TSK-2`), `src:<nguồn>.<số đoạn>` (`src:1.3`, không phải"
    " `src:1.P3`), `code:<file>#L10-L20`, `test:<file>::<tên>`, `doc:<file>#<nguyên văn một dòng tiêu đề của file, cả dòng>`,"
    " `artifact:<tên>`; một phán `pass` cần ít nhất một con trỏ."
)
WITHOUT_TOOLS = " Bạn không có công cụ nào: mọi thứ cần đọc đã ở trong gói."
# the review run as a command: the frame of the package, kept and filled (D-199: two of three real runs gave a report
# of the model's own shape, which the engine refuses)
REVIEW_NOTE = (
    " `report` là chính khung ở `## Frame` đã được điền: mở bằng đúng dòng tiêu đề của khung, rồi đúng các dòng"
    " `- Tên: giá trị` của khung (chỉ được đổi giá trị của `Merge verdict`), rồi mọi phần của khung theo đúng tên;"
    " giữ nguyên văn mọi mục có `By: machine` và mọi dòng bảng máy đã ghi; phát hiện mới thêm thành mục"
    " `## FIND-<số kế>` đặt ngay trước `## Verdicts`; không thêm phần nào ngoài các phần của khung, các mục `## FIND-n`"
    " và phần `## Performance impact` (phần văn xuôi của khuôn, khung thường để trống): khi không yêu cầu nào có"
    " `Target` mà phán là `merge`, phần này phải có, ghi `none`, lý do, và một con trỏ `code:` giải được."
)
_FRAME = re.compile(r"^BEGIN frame (\S+)\n(`{3,})\n(.*?)\n\2\nEND frame \1$", re.MULTILINE | re.DOTALL)
_PARTS = re.compile(r"(?m)^(?=## )")
_FIELD = re.compile(r"- ([^:\n]+):")
_FIND = re.compile(r"## FIND-[0-9]+")
# the tables only the engine writes (`formats.review.MACHINE_TABLES`): the others the reviewer fills
_MACHINE_SECTIONS = ("## Machine results", "## Sensitive code readers", "## Acceptance")
# the one prose part of a report (`formats.review`: `ProseSpec("Performance impact", required=False)`): the frame
# of the engine has no room for prose, and CAP-verify-05 asks for it when the report says `merge` (D-200)
_OPTIONAL_SECTIONS = ("## Performance impact",)

_CAPABILITY = {
    "type": "object",
    "properties": {
        "id": {"type": "string"},
        "verdict": {"type": "string", "enum": ["pass", "fail"]},
        "pointers": {"type": "array", "items": {"type": "string"}},
        "note": {"type": "string"},
    },
    "required": ["id", "verdict", "pointers", "note"],
    "additionalProperties": False,
}
_FINDING = {
    "type": "object",
    "properties": {"pointer": {"type": "string"}, "note": {"type": "string"}},
    "required": ["pointer", "note"],
    "additionalProperties": False,
}
# an item of one of the work's artifacts, as the engine's `pointers.py` knows them (the prefixes it reads)
_ITEM = re.compile(r"(REQ|ALERT|Q|NOTICE|DEC|DES|TSK|OPS|FIND|EXC|CMT)-[1-9][0-9]{0,8}")


def schema(report: bool) -> Dict[str, Any]:
    """What `claude` is told to answer with (`--json-schema`): the shape the engine reads, and nothing else."""
    found: Dict[str, Any] = {
        "type": "object",
        "properties": {
            "format": {"type": "integer", "enum": [1]},
            "capabilities": {"type": "array", "items": _CAPABILITY},
            "findings": {"type": "array", "items": _FINDING},
        },
        "required": ["format", "capabilities", "findings"],
        "additionalProperties": False,
    }
    if report:
        found["properties"]["report"] = {"type": "string"}
        found["required"] = ["format", "report", "capabilities", "findings"]
    return found


def _headings(page: Path) -> List[str]:
    """The text of each Markdown heading of `page` outside fenced code, as the engine reads anchors."""
    found: List[str] = []
    fence: Optional[str] = None
    for line in page.read_text(encoding="utf-8", errors="replace").split("\n"):
        if line.lstrip().startswith("```"):
            mark = line.lstrip()[:3]
            fence = None if fence == mark else mark
            continue
        if fence is None and line.lstrip().startswith("#"):
            found.append(line.strip().strip("#").strip())
    return found


def _slug(heading: str) -> str:
    """The anchor GitHub gives a heading, as the engine's `pointers.slug` makes it."""
    text = unicodedata.normalize("NFC", heading.strip().lower())
    return "".join(c for c in text if c.isalnum() or c in " -_").replace(" ", "-")


def pointer_problem(pointer: str, cwd: Path) -> Optional[str]:
    """Why `pointer` is not of a form the engine resolves (the kinds of its `pointers.py`); None when it is. Whether it
    resolves in the work stays with the engine: this catches what a judge writes wrong from the start. The first real
    run of a declared command wrote `src:1.P2` for `src:1.2`, and `doc:<file>#D-196` for the heading
    `D-196 — …`, and the engine could not follow either (D-197)."""
    kind, sep, rest = pointer.partition(":")
    if not sep:
        return None if _ITEM.fullmatch(pointer) else "không thuộc dạng nào: mã mục như `REQ-1`, hay `src:`, `sig:`, `code:`, `test:`, `doc:`, `artifact:`"
    forms = {
        "src": (r"src:[1-9][0-9]{0,5}\.[1-9][0-9]{0,8}", "`src:<nguồn>.<số đoạn>`, như `src:1.3` (số đoạn, không phải `P3`)"),
        "sig": (r"sig:[1-9][0-9]{0,5}\.[A-Za-z0-9_-]{1,80}", "`sig:<lượt>.<id>`"),
        "code": (r"code:.+#L[1-9][0-9]{0,8}(?:-L[1-9][0-9]{0,8})?", "`code:<file>#L<từ>-L<tới>`, như `code:src/a.py#L10-L20`"),
        "test": (r"test:.+::.+", "`test:<file>::<tên>`"),
        "doc": (r"doc:.+#.+", "`doc:<file>#<neo>`"),
    }
    if kind == "artifact":
        return None
    if kind not in forms:
        return "dạng không biết `%s`: chỉ `src:`, `sig:`, `code:`, `test:`, `doc:`, `artifact:` hay mã mục" % kind
    if re.fullmatch(forms[kind][0], pointer) is None:
        return "phải là " + forms[kind][1]
    if kind == "doc":  # the anchor is a heading's text as written, or the anchor GitHub gives it (D-199)
        path, _, anchor = rest.partition("#")
        page = cwd / path
        headings = _headings(page) if page.is_file() else []
        if page.is_file() and anchor not in headings and anchor not in [_slug(h) for h in headings]:
            near = [h for h in headings if anchor.strip() and anchor.strip() in h]
            shown = near[:3] or headings[:3]  # what to copy: the headings that look right, else the first ones
            return (
                "`neo` của `doc:` là nguyên văn một dòng tiêu đề của `%s` (hoặc neo GitHub của nó: chữ thường, dấu bỏ,"
                " dấu cách thành `-`), không phải số mục hay một phần của tiêu đề; tiêu đề của file: %s"
            ) % (path, " | ".join("`%s`" % h for h in shown) if shown else "(file không có tiêu đề)")
    return None


def check(obj: Any, report: bool, cwd: Path = Path(".")) -> Optional[str]:
    """Why `obj` is not an answer the engine reads; None when it is (the engine checks the rest: the capabilities
    asked, whether the pointers resolve)."""
    wanted = {"format", "report", "capabilities", "findings"} if report else {"format", "capabilities", "findings"}
    if not isinstance(obj, dict) or set(obj) != wanted:
        return "kết quả không đúng hình: cần đúng các khóa %s" % ", ".join(sorted(wanted))
    if obj["format"] != 1:
        return "`format` phải là 1"
    if report and not (isinstance(obj["report"], str) and obj["report"].strip()):
        return "`report` phải là báo cáo (Markdown), không rỗng"
    if not isinstance(obj["capabilities"], list) or not isinstance(obj["findings"], list):
        return "`capabilities` và `findings` phải là danh sách"
    for cap in obj["capabilities"]:
        if not isinstance(cap, dict) or set(cap) != {"id", "verdict", "pointers", "note"}:
            return "mỗi capability cần đúng các khóa id, verdict, pointers, note"
        if cap["verdict"] not in ("pass", "fail") or not isinstance(cap["id"], str) or not cap["id"]:
            return "`verdict` của một capability phải là `pass` hay `fail`, `id` phải là mã"
        if not isinstance(cap["pointers"], list) or not all(isinstance(p, str) for p in cap["pointers"]):
            return "`pointers` của một capability phải là danh sách chuỗi"
        if not isinstance(cap["note"], str):
            return "`note` của một capability phải là một câu"
        if cap["verdict"] == "pass":
            if not cap["pointers"]:
                return "`%s` phán `pass` mà không có con trỏ: `pass` cần ít nhất một con trỏ giải được" % cap["id"]
            for pointer in cap["pointers"]:
                wrong = pointer_problem(pointer, cwd)
                if wrong is not None:
                    return "con trỏ `%s` của `%s` %s" % (pointer, cap["id"], wrong)
    for finding in obj["findings"]:
        if not isinstance(finding, dict) or set(finding) != {"pointer", "note"}:
            return "mỗi mục `findings` cần đúng hai khóa pointer, note"
    return None


def _parts(text: str) -> List[Tuple[str, str]]:
    """`(heading, part)` of a report: its head first (``), then every part that opens with a `## ` line."""
    return [(part.split("\n", 1)[0].strip(), part) for part in _PARTS.split(text) if part.strip()]


def _fields(head: str) -> Tuple[List[str], List[str]]:
    """Of the head of a report (its title and what follows up to the first `## `): the names of its `- Name:` lines,
    and its other lines that are not blank."""
    names: List[str] = []
    stray: List[str] = []
    for line in head.split("\n")[1:]:
        shown = line.strip()
        if not shown:
            continue
        found = _FIELD.match(shown)
        (names if found else stray).append(found.group(1) if found else shown)
    return names, stray


def _rows(part: str) -> List[str]:
    """The rows of a table under their header, in a part of a report."""
    lines = [line for line in part.split("\n") if line.startswith("|")]
    return lines[2:] if len(lines) > 2 else []


def _squash(text: str) -> str:
    return " ".join(text.split())


def frame_problem(package: str, report: str) -> Optional[str]:
    """Why `report` is not the frame of `package` kept and filled (a review run as a command, D-199): None when it
    is, and when the package has no frame. What the engine refuses is said here first, so the model is asked again
    while it still can be; the engine stays the one that decides."""
    frame = _FRAME.search(package)
    if frame is None:
        return None
    want, got = _parts(frame.group(3)), _parts(report)
    if not got or got[0][0] != want[0][0]:
        return "báo cáo phải mở bằng đúng dòng tiêu đề của khung: `%s`" % want[0][0]
    names, stray = _fields(got[0][1])
    wanted, _ = _fields(want[0][1])
    if stray:
        return "sau tiêu đề chỉ được có các dòng `- Tên: giá trị` của khung; dòng lạ: `%s`" % stray[0][:80]
    if sorted(names) != sorted(wanted):
        return "các dòng ở đầu báo cáo phải đúng các dòng của khung, không thêm, không bỏ: %s" % ", ".join(
            "`- %s:`" % name for name in wanted
        )
    for heading, part in want[1:]:
        same = [text for title, text in got[1:] if _squash(title) == _squash(heading)]
        if not same:
            return "thiếu phần `%s` của khung" % heading
        if _FIND.match(heading) and "- By: machine" in part and _squash(same[0]) != _squash(part):
            return "`%s` do máy ghi: phải giữ nguyên văn mục này" % heading[:70]
        if heading in _MACHINE_SECTIONS:
            kept = [_squash(line) for line in same[0].split("\n")]
            for row in _rows(part):
                if _squash(row) not in kept:
                    return "dòng bảng do máy ghi ở `%s` phải giữ nguyên" % heading
    known = {_squash(heading) for heading, _ in want[1:]}
    allowed = {_squash(h) for h in _OPTIONAL_SECTIONS}
    for heading, _ in got[1:]:
        if _squash(heading) not in known and not _FIND.match(heading) and _squash(heading) not in allowed:
            return "phần lạ `%s`: chỉ được có các phần của khung và các mục `## FIND-n`" % heading
    return None


def command(mode: Mode, cwd: Path) -> List[str]:
    """What is run, after the program: the flags that keep the model to reading."""
    found = [
        "-p",
        "--output-format",
        "json",
        "--json-schema",
        json.dumps(schema(mode.report)),
        "--strict-mcp-config",
        "--no-session-persistence",
        "--tools",
        mode.tools,
    ]
    if mode.tools:
        found += ["--allowedTools", *GIT_READ]
    hooks = cwd / SETTINGS
    if hooks.is_file():  # the work's own guard, loaded whatever Claude Code thinks of the folder (spec SP5a §5.1)
        found += ["--settings", str(hooks)]
    return found


def prompt(package: str, mode: Mode, again: str = "") -> str:
    isolated = mode.name == "judge-isolated"
    note = NOTE % ("Review" if mode.report else ("Judge isolated" if isolated else "Judge"))
    note += WITHOUT_TOOLS if isolated else WITH_TOOLS
    if mode.report:
        note += REVIEW_NOTE
    found = package.rstrip("\n") + "\n\n---\n" + note + "\n"
    return found if not again else found + "\nLẦN TRƯỚC RA KẾT QUẢ KHÔNG DÙNG ĐƯỢC (%s). IN LẠI THEO ĐÚNG HÌNH.\n" % again


def environment() -> Dict[str, str]:
    found = dict(os.environ)
    for name in _NOT_MINE:
        found.pop(name, None)
    return found


def ask(program: str, argv: List[str], text: str, cwd: Path, timeout: float) -> "subprocess.CompletedProcess[str]":
    # `run` kills the child when it is past `timeout`; its pipes are read here, so a child that leaves a grandchild
    # holding them cannot keep this one waiting
    return subprocess.run(
        [program, *argv], input=text, capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(cwd),
        env=environment(), timeout=timeout,
    )


def _said(text: str, limit: int = 300) -> str:
    return " ".join(text.split())[:limit] or "(trống)"


def answer(out: "subprocess.CompletedProcess[str]", report: bool, cwd: Path = Path(".")) -> Any:
    """The object in what `claude --output-format json` printed, or a string saying why there is none."""
    try:
        envelope = json.loads(out.stdout)
    except ValueError:
        return "claude không in JSON: %s" % _said(out.stderr or out.stdout)
    if not isinstance(envelope, dict):
        return "claude in JSON không phải một đối tượng"
    if envelope.get("is_error"):
        return "claude báo lỗi: %s" % _said(str(envelope.get("result") or out.stderr))
    found = envelope.get("structured_output")
    if not isinstance(found, dict):
        try:
            found = json.loads(str(envelope.get("result")))
        except ValueError:
            return "claude không trả kết quả: %s" % _said(str(envelope.get("result") or out.stdout))
    why = check(found, report, cwd)
    return found if why is None else why


def run(mode: Mode, package: str, program: str, cwd: Path) -> Optional[str]:
    """The one ```json block for the engine, or None after saying why on stderr."""
    deadline = time.monotonic() + mode.budget
    again = ""
    for attempt in (1, 2):
        left = deadline - time.monotonic()
        if left < 20:
            break
        share = left if attempt == 2 else min(left - 20, max(60.0, mode.budget * 0.6))
        try:
            out = ask(program, command(mode, cwd), prompt(package, mode, again), cwd, share)
        except subprocess.TimeoutExpired:
            again = "quá %d giây" % share
        except OSError as e:
            again = "không chạy được claude: %s" % (e.strerror or type(e).__name__)
        else:
            if out.returncode != 0:
                again = "claude thoát mã %d: %s" % (out.returncode, _said(out.stderr or out.stdout))
            else:
                found = answer(out, mode.report, cwd)
                if not isinstance(found, str) and mode.report:
                    why = frame_problem(package, found["report"])
                    found = found if why is None else why
                if not isinstance(found, str):
                    return "```json\n%s\n```\n" % json.dumps(found, ensure_ascii=False)
                again = found
    sys.stderr.write("claude.py (%s): không có kết quả dùng được: %s\n" % (mode.name, again or "quá giờ"))
    return None


def main(argv: Optional[List[str]] = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1 or args[0] not in BY_NAME:
        print("dùng: claude.py judge | judge-isolated | review  (gói ở stdin)", file=sys.stderr)
        return 2
    mode = BY_NAME[args[0]]
    try:
        package = sys.stdin.buffer.read().decode("utf-8")
    except (AttributeError, UnicodeDecodeError):  # a stdin that is not a file, or not UTF-8
        package = ""
    if not package.strip():
        print("claude.py: không có gói UTF-8 ở stdin", file=sys.stderr)
        return 2
    given = os.environ.get("AW_CLAUDE_BUDGET")  # seconds: tests and slow machines
    if given:
        try:
            mode = Mode(mode.tools, float(given), mode.name)
        except ValueError:
            print("claude.py: AW_CLAUDE_BUDGET phải là số giây", file=sys.stderr)
            return 2
    program = os.environ.get("AW_CLAUDE") or shutil.which("claude")
    if not program:
        print("claude.py: không thấy `claude` trong PATH (hay đặt AW_CLAUDE)", file=sys.stderr)
        return 2
    found = run(mode, package, program, Path.cwd())
    if found is None:
        return 1
    sys.stdout.buffer.write(found.encode("utf-8"))
    sys.stdout.buffer.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
