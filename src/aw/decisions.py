"""The marks of one decision of a design (spec SP3a §5.7, SP4b1 §5.3).

Three digests of a `DEC`, each leaving out what may change under that mark:

- kept (`confirm`): all but `Durable` — the person's word on the decision as they read it;
- choice (`set`, in a `high` job): also not `### Critique`, which the agent writes after the choice;
- body: the decision as it was put to the person, without what choosing added. While it is the same,
  the choice stands; once it differs, the agent takes the choice out and the person chooses again.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Sequence

from aw import approvals
from aw.formats.read import Doc
from aw.text import digest, normalise_str

if TYPE_CHECKING:
    from aw.checks import Context

CHOICE = ":choice"  # `DEC-n:choice` is the target of the record of a choice


def _digest(doc: Doc, dec: str, fields: Sequence[str], parts: Sequence[str]) -> str:
    """The digest of the decision `dec` without these fields and subsections."""
    item = doc.item(dec)
    if item is None:
        raise KeyError(dec)
    held = {
        "id": item.id,
        "title": item.title,
        "fields": {k: v for k, v in item.fields.items() if k not in fields},
        "subsections": {k: v for k, v in item.subsections.items() if k not in parts},
        "body": item.body,
    }
    return digest(normalise_str(json.dumps(held, ensure_ascii=False, sort_keys=True)))


def kept_digest(doc: Doc, dec: str) -> str:
    return _digest(doc, dec, ("Durable",), ())


def choice_digest(doc: Doc, dec: str) -> str:
    return _digest(doc, dec, ("Durable",), ("Critique",))


def body_digest(doc: Doc, dec: str) -> str:
    return _digest(doc, dec, ("Chosen", "Durable"), ("Reason", "Critique"))


def chosen(ctx: Context, doc: Doc, dec: str) -> bool:
    """The person chose, and the decision is still what they chose in."""
    return approvals.valid(ctx.records, dec + CHOICE, choice_digest(doc, dec), ("set",)) is not None


def kept(ctx: Context, doc: Doc, dec: str, high: bool) -> bool:
    """The person agreed to the decision as it is now; in a `high` job they also chose in it."""
    if high and not chosen(ctx, doc, dec):
        return False
    return approvals.valid(ctx.records, dec, kept_digest(doc, dec), ("confirm",)) is not None
