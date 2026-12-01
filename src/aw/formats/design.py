"""`design.md` (spec SP3a §5.4).

The format does not ask for a `DES` or for `## Trust boundaries`: a `high` design is saved with only
its decisions while the person chooses (spec SP4b1 §5.3); the checkers ask for them.
"""

from __future__ import annotations

from aw.formats.requirements import YES_NO
from aw.formats.schema import TITLE_REQUIRED, FieldSpec, FileSpec, ItemSpec, ProseSpec

DESIGN = FileSpec(
    kind="design",
    title="Design",
    items=(
        ItemSpec(
            "DEC",
            fields=(
                FieldSpec("Serves"),
                FieldSpec("Chosen"),
                FieldSpec("Durable", values=YES_NO, human=True, default="no"),
            ),
            subsections=("Problem",),
            optional=("Reason", "Critique"),
            lettered="Option",
            body_required=False,
            title=TITLE_REQUIRED,
        ),
        ItemSpec("DES", fields=(FieldSpec("Serves"),), title=TITLE_REQUIRED),
    ),
    sections=(
        ProseSpec("Existing code"),
        ProseSpec("Knowledge"),
        ProseSpec("Trust boundaries", required=False, subheadings=True),
    ),
)
