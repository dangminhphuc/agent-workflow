"""`delivery.md` and `delivery-result.md` (spec SP3a §5.4, SP4c2 §5.7).

`delivery.md` is before the merge: the person's `Release` and the rollback they confirm. `delivery-result.md`
is after it, written by the engine on the records branch (`aw-records`).
"""

from __future__ import annotations

from aw.formats.schema import FieldSpec, FileSpec, ProseSpec

NONE = "none"
YES, NO = "yes", "no"
FAST_FORWARD, MERGE_COMMIT, CONTENT = "fast-forward", "merge-commit", "content"

# `Release` holds `none` until the person sets it, then `yes` or `no: <reason>`
DELIVERY = FileSpec(
    kind="delivery",
    title="Delivery",
    head=(
        FieldSpec("Release", values=(YES, NO), human=True, default=NONE),
        FieldSpec("Environment", required=False),
    ),
    sections=(ProseSpec("Rollback"),),
)

DELIVERY_RESULT = FileSpec(
    kind="delivery-result",
    title="Delivery result",
    head=(
        FieldSpec("Merged version"),
        FieldSpec("Merge commit"),
        FieldSpec("Merged by"),
        FieldSpec("Merged with", required=False),  # the engine, in which command of the person; missing: they did it
        FieldSpec("Detected", values=(FAST_FORWARD, MERGE_COMMIT, CONTENT)),
        FieldSpec("Commit author"),
        FieldSpec("Mismatch", required=False),
        FieldSpec("Released version", default=NONE),
        FieldSpec("Released commit", required=False, default=NONE),  # holds the merge commit (SP6a)
        FieldSpec("Released at", required=False, default=NONE),  # UTC, written by the machine (from `release`, SP6a)
        FieldSpec("Rolled back", required=False, default=NONE),  # `none`, or why, written by the machine (SP6a)
    ),
)
