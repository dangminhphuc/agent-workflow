from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple

from .markdown import ListItem
from .names import split_names


@dataclass(frozen=True)
class Field:
    name: str
    value: str
    line: int
    end_line: int


def _field(fields: Tuple[Field, ...], name: str) -> Optional[str]:
    for f in fields:
        if f.name == name:
            return f.value
    return None


@dataclass(frozen=True)
class InputRow:
    artifact: str
    required: str
    used_for: str
    line: int


@dataclass(frozen=True)
class OutputRow:
    artifact: str
    approval: str
    description: str
    line: int


@dataclass(frozen=True)
class Capability:
    id: str
    name: str
    line: int
    fields: Tuple[Field, ...]

    @property
    def rule(self) -> str:
        return _field(self.fields, "Rule") or ""

    @property
    def judged_by(self) -> str:
        return _field(self.fields, "Judged by") or ""

    @property
    def artifacts(self) -> Tuple[str, ...]:
        return tuple(split_names(_field(self.fields, "Artifact") or "—"))

    @property
    def fail_example(self) -> str:
        return _field(self.fields, "Fail example") or ""

    @property
    def pass_example(self) -> Optional[str]:
        return _field(self.fields, "Pass example")


@dataclass(frozen=True)
class Stage:
    id: str
    order: int
    path: str
    definition: str
    definition_line: int
    inputs: Tuple[InputRow, ...]
    outputs: Tuple[OutputRow, ...]
    capabilities: Tuple[Capability, ...]
    not_in_stage: Tuple[ListItem, ...]
    rationale: Tuple[ListItem, ...]
    text: str
