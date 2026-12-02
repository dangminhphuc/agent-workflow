"""`change.md` (spec SP3a §5.4, SP4b2 §5.8): the statement that goes with the change, one table per part.

The change itself is the code; this file says what is outside the plan, which tests were touched, which
suppressions and dependencies were added, and which tests keep which requirement.
"""

from __future__ import annotations

from aw.formats.schema import FileSpec, TableSpec

# `Action` of `Modified tests`: `modified`, `deleted` or `renamed <new name>`
CHANGE = FileSpec(
    kind="change",
    title="Change",
    sections=(
        TableSpec("Outside plan", ("File", "Task", "Reason")),
        TableSpec("Modified tests", ("Test", "Action", "Reason")),
        TableSpec("Suppressions", ("Location", "Reason")),
        TableSpec("New dependencies", ("Name", "Version", "Decision or reason")),
        TableSpec("Library versions", ("Name", "Old", "New")),
        TableSpec("Knowledge", ("Item", "Document")),
        TableSpec("Tests", ("Requirement", "Test")),
    ),
)
