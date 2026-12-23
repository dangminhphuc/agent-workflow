"""FIND-16 of D-206: every `D-NNN` cited in `src/`, `tests/` or `docs/specs/` must have its entry in `docs/decisions.md`.
A citation of a decision that was never written (FIND-13: `D-204`, `D-205` cited before they were in the log) is a
broken pointer; this test fails the CI run that carries it."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Set

REPO = Path(__file__).resolve().parents[2]
DECISIONS = REPO / "docs" / "decisions.md"
ROOTS = ("src", "tests", "docs/specs")
SUFFIXES = {".py", ".md", ".txt", ".json"}
SKIP_DIRS = {"__pycache__"}
# this file holds made-up ids as fixtures; the real scan must not read them as citations
SKIP_FILES = {"test_decision_refs.py"}
HEADING = re.compile(r"^### (D-\d{3,}) ", re.MULTILINE)
CITED = re.compile(r"(?<![A-Za-z0-9])(D-\d{3,})\b")


def defined(decisions: Path) -> Set[str]:
    """The ids that have a heading `### D-NNN — …` in the log."""
    return set(HEADING.findall(decisions.read_text(encoding="utf-8")))


def cited(roots: List[Path]) -> Dict[str, List[str]]:
    """Each cited id, with the files (relative to the root that holds them) that cite it."""
    found: Dict[str, List[str]] = {}
    for root in roots:
        for path in sorted(root.rglob("*")):
            if not path.is_file() or path.suffix not in SUFFIXES or SKIP_DIRS & set(path.parts) or ".egg-info" in str(path) or path.name in SKIP_FILES:
                continue
            text = path.read_text(encoding="utf-8")
            for number in sorted(set(CITED.findall(text))):
                found.setdefault(number, []).append(str(path.relative_to(root.parent)))
    return found


def missing(decisions: Path, roots: List[Path]) -> Dict[str, List[str]]:
    have = defined(decisions)
    return {n: files for n, files in cited(roots).items() if n not in have}


def test_every_cited_decision_is_written_down() -> None:
    have = defined(DECISIONS)
    assert len(have) > 100, "the log must be read: only %d headings found" % len(have)
    gone = missing(DECISIONS, [REPO / r for r in ROOTS])
    assert not gone, "cited but not in docs/decisions.md: %s" % ", ".join(
        "%s (%s)" % (n, ", ".join(sorted(set(files))[:3])) for n, files in sorted(gone.items())
    )


def test_the_check_catches_a_citation_without_an_entry(tmp_path: Path) -> None:
    """The check itself: a citation of an id with no heading is found, one with a heading is not."""
    log = tmp_path / "decisions.md"
    log.write_text("# Quyết định\n\n### D-001 — có mục\n- nội dung\n\n### D-002 — có mục\n", encoding="utf-8")
    src = tmp_path / "src"
    (src / "pkg").mkdir(parents=True)
    (src / "pkg" / "a.py").write_text("# theo D-001 và D-009\n", encoding="utf-8")
    (src / "pkg" / "b.md").write_text("xem D-002\n", encoding="utf-8")
    (src / "pkg" / "skip.bin").write_text("D-404\n", encoding="utf-8")
    assert missing(log, [src]) == {"D-009": ["src/pkg/a.py"]}


def test_a_word_containing_the_pattern_is_not_a_citation(tmp_path: Path) -> None:
    log = tmp_path / "decisions.md"
    log.write_text("### D-001 — có mục\n", encoding="utf-8")
    src = tmp_path / "src"
    src.mkdir()
    (src / "a.py").write_text("ID-123 và XD-456 và D-NNN\n", encoding="utf-8")
    assert missing(log, [src]) == {}
