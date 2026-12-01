"""`task-plan.md` (spec SP3a §5.4): the order of the `TSK` in the file is the order of work; the state of
a task is in `state.json`, never here."""

from __future__ import annotations

from aw.formats.schema import TITLE_REQUIRED, FieldSpec, FileSpec, ItemSpec

TASK_PLAN = FileSpec(
    kind="task-plan",
    title="Task plan",
    items=(
        ItemSpec(
            "TSK",
            fields=(
                FieldSpec("Serves", required=False),
                FieldSpec("Fixes", required=False),
                FieldSpec("Based on", required=False),
                FieldSpec("Code"),
                FieldSpec("Proof"),
                FieldSpec("Over threshold reason", required=False),
            ),
            title=TITLE_REQUIRED,
        ),
    ),
)
