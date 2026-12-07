"""`comments.md`, the comments of a PR reviewer (spec SP3a §5.4, SP4c2 §5.5).

Not an artifact of the interface. The engine writes each `CMT-n` with its verbatim text; the agent fills
`Author`, `Link`, `Location`, `Proposed` and `Reply`; only the person writes `Decision`.
"""

from __future__ import annotations

from aw.formats.schema import TITLE_NONE, FieldSpec, FileSpec, ItemSpec

NONE, UNKNOWN = "none", "unknown"
QUESTION, CODE, REQUIREMENT = "question", "code", "requirement"
FIX, SKIP, REPLY = "fix", "skip", "reply"

COMMENTS = FileSpec(
    kind="comments",
    title="Comments",
    items=(
        ItemSpec(
            "CMT",
            fields=(
                FieldSpec("Author"),
                FieldSpec("Link"),
                FieldSpec("Location"),
                FieldSpec("Proposed", values=(QUESTION, CODE, REQUIREMENT, UNKNOWN)),
                FieldSpec("Decision", values=(FIX, SKIP, REPLY), human=True, default=NONE),
                FieldSpec("Reply", required=False),
            ),
            quote=True,
            title=TITLE_NONE,
        ),
    ),
)
