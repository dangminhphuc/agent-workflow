"""Spec SP3a §5.2: the normal form of every engine file, and digests of it.

A digest is taken of normalised text only, so a checkout with CRLF, a BOM or trailing blanks has the
same digest as the file the engine wrote.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from typing import Mapping

UNSEEN = "\u2060"  # a word joiner: it parts a word without being seen
_CLOSING = re.compile(r"\b([cfr])((?:los|ix|esolv)(?:e[sd]?)?)\b", re.IGNORECASE)  # `Closes <link>`: as good as `#12`
_CLOSING_LAST = re.compile(_CLOSING.pattern + r"(?=[\W_]*\Z)", re.IGNORECASE)  # the link may stand on the next line
_BOM = "﻿"
_LINE_END = re.compile(r"\r\n?")


def normalise_str(s: str) -> str:
    """No BOM, LF line ends, no trailing whitespace on a line, exactly one final newline, NFC."""
    if s.startswith(_BOM):
        s = s[1:]
    lines = [line.rstrip() for line in _LINE_END.sub("\n", s).split("\n")]
    while lines and not lines[-1]:
        lines.pop()
    return unicodedata.normalize("NFC", "\n".join(lines) + "\n")


def normalise(raw: bytes) -> str:
    """Decode UTF-8 (raises UnicodeDecodeError on anything else) and normalise."""
    return normalise_str(raw.decode("utf-8"))


def nfc(s: str) -> str:
    """`s` as the engine's normalised text spells it: a path as git holds it may be decomposed."""
    return unicodedata.normalize("NFC", s)


def digest(s: str) -> str:
    """`sha256:<hex>` of the UTF-8 bytes of `s`; give it normalised text."""
    return "sha256:" + hashlib.sha256(s.encode("utf-8")).hexdigest()


def set_digest(items: Mapping[str, str]) -> str:
    """The version of an artifact made of several files: the digest of its sorted `path<TAB>digest` lines."""
    return digest("".join("%s\t%s\n" % (path, items[path]) for path in sorted(items)))


def parted(text: str, mark: str = UNSEEN) -> str:
    """`text` with `mark` inside each name, number and closing word that a forge would act on: `@name` calls somebody,
    `Fix #12` closes an issue."""
    closing = _CLOSING if "://" in text else _CLOSING_LAST
    text = re.sub(r"@(?=[A-Za-z0-9])", "@" + mark, text)
    text = re.sub(r"#(?=[0-9])", "#" + mark, text)
    text = re.sub(r"\b(GH-)(?=[0-9])", r"\1" + mark, text, flags=re.IGNORECASE)
    return closing.sub(lambda m: m.group(1) + mark + m.group(2), text)
