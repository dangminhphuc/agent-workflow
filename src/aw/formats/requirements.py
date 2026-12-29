"""`requirements.md` and `open-questions.md` (spec SP3a §5.4)."""

from __future__ import annotations

from aw.formats.schema import TITLE_REQUIRED, FieldSpec, FileSpec, ItemSpec, ProseSpec, SectionSpec, TableSpec

RISK_LEVELS = ("high", "normal")
QUESTION_LEVELS = ("blocking", "review-blocking", "non-blocking")
YES_NO = ("yes", "no")
NONE = "none"

REQUIREMENTS = FileSpec(
    kind="requirements",
    title="Requirements",
    head=(
        FieldSpec("Proposed risk", values=RISK_LEVELS),
        FieldSpec("Risk reason"),
        FieldSpec("Risk", values=RISK_LEVELS, human=True, default=NONE),
    ),
    items=(
        ItemSpec(
            "REQ",
            fields=(
                FieldSpec("Sources"),
                FieldSpec("Kind", required=False, values=("preserve", "restructure", "performance")),
                FieldSpec("Target", required=False),
                FieldSpec("Property", required=False),
                FieldSpec("Durable", values=YES_NO, human=True, default="no"),
            ),
            subsections=("Criteria",),
            title=TITLE_REQUIRED,
        ),
        ItemSpec(
            "ALERT",
            fields=(
                FieldSpec("Paragraph"),
                FieldSpec("Resolution", values=("not-followed", "legitimate"), human=True, default=NONE),
            ),
        ),
    ),
    sections=(
        TableSpec("Out of scope", ("Paragraph", "Reason")),
        ProseSpec("No abuse cases"),
        TableSpec("Skipped stages", ("Stage", "Reason")),
        SectionSpec(
            "Escaped defect",
            required=False,  # bugfix only; CAP-require-12 checks that
            fields=(
                FieldSpec("Caused by earlier change", values=("yes", "no", "unknown")),
                FieldSpec("Change", required=False),
                FieldSpec("Missed by", required=False),
                FieldSpec("Why", required=False),
                FieldSpec("Proposal", required=False),
            ),
        ),
    ),
)

OPEN_QUESTIONS = FileSpec(
    kind="open-questions",
    title="Open questions",
    items=(
        ItemSpec(
            "Q",
            fields=(
                FieldSpec("Level", values=QUESTION_LEVELS),
                FieldSpec("Abuse case", values=YES_NO),
                FieldSpec("Assumption"),
                FieldSpec("Answer", human=True, default=NONE),
            ),
        ),
    ),
)
