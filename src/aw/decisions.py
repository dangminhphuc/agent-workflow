"""The marks of one decision of a design (spec SP3a §5.7, SP4b1 §5.3).

Three digests of a `DEC`, each leaving out what may change under that mark:

- kept (`confirm`): all but `Durable` — the person's word on the decision as they read it;
- choice (`set`, in a `high` job): also not `### Critique`, which the agent writes after the choice;
- body: the decision as it was put to the person, without what choosing added. While it is the same,
  the choice stands; once it differs, the agent takes the choice out and the person chooses again.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, List, Optional, Sequence, Tuple

from aw import approvals
from aw.formats.read import Doc
from aw.text import digest, normalise_str

if TYPE_CHECKING:
    from aw.checks import Context

CHOICE = ":choice"  # `DEC-n:choice` is the target of the record of a choice
DESIGN_FILE = "design.md"
# what follows every step that waits for the person: their `/aw…` command calls the agent back by itself
THEN = "dừng ở đây. Người làm bằng `/aw…` thì phiên tự chạy tiếp; làm cách khác thì họ nhắn “tiếp”"
_CHOOSE = "việc `high`: người chọn ở %s. In gói cho người bằng `aw show` (lệnh `aw choose <DEC-n>`); " + THEN
_KEEP = "việc `high`: người đọc phản biện rồi giữ (`aw confirm <DEC-n>`) hay đổi (`aw choose <DEC-n>`) ở %s. In gói bằng `aw show`; " + THEN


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


def kept(ctx: Context, doc: Doc, dec: str, high: bool, by_person: bool = False) -> bool:
    """The person agreed to the decision as it is now; in a `high` job they also chose in it. A rule that approved the
    whole design of a `normal` job agreed to each (not when `by_person`: only their own word counts then)."""
    from aw.checks import approved_by_rule  # that package imports this module

    if high and not chosen(ctx, doc, dec):
        return False
    if not high and not by_person and approved_by_rule(ctx, "design") is not None:
        return True
    return approvals.valid(ctx.records, dec, kept_digest(doc, dec), ("confirm",)) is not None


def standing(ctx: Context, doc: Doc, dec: str) -> Optional[Tuple[str, str]]:
    """(letter, reason) of the person's choice while the decision is as it was put to them: what the
    save of a `high` job requires the file to hold."""
    found = approvals.in_force(ctx.records, dec + CHOICE, ("set",))
    if found is None or found.extra.get("body") != body_digest(doc, dec):
        return None
    values = found.extra.get("values")
    if not isinstance(values, dict):
        return None
    return str(values.get(dec + ".Chosen")), str(values.get(dec + ".Reason"))


def gate(ctx: Context) -> Optional[Tuple[str, List[str], str]]:
    """The step of a `high` design before any check of the stage (spec SP4b1 §5.3, CAP-design-07):
    (`work` or `human`, what it is about, what to do); None in a `normal` job, once the four steps are
    walked, and while `design` cannot be read (the checks say why).

    Worked out from the saved file and the records; nothing is remembered.
    """
    from aw.checks.design import decision_problems, is_high  # that module imports this one

    parsed = ctx.parsed(DESIGN_FILE)
    if parsed.doc is None or parsed.error is not None or not is_high(ctx):
        return None
    doc = parsed.doc
    found = [i for i in doc.items if i.id.startswith("DEC-")]
    # a person's mark is bound to the text: a decision the checks would send back is fixed first
    broken = {i.id: decision_problems(ctx, i) for i in found}
    ids = [id for id, problems in broken.items() if problems]
    if ids:
        said = "sửa quyết định trước khi trình người: %s; lưu, rồi gọi `aw next`" % "; ".join(
            f.message for id in ids for f in broken[id]
        )
        return "work", ids, said
    unchosen = [i for i in found if not chosen(ctx, doc, i.id)]
    held = {i.id: standing(ctx, doc, i.id) for i in unchosen}
    restore = [(id, choice) for id, choice in held.items() if choice is not None]
    if restore:
        said = "việc `high`: lựa chọn người đã ghi vẫn còn hiệu lực. Ghi lại đúng nó: %s; lưu, rồi gọi `aw next`" % "; ".join(
            "ở %s `Chosen: %s` và `### Reason` là «%s»" % (id, letter, reason) for id, (letter, reason) in restore
        )
        return "work", [id for id, _ in restore], said
    reset = [i.id for i in unchosen if i.fields.get("Chosen") != "none" or {"Reason", "Critique"} & set(i.subsections)]
    if reset:
        said = (
            "việc `high`: chỉ người chọn. Đặt lại `Chosen: none`, bỏ `### Reason` và `### Critique` ở %s, lưu, "
            "rồi gọi `aw next`" % ", ".join(reset)
        )
        return "work", reset, said
    if unchosen:
        ids = [i.id for i in unchosen]
        return "human", ids, _CHOOSE % ", ".join(ids)
    uncriticised = [i.id for i in found if "Critique" not in i.subsections]
    if uncriticised:
        said = (
            "việc `high`: viết `### Critique` (phản biện lựa chọn của người) ở %s; không sửa gì khác của quyết định, "
            "lưu, rồi gọi `aw next`" % ", ".join(uncriticised)
        )
        return "work", uncriticised, said
    unkept = [i.id for i in found if not kept(ctx, doc, i.id, True)]
    if unkept:
        return "human", unkept, _KEEP % ", ".join(unkept)
    if not any(i.id.startswith("DES-") for i in doc.items):
        said = "mọi quyết định đã được người giữ: viết phần còn lại của thiết kế (`DES-n`, `## Trust boundaries`), lưu, rồi gọi `aw next`"
        return "work", ["design"], said
    return None
