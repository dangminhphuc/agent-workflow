"""Claude Code as the judge and the reviewer of `aw` (spec SP5b): the commands `Judge`, `Judge isolated` and `Review`
of a declaration, which the engine runs itself (spec SP3b §5.6, SP4c1 §5.4).

    python3 aw/aw.py agent claude judge            < package.md  > answer.md
    python3 aw/aw.py agent claude judge-isolated   < package.md  > answer.md
    python3 aw/aw.py agent claude review           < package.md  > answer.md

It is part of the engine, so a repo that uses `aw` only names it in `## Agent commands`, which `aw init` does where
there is a `claude` (D-225; it was a file to copy). It uses only the standard library and nothing else of `aw`; the
name `tools/agent/claude.py` of the engine's own repo still runs it. The engine gives the package on stdin, in the root of the work; the answer is the one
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

The last line on stderr is `aw-usage: {…}`: how often Claude Code was asked, and the tokens and the estimated USD it
told, added up. The engine keeps the numbers in its log (spec SP12 §3); a command that says nothing of the kind is fine.

`review` does not ask for the report itself: the model gives the parts it fills in (its verdict on merging, its
findings, the rows of each table, the prose of `Performance impact`), and this script puts them into the frame of
the package and hands the engine the report it reads (D-201). Asked for the whole report, the model wrote it in a
shape of its own in most of the real runs (D-198, D-199): the machine's parts of a report are not its to retype.
"""

from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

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
# the review run as a command (D-201): the model fills the frame, it does not retype it. What it is told, and the
# parts of a report it may write (`formats.review`): the tables that are not the machine's, and the one prose part
REVIEW_NOTE = (
    " Bạn KHÔNG viết lại báo cáo. Khung ở `## Frame` đã có tiêu đề, các dòng `- Tên: giá trị`, mọi mục `## FIND-n`"
    " và các bảng của máy; bạn chỉ trả các phần điền theo đúng hình ở `## Result`: `merge` là `merge` hay"
    " `do-not-merge`; `findings_new` là phát hiện của bạn (mục mới do wrapper đánh số và đặt trước `## Verdicts`);"
    " `tables` là, với mỗi bảng của khung không phải của máy, các dòng dữ liệu `| a | b |` — không viết lại dòng tiêu"
    " đề và dòng gạch, mỗi dòng đúng số cột của tiêu đề trong khung, không ô chứa ký tự xuống dòng, con trỏ ghi"
    " thường không bọc dấu `; ở `Verdicts` mỗi `REQ-n` đúng một dòng với `met`, `partial`, `not-met` hay `pending`"
    " (cột `Kept from` để `none`, trừ dòng được giữ — xem dưới); bảng không có gì thì để chuỗi rỗng; `prose` là"
    " phần văn của"
    " `## Performance impact` — khi không yêu cầu nào có `Target` mà phán `merge`, ghi `none`, lý do, và một con trỏ"
    " `code:` giải được. Dòng được giữ: một dòng của khung mà ô `Kept from` khác `none` là kết luận lượt trước còn"
    " đúng — hoặc chép lại nguyên dòng kể cả ô `Kept from`, hoặc bỏ nó và ghi ở bảng `Not kept` một dòng"
    " `| <Tên bảng>: <ô đầu của dòng> | <số ở Kept from> | <lý do> |`; không dòng nào khác được ghi `Kept from`;"
    " `Not kept` chỉ nhận dòng của bốn bảng đó, không nhận dòng về người đọc mã hay lời chấp nhận. Ba luật máy của"
    " engine về báo cáo, wrapper kiểm trước khi trả: phán `met` cần ít nhất một con trỏ `test:` trong dòng đó; phán"
    " `pending` cần mã câu hỏi (`Q-n`) ở cột `Questions`; mỗi dòng `Behaviour changes` cần con trỏ."
)
REVIEWER_TABLES = ("Verdicts", "Security points", "Security catalogue", "Behaviour changes", "Not kept")
# the tables whose rows can be kept from the round before (`keep.AGENT_TABLES`): `Kept from` is their last column
_KEPT_TABLES = ("Verdicts", "Security points", "Security catalogue", "Behaviour changes")
# the columns that hold pointers, by table (`formats.review`: where `Kept from` is not the last column, nothing
# else does): the engine splits them on commas, so a `;` the model put between two is taken for part of a pointer
_POINTER_COLUMN = {"Verdicts": 2, "Security points": 1, "Behaviour changes": 1}
_SEMICOLON = re.compile(r";(?=\s*(?:(?:src|sig|code|test|doc|artifact):|[A-Z]+-[1-9]|none\b|;|$))")  # one in the name of a test stays
_QUESTION = re.compile(r"Q-[1-9][0-9]{0,8}")
PROSE = "Performance impact"
_VERDICTS = ("met", "partial", "not-met", "pending")
_LEVELS = ("block", "should-fix")
_FRAME = re.compile(r"^BEGIN frame (\S+)\n(`{3,})\n(.*?)\n\2\nEND frame \1$", re.MULTILINE | re.DOTALL)
_PARTS = re.compile(r"(?m)^(?=## )")
_FIELD = re.compile(r"- ([^:\n]+):")
_FIND = re.compile(r"## FIND-[0-9]+")
# the tables only the engine writes (`formats.review.MACHINE_TABLES`): the others the reviewer fills
_MACHINE_SECTIONS = ("## Machine results", "## Sensitive code readers", "## Acceptance", "## Decided by rules")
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
# a finding of the reviewer, as it gives it (the item of the report is written here from it)
_NEW_FINDING = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "level": {"type": "string", "enum": ["block", "should-fix"]},
        "location": {"type": "string"},
        "requirement": {"type": "string"},
        "items": {"type": "string"},
        "text": {"type": "string"},
    },
    "required": ["title", "level", "location", "requirement", "items", "text"],
    "additionalProperties": False,
}
REVIEW_KEYS = {"format", "merge", "capabilities", "findings", "new_findings", "tables", "prose"}
# an item of one of the work's artifacts, as the engine's `pointers.py` knows them (the prefixes it reads)
_ITEM = re.compile(r"(?:REQ|ALERT|Q|NOTICE|DEC|DES|TSK|OPS|FIND|EXC|CMT|DIR)-[1-9][0-9]{0,8}")


