"""The empty frame of an artifact (spec SP3a §5.3: the engine hands out frames, the agent fills them).

Every blank is `TODO`, which `parse` reports, so a frame passes only once filled. Fields with a set of
values name the choices; human fields (†) start at their default. Items the engine writes itself are
left out; one example of every other item and every section is in, for the agent to fill or delete.
"""

from __future__ import annotations

from typing import List, Sequence

from aw.formats.read import TODO
from aw.formats.schema import TITLE_REQUIRED, FieldSpec, FileSpec

_OPTIONAL = "tuỳ chọn"


def _value(spec: FieldSpec) -> str:
    if spec.human and spec.default is not None:
        return spec.default
    notes = [] if spec.required else [_OPTIONAL]
    if spec.values:
        notes.append(", ".join(spec.values))
    return TODO + (" (%s)" % ": ".join(notes) if notes else "")


def _fields(specs: Sequence[FieldSpec]) -> List[str]:
    return ["- %s: %s" % (s.name, _value(s)) for s in specs]


def skeleton(spec: FileSpec) -> str:
    parts = ["\n".join(["# " + spec.title.replace("<n>", TODO)] + _fields(spec.head))]
    for item in spec.items:
        if item.machine:
            continue
        id = item.prefix + item.joiner + "1"
        out = ["## " + id + (" — " + TODO if item.title == TITLE_REQUIRED else "")] + _fields(item.fields)
        if item.quote:
            out += ["> " + TODO] if not item.fields else ["", "> " + TODO]
        elif item.body_required:
            out += ["", TODO]
        lettered = ["%s %s" % (item.lettered, letter) for letter in "AB"] if item.lettered else []
        for name in [*item.subsections, *lettered]:
            out += ["", "### " + name, "- " + TODO]
        parts.append("\n".join(out))
    for section in spec.sections:
        out = ["## " + section.name] + _fields(section.fields)
        if section.columns is not None:
            out += [
                "",
                "| " + " | ".join(section.columns) + " |",
                "|" + "---|" * len(section.columns),
                "| " + " | ".join(TODO for _ in section.columns) + " |",
            ]
        elif section.prose:
            out += ["", TODO]
        parts.append("\n".join(out))
    return "\n\n".join(parts) + "\n"
