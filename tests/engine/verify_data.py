"""A work at `verify` for the checkers: a change after the base, round 1 opened, a report that can merge."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

import aw
from aw import evidence, machine_runs, review
from aw.checks import Context
from aw.formats.read import render
from aw.git import Git
from aw.state import State
from aw.store import save_files
from aw.text import normalise_str

from .implement_data import SCANS_ON
from .checks_data import CONTRACT, REQUIREMENTS, TASK_PLAN, WORK_ITEM, context, loaded_declaration

TEST_POINTER = "test:tests/test_a.py::test_lock"
MET = ["REQ-1", "met", "code:src/app/a.py#L1-L1, " + TEST_POINTER, "none", "none"]
IMPACT = "none — chỉ đổi một nhánh điều kiện, không thêm vòng lặp. code:src/app/a.py#L1-L1"
FIND = "## FIND-%d — tên\n- Level: %s\n- Location: a\n- Requirement: REQ-1\n- By: %s\n- Items: %s\n- Choice: none\n\nMô tả.\n"


def finding(number: int, level: str = "block", by: str = "agent", items: str = "none") -> str:
    return FIND % (number, level, by, items)


class Verify:
    def __init__(
        self, repo: Git, work_item: str = WORK_ITEM, requirements: str = REQUIREMENTS,
        files: Optional[Dict[str, str]] = None, tests: str = "passed", test_name: str = "tests.test_a::test_lock",
        **sections: str,
    ) -> None:
        self.repo = repo
        self.write(".gitignore", ".aw/\n")
        self.write("requirements.txt", "requests==2.0.0\n")
        self.base = repo.head("HEAD")
        wanted = {"src/app/a.py": "def lock():\n    return 1\n", "tests/test_a.py": "def test_lock():\n    pass\n"}
        wanted.update(files or {})
        for rel, text in wanted.items():
            self.write(rel, text)
        sections.setdefault("Security_scans", SCANS_ON)  # the lister of Python dependencies, as `implement_data` declares it
        self.declaration = loaded_declaration(**sections)
        work: Dict[str, Optional[str]] = {"work-item.md": work_item, "requirements.md": requirements, "task-plan.md": TASK_PLAN}
        first = context(repo.root, work, git=repo, base=self.base, declaration=self.declaration)
        self.work = first.work
        self.records: List[Any] = []
        assert save_files(self.work, {"requirements.md": requirements}, "aw: yêu cầu", keep_drafts=True).ok
        head = repo.head("HEAD")
        assert head is not None
        run = {"commit": head, "change_version": repo.change_version(head), "broken": False, "problem": None,
               "tests": {test_name: tests}, "commands": []}
        ctx = self.ctx()
        evidence.save(ctx, "test", {"base": {"status": "none", "tests": {}, "broken": False}, "change": run}, "aw: test")
        evidence.save(ctx, "security", {"change_version": repo.change_version(head), "scanner": aw.__version__, "scan_format": evidence.SECURITY_FORMAT, "findings": [], "groups": {}}, "aw: quét")
        review.open_round(self.ctx())

    def write(self, rel: str, text: str) -> None:
        path = self.repo.root.joinpath(*rel.split("/"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        self.repo.commit([rel], "đổi " + rel)

    def ctx(self) -> Context:
        state = self.work.state() if (self.work.path / "state.json").exists() else State(self.work.path)
        return Context(CONTRACT, self.repo, self.work, self.declaration, state, self.records, self.base)

    def report(
        self, merge: str = "merge", finds: str = "", impact: Optional[str] = IMPACT, **tables: List[List[str]]
    ) -> None:
        """The report of round 1; by default one that can merge."""
        doc = review.doc(self.ctx(), 1)
        assert doc is not None
        rows = {"Verdicts": [MET], "Security_points": [["điểm vào", "code:src/app/a.py#L1-L1", "none"]]}
        rows.update(tables)
        for name, found in rows.items():
            section = name.replace("_", " ")
            columns = next(s.columns for s in doc.spec.sections if s.name == section)
            assert columns is not None
            doc.tables[section] = [dict(zip(columns, row)) for row in found]
        doc.head["Merge verdict"] = merge
        text = re.sub(r"(?ms)^## (?:(?:FIND|EXC)-\d+|Performance impact)\b.*?(?=^## |\Z)", "", render(doc))
        if finds:
            text = text.replace("## Verdicts", finds + "\n## Verdicts", 1)
        if impact is not None:
            text += "\n## Performance impact\n\n%s\n" % impact
        saved = save_files(self.work, {review.path(1): normalise_str(text)}, "aw: rà", keep_drafts=True, engine=True)
        assert saved.ok, saved.messages()

    def machine(self, blocked: Optional[Dict[str, str]] = None) -> None:
        ctx = self.ctx()
        entry = {**review.rounds(ctx)["1"], "machine": {"key": machine_runs.key(ctx), "rows": [], "blocking": blocked or {}, "findings": {}}}
        evidence.save(ctx, "review", {"rounds": {"1": entry}}, "aw: kết quả máy")
