"""Lasting knowledge (spec SP3c §5.7): the documents of a commit, what each covers, which relate to files.

A process document (`aw/knowledge/*.md`) says what it covers in its head; a document the declaration
lists covers its folder. A document that cannot be read as asked is kept, covering everything and
saying why: never dropped without a word.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional, Sequence

from aw.declaration import pattern_regex
from aw.git import Git
from aw.markdown import Heading, ListItem, lex_blocks
from aw.text import nfc, normalise

FOLDER = "aw/knowledge/"
KINDS = ("decision", "business-rule", "module")
_FIELD = re.compile(r"([A-Za-z]+):[ \t]+(.+)")
_EVERYTHING = ["**"]


@dataclass(frozen=True)
class Document:
    path: str
    covers: List[str]  # path patterns
    problem: Optional[str] = None


def _read(path: str, raw: bytes) -> Document:
    def broken(why: str) -> Document:
        return Document(path, list(_EVERYTHING), why)

    try:
        text = normalise(raw)
    except UnicodeDecodeError:
        return broken("không phải UTF-8")
    blocks = lex_blocks(text)[0]
    if not blocks or not isinstance(blocks[0], Heading) or blocks[0].level != 1:
        return broken("không mở bằng `# <tiêu đề>`")
    fields = {}
    for block in blocks[1:]:
        m = _FIELD.fullmatch(block.text) if isinstance(block, ListItem) else None
        if m is None:
            break
        fields[m.group(1)] = m.group(2).strip()
    missing = [name for name in ("Kind", "Covers", "From") if name not in fields]
    if missing:
        return broken("đầu file thiếu trường %s" % ", ".join("`%s`" % n for n in missing))
    if fields["Kind"] not in KINDS:
        return broken("`Kind` phải là một trong %s" % ", ".join("`%s`" % k for k in KINDS))
    covers = [c.strip().strip("`") for c in fields["Covers"].split(",")]
    if not all(covers):
        return broken("`Covers` có mẫu rỗng")
    return Document(path, covers)


def _folder_of(path: str) -> str:
    folder, slash, _ = path.rpartition("/")
    return folder + "/**" if slash else "**"


def documents(git: Git, commit: str, declared: Sequence[str]) -> List[Document]:
    """Every knowledge document at `commit`, by path. `declared`: the patterns of `## Knowledge documents`."""
    wanted = [pattern_regex(p) for p in declared]
    found: List[Document] = []
    for path in git.ls(commit, ""):
        own = path.startswith(FOLDER) and "/" not in path[len(FOLDER) :] and path.endswith(".md")
        if own:
            found.append(_read(path, git.show(commit, path) or b""))
        elif any(w.fullmatch(path) for w in wanted):
            found.append(Document(path, [_folder_of(path)]))
    return found


def relevant(found: Sequence[Document], files: Sequence[str]) -> List[Document]:
    """The documents whose scope holds at least one of `files`."""
    out = []
    for document in found:
        wanted = [pattern_regex(p) for p in document.covers]
        if any(w.fullmatch(nfc(f)) for w in wanted for f in files):
            out.append(document)
    return out
