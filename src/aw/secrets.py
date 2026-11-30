"""Spec SP4a §5.4: the secret scanner and the masking of personal data.

Every durable write of the engine passes `scan_secrets`. Nothing here reads the environment, a flag or
a file, so nothing can switch it off. A hit says the line and the kind, never the value.

Every expression is written to stay linear on large input: repetitions are bounded, or one cannot
start again inside the run it has just read.
"""

from __future__ import annotations

import math
import re
from bisect import bisect_left
from collections import Counter
from dataclasses import dataclass
from typing import Callable, Dict, Iterator, List, Match, Optional, Pattern, Sequence, Set, Tuple


@dataclass(frozen=True)
class SecretHit:
    line: int
    kind: str


# --- secrets with a shape of their own -------------------------------------------------------------

_NOT_AFTER_WORD = r"(?<![A-Za-z0-9])"

_SHAPES: Tuple[Tuple[str, Pattern[str]], ...] = (
    ("private-key", re.compile(r"-{4,5} ?BEGIN [A-Z0-9 ]{0,40}PRIVATE KEY(?: BLOCK)? ?-{4,5}")),
    ("aws", re.compile(_NOT_AFTER_WORD + r"(?:AKIA|ASIA)[A-Z0-9]{16}(?![A-Za-z0-9])")),
    ("github", re.compile(_NOT_AFTER_WORD + r"(?:gh[pousr]_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{22})")),
    (
        "slack",
        re.compile(
            _NOT_AFTER_WORD + r"(?:xox[abeoprs]|xapp)-(?=[A-Za-z-]{0,100}[0-9])[A-Za-z0-9-]{10}"
            r"|hooks\.slack\.com/services/T[A-Z0-9]{1,20}/B[A-Z0-9]{1,20}/[A-Za-z0-9]{20}"
        ),
    ),
    (
        "google",
        re.compile(
            _NOT_AFTER_WORD + r"(?:AIza[A-Za-z0-9_-]{35}|GOCSPX-[A-Za-z0-9_-]{28}|ya29\.[A-Za-z0-9_-]{30})"
        ),
    ),
    (
        "stripe",
        re.compile(_NOT_AFTER_WORD + r"(?:(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{16}|whsec_[A-Za-z0-9]{24})"),
    ),
)

# --- JWT -------------------------------------------------------------------------------------------

_DOTTED_RUN = re.compile(r"[A-Za-z0-9_.-]+")


def _has_jwt(line: str) -> bool:
    for run in _DOTTED_RUN.finditer(line):
        parts = run.group().split(".")
        for head, payload, signature in zip(parts, parts[1:], parts[2:]):
            start = head.find("eyJ")
            if start < 0 or len(head) - start < 10 or len(payload) < 8:
                continue
            # an unsigned token has an empty signature, but its payload is still encoded JSON
            if len(signature) >= 8 or payload.startswith("eyJ"):
                return True
    return False


# --- placeholders ----------------------------------------------------------------------------------


# `{name}`, `$NAME`, `%s`, `%(name)s`: a placeholder only when it is the whole value, and only in the
# letter case such names are written in
_NAMED_PLACEHOLDER = re.compile(r"\{[a-z_][a-z0-9_]*\}|\$[A-Z_][A-Z0-9_]*|%s|%\([a-z_][a-z0-9_]*\)s")


def _is_placeholder(value: str, whole: bool = True) -> bool:
    """Does `value` only hold a place? `whole` is false when more is glued to what was read of it."""
    if whole and _NAMED_PLACEHOLDER.fullmatch(value):
        return True
    if value.startswith("${"):
        return "}" in value
    return value.startswith(("<", "[redacted")) or value.strip("*") == ""


# --- password in a URL -----------------------------------------------------------------------------

_URL_USERINFO = re.compile(r"://[^/\s:@\"'`]{0,256}:(?P<userinfo>[^/\s\"'`]{1,2048})@")
_PORT_THEN_QUERY = re.compile(r"[0-9]{1,5}[?#]")


