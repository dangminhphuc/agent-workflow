"""Shared data for the checker tests: a valid work as files, and contexts over it without git spawns.

`context` writes the work into a plain directory: checkers read files through `ctx.work`, and git
only through `ctx.git`, which tests that need git point at one shared repo per module.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional, Sequence

import pytest

from aw import approvals
from aw.checks import Context, Finding
from aw.contract import Contract, load_contract
from aw.declaration import Loaded, parse_declaration
from aw.git import Git
from aw.state import State
from aw.store import WorkDir
from aw.text import normalise_str

from .conftest import declaration_text

NAME = "2026-11-30-khoa-tai-khoan"
BY = {"name": "Người Thử", "email": "thu@example.invalid"}
CONTRACT: Contract = load_contract()

WORK_ITEM = """# Work item
- Job type: feature
- Base: none
- Target: main

## Sources

| Source | Kind | Ref | Trust | Replaces |
|---|---|---|---|---|
| 1 | ticket | PROJ-42 | untrusted | none |
"""

SOURCE_1 = """# Source 1

## P1
> Khoá tài khoản sau 5 lần đăng nhập sai.

## P2
> Tài khoản quản trị không bị khoá.
"""

REQUIREMENTS = """# Requirements
- Proposed risk: normal
- Risk reason: chỉ đổi luồng đăng nhập
- Risk: none

## REQ-1 — Khoá sau 5 lần sai
- Sources: src:1.1, Q-1
- Durable: no

Sau 5 lần sai liên tiếp, tài khoản bị khoá.

### Criteria
- lần sai thứ 5 thì khoá

## Out of scope

| Paragraph | Reason |
|---|---|
| src:1.2 | việc khác lo tài khoản quản trị |

## No abuse cases

none

## Skipped stages

| Stage | Reason |
|---|---|
"""

QUESTIONS = """# Open questions

## Q-1
- Level: non-blocking
- Abuse case: no
- Assumption: khoá 15 phút
- Answer: none

Khoá bao lâu?
"""

OPTION_B = """
### Option B
Đếm trong bộ nhớ đệm: nhanh, mất khi khởi động lại.
"""

DESIGN = """# Design

## Existing code

- `src/app/*.py` — luồng đăng nhập

## Knowledge

none

## DEC-1 — Nơi lưu số lần sai
- Serves: REQ-1
- Chosen: A
- Durable: no

### Problem
Số lần sai phải sống qua các lần đăng nhập.

### Option A
Lưu trong bảng người dùng: thêm một cột.
""" + OPTION_B + """
## DES-1 — Khoá tài khoản
- Serves: REQ-1

Sau lần sai thứ năm, đặt cờ khoá cho tài khoản.
"""

TASK_PLAN = """# Task plan

## TSK-1 — Đếm lần sai và khoá
- Serves: REQ-1
- Based on: DEC-1
- Code: `src/app/**`
- Proof: python -m pytest --junitxml=.aw/junit.xml

Đếm số lần đăng nhập sai và khoá ở lần thứ năm.
"""

CHANGE_TABLES = (
    ("Outside plan", ("File", "Task", "Reason")),
    ("Modified tests", ("Test", "Action", "Reason")),
    ("Suppressions", ("Location", "Reason")),
    ("New dependencies", ("Name", "Version", "Decision or reason")),
    ("Library versions", ("Name", "Old", "New")),
    ("Knowledge", ("Item", "Document")),
    ("Tests", ("Requirement", "Test")),
)


def CHANGE_ROWS(**rows: List[List[str]]) -> str:  # noqa: N802
    """A `change.md`; a keyword (`Outside_plan`…) gives the rows of that table, the others have none."""
    out = ["# Change", ""]
    for name, columns in CHANGE_TABLES:
        out += ["## " + name, "", "| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
        out += ["| " + " | ".join(row) + " |" for row in rows.get(name.replace(" ", "_"), [])]
        out.append("")
    return "\n".join(out)


CHANGE = CHANGE_ROWS()

VALID: Dict[str, str] = {
    "work-item.md": WORK_ITEM,
    "sources/1.md": SOURCE_1,
    "requirements.md": REQUIREMENTS,
    "open-questions.md": QUESTIONS,
}


def loaded_declaration(**sections: str) -> Loaded:
    declaration, problems = parse_declaration(declaration_text(**sections))
    assert declaration is not None, problems
    return Loaded(declaration, [], True, "0" * 40)


def write_work(root: Path, files: Dict[str, Optional[str]]) -> WorkDir:
    """The work `NAME` under `root` with these files (None: left out)."""
    work = WorkDir(Git(root), NAME)
    for rel, text in files.items():
        if text is None:
            continue
        path = work.path.joinpath(*rel.split("/"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
    return work


def context(
    root: Path,
    changes: Optional[Dict[str, Optional[str]]] = None,
    records: Sequence[approvals.Record] = (),
    git: Optional[Git] = None,
    base: Optional[str] = None,
    declaration: Optional[Loaded] = None,
) -> Context:
    """A context over `VALID` with `changes` (path -> new text, None to delete)."""
    files: Dict[str, Optional[str]] = {**VALID, **(changes or {})}
    work = write_work(root, files)
    return Context(
        CONTRACT,
        git or Git(root),
        work,
        declaration if declaration is not None else loaded_declaration(),
        State(work.path),
        list(records),
        base,
    )


def record(kind: str, target: str, digest: str, at: str = "2026-11-30T10:00:00Z", **extra: object) -> approvals.Record:
    found = approvals.record(kind, target, digest, BY, extra=extra)
    found.at = at
    return found


def approve(ctx: Context, artifact: str, at: str = "2026-11-30T10:00:00Z") -> approvals.Record:
    """A record approving `artifact` as saved now, added to the context."""
    version = ctx.work.version(artifact)
    assert version is not None, artifact
    from aw.store import _parts

    found = record("approve", artifact, version, at)
    found.parts = _parts(ctx.work.texts(), artifact)
    ctx.records.append(found)
    return found


def answer(ctx: Context, qid: str, value: str, at: str = "2026-11-30T10:00:00Z") -> None:
    """Write the answer into `open-questions.md` and record it as `aw answer` does."""
    path = ctx.work.path / "open-questions.md"
    text = path.read_text(encoding="utf-8")
    head, _, rest = text.partition("## %s\n" % qid)
    before, _, after = rest.partition("- Answer: none\n")
    path.write_bytes(normalise_str(head + "## %s\n" % qid + before + "- Answer: %s\n" % value + after).encode("utf-8"))
    ctx._parsed.clear()
    doc = ctx.parsed("open-questions.md").doc
    assert doc is not None and ctx.parsed("open-questions.md").error is None, ctx.parsed("open-questions.md").error
    ctx.records.append(
        record("set", qid, doc.parts[qid], at, artifact="open-questions", values={"%s.Answer" % qid: value}, differs="no")
    )


def codes(findings: List[Finding]) -> List[str]:
    return [f.code for f in findings]
