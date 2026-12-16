"""`operational-feedback.md` (spec SP3a §5.4, SP4d3 §5.3): what production showed in the watch window.

The person sets `Window`; the agent writes each `OPS-n` with its `Source` (a stored signal, `sig:<round>.<id>`,
or `delivery-result` for a release rolled back at `deploy`); only the person writes `Rollback` and `Decision`; only the machine writes `Rolled back at`.
"""

from __future__ import annotations

from aw.formats.schema import FieldSpec, FileSpec, ItemSpec

NONE = "none"
NEW_WORK, DISMISS = "new-work", "dismiss"
DELIVERY_RESULT_SOURCE = "delivery-result"

OPERATIONAL_FEEDBACK = FileSpec(
    kind="operational-feedback",
    title="Operational feedback",
    head=(FieldSpec("Window", human=True, default=NONE),),
    items=(
        ItemSpec(
            "OPS",
            fields=(
                FieldSpec("Source"),
                FieldSpec("Requirement"),
                FieldSpec("Rollback", values=("yes", "no"), human=True, default=NONE),
                FieldSpec("Decision", values=(NEW_WORK, DISMISS), human=True, default=NONE),
                FieldSpec("Rolled back at", required=False, default=NONE),  # the machine's, from a `release` report
            ),
        ),
    ),
)