def schema(report: bool) -> Dict[str, Any]:
    """What `claude` is told to answer with (`--json-schema`): for a judge the shape the engine reads; for a review
    the parts of the frame it fills (D-201), the report is made here from them."""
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
        found["properties"]["merge"] = {"type": "string", "enum": ["merge", "do-not-merge"]}
        found["properties"]["new_findings"] = {"type": "array", "items": _NEW_FINDING}
        found["properties"]["tables"] = {
            "type": "object",
            "properties": {name: {"type": "string"} for name in REVIEWER_TABLES},
            "required": list(REVIEWER_TABLES),
            "additionalProperties": False,
        }
        found["properties"]["prose"] = {
            "type": "object",
            "properties": {PROSE: {"type": "string"}},
            "required": [PROSE],
            "additionalProperties": False,
        }
        found["required"] = ["format", "merge", "capabilities", "findings", "new_findings", "tables", "prose"]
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
    """Why `obj` is not an answer the engine reads (a judge), or not the parts of a report it fills (a review, D-201);
    None when it is (the engine checks the rest: the capabilities asked, whether the pointers resolve)."""
    wanted = REVIEW_KEYS if report else {"format", "capabilities", "findings"}
    if not isinstance(obj, dict) or set(obj) != wanted:
        return "kết quả không đúng hình: cần đúng các khóa %s" % ", ".join(sorted(wanted))
    if obj["format"] != 1:
        return "`format` phải là 1"
    if not isinstance(obj["capabilities"], list) or not isinstance(obj["findings"], list):
        return "`capabilities` và `findings` phải là danh sách"
    if report:
        if obj["merge"] not in ("merge", "do-not-merge"):
            return "`merge` phải là `merge` hay `do-not-merge`"
        made = obj["new_findings"]
        if not isinstance(made, list):
            return "`new_findings` phải là danh sách"
        for finding in made:
            if not isinstance(finding, dict) or set(finding) != {"title", "level", "location", "requirement", "items", "text"}:
                return "mỗi mục `new_findings` cần đúng các khóa title, level, location, requirement, items, text"
            if finding["level"] not in _LEVELS or not all(isinstance(finding[k], str) for k in finding):
                return "`level` của một phát hiện phải là `block` hay `should-fix`; các trường khác là chuỗi"
            if not all(finding[k].strip() for k in ("title", "location", "text")):
                return "phát hiện `%s`: `title`, `location` và `text` không được rỗng" % finding["title"][:40]
        tables, prose = obj["tables"], obj["prose"]
        if not isinstance(tables, dict) or set(tables) != set(REVIEWER_TABLES) or not all(isinstance(v, str) for v in tables.values()):
            return "`tables` cần đúng một chuỗi cho mỗi bảng: %s" % ", ".join("`%s`" % n for n in REVIEWER_TABLES)
        if not isinstance(prose, dict) or set(prose) != {PROSE} or not isinstance(prose[PROSE], str):
            return "`prose` cần đúng một chuỗi ở `%s`" % PROSE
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


