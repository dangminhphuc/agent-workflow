"""`state.json` of a work (spec SP3a §5.9, SP3b §5.7–§5.8): what the engine keeps beside the artifacts.

Keys the engine of this version does not know are kept as they are, so a later version's data survives.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from aw.formats.work_item import SOURCE_NUMBER
from aw.secrets import scan_secrets

FORMAT = 1
FILE = "state.json"
_SOURCE_NUMBER = re.compile(SOURCE_NUMBER)


RESCUE = ". Người lấy lại bản đã commit"  # how the sentence of `rescue` starts


def rescue(path: Path) -> str:
    """How a person gets a broken file of a work back. Every save is a commit, so `HEAD` holds the last good one."""
    rel = "/".join(path.parts[-4:])
    if not rel.startswith("docs/aw/"):
        return ""
    return RESCUE + " bằng cách chạy ở worktree của việc: `git checkout HEAD -- %s`, rồi nhắn “tiếp”" % rel


class StateError(Exception):
    """`state.json` cannot be read or written."""


@dataclass
class Reopen:
    """A request to reopen `stage`: the id that caused it, why, and who asked (`human` or `agent`)."""

    stage: str
    because: str
    reason: str
    by: str
    extra: Dict[str, Any] = field(default_factory=dict)  # more keys a later task records

    def to_dict(self) -> Dict[str, Any]:
        return {**self.extra, "stage": self.stage, "because": self.because, "reason": self.reason, "by": self.by}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Reopen":
        own = ("stage", "because", "reason", "by")
        extra = {k: v for k, v in data.items() if k not in own}
        return cls(str(data["stage"]), str(data["because"]), str(data["reason"]), str(data["by"]), extra)


def dumps(obj: Any) -> str:
    """The JSON text of every engine file (plan: global constraints)."""
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=2) + "\n"


def write_atomic(path: Path, text: str) -> None:
    """Write through a temporary file in the same directory, then replace: never a half-written file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(".%s.aw-tmp" % path.name)
    try:
        with open(tmp, "wb") as f:
            f.write(text.encode("utf-8"))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


class State:
    def __init__(self, directory: Path) -> None:
        self.dir = Path(directory)
        self.ids: Dict[str, int] = {}  # prefix -> highest id ever given
        self.artifacts: Dict[str, Dict[str, Any]] = {}  # name -> version, parts, built_from
        self.files: Dict[str, str] = {}  # path in the work directory -> digest as saved
        self.reopen: List[Reopen] = []
        self.redo: List[Any] = []
        self.failures: Dict[str, Dict[str, Any]] = {}  # code -> {"count": int, "seen": digest}
        self.pending: Dict[str, Dict[str, str]] = {}  # stage -> built_from handed to the agent
        self.proposed_base: Optional[str] = None
        # number of a source the person typed -> its digest; only `aw source add` adds to it
        self.person_sources: Dict[str, str] = {}
        self.other: Dict[str, Any] = {}

    @property
    def path(self) -> Path:
        return self.dir / FILE

    @classmethod
    def load(cls, directory: Path) -> "State":
        """The state in `directory`; an empty one when there is no file yet."""
        state = cls(directory)
        try:
            raw = state.path.read_bytes()
        except FileNotFoundError:
            return state
        except OSError as e:
            raise StateError("không đọc được %s: %s" % (state.path, e)) from e
        try:
            data = json.loads(raw.decode("utf-8"))
            if not isinstance(data, dict) or data.get("format") != FORMAT:
                raise ValueError("format khác %d" % FORMAT)
            state.ids = {str(k): int(v) for k, v in data.pop("ids", {}).items()}
            state.artifacts = dict(data.pop("artifacts", {}))
            state.files = {str(k): str(v) for k, v in data.pop("files", {}).items()}
            state.reopen = [Reopen.from_dict(r) for r in data.pop("reopen", [])]
            state.redo = list(data.pop("redo", []))
            state.failures = dict(data.pop("failures", {}))
            state.pending = dict(data.pop("pending", {}))
            state.proposed_base = data.pop("proposed_base", None)
            if state.proposed_base is not None and not isinstance(state.proposed_base, str):
                raise ValueError("`proposed_base` không phải chuỗi")
            persons = data.pop("person_sources", {})
            if not isinstance(persons, dict) or not all(
                _SOURCE_NUMBER.fullmatch(k) and isinstance(v, str) for k, v in persons.items()
            ):
                raise ValueError("`person_sources` sai hình")
            state.person_sources = dict(persons)
        except (ValueError, TypeError, KeyError, AttributeError) as e:
            raise StateError("%s hỏng: %s%s" % (state.path, e, rescue(state.path))) from e
        data.pop("format", None)
        state.other = data
        return state

    def to_dict(self) -> Dict[str, Any]:
        return {
            **self.other,
            "format": FORMAT,
            "ids": self.ids,
            "artifacts": self.artifacts,
            "files": self.files,
            "reopen": [r.to_dict() for r in self.reopen],
            "redo": self.redo,
            "failures": self.failures,
            "pending": self.pending,
            "proposed_base": self.proposed_base,
            "person_sources": self.person_sources,
        }

    def to_text(self) -> str:
        return dumps(self.to_dict())

    def save(self) -> None:
        """Write the file (secret-scanned, atomic). It is not committed: the save path of `aw.store` does that."""
        text = self.to_text()
        hits = scan_secrets(text)
        if hits:
            where = ", ".join("dòng %d (%s)" % (h.line, h.kind) for h in hits)
            raise StateError("không ghi %s: có secret ở %s" % (FILE, where))
        try:
            write_atomic(self.path, text)
        except OSError as e:
            raise StateError("không ghi được %s: %s" % (self.path, e)) from e
