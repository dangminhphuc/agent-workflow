"""`review/<n>.md`, the report of one round of review (spec SP3a §5.4, SP4c1 §5)."""

from __future__ import annotations

from aw.formats.schema import TITLE_REQUIRED, FieldSpec, FileSpec, ItemSpec, ProseSpec, TableSpec

NONE = "none"
MERGE, DO_NOT_MERGE = "merge", "do-not-merge"
BLOCK, SHOULD_FIX = "block", "should-fix"
MACHINE = "machine"

# what only the engine writes: these tables, and the findings with `By: machine`
DECIDED = "Decided by rules"  # only in a report that has some (`aw.ruled`)
MACHINE_TABLES = ("Machine results", "Sensitive code readers", "Acceptance", DECIDED)

REVIEW = FileSpec(
    kind="review-report",
    title="Review <n>",
    head=(
        FieldSpec("Change version"),
        FieldSpec("Base"),
        FieldSpec("Merge verdict", values=(MERGE, DO_NOT_MERGE)),
    ),
    items=(
        ItemSpec(
            "FIND",
            fields=(
                FieldSpec("Level", values=(BLOCK, SHOULD_FIX)),
                FieldSpec("Location"),
                FieldSpec("Requirement"),
                FieldSpec("By", values=("agent", MACHINE)),
                FieldSpec("Items"),
                FieldSpec("Choice", values=("fix", "skip"), human=True, default=NONE),
            ),
            title=TITLE_REQUIRED,
        ),
        ItemSpec("EXC", fields=(FieldSpec("Item"), FieldSpec("Reason")), body_required=False),
    ),
    sections=(
        TableSpec("Verdicts", ("Requirement", "Verdict", "Pointers", "Questions", "Kept from")),
        TableSpec("Security points", ("Kind", "Pointers", "Kept from")),
        TableSpec("Security catalogue", ("Category", "Result", "Pointers or reason", "Kept from")),
        TableSpec("Behaviour changes", ("Change", "Pointers", "Kept from")),
        TableSpec("Machine results", ("Kind", "Result", "Detail")),
        TableSpec("Sensitive code readers", ("Name", "Kept from")),
        TableSpec("Acceptance", ("Name", "Words", "Kept from")),
        TableSpec("Not kept", ("Conclusion", "Round", "Reason")),
        TableSpec(DECIDED, ("Item", "Decision", "Rule", "Reason", "At"), required=False),
        ProseSpec("Performance impact", required=False),
    ),
)