_POINTED = re.compile(r"`\s*((?:code|test|doc|src|sig|artifact):[^`\n]*?|[A-Z]+-[1-9][0-9]{0,8})\s*`")


def _tidy(text: str) -> str:
    """What the model wrote around a pointer that is not the pointer: spaces, and the backticks it likes to put
    round one (`REQ-1`; a space after the `#` of a `doc:` anchor). The engine resolves none of those (D-198, D-201)."""
    found = _POINTED.sub(lambda m: m.group(1).strip(), text)
    return re.sub(r"(doc:[^#\s|,]+#)[ \t]+", r"\1", found)


def _cells(row: str) -> List[str]:
    return [_tidy(cell.strip()) for cell in row.strip().strip("|").split("|")]


def _one_line(text: str) -> str:
    return " ".join(text.split())


def _item(number: int, finding: Dict[str, str]) -> str:
    """A finding of the reviewer as an item of the report, in the shape of the frame's items."""
    return "\n".join(
        [
            "## FIND-%d — %s" % (number, _one_line(finding["title"])),
            "- Level: %s" % finding["level"],
            "- Location: %s" % _one_line(finding["location"]),
            "- Requirement: %s" % (", ".join(dict.fromkeys(_ITEM.findall(finding["requirement"]))) or "none"),
            "- By: agent",
            "- Items: %s" % _one_line(finding["items"]) if _one_line(finding["items"]) else "- Items: none",
            "- Choice: none",
            "",
            finding["text"].strip(),
        ]
    ) + "\n"


def _rows_of(text: str) -> List[str]:
    return [line.strip() for line in str(text).split("\n") if line.strip().startswith("|")]


def _kept_problem(section: str, frame: List[List[str]], rows: List[List[str]], dropped: Set[Tuple[str, str]]) -> Optional[str]:
    """What the engine refuses about conclusions kept from the round before (`CAP-verify-18`, as `keep.check` reads
    it): each kept row of the frame — its `Kept from` is not `none` — is there as it was, or in `Not kept` with a
    reason; no other row says it was kept."""
    kept = [row for row in frame if row and row[-1] != "none"]
    given = [tuple(row) for row in rows]
    for row in kept:
        label = "%s: %s" % (section, row[0])
        if tuple(row) not in given and (label, row[-1]) not in dropped:
            return (
                "dòng được giữ `%s` (lượt %s) phải còn nguyên — chép đúng cả ô `Kept from` — hoặc bỏ nó và ghi ở bảng"
                " `Not kept`: `| %s | %s | <lý do> |`" % (label, row[-1], label, row[-1])
            )
    for row in rows:
        if row[-1] != "none" and tuple(row) not in [tuple(k) for k in kept]:
            return "dòng `%s: %s` ghi `Kept from` mà không có trong danh sách được giữ: để `none`" % (section, row[0])
    return None


