"""Artifact formats: each kind of file declared once (spec SP4a §5.1, F3)."""

from __future__ import annotations

import re
from typing import Dict, Optional

from aw.formats.change import CHANGE
from aw.formats.comments import COMMENTS
from aw.formats.delivery import DELIVERY, DELIVERY_RESULT
from aw.formats.design import DESIGN
from aw.formats.directives import DIRECTIVES
from aw.formats.operate import OPERATIONAL_FEEDBACK
from aw.formats.requirements import OPEN_QUESTIONS, REQUIREMENTS
from aw.formats.review import REVIEW
from aw.formats.schema import FileSpec
from aw.formats.task_plan import TASK_PLAN
from aw.formats.work_item import SOURCE, WORK_ITEM

__all__ = [
    "CHANGE",
    "COMMENTS",
    "DELIVERY",
    "DELIVERY_RESULT",
    "DESIGN",
    "DIRECTIVES",
    "OPEN_QUESTIONS",
    "OPERATIONAL_FEEDBACK",
    "REQUIREMENTS",
    "REVIEW",
    "SOURCE",
    "TASK_PLAN",
    "WORK_ITEM",
    "ARTIFACT_FILES",
    "SAVEABLE",
    "spec_for",
    "source_path",
    "review_path",
    "review_number",
]

# file in the work directory -> its format
ARTIFACT_FILES: Dict[str, FileSpec] = {
    "work-item.md": WORK_ITEM,
    "requirements.md": REQUIREMENTS,
    "open-questions.md": OPEN_QUESTIONS,
    "design.md": DESIGN,
    "task-plan.md": TASK_PLAN,
    "change.md": CHANGE,
    "delivery.md": DELIVERY,
    "comments.md": COMMENTS,
    "directives.md": DIRECTIVES,
    "operational-feedback.md": OPERATIONAL_FEEDBACK,
}
# those `aw save` takes: what the person said is written by the engine alone
SAVEABLE = tuple(sorted(name for name, spec in ARTIFACT_FILES.items() if spec is not DIRECTIVES))
_SOURCE_PATH = re.compile(r"sources/([1-9][0-9]*)\.md")


def source_path(number: int) -> str:
    return "sources/%d.md" % number


_REVIEW_PATH = re.compile(r"review/([1-9][0-9]{0,5})\.md")


def review_path(number: int) -> str:
    return "review/%d.md" % number


def review_number(rel: str) -> Optional[int]:
    """The round of a report path `review/<n>.md`; None for any other path."""
    found = _REVIEW_PATH.fullmatch(rel)
    return int(found.group(1)) if found else None


def spec_for(rel: str) -> Optional[FileSpec]:
    """The format of a file of the work directory (path relative to it, with `/`); None if it has none."""
    if _SOURCE_PATH.fullmatch(rel):
        return SOURCE
    if review_number(rel) is not None:
        return REVIEW
    return ARTIFACT_FILES.get(rel)
