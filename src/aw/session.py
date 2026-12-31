"""Which work an agent session opened in the checkout the works start from is on (spec SP10 §7 q. 5, D-257).

Files under `.aw/session/` of that checkout, never in git: `<session>.json` ties the session to a work, `<session>.asked`
holds what its person asked for until a work is made of it. The hooks read them by the id the agent's harness gives.
Nothing here asks git: whether a session is tied must be known when all else fails.
"""

from __future__ import annotations

import json
import re
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional

from aw.state import write_atomic

FOLDER = ".aw/session"
_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")


@dataclass(frozen=True)
class Asked:
    """What the person typed there last: `words` for a new work, or the name of a `work` to go on with."""

    words: str = ""
    work: str = ""


def _file(home: Path, session: str, kind: str) -> Optional[Path]:
    return home.joinpath(*FOLDER.split("/"), session + kind) if _ID.fullmatch(session) else None


def _read(path: Optional[Path]) -> Optional[Dict[str, Any]]:
    """None: there is no such file. One that cannot be read raises: it must not pass for none."""
    try:
        data = json.loads(path.read_text(encoding="utf-8")) if path is not None else None
    except FileNotFoundError:
        return None
    if data is not None and not isinstance(data, dict):
        raise ValueError("%s sai hình" % FOLDER)
    return data


def _write(home: Path, session: str, kind: str, data: Dict[str, str]) -> None:
    path = _file(home, session, kind)
    if path is None:
        raise ValueError("mã phiên lạ hình")
    path.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(path, json.dumps({"format": 1, **data}, ensure_ascii=False) + "\n")


def tied(home: Path, session: str) -> bool:
    """There is a file that ties the session, readable or not."""
    path = _file(home, session, ".json")
    return path is not None and path.exists()


def bind(home: Path, session: str, work: str, tree: Path) -> None:
    _write(home, session, ".json", {"work": work, "tree": str(tree)})
    forget(home, session)


def bound(home: Path, session: str) -> Optional[Path]:
    """The worktree of the work the session is on; None when it is on none, or when that worktree is gone."""
    data = _read(_file(home, session, ".json"))
    if data is None:
        return None
    tree = Path(str(data["tree"]))
    return tree if tree.is_dir() else None


def leave(home: Path, session: str) -> None:
    path = _file(home, session, ".json")
    if path is not None:
        with suppress(FileNotFoundError):
            path.unlink()


def release(home: Path, work: str) -> None:
    """The work is over: every session on it is back in the checkout the works start from."""
    for path in home.joinpath(*FOLDER.split("/")).glob("*.json"):
        with suppress(OSError, ValueError, AttributeError):
            if json.loads(path.read_text(encoding="utf-8")).get("work") == work:
                path.unlink()


def keep(home: Path, session: str, asked: Asked) -> None:
    _write(home, session, ".asked", {"words": asked.words, "work": asked.work})


def asked(home: Path, session: str) -> Optional[Asked]:
    data = _read(_file(home, session, ".asked"))
    return None if data is None else Asked(str(data.get("words") or ""), str(data.get("work") or ""))


def forget(home: Path, session: str) -> None:
    path = _file(home, session, ".asked")
    if path is not None:
        with suppress(FileNotFoundError):
            path.unlink()