def _joined(cells: List[str]) -> str:
    return "| " + " | ".join(cells) + " |"


def _verdict_problem(row: List[str]) -> Optional[str]:
    """What CAP-verify-01 refuses in a row of `Verdicts`, as far as it can be told here: a `met` without a `test:`
    pointer has nothing that passed; a `pending` without the id of a question names nothing that waits (the engine
    looks the test and the question up)."""
    if len(row) < 4:
        return None
    req, verdict, pointers, questions = row[0], row[1], row[2], row[3]
    if verdict == "met" and not any(p.strip().startswith("test:") for p in pointers.split(",")):
        return "bảng `Verdicts`: `%s` phán `met` cần ít nhất một con trỏ `test:<file>::<tên>` của test đạt ở lượt cuối; không có thì phán `partial` hay `not-met` kèm phát hiện" % req
    if verdict == "pending" and not _QUESTION.search(questions):
        return "bảng `Verdicts`: `%s` phán `pending` phải nêu mã câu hỏi mở đang chờ ở cột `Questions` (như `Q-1`); không có câu hỏi nào đang chờ thì phán `partial` hay `not-met` kèm phát hiện" % req
    return None


def fill(frame: str, parts: Dict[str, Any]) -> Tuple[str, Optional[str]]:
    """The report the engine reads: `frame` with `parts` put where they belong (D-201). The title, the fields (but
    `Merge verdict`), every item of the frame and the machine's tables stay as they are; what the model wrote goes
    into the other tables, as new `FIND` items before `## Verdicts`, and as `## Performance impact` last. `( "", why )`
    when that cannot be done: the model is asked again with `why`, the engine never sees it."""
    whole = _parts(frame)
    title, _, fields = whole[0][1].partition("\n")
    head = ["- Merge verdict: " + parts["merge"] if line.startswith("- Merge verdict:") else line for line in fields.split("\n")]
    blocks = ["\n".join([title] + head).rstrip("\n")]
    used = [int(n) for heading, _ in whole[1:] for n in re.findall(r"^## FIND-([0-9]+)", heading)]
    made = "\n".join(_item(max(used, default=0) + 1 + n, finding) for n, finding in enumerate(parts["new_findings"]))
    placed = False
    verdicts: List[str] = []
    dropped_cells = [_cells(row) for row in _rows_of(parts["tables"]["Not kept"])]
    dropped = {(c[0], c[1]) for c in dropped_cells if len(c) >= 3 and c[2] not in ("", "none")}
    for heading, part in whole[1:]:
        name = heading[3:]
        if made and not placed and (name == "Verdicts" or name == PROSE):
            blocks.append(made.rstrip("\n"))
            placed = True
        if name == PROSE:
            continue  # written again below, from what the model gave
        if name in REVIEWER_TABLES:
            lines = [line for line in part.split("\n") if line.startswith("|")]
            if len(lines) < 2:
                blocks.append(part.rstrip("\n"))
                continue
            given = [line.strip() for line in str(parts["tables"][name]).split("\n")]
            given = [line for line in given if line and line.lower() != "none"]  # nothing to say: an empty table
            if any(not line.startswith("|") for line in given):
                return "", "bảng `%s`: chỉ các dòng bắt đầu bằng `|` (bảng không có gì thì để trống), không chữ nào khác" % name
            rows = [_tidy(row) for row in given]
            if name == "Not kept":  # only a conclusion of the agent's tables can be dropped; readers and acceptance are the machine's rows here
                rows = [row for row in rows if _cells(row) and any(_cells(row)[0].startswith("%s: " % s) for s in _KEPT_TABLES)]
            for row in rows:
                if row.count("|") != lines[0].count("|"):
                    return "", "bảng `%s`: dòng `%s` có %d cột, tiêu đề có %d" % (
                        name, row[:40], row.count("|") - 1, lines[0].count("|") - 1,
                    )
            cells = [_cells(row) for row in rows]
            if name in _POINTER_COLUMN:  # `;` between two pointers is the model's, not the engine's separator
                at = _POINTER_COLUMN[name]
                rows = [_joined([_SEMICOLON.sub(",", c) if n == at else c for n, c in enumerate(cells_row)]) for cells_row in cells]
                cells = [_cells(joined) for joined in rows]
            if name == "Verdicts":
                for req in [_cells(row)[0] for row in _rows(part)]:
                    mine = [row for row in cells if row[0] == req]
                    if len(mine) != 1:
                        return "", "bảng `Verdicts`: `%s` cần đúng một dòng" % req
                    if mine[0][1] not in _VERDICTS:
                        return "", "bảng `Verdicts`: phán của `%s` phải là một trong %s" % (req, ", ".join(_VERDICTS))
                for cells_row in cells:
                    why = _verdict_problem(cells_row)
                    if why is not None:
                        return "", why
                verdicts = [cells_row[1] for cells_row in cells]
            if name == "Behaviour changes" and any(len(c) > 1 and c[1].strip().lower() in ("", "none") for c in cells):
                return "", "bảng `Behaviour changes`: mỗi dòng cần con trỏ tới chỗ hành vi đó đã được định nghĩa (`code:…`, `doc:…`, `test:…`), không để `none`"
            if name in _KEPT_TABLES:
                why = _kept_problem(name, [_cells(row) for row in _rows(part)], cells, dropped)
                if why is not None:
                    return "", why
            blocks.append("\n".join([heading, "", lines[0], lines[1]] + rows))
        else:
            blocks.append(part.rstrip("\n"))
    if made and not placed:
        blocks.append(made.rstrip("\n"))
    prose = str(parts["prose"].get(PROSE, "")).strip()
    if prose:
        blocks.append("\n".join(["## " + PROSE, "", prose]))
    if parts["merge"] == "merge":
        if any(finding["level"] == "block" for finding in parts["new_findings"]):
            return "", "phán `merge` mà có phát hiện mức `block`: hoặc đổi mức phát hiện, hoặc phán `do-not-merge`"
        if any(said not in ("met", "pending") for said in verdicts):
            return "", "phán `merge` mà có yêu cầu chưa `met`: phán `do-not-merge`, hoặc sửa phán của yêu cầu"
        if not prose:
            return "", "phán `merge` mà `prose.%s` rỗng: ghi `none`, lý do, và một con trỏ `code:`" % PROSE
    return "\n\n".join(blocks) + "\n", None  # a blank line between the blocks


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


