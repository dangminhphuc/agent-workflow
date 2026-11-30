"""`work-item.md` and `sources/<n>.md` (spec SP3a §5.4)."""

from __future__ import annotations

from aw.formats.schema import TITLE_NONE, FieldSpec, FileSpec, ItemSpec, TableSpec

SOURCE_COLUMNS = ("Source", "Kind", "Ref", "Trust", "Replaces")
# the one bound of a source number, for the table, the file names, the record and the allocator
MAX_SOURCE_NUMBER = 999999
SOURCE_NUMBER = r"[1-9][0-9]{0,5}"

WORK_ITEM = FileSpec(
    kind="work-item",
    title="Work item",
    head=(
        FieldSpec("Job type"),  # the set lives in the contract; CAP-plan-01 checks it
        FieldSpec("Base"),
        FieldSpec("Target"),
    ),
    sections=(TableSpec("Sources", SOURCE_COLUMNS),),
    items=(ItemSpec("NOTICE", fields=(FieldSpec("Paragraph"),), machine=True),),
)

SOURCE = FileSpec(
    kind="source",
    title="Source <n>",
    items=(ItemSpec("P", joiner="", counted=False, quote=True, title=TITLE_NONE),),
)