def _has_url_password(line: str) -> bool:
    for match in _URL_USERINFO.finditer(line):
        found = match.group("userinfo")
        if not _is_placeholder(found) and not _PORT_THEN_QUERY.match(found):
            return True
    return False


# --- assignment to a telling name ------------------------------------------------------------------

_MIN_LENGTH = 8
_MIN_ENTROPY = 3.0

_KEYWORD = re.compile(r"password|passwd|secret|token|api[_-]?key", re.IGNORECASE)
_NAME_REST = r"[\w-]{0,100}"
# what may stand between the name and the operator: closing quotes and brackets, Markdown emphasis
_CLOSERS = r"(?:\\?[\"'`\])]|\*\*|__){0,4}[ \t]{0,200}"
# A type between the name and a lone `=` that has something after it: `name: Optional[str] = …`
_TYPED = re.compile(
    _NAME_REST + _CLOSERS + r":[ \t]{0,20}(?P<type>[A-Za-z_][\w.]{0,60}(?:\[[\w.\[\], |]{0,60}\])?"
    r"(?:[ \t]{0,4}\|[ \t]{0,4}[\w.]{1,40}){0,4})(?P<gap>[ \t]{0,20})=(?![=>])(?=[ \t]{0,200}\S)"
)
# a type name without digits cannot be taken for a value
_ONLY_TYPE = re.compile(r"[A-Za-z_.]+")
# `=`, `:`, `:=`, `=>`. Not `==` or `!=`, which compare; not `::`, which joins the names of a test.
_AFTER_NAME: Tuple[Pattern[str], ...] = (
    re.compile(_NAME_REST + _CLOSERS + r"(?::=|=>|=(?!=)|:(?!:))"),
    # Go: `name string = …`
    re.compile(_NAME_REST + r"[ \t]{1,20}string[ \t]{0,20}=(?!=)"),
    # a dotted name, as in a properties file; only before `=`, so that `token.py: …` is not one
    re.compile(_NAME_REST + r"(?:\.[\w-]{1,50}){1,6}" + _CLOSERS + r"(?::=|=(?!=))"),
)
_BEFORE_VALUE = re.compile(
    r"[ \t]{0,200}(?:(?:\*\*|__)[ \t]{1,20})?(?:[rbuf]{1,2}(?=[\"'`]))?(?:\\?(?P<quote>[\"'`]){1,3})?"
)
_VALUE_IN = {quote: re.compile(r"[^\s%s]{0,512}" % quote) for quote in "\"'`"}
_BARE_VALUE = re.compile(r"[^\s\"`]{0,512}")
# what may follow a bare value that has been read in full
_BARE_END = re.compile(r"[\\,;:.'\"`)\]}]{0,8}(?=\s|$)")
# bare values that are code rather than a secret (D-090): dotted names, or lower-case letters and `_`
_NAMES = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)+|[a-z_]+")
# the `(`/`[` test reads a bare value up to the first of these: what follows may be another field,
# option or comment
_BARE_CUT = re.compile(r"[;&,#'|]")
_OPENER_OF = {")": "(", "]": "[", "}": "{"}
# a string literal; one never closed runs to the end of the line. `'` after a letter is an apostrophe.
# unrolled, so that a long literal does not cost one backtracking state for each character
_LITERAL = re.compile(
    r"\"[^\"\\]*(?:\\.[^\"\\]*)*(?:\"|\\?$)"
    r"|`[^`\\]*(?:\\.[^`\\]*)*(?:`|\\?$)"
    r"|(?:(?<![A-Za-z0-9_])|(?<=\b[rRbBuUfF])|(?<=\b[rRbBuUfF]{2}))'[^'\\]*(?:\\.[^'\\]*)*(?:'|\\?$)"
)
# what stands before a literal that is a fallback: a comma (and perhaps `default=` or its like), `or`,
# `||`, `??`, then opening brackets
_BEFORE_DEFAULT = re.compile(
    r"(?:,(?:[ \t]{0,40}(?i:default(?:_?value)?|fallback)[ \t]{0,20}=)?|\|\||\?\?|(?<![\w.])or(?!\w))"
    r"[ \t(\[{]{0,40}(?:[rRbBuUfF]{1,2})?(?:\"\"|'')?\Z"
)
_BACKSLASHES = re.compile(r"\\*")
# an escaped character is consumed whole, so a quote matched on its own is not escaped
_QUOTE_OR_ESCAPE = re.compile(r"\\.|[\"`]")