# what `claude` tells of an ask -> the name of the number in the line for the engine
_TOKENS = {"input_tokens": "input", "cache_creation_input_tokens": "input", "output_tokens": "output", "cache_read_input_tokens": "cached"}


def _unreachable(out: "subprocess.CompletedProcess[str]") -> bool:
    """Whether Claude Code failed, as against answered badly or used up a limit it was given (`error_max_turns`…)."""
    try:
        envelope = json.loads(out.stdout)
    except ValueError:
        envelope = None
    told = envelope if isinstance(envelope, dict) else {}
    return (out.returncode != 0 or told.get("is_error") is True) and not str(told.get("subtype")).startswith("error_max")


def _add_cost(spent: Dict[str, float], stdout: str) -> None:
    """Add what one ask cost, as its answer tells it; an answer that does not tell adds nothing."""
    try:
        envelope = json.loads(stdout)
    except ValueError:
        return
    if not isinstance(envelope, dict):
        return
    usd = envelope.get("total_cost_usd")
    if isinstance(usd, (int, float)) and not isinstance(usd, bool) and math.isfinite(usd) and usd >= 0:
        spent["usd"] = round(spent.get("usd", 0) + usd, 6)
    usage = envelope.get("usage")
    for key, name in _TOKENS.items():
        count = usage.get(key) if isinstance(usage, dict) else None
        if type(count) is int and count >= 0:
            spent[name] = spent.get(name, 0) + count


