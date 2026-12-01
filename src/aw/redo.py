"""The redo list (spec SP4b1 §5.6, SP3b §5.7, D-069): what of a stage's output has to be looked at
again after an input changed, worked out from the links the artifacts already hold.

`built_parts` of an output in `state.json` holds the parts of each input as they were when it was
built; the machine marks the items whose links reach a part that changed or is gone. The agent may add
to the list (`aw redo add`), never take from it; the list of a stage goes once the stage is done.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Mapping, Set, Tuple

from aw.checks import Context
from aw.pointers import split_list
from aw.store import _parts

# stage -> its output, its file, the items of it, and what each link field points at
_STAGES: Dict[str, Tuple[str, str, Tuple[str, ...], Tuple[Tuple[str, str, str], ...]]] = {
    "design": ("design", "design.md", ("DEC", "DES"), (("Serves", "requirements", "REQ"),)),
    "breakdown": (
        "task-plan",
        "task-plan.md",
        ("TSK",),
        (("Serves", "requirements", "REQ"), ("Based on", "design", "DEC")),
    ),
}


@dataclass(frozen=True)
class Redo:
    marked: List[Tuple[str, str]]  # (id, why)
    kept: List[str]  # the other items of the output
    added: List[str]  # `REQ`, `DEC` the inputs have gained
    removed: List[str]  # and lost


def items(ctx: Context, stage: str) -> List[str]:
    """The ids of the items of the output of `stage` as saved; none for a stage without a redo list."""
    if stage not in _STAGES:
        return []
    _, rel, prefixes, _ = _STAGES[stage]
    doc = ctx.parsed(rel).doc
    return [] if doc is None else [i.id for i in doc.items if i.id.split("-")[0] in prefixes]


def compute(ctx: Context, stage: str) -> Redo:
    """What the changes of the inputs since the output of `stage` was built touch. Without a record of
    that build nothing is marked."""
    if stage not in _STAGES:
        return Redo([], [], [], [])
    artifact, rel, _, links = _STAGES[stage]
    entry = ctx.state.artifacts.get(artifact)
    built = entry.get("built_parts") if isinstance(entry, dict) else None
    texts = ctx.work.texts()
    changed: Dict[str, str] = {}  # id -> what happened to it
    added: List[str] = []
    removed: List[str] = []
    for _, source, prefix in links:
        old = built.get(source) if isinstance(built, Mapping) else None
        if not isinstance(old, Mapping):
            continue
        now = _parts(texts, source)
        before: Set[str] = {str(k) for k in old if str(k).startswith(prefix + "-")}
        after = {k for k in now if k.startswith(prefix + "-")}
        for key in sorted(before, key=_by_number):
            if key not in after:
                changed[key] = "bị bỏ"
                removed.append(key)
            elif now[key] != old[key]:
                changed[key] = "đổi"
        added += sorted(after - before, key=_by_number)
    marked: List[Tuple[str, str]] = []
    kept: List[str] = []
    doc = ctx.parsed(rel).doc
    for id in items(ctx, stage):
        item = doc.item(id) if doc is not None else None
        if item is None:
            continue
        hit = [p for field, _, _ in links for p in split_list(item.fields.get(field, "")) if p in changed]
        if hit:
            marked.append((id, ", ".join("`%s` %s" % (p, changed[p]) for p in dict.fromkeys(hit))))
        else:
            kept.append(id)
    return Redo(marked, kept, added, removed)


def _by_number(id: str) -> Tuple[int, str]:
    number = id.rsplit("-", 1)[-1]
    return (int(number) if number.isdigit() else 0), id


def entries(ctx: Context, stage: str) -> List[Dict[str, str]]:
    """The list of `stage` as `state.json` holds it; anything of another shape is left out."""
    keys = ("stage", "id", "reason", "by")
    return [
        {k: e[k] for k in keys}
        for e in ctx.state.redo
        if isinstance(e, dict) and all(isinstance(e.get(k), str) for k in keys) and e["stage"] == stage
    ]