def _entropy(value: str) -> float:
    """Shannon entropy in bits per character."""
    total = len(value)
    return -sum(n / total * math.log2(n / total) for n in Counter(value).values())


def _looks_secret(value: str) -> bool:
    return len(value) >= _MIN_LENGTH and _entropy(value) >= _MIN_ENTROPY


def _closes_at(text: str, pos: int, quote: str) -> bool:
    """Does `quote`, escaped or not, stand at `pos`? Nothing of the line is copied to find out."""
    escapes = _BACKSLASHES.match(text, pos)
    assert escapes is not None  # it matches the empty string
    return text.startswith(quote, escapes.end())


class _Line:
    """One line, with what the assignment rule asks about the text before a value."""

    def __init__(self, text: str) -> None:
        self.text = text
        # found once, so that a line with many names is still read in linear time
        self._quotes: Dict[str, List[int]] = {'"': [], "`": []}
        for match in _QUOTE_OR_ESCAPE.finditer(text):
            if match.group() in self._quotes:
                self._quotes[match.group()].append(match.start())
        self._openers = {opener: text.find(opener) for opener in _OPENER_OF.values()}
        self._last_default: Optional[int] = None

    def open_quote(self, pos: int) -> str:
        """The `"` or backtick still open at `pos`, or nothing."""
        for quote, places in self._quotes.items():
            if bisect_left(places, pos) % 2:
                return quote
        return ""

    def without_closers(self, value: str, pos: int) -> str:
        """`value`, which starts at `pos`, less the brackets at its end that close one opened before."""
        end = len(value)
        while end and value[end - 1] in _OPENER_OF and 0 <= self._openers[_OPENER_OF[value[end - 1]]] < pos:
            end -= 1
        return value[:end]

    def secret_default_after(self, pos: int) -> bool:
        """Does a fallback string that is a secret start after `pos`?"""
        if self._last_default is None:
            self._last_default = max(
                (m.start() for m in _LITERAL.finditer(self.text) if self._is_secret_default(m.start())),
                default=-1,
            )
        return self._last_default > pos

    def _is_secret_default(self, pos: int) -> bool:
        """Is the literal that opens at `pos` a fallback holding a secret?"""
        quote = self.text[pos]
        found = _VALUE_IN[quote].match(self.text, pos + 1)
        assert found is not None
        value = found.group().rstrip("\\")
        whole = _closes_at(self.text, pos + 1 + len(value), quote)
        if not _looks_secret(value) or _is_placeholder(value, whole):
            return False
        # last, as it is the dearest question and few strings get this far
        return _BEFORE_DEFAULT.search(self.text, max(0, pos - 200), pos) is not None


def _is_secret_at(line: _Line, pos: int) -> bool:
    """Is what starts at `pos`, read as the value of a telling name, a secret?"""
    text = line.text
    before = _BEFORE_VALUE.match(text, pos)
    assert before is not None  # every part of it is optional
    start = before.end()
    quote = before.group("quote")
    found = (_VALUE_IN[quote] if quote else _BARE_VALUE).match(text, start)
    assert found is not None
    # a value inside a quote opened earlier on the line is quoted too
    quote = quote or line.open_quote(start)
    # the backslash of an escaped closing quote, or the punctuation that follows a bare value
    value = found.group().rstrip("\\" if quote else "\\,;.'")
    if not quote:
        cut = _BARE_CUT.search(value)
        head = value[: cut.start()] if cut else value
        if "(" in head or "[" in head:
            # the call or subscript is code, but the strings it falls back on are still read (D-091)
            return line.secret_default_after(start)
    if not _looks_secret(value):
        return False
    end = start + len(value)
    if quote:
        whole = _closes_at(text, end, quote)
    else:
        whole = _BARE_END.match(text, end) is not None
        if whole and _NAMES.fullmatch(line.without_closers(value, start)):
            return False
    return not _is_placeholder(value, whole)


