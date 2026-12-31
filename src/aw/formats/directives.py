"""`directives.md`: what the person said about a work after its scope was approved (spec SP10 §5.4).

Not an artifact of the interface. The engine alone writes it: each `DIR-n` with the words as they were said, and, when
the agent has said what they are (`aw directive`), that reading and what stood at that moment.
"""

from __future__ import annotations

from aw.formats.schema import TITLE_NONE, FieldSpec, FileSpec, ItemSpec

UNKNOWN = "unknown"
QUESTION, CHANGE, SOURCE, PAUSE, CANCEL, NEW_WORK = "question", "change", "source", "pause", "cancel", "new-work"
MEANINGS = (QUESTION, CHANGE, SOURCE, PAUSE, CANCEL, NEW_WORK)

DIRECTIVES = FileSpec(
    kind="directives",
    title="Directives",
    items=(
        ItemSpec(
            "DIR",
            fields=(
                FieldSpec("At"),
                FieldSpec("Meaning", values=(UNKNOWN, *MEANINGS)),
                FieldSpec("On"),
                FieldSpec("Against"),
                FieldSpec("From"),
                FieldSpec("Objection", required=False),
                FieldSpec("Before", required=False),  # what it was read as before the person said it again
                FieldSpec("Unchanged", required=False),  # the artifacts saved again as they were, for these words
            ),
            quote=True,
            title=TITLE_NONE,
        ),
    ),
)
