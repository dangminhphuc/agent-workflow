"""`aw source add` and the marks a terminal sends around a multi-line paste (spec SP3b §5.2; D-172 finding 5).

The reproduction test lives in its own file: INV-008 runs it on the unchanged code, and the file must be new.
"""

from __future__ import annotations

from aw import work
from aw.git import Git
from aw.store import WorkDir

from .conftest import FakeConsole

NAME = "2026-11-30-khoa-tai-khoan"


def started(git: Git) -> WorkDir:
    return work.current(Git(work.start(git, NAME, "main")))


def person(*lines: str) -> FakeConsole:
    return FakeConsole([*lines, "."])


def test_source_add_drops_bracketed_paste_markers(declared_repo: Git) -> None:
    """A multi-line paste carries ESC[200~ / ESC[201~ from the terminal: they are not the person's words."""
    item = started(declared_repo)
    start, end = "\x1b[200~", "\x1b[201~"
    work.add_person_source(item, person("trước %sdán nhiều dòng%s" % (start, end), "dòng hai%s" % end))
    saved = item.read("sources/1.md")
    assert saved is not None and start not in saved and end not in saved
    assert "> trước dán nhiều dòng" in saved and "> dòng hai" in saved


def test_source_add_keeps_text_without_markers_byte_for_byte(declared_repo: Git) -> None:
    item = started(declared_repo)
    work.add_person_source(item, person("Dòng một, có é.", "Dòng hai: [x] ~ ^"))
    saved = item.read("sources/1.md")
    assert saved is not None and "> Dòng một, có é." in saved and "> Dòng hai: [x] ~ ^" in saved
