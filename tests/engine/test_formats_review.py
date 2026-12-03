"""`review/<n>.md` (SP4c1 Task 1)."""

from __future__ import annotations

from pathlib import Path

from aw.formats import REVIEW, spec_for
from aw.formats.read import parse, render
from aw.git import Git
from aw.store import WorkDir, artifact_of, save_files

from .test_store import work  # noqa: F401

TABLES = {
    "Verdicts": "| Requirement | Verdict | Pointers | Questions | Kept from |",
    "Security points": "| Kind | Pointers | Kept from |",
    "Security catalogue": "| Category | Result | Pointers or reason | Kept from |",
    "Behaviour changes": "| Change | Pointers | Kept from |",
    "Machine results": "| Kind | Result | Detail |",
    "Sensitive code readers": "| Name | Kept from |",
    "Acceptance": "| Name | Words | Kept from |",
    "Not kept": "| Conclusion | Round | Reason |",
}


def report(n: int = 1, finds: str = "", rows: dict[str, str] | None = None) -> str:
    out = ["# Review %d" % n, "", "- Change version: sha256:ab", "- Base: none", "- Merge verdict: do-not-merge", ""]
    if finds:
        out += [finds, ""]
    for name, header in TABLES.items():
        rule = "|" + "---|" * (header.count("|") - 1)
        out += ["## " + name, "", header, rule]
        if rows and name in rows:
            out.append(rows[name])
        out.append("")
    return "\n".join(out)


def find(number: int, by: str = "agent", level: str = "block") -> str:
    return (
        "## FIND-%d — lỗi\n- Level: %s\n- Location: src/a.py\n- Requirement: none\n- By: %s\n- Items: none\n- Choice: none\n\nMô tả."
        % (number, level, by)
    )


def put(work: WorkDir, rel: str, text: str) -> list[str]:
    return save_files(work, {rel: text}, "aw: thử").messages()


def test_review_format_round_trips() -> None:
    text = report(1, find(1))
    doc, problems = parse(REVIEW, text, "review/1.md")
    assert problems == []
    assert parse(REVIEW, render(doc), "review/1.md")[0].parts == doc.parts


def test_review_name_refuses_leading_zero() -> None:
    assert spec_for("review/1.md") is REVIEW
    assert spec_for("review/10.md") is REVIEW
    for name in ("review/0.md", "review/01.md", "review/a.md", "review.md"):
        assert spec_for(name) is None, name
    assert artifact_of("review/3.md") == "review-report"


def test_review_version_is_highest_number(work: WorkDir) -> None:  # noqa: F811
    assert put(work, "review/2.md", report(2)) == []
    second = work.version("review-report")
    assert put(work, "review/10.md", report(10)) == []
    tenth = work.version("review-report")
    assert tenth != second
    assert put(work, "review/2.md", report(2, find(1))) == []
    assert work.version("review-report") == tenth


def test_agent_cannot_write_machine_finding(work: WorkDir) -> None:  # noqa: F811
    assert any("chỉ máy ghi" in m for m in put(work, "review/1.md", report(1, find(1, by="machine"))))


def test_agent_cannot_edit_machine_finding(work: WorkDir) -> None:  # noqa: F811
    text = report(1, find(1, by="machine"))
    assert save_files(work, {"review/1.md": text}, "aw: khung", engine=True).ok
    assert put(work, "review/1.md", text) == []
    assert any("chỉ máy ghi" in m for m in put(work, "review/1.md", text.replace("Mô tả.", "Khác.")))
    assert any("chỉ máy ghi" in m for m in put(work, "review/1.md", report(1)))
    assert any("chỉ máy ghi" in m for m in put(work, "review/1.md", text.replace("- By: machine", "- By: agent")))


def test_agent_cannot_edit_machine_results(work: WorkDir) -> None:  # noqa: F811
    row = {"Machine results": "| e2e | pass | ok |"}
    assert any("Machine results" in m for m in put(work, "review/1.md", report(1, rows=row)))


def test_agent_cannot_write_acceptance(work: WorkDir) -> None:  # noqa: F811
    for name, row in (("Acceptance", "| An | ok | none |"), ("Sensitive code readers", "| An | none |")):
        assert any(name in m for m in put(work, "review/1.md", report(1, rows={name: row}))), name


def test_find_ids_unique_over_rounds(work: WorkDir) -> None:  # noqa: F811
    assert put(work, "review/1.md", report(1, find(1) + "\n\n" + find(2))) == []
    assert put(work, "review/2.md", report(2, find(2) + "\n\n" + find(3))) == []
    assert any("FIND-" in m for m in put(work, "review/3.md", report(3, find(5))))


def test_later_labels() -> None:
    from aw.checks.registry import SLICE
    from aw.cli import LATER_COMMANDS

    assert (SLICE["verify"], SLICE["deploy"], SLICE["operate"]) == ("SP4c1", "SP4c2", "SP4d")
    assert set(LATER_COMMANDS.values()) == {"SP4c2"}