def _operators(line: str, pos: int) -> Iterator[Match[str]]:
    """The ways to read what follows a name ending at `pos` as an assignment."""
    typed = _TYPED.match(line, pos)
    if typed is not None:
        yield typed
        # `=` glued to a bare word may be the padding of a value, and a word with digits may be a value
        if typed.group("gap") and _ONLY_TYPE.fullmatch(typed.group("type")):
            return
    for pattern in _AFTER_NAME:
        found = pattern.match(line, pos)
        if found is not None:
            yield found


def _has_assignment(text: str) -> bool:
    keywords = list(_KEYWORD.finditer(text))
    if not keywords:
        return False
    line = _Line(text)
    return any(
        _is_secret_at(line, operator.end())
        for keyword in keywords
        for operator in _operators(text, keyword.end())
    )


_CHECKS: Tuple[Tuple[str, Callable[[str], bool]], ...] = tuple(
    [(kind, lambda line, p=pattern: p.search(line) is not None) for kind, pattern in _SHAPES]
) + (("jwt", _has_jwt), ("url-password", _has_url_password), ("assignment", _has_assignment))


def scan_secrets(text: str) -> List[SecretHit]:
    """One hit for each line and kind, in line order. Lines end at `\\n` only."""
    return [
        SecretHit(number, kind)
        for number, line in enumerate(text.split("\n"), start=1)
        for kind, found in _CHECKS
        if found(line)
    ]


# --- personal data ---------------------------------------------------------------------------------

DEFAULT_PII: Tuple[str, ...] = ("default",)

_REDACTED = "[redacted: pii]"

# email, Vietnamese phone number, 12-digit identity number; card numbers need Luhn and come apart
_BUILT_IN: Tuple[Pattern[str], ...] = (
    re.compile(r"(?<![\w.%+-])[\w.%+-]{1,254}@(?:[\w-]{1,63}\.){1,20}[^\W\d_]{2,63}"),
    re.compile(r"(?<!\d)(?<!\d\.)(?:\+84[ .-]?|\b0)\d(?:[ .-]?\d){8}\b"),
    re.compile(r"(?<![\w-])\d{12}(?![\w-])"),
)
_DIGIT_RUN = re.compile(r"\d+(?:[ -]\d+)*")
_DIGITS = re.compile(r"\d+")
_CARD_MIN, _CARD_MAX = 13, 19

_MARK_BRACES = re.compile(r"(?P<pii>\{\{[ \t]{0,20}pii[ \t]{0,20}:[ \t]{0,200})|(?P<open>\{\{(?!\{))|\}\}", re.IGNORECASE)
_BLANK_LINE = re.compile(r"\r?\n[ \t]*\r?\n")

Span = Tuple[int, int]


def default_pii_expressions() -> Tuple[str, ...]:
    """What the pattern `default` stands for, written out: a change to the built-in set shows here."""
    return tuple(p.pattern for p in _BUILT_IN) + ("luhn %d-%d" % (_CARD_MIN, _CARD_MAX),)


def _luhn(digits: str) -> bool:
    total = 0
    for index, char in enumerate(reversed(digits)):
        number = int(char) * (2 if index % 2 else 1)
        total += number - 9 if number > 9 else number
    return total % 10 == 0


def _is_word(char: str) -> bool:
    return char.isalnum() or char == "_"


