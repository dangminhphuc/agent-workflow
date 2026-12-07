"""The direct dependencies a Python project declares (spec SP4b2 §5.8): `pyproject.toml` (`[project]
dependencies`, `[project.optional-dependencies]`) and `requirements*.txt`. Only the declaration files, never a
lock file. What cannot be read is said, not skipped."""

from __future__ import annotations

import fnmatch
import json
import os
import re
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

_NAME = re.compile(r"([A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?)\s*(?:\[[^\]]*\])?\s*(.*)")
_SECTION = re.compile(r"\[([^\[\]]+)\]\s*(?:#.*)?")
_STRING = re.compile(r"\"((?:[^\"\\]|\\.)*)\"|'([^']*)'")
_URL = re.compile(r"://|@")


def canonical(name: str) -> str:
    """PEP 503: lower case, runs of `-_.` become one `-`."""
    return re.sub(r"[-_.]+", "-", name).lower()


def is_declaration(path: str) -> bool:
    base = path.rsplit("/", 1)[-1]
    return base == "pyproject.toml" or fnmatch.fnmatch(base, "requirements*.txt")


def _requirement(text: str) -> Optional[Tuple[str, str]]:
    """(canonical name, version part) of one requirement string; None when it is not a plain one."""
    spec = text.split(";", 1)[0].strip()
    if not spec or _URL.search(spec.split("[")[0] if "@" in spec and "==" not in spec else ""):
        return None
    m = _NAME.fullmatch(spec)
    if m is None or ("@" in m.group(2) or "://" in m.group(2)):
        return None
    return canonical(m.group(1)), m.group(2).strip()


def _strip_comment(line: str) -> str:
    out, quote = [], ""
    for ch in line:
        if quote:
            if ch == quote:
                quote = ""
        elif ch in "\"'":
            quote = ch
        elif ch == "#":
            break
        out.append(ch)
    return "".join(out)


def _closed(body: str) -> Optional[int]:
    """The index of the `]` that closes the array `body` opens (strings skipped); None while it is open."""
    depth, quote = 0, ""
    for at, ch in enumerate(body):
        if quote:
            if ch == quote:
                quote = ""
        elif ch in "\"'":
            quote = ch
        elif ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
            if depth == 0:
                return at
    return None


def _array(lines: List[str], start: int, first: str) -> Tuple[Optional[List[str]], int]:
    """The strings of an array that opens in `first` (after `=`), over as many lines as it takes; and the index
    of the last line read. None when it is not an array of strings."""
    body, at = _strip_comment(first).strip(), start
    if not body.startswith("["):
        return None, start
    while _closed(body) is None and at + 1 < len(lines):
        at += 1
        body += "\n" + _strip_comment(lines[at])
    end = _closed(body)
    if end is None:
        return None, at
    inner = body[1:end]
    if _STRING.sub("", inner).replace(",", "").strip():
        return None, at
    return [a or b for a, b in _STRING.findall(inner)], at


def _pyproject(path: str, text: str, found: Dict[str, str], bad: List[str]) -> None:
    lines = text.split("\n")
    section = ""
    n = 0
    while n < len(lines):
        raw = _strip_comment(lines[n]).strip()
        if raw:
            head = _SECTION.fullmatch(raw) if raw.startswith("[") and not raw.startswith("[[") else None
            if head is not None:
                section = head.group(1).strip()
            elif section in ("project", "project.optional-dependencies") and "=" in raw:
                key, _, value = raw.partition("=")
                key = key.strip().strip("\"'")
                wanted = key == "dependencies" if section == "project" else True
                if wanted:
                    items, last = _array(lines, n, value)
                    if items is None:
                        bad.append("%s: `%s` không phải mảng chuỗi" % (path, key))
                    else:
                        for entry in items:
                            got = _requirement(entry)
                            if got is None:
                                bad.append("%s: không đọc được `%s`" % (path, entry[:60]))
                            else:
                                found.setdefault(got[0], got[1])
                    n = last
                elif section == "project" and key == "dynamic" and "dependencies" in value:
                    bad.append("%s: `dependencies` là động, không đọc được" % path)
        n += 1


def _requirements(path: str, text: str, found: Dict[str, str], bad: List[str]) -> None:
    joined: List[str] = []
    carry = ""
    for raw in text.split("\n"):
        line = raw.rstrip()
        if line.endswith("\\"):
            carry += line[:-1] + " "
            continue
        joined.append(carry + line)
        carry = ""
    for line in joined:
        spec = line.split(" #", 1)[0].strip()
        if not spec or spec.startswith("#") or spec.startswith("-"):
            continue
        spec = re.split(r"\s+--hash", spec)[0].strip()
        got = _requirement(spec)
        if got is None:
            bad.append("%s: không đọc được `%s`" % (path, spec[:60]))
        else:
            found.setdefault(got[0], got[1])


def direct(read: Callable[[str], Optional[str]], files: Sequence[str]) -> Tuple[Dict[str, str], List[str]]:
    """name -> version part, from the declaration files among `files`; and what could not be read."""
    found: Dict[str, str] = {}
    bad: List[str] = []
    for path in sorted(f for f in files if is_declaration(f)):
        text = read(path)
        if text is None:
            bad.append("%s: không đọc được file" % path)
        elif path.rsplit("/", 1)[-1] == "pyproject.toml":
            _pyproject(path, text, found, bad)
        else:
            _requirements(path, text, found, bad)
    return found, bad


_UNREAD = re.compile(r": không đọc được `(.+)`$")
_SKIPPED = (".git", "node_modules", ".venv", "venv", "__pycache__", ".tox", ".aw")


def listing(root: Path) -> Tuple[bytes, List[str]]:
    """The direct dependencies of the Python project at `root` as the `aw-deps/1` report (`aw deplist`), and
    what could not be read. It reads declaration files only, so `pinned` is always false: a repo that wants the
    check of the pin lists its dependencies with a command that reads its lock file."""
    files: List[str] = []
    for folder, names, found in os.walk(root):
        names[:] = sorted(n for n in names if n not in _SKIPPED)
        base = Path(folder).relative_to(root)
        files += [(base / n).as_posix() for n in found]

    def read(path: str) -> Optional[str]:
        try:
            return (root / path).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return None

    found_deps, bad = direct(read, [f for f in files if is_declaration(f)])
    # a requirement that is no registry package (an url, a path) is listed as it is written: it is a dependency like
    # another to the checks, new only when the change adds it; other trouble (a file, a dynamic list) stays an error
    spelled = [m.group(1) for m in (_UNREAD.search(b) for b in bad) if m is not None]
    rows = [
        {"ecosystem": "pypi", "name": name, "version": version, "direct": True, "pinned": False}
        for name, version in sorted(found_deps.items())
    ] + [{"ecosystem": "pypi", "name": text, "version": "", "direct": True, "pinned": False} for text in sorted(set(spelled))]
    errors = [b for b in bad if _UNREAD.search(b) is None]
    return json.dumps({"format": "aw-deps/1", "dependencies": rows}, ensure_ascii=False).encode("utf-8"), errors
