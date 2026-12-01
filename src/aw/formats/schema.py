"""How a Markdown artifact is declared (spec SP3a §5.3): once per kind of file, for reader and skeleton alike.

A file is a `# <title>`, head fields (`- Field: value`), then `##` parts: items with an id
(`## REQ-2 — <title>`) and fixed sections (`## Out of scope`). An item has fields right under its
heading, free text, and fixed `###` subsections.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple


@dataclass(frozen=True)
class FieldSpec:
    """`- <name>: <value>`.

    `values`: the allowed values; the first word of the value must be one of them (so `unknown — lý do`
    carries its reason), or the value equals `default`. `human`: only a human command of `aw` writes it
    (spec SP3a §5.7, the † fields); `default` is its value before any record.
    """

    name: str
    required: bool = True
    values: Optional[Tuple[str, ...]] = None
    human: bool = False
    default: Optional[str] = None


@dataclass(frozen=True)
class SectionSpec:
    """A fixed `## <name>` section: fields, then a table with exactly `columns`, or free text."""

    name: str
    required: bool = True
    fields: Tuple[FieldSpec, ...] = ()
    columns: Optional[Tuple[str, ...]] = None
    prose: bool = False
    subheadings: bool = False  # free text that may hold its own `###` headings


def TableSpec(name: str, columns: Tuple[str, ...], required: bool = True) -> SectionSpec:  # noqa: N802
    """A section holding one table with these columns (it may have no rows)."""
    return SectionSpec(name, required=required, columns=columns)


def ProseSpec(name: str, required: bool = True, subheadings: bool = False) -> SectionSpec:  # noqa: N802
    """A section of free text that may not be empty (`none` where there is nothing to say)."""
    return SectionSpec(name, required=required, prose=True, subheadings=subheadings)


TITLE_REQUIRED = "required"
TITLE_OPTIONAL = "optional"
TITLE_NONE = "none"


@dataclass(frozen=True)
class ItemSpec:
    """`## <prefix><joiner><n>[ — <title>]`, any number of them.

    `counted`: ids come from the work's counter in `state.json` and are never reused (spec SP3a §5.2);
    otherwise they run 1, 2, 3… in the file (paragraphs `P<m>` of a source). `quote`: the body is
    exactly one `>` block (the verbatim text of a source). `machine`: only the engine adds these, so
    the skeleton leaves them out. `optional`: fixed subsections that may be absent. `lettered`: the
    prefix of repeated subsections `### <prefix> <A-Z>`; how many there must be is a checker's rule.
    """

    prefix: str
    fields: Tuple[FieldSpec, ...] = ()
    subsections: Tuple[str, ...] = ()
    body_required: bool = True
    title: str = TITLE_OPTIONAL
    joiner: str = "-"
    counted: bool = True
    quote: bool = False
    machine: bool = False
    optional: Tuple[str, ...] = ()
    lettered: Optional[str] = None


@dataclass(frozen=True)
class FileSpec:
    """`title` may hold `<n>`, a number (`# Source <n>`)."""

    kind: str
    title: str
    head: Tuple[FieldSpec, ...] = ()
    items: Tuple[ItemSpec, ...] = ()
    sections: Tuple[SectionSpec, ...] = ()
    ordered: bool = False

    @property
    def quotes(self) -> bool:
        return any(item.quote for item in self.items)