def _card_spans(text: str) -> Iterator[Span]:
    """Card numbers: a whole run of digit groups, or some neighbouring groups inside a longer run."""
    for run in _DIGIT_RUN.finditer(text):
        groups = [(m.start(), m.end()) for m in _DIGITS.finditer(text, run.start(), run.end())]
        # a group glued to a word belongs to an identifier or a digest
        if run.start() > 0 and _is_word(text[run.start() - 1]):
            groups = groups[1:]
        if groups and run.end() < len(text) and _is_word(text[run.end()]):
            groups = groups[:-1]
        if not groups:
            continue
        whole = "".join(text[a:b] for a, b in groups)
        if _CARD_MIN <= len(whole) <= _CARD_MAX and _luhn(whole):
            yield groups[0][0], groups[-1][1]
            continue
        first = 0
        while first < len(groups):
            digits = ""
            last = -1
            for index in range(first, len(groups)):
                a, b = groups[index]
                # printed card numbers have no group shorter than three digits
                if b - a < 3 or len(digits) + b - a > _CARD_MAX:
                    break
                digits += text[a:b]
                if len(digits) >= _CARD_MIN and _luhn(digits):
                    last = index
            if last < 0:
                first += 1
            else:
                yield groups[first][0], groups[last][1]
                first = last + 1


def _marks(text: str) -> Tuple[List[Span], List[Span]]:
    """The `{{pii: …}}` marks: what each covers, and the braces to drop when the text is kept.

    Braces may nest. A mark that is never closed covers the rest of its paragraph.
    """
    covered: List[Span] = []
    braces: List[Span] = []
    opened: List[Tuple[bool, int, int]] = []  # is a mark, start, end of the opening braces
    for brace in _MARK_BRACES.finditer(text):
        if brace.group("pii") is not None:
            opened.append((True, brace.start(), brace.end()))
        elif brace.group("open") is not None:
            if opened:
                opened.append((False, brace.start(), brace.end()))
        elif opened:
            is_mark, start, end = opened.pop()
            if is_mark:
                covered.append((start, brace.end()))
                braces += [(start, end), (brace.start(), brace.end())]
    blank_start, blank_end = -1, -1
    for is_mark, start, end in opened:  # in order of position, so one forward search is enough
        if not is_mark:
            continue
        if blank_start < end:
            blank = _BLANK_LINE.search(text, end)
            blank_start, blank_end = (blank.start(), blank.end()) if blank else (len(text), len(text))
        covered.append((start, blank_start))
        braces.append((start, end))
    return covered, braces


def _replace(text: str, spans: Sequence[Span], with_: str) -> str:
    """Replace each span; spans that overlap are replaced once, as one."""
    merged: List[Span] = []
    for start, end in sorted(spans):
        if merged and start < merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    out: List[str] = []
    done = 0
    for start, end in merged:
        out += [text[done:start], with_]
        done = end
    out.append(text[done:])
    return "".join(out)


def mask_pii(text: str, patterns: Sequence[str], enabled: bool) -> str:
    """Hide what matches `patterns` and what is marked `{{pii: …}}`.

    `patterns` are regular expressions; the entry `default` stands for the built-in set. With
    `enabled` false only the braces of the marks are removed.
    """
    covered, braces = _marks(text)
    if not enabled:
        return _replace(text, braces, "")
    spans: Set[Span] = set(covered)
    for number, pattern in enumerate(patterns, start=1):
        if pattern == "default":
            expressions: Sequence[Pattern[str]] = _BUILT_IN
            spans.update(_card_spans(text))
        else:
            try:
                expressions = (re.compile(pattern),)
            except re.error:
                # the pattern itself may hold personal data, so only its place is named
                raise ValueError(f"mẫu che dữ liệu cá nhân không hợp lệ: mẫu thứ {number}") from None
        for expression in expressions:
            spans.update(m.span() for m in expression.finditer(text) if m.end() > m.start())
    return _replace(text, list(spans), _REDACTED)