def answer(out: "subprocess.CompletedProcess[str]", mode: Mode, cwd: Path, package: str = "") -> Any:
    """The object in what `claude --output-format json` printed, or a string saying why there is none: a judge's
    result as it is; for a review, the object with the report made from the frame and the parts (D-201)."""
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
    if isinstance(found, dict) and isinstance(found.get("capabilities"), list):
        found["capabilities"] = [  # the pointers as the engine reads them, without what the model put round them
            {**cap, "pointers": [_tidy(pointer).strip() for pointer in cap.get("pointers", [])]} if isinstance(cap, dict) else cap
            for cap in found["capabilities"]
        ]
    why = check(found, mode.report, cwd)
    if why is not None:
        return why
    if mode.report:
        frame = _FRAME.search(package)
        if frame is None:
            return "gói rà không có khung (`BEGIN frame … END frame`): không có gì để điền"
        report, why = fill(frame.group(3), found)
        if why is not None:
            return why
        why = frame_problem(package, report)  # a guard on what was made, not on the model
        if why is not None:
            return why
        return {"format": 1, "report": report, "capabilities": found["capabilities"], "findings": found["findings"]}
    return found


TEMPORARY = 75  # the exit code that asks the engine to try again after a pause (spec SP13 §3)


class Unreachable(Exception):
    """Claude Code gave no answer at all (network, limits, an error on its side): the same call may work soon."""


def run(mode: Mode, package: str, program: str, cwd: Path) -> Optional[str]:
    """The one ```json block for the engine, or None after saying why on stderr; what it cost on stderr either way.
    `Unreachable` when Claude Code itself failed at the last ask."""
    spent: Dict[str, float] = {"asks": 0}
    try:
        return _run(mode, package, program, cwd, spent)
    finally:
        sys.stderr.write("aw-usage: %s\n" % json.dumps(spent))


def _run(mode: Mode, package: str, program: str, cwd: Path, spent: Dict[str, float]) -> Optional[str]:
    deadline = time.monotonic() + mode.budget
    again = ""
    failed = False
    for attempt in (1, 2):
        left = deadline - time.monotonic()
        if left < 20:
            break
        share = left if attempt == 2 else min(left - 20, max(60.0, mode.budget * 0.6))
        spent["asks"] += 1
        failed = False
        try:
            out = ask(program, command(mode, cwd), prompt(package, mode, again), cwd, share)
        except subprocess.TimeoutExpired:
            again = "quá %d giây" % share
        except OSError as e:
            again = "không chạy được claude: %s" % (e.strerror or type(e).__name__)
        else:
            _add_cost(spent, out.stdout)
            failed = _unreachable(out)
            if out.returncode != 0:
                again = "claude thoát mã %d: %s" % (out.returncode, _said(out.stderr or out.stdout))
            else:
                found = answer(out, mode, cwd, package)
                if not isinstance(found, str):
                    return "```json\n%s\n```\n" % json.dumps(found, ensure_ascii=False)
                again = found
                if attempt == 1 and mode.report:  # said, so that a round that took two asks can be told apart (D-201)
                    sys.stderr.write("claude.py (review): lần 1 không dùng được: %s; hỏi lại một lần\n" % again)
    sys.stderr.write("claude.py (%s): không có kết quả dùng được: %s\n" % (mode.name, again or "quá giờ"))
    if failed:
        raise Unreachable
    return None


def _program() -> Optional[str]:
    return os.environ.get("AW_CLAUDE") or shutil.which("claude")


def declared() -> Dict[str, str]:
    """The lines of `## Agent commands` for a machine that has Claude Code; none for one that does not."""
    if _program() is None:
        return {}
    call = "python3 aw/aw.py agent claude "
    return {"Judge": call + "judge", "Judge isolated": call + "judge-isolated", "Review": call + "review"}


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
    program = _program()
    if not program:
        print("claude.py: không thấy `claude` trong PATH (hay đặt AW_CLAUDE)", file=sys.stderr)
        return 2
    try:
        found = run(mode, package, program, Path.cwd())
    except Unreachable:
        return TEMPORARY
    if found is None:
        return 1
    sys.stdout.buffer.write(found.encode("utf-8"))
    sys.stdout.buffer.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
